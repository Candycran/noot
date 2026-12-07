from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import transaction,IntegrityError,OperationalError
from django.shortcuts import redirect,get_object_or_404
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods,require_safe
from accounts.views import live_render,variant
from finance.models import FinancialEvent,FinancialProfile
from engine.money import format_minor
from engine.dashboard_math import ReportError
from .forms import ReturnForm
from .services import capital_context,capital_journal,preview_return,confirm_return

def base(p):return dict(profile=p,section='capital',page_title='Web3 Capital',design_preview=settings.DEBUG and settings.NOOT_ENABLE_PREVIEW)

def profile(request):return FinancialProfile.objects.for_user(request.user).filter(setup_complete=True).first()

@never_cache
@login_required
@require_http_methods(['GET','POST'])
def capital_page(request):
    p=profile(request)
    if not p:return redirect('setup')
    ctx=base(p);status=200;fmt=lambda n:f'{p.base_currency} {format_minor(n,p.minor_scale)}'
    action=request.POST.get('action');ctx['capital_bound']=request.method=='POST'
    try:
        if request.method=='POST' and action=='confirm':
            e=confirm_return(request.user,request.POST.get('confirmation_token'))
            return redirect(reverse('capital-receipt',kwargs={'event_id':e.pk})+'?layout='+variant(request))
        form=ReturnForm(p,request.POST if request.method=='POST' else None)
        if request.method=='POST':
            if action!='preview':raise ValidationError('Preview a principal return first.')
            if not form.is_valid():status=400
            else:
                old,i,plan,token=preview_return(request.user,form.cleaned_data)
                if old:return redirect('capital-receipt',event_id=old.pk)
                p=profile(request);ctx['profile']=p;revised=request.POST.copy();revised['revision']=str(p.revision);form=ReturnForm(p,revised)
                ctx['return_preview']=dict(token=token,amount=fmt(i.conversion.base_minor),category=plan['category_name'],deployment=i.deployment,original=f'{i.conversion.quantity_text} {i.conversion.currency}',**{k:fmt(plan[k]) for k in ('remaining','after_principal','balance','after_balance','cash','after_cash')})
    except ValidationError as exc:ctx['capital_error']=' '.join(exc.messages);status=400
    except (OperationalError,IntegrityError):ctx['capital_error']='Unable to complete the operation. Check capital history before retrying the same confirmation.';status=409
    try:
        with transaction.atomic():
            p=profile(request);ctx['profile']=p
            report=capital_context(p,request.GET.get('month',''))
            if FinancialProfile.objects.get(pk=p.pk).revision!=p.revision:raise ReportError('Financial state changed.')
            ctx['capital']=report;ctx['history_page']=Paginator(report.pop('history'),20).get_page(request.GET.get('page'))
            ctx['form']=form if 'form' in locals() else ReturnForm(p)
    except (ValidationError,ReportError,OperationalError):
        ctx.pop('capital',None);ctx.pop('return_preview',None);ctx['capital_error']='Capital summary unavailable. Check the reporting month or reconcile your capital records before retrying.';status=409
    return live_render(request,'workspace',ctx,status=status)

@never_cache
@login_required
@require_safe
def capital_receipt(request,event_id):
    p=profile(request)
    if not p:return redirect('setup')
    e=get_object_or_404(FinancialEvent.objects.for_user(request.user).filter(kind='capital_return',category__user=request.user),pk=event_id)
    try:
        with transaction.atomic():
            capital_journal(request.user)
            s=e.label_snapshot;fmt=lambda n:f'{p.base_currency} {format_minor(n,p.minor_scale)}'
            receipt=dict(id=e.pk,day=e.local_date,description=e.description,notes=e.notes,category=s['category_name'],deployment=s['deployment_id'],amount=fmt(e.base_amount_minor),original=f'{e.original_quantity_text} {e.currency}',rate=e.fx_rate_text,before=fmt(s['principal_before']),after=fmt(s['principal_after']),reversed=hasattr(e,'reversal'))
    except (ValidationError,KeyError,TypeError,OperationalError):return live_render(request,'workspace',dict(base(p),capital_error='Capital receipt does not reconcile.'),status=409)
    return live_render(request,'workspace',dict(base(p),capital_receipt=receipt))
