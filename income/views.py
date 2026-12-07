from uuid import UUID
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Q
from django.db import IntegrityError, OperationalError
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe
from accounts.views import live_render
from engine.money import format_minor
from finance.models import AllocationTrace, FinancialEvent, FinancialProfile, LedgerEntry
from .forms import HistoryFilter, IncomePreviewForm
from .confirmation import preview_income, confirm_income
from accounts.views import variant


def current_profile(request):
    return FinancialProfile.objects.for_user(request.user).filter(setup_complete=True).select_related('active_rule_set').first()


def owned_income(user):
    return FinancialEvent.objects.for_user(user).filter(kind='income',source__user=user,rule_set__user=user).select_related('source','rule_set','reversal')


def event_summary(event, profile):
    labels = event.label_snapshot if isinstance(event.label_snapshot, dict) else {}
    # Earlier test fixtures may lack snapshots; clearly label the fallback.
    source_name = labels.get('source_name') or event.source.name
    base = labels.get('base_currency') or profile.base_currency
    scale = labels.get('minor_scale', profile.minor_scale)
    if type(scale) is not int or not 0 <= scale <= 3:
        scale = profile.minor_scale
    reversal = getattr(event,'reversal',None)
    return {'id':event.pk,'date':event.local_date,'description':event.description,
            'source':source_name,'source_snapshot':bool(labels.get('source_name')),
            'original':f'{event.original_quantity_text} {event.currency}',
            'rate':event.fx_rate_text,'converted':f'{base} {format_minor(event.base_amount_minor,scale)}',
            'base':base,'scale':scale,'rule_version':event.rule_set.version,
            'reversed':bool(reversal and reversal.user_id==event.user_id),'notes':event.notes,
            'posted_at':event.posted_at}


def history_context(request, p):
    form=HistoryFilter(request.user,request.GET)
    qs=owned_income(request.user).order_by('-local_date','-posting_seq')
    if form.is_valid():
        q=form.cleaned_data['q']
        if q:
            condition=Q(description__icontains=q)|Q(label_snapshot__source_name__icontains=q)|Q(source__name__icontains=q)
            try: condition |= Q(pk=UUID(q))
            except ValueError: pass
            qs=qs.filter(condition)
        if form.cleaned_data['source_filter']:
            qs=qs.filter(source=form.cleaned_data['source_filter'])
    else:
        # Invalid or foreign filters must never broaden the result set.
        qs=qs.none()
    page=Paginator(qs,20).get_page(request.GET.get('page'))
    query=request.GET.copy(); query.pop('page',None)
    # Carry only supported, bounded query parameters, not arbitrary input.
    from urllib.parse import urlencode
    params={k:query[k][:120] for k in ('q','source_filter','layout') if k in query}
    return {'history_filter':form,'history_rows':[event_summary(e,p) for e in page.object_list],
            'history_page':page,'history_count':page.paginator.count,'history_query':urlencode(params)}


def page_context(p):
    return {'section':'income','page_title':'Income Log','profile':p,
            'design_preview':settings.DEBUG and settings.NOOT_ENABLE_PREVIEW}


@never_cache
@login_required
@require_http_methods(['GET','POST'])
def income_page(request):
    p=current_profile(request)
    if not p: return redirect('setup')
    action=request.POST.get('action') if request.method=='POST' else None
    form=IncomePreviewForm(p,request.POST if action=='preview' else None)
    ctx=page_context(p); status=200
    if request.method=='POST':
        try:
            if action=='confirm':
                event=confirm_income(request.user,request.POST.get('confirmation_token'))
                from django.urls import reverse
                return redirect(reverse('income-receipt',kwargs={'event_id':event.pk})+'?layout='+variant(request))
            if action!='preview':
                raise ValidationError('Preview and confirm the win before posting.')
            if not form.is_valid():
                status=400
            else:
                old,p,intent,plan,detail=preview_income(request.user,form.cleaned_data)
                if old: return redirect('income-receipt',event_id=old.pk)
                labels,token=detail
                c=intent.conversion
                initial=dict(plan.initial); final={key:0 for key in initial}
                for line in plan.lines: final[line.destination]=final.get(line.destination,0)+line.amount
                def fmt(n): return format_minor(n,c.minor_scale)
                rows=[{'name':labels[key],'initial':fmt(initial.get(key,0)),'amount':fmt(value)} for key,value in final.items()]
                traces=[{'origin':labels[line.origin],'destination':labels[line.destination],'amount':fmt(line.amount),'reason':line.reason} for line in plan.lines]
                # The explicit period command may have advanced the profile revision.
                revised=request.POST.copy(); revised['revision']=str(p.revision)
                form=IncomePreviewForm(p,revised)
                ctx.update(profile=p,preview={'reference':str(intent.request_key),'original':f'{c.quantity_text} {c.currency}',
                   'rate':c.rate_text,'converted':f'{c.base_currency} {fmt(c.base_minor)}','date':intent.local_date,
                   'description':intent.description,'source':intent.source_name,'notes':intent.notes,
                   'rule_version':intent.rule_version,'rows':rows,'trace':traces,'token':token})
        except ValidationError as exc:
            ctx['confirmation_error']=' '.join(exc.messages);status=400
            p=current_profile(request)
            # Do not silently create a new key or revision on a failed confirmation.
            # The original preview can be retried using browser Back while still valid.
        except (IntegrityError,OperationalError):
            ctx['confirmation_error']='Unable to complete the operation. Check Income History before retrying the same confirmation.';status=409
            p=current_profile(request)
    ctx.update(profile=p,form=form,income_bound=request.method=='POST',**history_context(request,p))
    return live_render(request,'workspace',ctx,status=status)


@never_cache
@login_required
@require_safe
def income_receipt(request,event_id):
    p=current_profile(request)
    if not p: return redirect('setup')
    event=get_object_or_404(owned_income(request.user),pk=event_id)
    receipt=event_summary(event,p)
    labels=event.label_snapshot if isinstance(event.label_snapshot,dict) else {}
    cat_labels=labels.get('category_labels',{})
    if not isinstance(cat_labels,dict): cat_labels={}
    trace=AllocationTrace.objects.filter(event=event,origin_leaf__user=request.user,destination_leaf__user=request.user,
                ledger_entry__event=event,ledger_entry__category__user=request.user).select_related('origin_leaf','destination_leaf').order_by('sequence')
    rows=[]; total=0; valid=True; traced_ids=set()
    for line in trace.select_related('ledger_entry'):
        total+=line.amount_minor
        credit=line.ledger_entry
        traced_ids.add(credit.pk)
        valid=valid and credit.category_id==line.destination_leaf_id and credit.signed_delta_minor==line.amount_minor
        rows.append({'origin':cat_labels.get(str(line.origin_leaf_id),line.origin_leaf.name),
                     'destination':cat_labels.get(str(line.destination_leaf_id),line.destination_leaf.name),
                     'amount':f'{receipt["base"]} {format_minor(line.amount_minor,receipt["scale"])}','reason':line.reason})
    ledger_ids=set(LedgerEntry.objects.filter(event=event).values_list('pk',flat=True))
    receipt.update(rows=rows, trace_reconciles=bool(rows) and valid and traced_ids==ledger_ids and total==event.base_amount_minor)
    return live_render(request,'workspace',dict(page_context(p),receipt=receipt))
