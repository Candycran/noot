from datetime import date
from uuid import UUID
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import IntegrityError,OperationalError
from django.db.models import Q
from django.shortcuts import get_object_or_404,redirect
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods,require_safe
from accounts.views import live_render,variant
from income.views import current_profile
from income.services import local_today
from engine.money import format_minor
from finance.models import FinancialEvent
from .forms import ExpenseForm
from .services import CLASSES,preview_expense,confirm_expense


def owned(user):return FinancialEvent.objects.for_user(user).filter(kind__in=('expense','capital_deployment'),category__user=user).select_related('category','category__parent','reversal')

def summary(e,p):
    s=e.label_snapshot or {};base=s.get('base_currency',p.base_currency);scale=s.get('minor_scale',p.minor_scale)
    return dict(id=e.pk,date=e.local_date,description=e.description,notes=e.notes,category=s.get('category_name',e.category.name),parent=s.get('parent_name',''),classification=CLASSES.get(e.classification,e.classification),method=e.payment_method,original=f'{e.original_quantity_text} {e.currency}',rate=e.fx_rate_text,amount=f'{base} {format_minor(e.base_amount_minor,scale)}',deployment=e.kind=='capital_deployment',reversed=bool(getattr(e,'reversal',None)),acknowledged=s.get('acknowledged',False))

def context(p):return dict(section='expenses',page_title='Expense Log',profile=p,design_preview=settings.DEBUG and settings.NOOT_ENABLE_PREVIEW)

def history(request,p):
    qs=owned(request.user).order_by('-local_date','-posting_seq');today=local_today(p)
    period=request.GET.get('period',today.strftime('%Y-%m'));q=request.GET.get('q','')[:120]
    if period!='all':
        try:
            d=date.fromisoformat(period+'-01');qs=qs.filter(local_date__year=d.year,local_date__month=d.month)
        except ValueError:qs=qs.none()
    if q:
        clause=Q(description__icontains=q)|Q(category__name__icontains=q)|Q(label_snapshot__category_name__icontains=q)
        try:clause|=Q(pk=UUID(q))
        except ValueError:pass
        qs=qs.filter(clause)
    totals={'expense':0,'capital_deployment':0}
    for kind,amount in qs.filter(reversal__isnull=True).values_list('kind','base_amount_minor'):totals[kind]+=amount
    page=Paginator(qs,20).get_page(request.GET.get('page'))
    from urllib.parse import urlencode
    return dict(history_rows=[summary(e,p) for e in page.object_list],history_page=page,history_query=urlencode(dict(period=period,q=q,layout=variant(request))),period=period,q=q,expenses_total=format_minor(totals['expense'],p.minor_scale),deployment_total=format_minor(totals['capital_deployment'],p.minor_scale),outflow_total=format_minor(sum(totals.values()),p.minor_scale))

@never_cache
@login_required
@require_http_methods(['GET','POST'])
def expense_page(request):
    p=current_profile(request)
    if not p:return redirect('setup')
    action=request.POST.get('action');form=ExpenseForm(p,request.POST if action=='preview' else None);ctx=context(p);status=200
    if request.method=='POST':
        try:
            if action=='confirm':
                e=confirm_expense(request.user,request.POST.get('confirmation_token'),request.POST.get('acknowledge')=='yes')
                return redirect(reverse('expense-receipt',kwargs={'event_id':e.pk})+'?layout='+variant(request))
            if action!='preview':raise ValidationError('Preview and confirm an expense first.')
            if not form.is_valid():status=400
            else:
                e,i,plan,token=preview_expense(request.user,form.cleaned_data)
                if e:return redirect('expense-receipt',event_id=e.pk)
                c=i.conversion;s=plan.spending;p=current_profile(request)
                revised=request.POST.copy();revised['revision']=str(p.revision);form=ExpenseForm(p,revised)
                money=lambda x:f'{c.base_currency} {format_minor(x,c.minor_scale)}'
                ctx['preview']=dict(token=token,description=i.description,category=plan.category_name,parent=plan.parent_name,target=plan.target_name,classification=CLASSES[i.classification],original=f'{c.quantity_text} {c.currency}',amount=money(c.base_minor),before=money(s.before),after=money(s.after),cash_before=money(s.cash_before),cash_after=money(s.cash_after),category_shortfall=money(s.category_shortfall) if s.category_shortfall else '',cash_shortfall=money(s.cash_shortfall) if s.cash_shortfall else '',ack=s.acknowledgement_required,status=s.status,used=money(s.used),budget=money(s.budget))
        except ValidationError as exc:ctx['confirmation_error']=' '.join(exc.messages);status=400
        except (IntegrityError,OperationalError):ctx['confirmation_error']='Unable to complete the operation. Check Expense History before retrying the same confirmation.';status=409
    ctx.update(profile=p,form=form,expense_bound=request.method=='POST',**history(request,p))
    return live_render(request,'workspace',ctx,status=status)

@never_cache
@login_required
@require_safe
def expense_receipt(request,event_id):
    p=current_profile(request)
    if not p:return redirect('setup')
    e=get_object_or_404(owned(request.user),pk=event_id);r=summary(e,p);lines=list(e.entries.select_related('category'))
    r['reconciled']=len(lines)==1 and lines[0].category.user_id==request.user.pk and lines[0].category_id==e.category_id and lines[0].target_cycle_id==e.target_cycle_id and lines[0].signed_delta_minor==-e.base_amount_minor and not e.allocation_trace.exists()
    return live_render(request,'workspace',dict(context(p),receipt=r))
