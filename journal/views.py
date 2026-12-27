from uuid import uuid4
from django import forms
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import IntegrityError, OperationalError, transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods
from accounts.views import live_render, style_form, variant
from finance.models import Category, FinancialEvent, FinancialProfile
from engine.money import format_minor
from engine.dashboard_math import SIGNS
from . import services as svc


class JournalForm(forms.Form):
    action=forms.ChoiceField(choices=(('opening','Opening cash'),('reconcile','Reconcile unrecorded existing cash'),('reverse','Reverse or correct transaction')),widget=forms.HiddenInput)
    revision=forms.IntegerField(min_value=0,widget=forms.HiddenInput)
    request_key=forms.UUIDField(widget=forms.HiddenInput)
    category=forms.ModelChoiceField(queryset=Category.objects.none(),required=False)
    event=forms.UUIDField(required=False,widget=forms.HiddenInput)
    day=forms.DateField(required=False,widget=forms.DateInput(attrs={'type':'date'}))
    quantity=forms.CharField(required=False,max_length=37,label='Amount / corrected original quantity')
    rate=forms.CharField(required=False,max_length=37,label='Corrected exchange rate (optional)')
    source_reference=forms.CharField(required=False,max_length=120,label='Evidence reference (statement date, cash count or record ID)')
    attested=forms.BooleanField(required=False,label='I checked my actual cash balance, and this missing cash has not already been recorded in Noot.')
    reason=forms.CharField(max_length=2000,widget=forms.Textarea(attrs={'rows':3}),label='Reason or opening cash note')
    def __init__(self,p,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.fields['category'].queryset=Category.objects.for_user(p.user).filter(archived_at__isnull=True,children__isnull=True).select_related('parent').order_by('name')
        self.fields['category'].label_from_instance=lambda c: (c.parent.name+' / ' if c.parent_id else '')+c.name
        style_form(self)
        action=(self.data.get('action') if self.is_bound else self.initial.get('action'))
        if action=='reconcile':
            self.fields['quantity'].label='Verified current balance in reporting currency'
            self.fields['day'].widget.attrs['readonly']='readonly'
    def clean(self):
        d=super().clean()
        if d.get('action')=='opening' and (not d.get('category') or not d.get('day') or not d.get('quantity') or d.get('event') or d.get('rate')):raise ValidationError('Choose a category, date and positive opening cash amount in the reporting currency.')
        if d.get('action')=='reconcile':
            if not d.get('category') or not d.get('day') or not d.get('quantity') or d.get('event') or d.get('rate'):
                raise ValidationError('Choose the category, today’s date and the current cash amount you can verify.')
            if not (d.get('source_reference') or '').strip() or not d.get('attested'):
                raise ValidationError('Include a balance reference and tick the confirmation that these funds have not already been recorded.')
        if d.get('action')=='reverse' and (not d.get('event') or d.get('category') or d.get('day') or (d.get('rate') and not d.get('quantity'))):raise ValidationError('Choose a transaction. A corrected rate requires a replacement quantity.')
        return d


def signed_amount(e):
    o=e.reverses if e.kind=='correction_reversal' else e
    return e.base_amount_minor*SIGNS.get(o.kind,0)*(-1 if e.kind=='correction_reversal' else 1)


def link(e,p):
    return dict(id=e.pk,day=e.local_date,kind=e.kind.replace('_',' '),description=e.description,amount=f'{p.base_currency} {format_minor(signed_amount(e),p.minor_scale)}',reversed=hasattr(e,'reversal'))


@never_cache
@login_required
@require_http_methods(['GET','POST'])
def history(request,event_id=None):
    p=FinancialProfile.objects.for_user(request.user).filter(setup_complete=True).first()
    if not p:return redirect('setup')
    e=get_object_or_404(FinancialEvent.objects.for_user(request.user).select_related('reverses'),pk=event_id) if event_id else None
    ctx=dict(profile=p,section='journal',page_title='Financial History',design_preview=False)
    fmt=lambda n:f'{p.base_currency} {format_minor(n,p.minor_scale)}'
    status=200
    try:
        if request.method=='POST':
            if request.POST.get('action')=='confirm':
                result=svc.confirm(request.user,request.POST.get('confirmation_token'),request.POST.get('acknowledged')=='on')
                return redirect(reverse('journal-receipt',kwargs={'event_id':result.pk})+'?layout='+variant(request))
            form=JournalForm(p,request.POST,auto_id='id_reconcile_%s' if request.POST.get('action')=='reconcile' else 'id_%s')
            if request.POST.get('action')=='reconcile':ctx['reconciliation_form']=form
            if not form.is_valid():status=400
            else:
                d=form.cleaned_data
                if (d['action']=='reverse' and (not e or d['event']!=e.pk)) or (d['action'] in ('opening','reconcile') and e):raise ValidationError('The selected action does not match this page.')
                data=dict(owner=str(request.user.pk),action=d['action'],revision=d['revision'],key=str(d['request_key']),category=str(d['category'].pk) if d['category'] else '',event=str(d['event']) if d['event'] else '',day=d['day'].isoformat() if d['day'] else '',quantity=d['quantity'],rate=d['rate'],reason=d['reason'].strip(),source_reference=(d.get('source_reference') or '').strip(),attested=bool(d.get('attested')))
                result,token=svc.preview(request.user,data)
                ctx['journal_preview']=dict(token=token,cash=fmt(result['cash']),rows=[dict(r,amount=fmt(r['delta']),balance=fmt(result['balances'][r['category']])) for r in result['rows']],replacement=fmt(result['replacement_amount']) if result['replacement_amount'] else '')
    except ValidationError as exc:ctx['journal_error']=' '.join(exc.messages);status=400
    except (IntegrityError,OperationalError):ctx['journal_error']='Financial operation unavailable. Check history before retrying the same confirmation.';status=409
    p.refresh_from_db();ctx['profile']=p
    if not e and 'reconciliation_form' not in ctx:
        ctx['reconciliation_form']=JournalForm(p,auto_id='id_reconcile_%s',initial=dict(action='reconcile',revision=p.revision,request_key=uuid4(),day=svc.local_today(p)))
    if e:
        e.refresh_from_db();ctx['journal_receipt']=dict(link(e,p),original=f'{e.original_quantity_text} {e.currency}',rate=e.fx_rate_text,notes=e.notes,original_id=e.reverses_id,reversal_id=e.reversal.pk if hasattr(e,'reversal') else None,rows=[dict(name=l.category.name,amount=fmt(l.signed_delta_minor)) for l in e.entries.select_related('category').filter(category__user=request.user)])
        snap=e.label_snapshot or {}
        if e.classification=='late_cash_reconciliation':
            ctx['journal_receipt'].update(reconciliation=dict(reference=snap.get('reconciliation_ref',''),
                verified=fmt(snap.get('verified_balance_minor',0)),
                recorded_before=fmt(snap.get('recorded_before_minor',0))))
        ref=snap.get('replacement_key')
        if ref:ctx['journal_receipt']['replacement_id']=FinancialEvent.objects.for_user(request.user).filter(request_key=ref).values_list('pk',flat=True).first()
        eligible=e.kind in svc.KINDS and not hasattr(e,'reversal') and e.local_date.replace(day=1)==svc.local_today(p).replace(day=1) and e.local_date<=svc.local_today(p)
        ctx['can_correct']=eligible;ctx['can_replace']=e.kind in ('income','expense');ctx['original_quantity']=e.original_quantity_text;ctx['original_rate']=e.fx_rate_text
        ctx['journal_form']=form if 'form' in locals() else JournalForm(p,initial=dict(action='reverse',revision=p.revision,request_key=uuid4(),event=e.pk))
    else:
        qs=FinancialEvent.objects.for_user(request.user).select_related('reverses','reversal').order_by('-local_date','-posting_seq')
        kind=request.GET.get('kind','');q=request.GET.get('q','').strip()[:120]
        if kind in FinancialEvent.KINDS:qs=qs.filter(kind=kind)
        if q:qs=qs.filter(description__icontains=q)
        page=Paginator(qs,20).get_page(request.GET.get('page'))
        ctx.update(journal_rows=[link(x,p) for x in page],journal_page=page,journal_kind=kind,journal_q=q,journal_kinds=FinancialEvent.KINDS,opening_allowed=not FinancialEvent.objects.for_user(request.user).exclude(Q(kind='opening_cash')|Q(kind='correction_reversal',reverses__kind='opening_cash')).exists(),journal_form=form if 'form' in locals() and request.POST.get('action')=='opening' else JournalForm(p,initial=dict(action='opening',revision=p.revision,request_key=uuid4(),day=svc.local_today(p))))
    return live_render(request,'workspace',ctx,status=status)
