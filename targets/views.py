from decimal import Decimal
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import IntegrityError, OperationalError
from django.shortcuts import redirect
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods
from accounts.views import live_render
from finance.models import FinancialProfile, Category, Target
from engine.money import format_minor
from engine.target_math import add_months
from income.services import local_today
from .forms import TargetCreationForm
from .rent import display_rows
from .services import (create_target, revise_target, advance_periods, complete_goal, renew_annual, latest_cycle,state)


def context(p, section, selected):
    today=local_today(p)
    qs=Target.objects.for_user(p.user).filter(archived_at__isnull=True).select_related('category').order_by('name')
    targets=list(qs); used={t.category_id for t in targets}
    parents=set(Category.objects.for_user(p.user).exclude(parent__isnull=True).values_list('parent_id',flat=True))
    leaves=[c for c in Category.objects.for_user(p.user).filter(archived_at__isnull=True).exclude(role='unallocated').order_by('name') if c.pk not in parents|used]
    def fmt(n): return f'{p.base_currency} {format_minor(n,p.minor_scale)}'
    rows=[]; totals=dict(planned=0,funded=0,paid=0,remaining=0)
    for t in targets:
        if section=='bills' and t.subtype!='bill': continue
        if selected and selected!=t.kind: continue
        c=latest_cycle(t)
        if not c: continue
        s=state(c); closed=c.status=='closed'
        if closed and c.close_snapshot:
            from engine.target_math import funding
            snap=c.close_snapshot; s=funding(snap['planned_minor'],snap['paid_minor'],snap['balance_minor'],t.subtype,closed=True)
        overdue=c.status=='overdue' or (not closed and c.end_date_exclusive and c.end_date_exclusive<=today)
        due=c.revision.due_date
        if t.kind!='annual':
            due=t.revisions.order_by('revision').first().due_date
        if due and t.kind=='monthly':
            due=c.start_date.replace(day=min(due.day,(add_months(c.start_date,1)-c.start_date).days))
        pending=t.revisions.order_by('-revision').first()
        rows.append(dict(target=t,cycle=c,planned=fmt(s.planned),paid=fmt(s.paid),reserve=fmt(s.balance),remaining=fmt(s.remaining),outstanding=fmt(max(0,s.planned-s.paid)),carry=fmt(c.carry_in_minor),due=due,overdue=overdue,status='Overdue / advance required' if overdue and c.status!='overdue' else 'Overdue' if overdue else s.status,payment=s.payment_status,progress=f'{Decimal(s.progress)*100/Decimal(s.planned):.1f}',bar=min(100,max(0,s.progress*100//s.planned)),can_complete=t.kind=='one_time' and not closed and s.remaining==0 and s.balance>=0,can_revise=t.kind!='annual' and not closed,can_renew=t.kind=='annual' and closed,amount=str(Decimal(s.planned).scaleb(-p.minor_scale)),pending=fmt(pending.amount_minor) if pending.pk!=c.revision_id else '',pending_date=pending.start_date,hero=t.subtype in ('debt','rent')))
        if t.subtype=='rent':
            rent_rows=display_rows(c,today)
            for item in rent_rows:
                for field in ('planned','carry_in','need','contributions','remaining','carry_out'):
                    if field in item: item[field]=fmt(item[field])
            rows[-1]['rent_rows']=rent_rows
        if t.subtype=='bill' and not closed:
            totals['planned']+=s.planned;totals['funded']+=min(max(0,s.balance),max(0,s.planned-s.paid));totals['paid']+=s.paid;totals['remaining']+=s.remaining
    return dict(section=section,page_title='Recurring Bills' if section=='bills' else 'Targets & Goals',profile=p,rows=rows,leaves=leaves,totals={k:fmt(v) for k,v in totals.items()},selected=selected,filters=[('','All Targets'),('monthly','Monthly'),('annual','Yearly'),('rolling','Rolling'),('one_time','One-Time')],design_preview=settings.DEBUG and settings.NOOT_ENABLE_PREVIEW)


@never_cache
@login_required
@require_http_methods(['GET','POST'])
def target_page(request, section='targets'):
    p=FinancialProfile.objects.for_user(request.user).filter(setup_complete=True).first()
    if not p: return redirect('setup')
    error=''; status=200
    route='day10-bills' if section=='bills' else 'day10-targets'
    create_form=TargetCreationForm(p,section,request.POST if request.method=='POST' and request.POST.get('action')=='create' else None)
    if request.method=='POST':
        try:
            revision=int(request.POST.get('revision','')); action=request.POST.get('action')
            if action=='create' and not create_form.is_valid():
                raise ValidationError('Review the target fields highlighted below and try again.')
            if action=='advance': advance_periods(request.user,revision)
            elif action=='create': create_target(request.user,revision,request.POST)
            elif action=='revise': revise_target(request.user,revision,request.POST)
            elif action=='complete': complete_goal(request.user,revision,request.POST)
            elif action=='renew': renew_annual(request.user,revision,request.POST)
            else: raise ValidationError('Unknown target action.')
        except (ValueError,TypeError,ValidationError) as exc:
            error=' '.join(exc.messages) if isinstance(exc,ValidationError) else 'Invalid request.';status=400
        except (IntegrityError,OperationalError): error='Unable to save. Reload and retry; no partial changes were committed.';status=409
        else:
            from accounts.views import variant
            return redirect(reverse(route)+'?layout='+variant(request)+'&saved=1')
        p.refresh_from_db()
    selected=request.GET.get('kind','') if section=='targets' else ''
    if selected not in ('','monthly','annual','rolling','one_time'): selected=''
    ctx=context(p,section,selected);ctx.update(target_error=error,target_form=create_form,saved=request.GET.get('saved')=='1' and request.method=='GET',target_route=route)
    return live_render(request,'workspace',ctx,status=status)
