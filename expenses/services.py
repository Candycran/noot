"""Account-owned expense preparation, confirmation and append-only posting."""
from dataclasses import asdict, dataclass
from datetime import date
from hashlib import sha256
import json
from uuid import UUID
from django.core import signing
from django.core.exceptions import ValidationError
from django.db import connection, transaction, OperationalError
from django.db.models import Max
from django.contrib.auth import get_user_model
from engine.money import convert, Conversion, MoneyError
from engine.expense_math import Spending, spending, check_payment
from finance.models import Category, FinancialProfile, FinancialEvent, LedgerEntry, Target, AuditEvent
from income.services import local_today
from targets.services import locked, advance_periods, latest_cycle, state, PAYMENT_CLASSES
from income.posting import _checked

SALT='noot.expense.confirmation.v1'
MAX_AGE=900
CLASSES={
    'ordinary':'Ordinary spending','living':'Living expenses','lifestyle':'Lifestyle','giving':'Giving',
    'bill_payment':'Bill payment','debt_repayment':'Debt repayment','rent_payment':'Rent payment',
    'target_purchase':'Goal purchase','savings_withdrawal':'Savings withdrawal for actual spending',
    'web3_operating':'Web3 operating cost','capital_deployment':'Trading capital deployment',
}
ROLE_CLASSES={'living':'living','lifestyle':'lifestyle','giving':'giving','savings_withdrawal':'savings',
              'web3_operating':'crypto','capital_deployment':'crypto','debt_repayment':'debt','rent_payment':'rent'}
TARGET_CLASSES={'bill_payment':'bill','debt_repayment':'debt','rent_payment':'rent','target_purchase':'purchase'}

@dataclass(frozen=True)
class Intent:
    user_id: str
    request_key: str
    revision: int
    local_date: str
    category_id: str
    classification: str
    description: str
    notes: str
    payment_method: str
    conversion: Conversion

    @property
    def kind(self): return 'capital_deployment' if self.classification=='capital_deployment' else 'expense'

    @property
    def request_hash(self):
        data=asdict(self)
        for key in ('user_id','request_key','revision'): data.pop(key)
        return sha256(json.dumps(data,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()

@dataclass(frozen=True)
class Plan:
    spending: Spending
    cycle_id: str | None
    rent_month_id: str | None
    category_name: str
    parent_name: str
    target_name: str


def profile_for(user):
    if not getattr(user,'is_authenticated',False): raise ValidationError('Sign in first.')
    p=FinancialProfile.objects.for_user(user).filter(setup_complete=True).first()
    if not p: raise ValidationError('Complete financial setup first.')
    return p


def active_category(user, key):
    try: c=Category.objects.for_user(user).select_related('parent').filter(pk=key,archived_at__isnull=True).first()
    except (ValueError,ValidationError): c=None
    if not c: raise ValidationError('Select your own active category.')
    return c


def prepare(user,p,data):
    if p.user_id!=user.pk or type(data.get('revision')) is not int or p.revision!=data['revision']:
        raise ValidationError('Financial state changed. Start a new preview.')
    day=data.get('local_date'); today=local_today(p)
    if type(day) is not date or day>today or (day.year,day.month)!=(today.year,today.month):
        raise ValidationError('Choose a nonfuture date in the current local calendar month.')
    if not isinstance(data.get('request_key'),UUID): raise ValidationError('Invalid request identifier.')
    c=active_category(user,data.get('category_id'))
    if c.children.exists() or (c.parent_id and (c.parent.user_id!=user.pk or c.parent.archived_at)):
        raise ValidationError('Choose a terminal category or subcategory.')
    classification=data.get('classification')
    if classification not in CLASSES or (classification in ROLE_CLASSES and c.role!=ROLE_CLASSES[classification]):
        raise ValidationError('Choose an expense classification appropriate for this category.')
    desc=data.get('description'); notes=data.get('notes',''); method=data.get('payment_method')
    if any(not isinstance(v,str) or len(v)>limit or (required and not v.strip()) for v,limit,required in ((desc,250,True),(notes,2000,False),(method,80,True))):
        raise ValidationError('Enter a description and payment method within the supported lengths.')
    try: conv=convert(data.get('currency'),data.get('quantity'),data.get('rate',''),p.base_currency,p.minor_scale)
    except MoneyError as exc: raise ValidationError(str(exc)) from exc
    return Intent(str(user.pk),str(data['request_key']),p.revision,day.isoformat(),str(c.pk),classification,desc.strip(),notes.strip(),method.strip(),conv)


def plan_for(user,p,i):
    c=active_category(user,i.category_id); today=local_today(p); day=date.fromisoformat(i.local_date)
    # Include all envelopes, including Unallocated, but never add parent balances twice.
    entries=LedgerEntry.objects.filter(event__user=user,category__user=user)
    category_entries=entries.filter(category=c)
    b=sum(category_entries.values_list('signed_delta_minor',flat=True)); cash=sum(entries.values_list('signed_delta_minor',flat=True))
    period=category_entries.filter(event__local_date__gte=today.replace(day=1),event__local_date__lte=today).select_related('event','event__reverses')
    outflow=0
    for line in period:
        original=line.event.reverses if line.event.kind=='correction_reversal' else line.event
        if original and original.user_id==user.pk and original.kind in ('expense','capital_deployment'):
            outflow-=line.signed_delta_minor
    # A correction of earlier-month activity is not expected under V1 restrictions.
    outflow=max(0,outflow)
    t=Target.objects.for_user(user).filter(category=c,archived_at__isnull=True).first()
    cy=latest_cycle(t) if t else None; month=None; paid=planned=0; qualifying=False
    required=TARGET_CLASSES.get(i.classification)
    if required and (not t or t.subtype!=required or not cy or cy.status not in ('open','overdue')):
        raise ValidationError('This payment requires a matching active target and funding cycle.')
    if cy and cy.status in ('open','overdue'):
        if day<cy.start_date or (cy.status=='open' and cy.end_date_exclusive and (day>=cy.end_date_exclusive or today>=cy.end_date_exclusive)) or (cy.status=='overdue' and day<cy.end_date_exclusive):
            raise ValidationError('Expense date is outside the eligible funding cycle.')
        if t.subtype=='rent' and cy.status=='open':
            month=cy.rent_months.filter(start_date__lte=day,end_date_exclusive__gt=day,closed_funding_minor__isnull=True).first()
            if not month: raise ValidationError('No open rent funding month for this date.')
        s=state(cy); paid=s.paid; planned=s.planned
        qualifying=i.classification in PAYMENT_CLASSES[t.subtype] and i.kind=='expense'
        if required:
            try: check_payment(i.classification,planned,paid,i.conversion.base_minor)
            except ValueError as exc: raise ValidationError(str(exc)) from exc
    else: cy=None
    try: check=spending(i.conversion.base_minor,b,cash,outflow,paid,planned,qualifying)
    except ValueError as exc: raise ValidationError(str(exc)) from exc
    return Plan(check,str(cy.pk) if cy else None,str(month.pk) if month else None,c.name,c.parent.name if c.parent_id else '',t.name if t else '')


def existing(user,i):
    e=FinancialEvent.objects.for_user(user).filter(request_key=i.request_key).first()
    if e is None: return None
    if e.kind!=i.kind or e.request_hash!=i.request_hash or str(e.category_id)!=i.category_id:
        raise ValidationError('This request key belongs to different transaction data.')
    rows=list(e.entries.select_related('category'))
    if len(rows)!=1 or rows[0].category.user_id!=user.pk or rows[0].category_id!=e.category_id or rows[0].target_cycle_id!=e.target_cycle_id or rows[0].signed_delta_minor!=-e.base_amount_minor or e.base_amount_minor!=i.conversion.base_minor or e.allocation_trace.exists():
        raise ValidationError('Existing expense receipt does not reconcile.')
    return e


@transaction.atomic
def preview_expense(user,data):
    p=profile_for(user); i=prepare(user,p,data)
    p=locked(user,i.revision)
    e=existing(user,i)
    if e: return e,None,None,None
    advance_periods(user,p.revision);p.refresh_from_db()
    i=prepare(user,p,dict(data,revision=p.revision)); plan=plan_for(user,p,i)
    token=signing.dumps({'intent':asdict(i),'plan':asdict(plan)},salt=SALT,compress=True)
    return None,i,plan,token


def decode(token):
    if not isinstance(token,str) or not token or len(token)>200000: raise ValidationError('Confirm a valid expense preview first.')
    try:
        d=signing.loads(token,salt=SALT,max_age=MAX_AGE); i=d['intent']; p=d['plan']
        return Intent(**dict(i,conversion=Conversion(**i['conversion']))),Plan(**dict(p,spending=Spending(**p['spending'])))
    except (signing.BadSignature,ValueError,TypeError,KeyError) as exc:
        raise ValidationError('Preview invalid or expired. Check Expense History before retrying.') from exc


def confirm_expense(user,token,acknowledged=False):
    i,plan=decode(token)
    if not getattr(user,'is_authenticated',False) or i.user_id!=str(user.pk): raise ValidationError('This preview belongs to another account.')
    try: return _post(user,i,plan,acknowledged)
    except OperationalError as exc:
        if connection.vendor=='sqlite' and ('locked' in str(exc).lower() or 'busy' in str(exc).lower()):
            raise ValidationError('Financial database is busy. Retry the same confirmation.') from exc
        raise


@transaction.atomic
def _post(user,i,plan,acknowledged):
    if connection.vendor not in ('sqlite','postgresql') or (connection.vendor=='sqlite' and connection.settings_dict.get('OPTIONS',{}).get('transaction_mode')!='IMMEDIATE'):
        raise ValidationError('Financial writes require the configured transactional database.')
    get_user_model().objects.select_for_update().get(pk=user.pk)
    old=existing(user,i)
    if old: return old
    p=locked(user,i.revision); c=i.conversion
    fresh=prepare(user,p,dict(revision=i.revision,request_key=UUID(i.request_key),local_date=date.fromisoformat(i.local_date),category_id=i.category_id,classification=i.classification,description=i.description,notes=i.notes,payment_method=i.payment_method,currency=c.currency,quantity=c.quantity_text,rate=c.rate_text))
    if fresh!=i or plan_for(user,p,fresh)!=plan: raise ValidationError('Expense or financial state changed. Confirm a refreshed preview.')
    if plan.spending.acknowledgement_required and acknowledged is not True:
        raise ValidationError('Acknowledge the category or total cash shortfall before recording actual spending.')
    seq=(FinancialEvent.objects.for_user(user).aggregate(n=Max('posting_seq'))['n'] or 0)+1
    e=_checked(FinancialEvent(user=user,kind=i.kind,local_date=date.fromisoformat(i.local_date),posting_seq=seq,category_id=i.category_id,target_cycle_id=plan.cycle_id,currency=c.currency,original_quantity_text=c.quantity_text,fx_rate_text=c.rate_text,base_amount_minor=c.base_minor,description=i.description,notes=i.notes,payment_method=i.payment_method,classification=i.classification,request_key=UUID(i.request_key),request_hash=i.request_hash,label_snapshot={'category_name':plan.category_name,'parent_name':plan.parent_name,'target_name':plan.target_name,'base_currency':c.base_currency,'minor_scale':c.minor_scale,'spending':asdict(plan.spending),'acknowledged':plan.spending.acknowledgement_required and acknowledged}))
    _checked(LedgerEntry(event=e,category_id=i.category_id,target_cycle_id=plan.cycle_id,rent_month_id=plan.rent_month_id,signed_delta_minor=-c.base_minor,entry_kind=i.kind))
    _checked(AuditEvent(user=user,action=i.kind+'_posted',entity_type='FinancialEvent',entity_id=str(e.pk)))
    p.revision+=1;p.full_clean();p.save(update_fields=['revision'])
    if existing(user,i).pk!=e.pk: raise ValidationError('Expense posting did not reconcile.')
    return e
