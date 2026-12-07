"""Principal return is a cash credit, not a win. All writes share the owner lock."""
from dataclasses import asdict, dataclass
from datetime import date
from hashlib import sha256
import json
from uuid import UUID
from django.contrib.auth import get_user_model
from django.core import signing
from django.core.exceptions import ValidationError
from django.db import transaction, connection, OperationalError
from django.db.models import Max, Q
from engine.capital_math import CapitalError, Movement, principal_state
from engine.money import Conversion, MoneyError, convert, format_minor
from engine.dashboard_math import Envelope, Event, Entry, report, ReportError
from engine.target_math import add_months
from finance.models import Category, FinancialEvent, FinancialProfile, LedgerEntry, AuditEvent, Target
from income.services import local_today
from income.posting import _checked
from targets.services import locked, advance_periods, latest_cycle

SALT='noot.capital.return.v1'
MAX_AGE=900

@dataclass(frozen=True)
class Intent:
    user_id: str
    key: str
    revision: int
    deployment: str
    category: str
    day: str
    description: str
    notes: str
    conversion: Conversion
    @property
    def digest(self):
        data=asdict(self);data.pop('revision');data.pop('key')
        return sha256(json.dumps(data,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()


def profile_for(user):
    if not getattr(user,'is_authenticated',False):raise ValidationError('Sign in first.')
    p=FinancialProfile.objects.for_user(user).filter(setup_complete=True).first()
    if not p:raise ValidationError('Complete financial setup first.')
    return p


def capital_journal(user):
    qs=FinancialEvent.objects.for_user(user).filter(Q(kind__in=('capital_deployment','capital_return'))|Q(kind='correction_reversal',reverses__kind__in=('capital_deployment','capital_return'))).select_related('category','reverses','reverses__category').prefetch_related('entries').order_by('posting_seq')
    events=list(qs); movements=[]
    for e in events:
        original=e.reverses if e.kind=='correction_reversal' else e
        c=original.category if original else None
        lines=list(e.entries.all()); delta=original.base_amount_minor*(1 if original.kind=='capital_return' else -1) if original else 0
        if e.kind=='correction_reversal':delta=-delta
        if (not original or original.user_id!=user.pk or not c or c.user_id!=user.pk or c.role!='crypto' or e.category_id!=c.pk or e.base_amount_minor!=original.base_amount_minor or len(lines)!=1 or lines[0].category_id!=c.pk or lines[0].signed_delta_minor!=delta or lines[0].target_cycle_id!=e.target_cycle_id):
            raise ValidationError('Capital ledger does not reconcile.')
        if e.kind=='correction_reversal' and lines[0].reverses_entry_id!=original.entries.values_list('pk',flat=True).first():raise ValidationError('Capital reversal does not match its ledger entry.')
        snapshot=e.label_snapshot or {}
        if not isinstance(snapshot,dict):raise ValidationError('Invalid capital snapshot.')
        ref=snapshot.get('deployment_id','') if e.kind=='capital_return' else ''
        if not isinstance(ref,str):raise ValidationError('Invalid capital deployment reference.')
        movements.append(Movement(str(e.pk),e.kind,str(c.pk),e.local_date,e.posting_seq,e.base_amount_minor,ref,str(e.reverses_id) if e.reverses_id else ''))
    try: s=principal_state(movements)
    except CapitalError as exc:raise ValidationError(str(exc)) from exc
    return events,s


def prepare(user,p,data):
    if p.user_id!=user.pk or type(data.get('revision')) is not int or data['revision']!=p.revision:raise ValidationError('Financial state changed. Start a new preview.')
    day=data.get('local_date');today=local_today(p)
    if type(day) is not date or day>today or day.replace(day=1)!=today.replace(day=1):raise ValidationError('Choose a nonfuture date in the current local calendar month.')
    if not isinstance(data.get('request_key'),UUID) or not isinstance(data.get('deployment'),UUID):raise ValidationError('Invalid deployment or request reference.')
    e=FinancialEvent.objects.for_user(user).filter(pk=data['deployment'],kind='capital_deployment',category__user=user,category__role='crypto').select_related('category').first()
    if not e or e.category.archived_at or e.category.children.exists() or day<e.local_date:raise ValidationError('Choose an eligible deployment in an active Web3 leaf, dated before or on the return date.')
    desc=data.get('description');notes=data.get('notes','')
    if not isinstance(desc,str) or not desc.strip() or len(desc)>250 or not isinstance(notes,str) or len(notes)>2000:raise ValidationError('Enter a description and optional notes within the supported lengths.')
    try:c=convert(data.get('currency'),data.get('quantity'),data.get('rate',''),p.base_currency,p.minor_scale)
    except MoneyError as exc:raise ValidationError(str(exc)) from exc
    return Intent(str(user.pk),str(data['request_key']),p.revision,str(e.pk),str(e.category_id),day.isoformat(),desc.strip(),notes.strip(),c)


def plan_for(user,p,i):
    events,s=capital_journal(user); available=s['remaining'].get(i.deployment,0)
    if i.conversion.base_minor>available:raise ValidationError('Return exceeds the remaining recorded principal. Record actual profit separately through Income Log.')
    c=Category.objects.for_user(user).get(pk=i.category); day=date.fromisoformat(i.day); today=local_today(p)
    t=Target.objects.for_user(user).filter(category=c,archived_at__isnull=True).first();cy=latest_cycle(t) if t else None
    if cy and cy.status in ('open','overdue'):
        if day<cy.start_date or (cy.status=='open' and cy.end_date_exclusive and (day>=cy.end_date_exclusive or today>=cy.end_date_exclusive)) or (cy.status=='overdue' and day<cy.end_date_exclusive):raise ValidationError('Return date is outside the current eligible target cycle.')
        if t.subtype=='rent':raise ValidationError('Web3 principal cannot be attributed to a rent cycle.')
    else:cy=None
    b=sum(LedgerEntry.objects.filter(event__user=user,category=c).values_list('signed_delta_minor',flat=True))
    cash=sum(LedgerEntry.objects.filter(event__user=user,category__user=user).values_list('signed_delta_minor',flat=True))
    return dict(remaining=available,after_principal=available-i.conversion.base_minor,balance=b,after_balance=b+i.conversion.base_minor,cash=cash,after_cash=cash+i.conversion.base_minor,cycle=str(cy.pk) if cy else None,category_name=c.name)


def existing(user,i):
    e=FinancialEvent.objects.for_user(user).filter(request_key=i.key).first()
    if e is None:return None
    if e.kind!='capital_return' or e.request_hash!=i.digest or str(e.category_id)!=i.category or e.base_amount_minor!=i.conversion.base_minor or (e.label_snapshot or {}).get('deployment_id')!=i.deployment:raise ValidationError('This request key belongs to different transaction data.')
    capital_journal(user)
    return e


@transaction.atomic
def preview_return(user,data):
    p=locked(user,data.get('revision'));i=prepare(user,p,data)
    old=existing(user,i)
    if old:return old,None,None,None
    advance_periods(user,p.revision);p.refresh_from_db();i=prepare(user,p,dict(data,revision=p.revision));plan=plan_for(user,p,i)
    return None,i,plan,signing.dumps({'intent':asdict(i),'plan':plan},salt=SALT,compress=True)


def confirm_return(user,token):
    if not isinstance(token,str) or not token or len(token)>200000:raise ValidationError('Confirm a valid principal return preview first.')
    try:
        payload=signing.loads(token,salt=SALT,max_age=MAX_AGE);d=payload['intent'];i=Intent(**dict(d,conversion=Conversion(**d['conversion'])));plan=payload['plan']
    except (signing.BadSignature,ValueError,KeyError,TypeError) as exc:raise ValidationError('Preview invalid or expired. Check capital history before retrying.') from exc
    if not getattr(user,'is_authenticated',False) or i.user_id!=str(user.pk):raise ValidationError('This preview belongs to another account.')
    try:return _post(user,i,plan)
    except OperationalError as exc:
        if connection.vendor=='sqlite' and any(x in str(exc).lower() for x in ('locked','busy')):raise ValidationError('Database busy. Retry the same confirmation.') from exc
        raise


@transaction.atomic
def _post(user,i,plan):
    get_user_model().objects.select_for_update().get(pk=user.pk)
    old=existing(user,i)
    if old:return old
    p=locked(user,i.revision);c=i.conversion
    fresh=prepare(user,p,dict(revision=i.revision,request_key=UUID(i.key),deployment=UUID(i.deployment),local_date=date.fromisoformat(i.day),description=i.description,notes=i.notes,currency=c.currency,quantity=c.quantity_text,rate=c.rate_text))
    if fresh!=i or plan_for(user,p,fresh)!=plan:raise ValidationError('Capital position changed. Confirm a refreshed preview.')
    seq=(FinancialEvent.objects.for_user(user).aggregate(n=Max('posting_seq'))['n'] or 0)+1
    e=_checked(FinancialEvent(user=user,kind='capital_return',category_id=i.category,target_cycle_id=plan['cycle'],local_date=date.fromisoformat(i.day),posting_seq=seq,currency=c.currency,original_quantity_text=c.quantity_text,fx_rate_text=c.rate_text,base_amount_minor=c.base_minor,description=i.description,notes=i.notes,classification='capital_return',request_key=UUID(i.key),request_hash=i.digest,label_snapshot={'deployment_id':i.deployment,'category_name':plan['category_name'],'base_currency':c.base_currency,'minor_scale':c.minor_scale,'principal_before':plan['remaining'],'principal_after':plan['after_principal']}))
    _checked(LedgerEntry(event=e,category_id=i.category,target_cycle_id=plan['cycle'],signed_delta_minor=c.base_minor,entry_kind='capital_return'))
    _checked(AuditEvent(user=user,action='capital_return_posted',entity_type='FinancialEvent',entity_id=str(e.pk)))
    p.revision+=1;p.full_clean();p.save(update_fields=['revision'])
    existing(user,i)
    return e


def capital_context(p,month):
    from dashboard.services import selected_month
    today=local_today(p);start=selected_month(month,today);end=add_months(start,1)
    fmt=lambda n:f'{p.base_currency} {format_minor(n,p.minor_scale)}'
    cap_events,principal=capital_journal(p.user)
    cats=list(Category.objects.for_user(p.user));by={c.pk:c for c in cats};parents={c.parent_id for c in cats if c.parent_id}
    if not parents.issubset(by):raise ReportError('Invalid category hierarchy.')
    journal=list(FinancialEvent.objects.for_user(p.user).select_related('reverses','category').order_by('-local_date','-posting_seq'));events=[]
    for e in journal:
        o=e.reverses if e.kind=='correction_reversal' else e
        if not o or o.user_id!=p.user_id or o.base_amount_minor!=e.base_amount_minor or e.local_date>today:raise ReportError('Invalid event.')
        events.append(Event(e.pk,o.kind,e.local_date,e.base_amount_minor,e.kind=='correction_reversal'))
    entries=[Entry(*r) for r in LedgerEntry.objects.filter(event__user=p.user).values_list('event_id','category_id','signed_delta_minor')]
    r=report([Envelope(c.pk,c.parent_id or c.pk,c.role,c.spendable) for c in cats if c.pk not in parents],events,entries,start,end)
    event_map={e.key:e for e in events}; raw={e.pk:e for e in journal}; leaf_stats={c.pk:dict(allocated=0,deployed=0,returned=0,costs=0,other=0) for c in cats if c.role=='crypto' and c.pk not in parents}
    history_ids=set(); profits=0
    for l in entries:
        if l.category not in leaf_stats:continue
        e=event_map[l.event];o=raw[e.key].reverses if e.reversal else raw[e.key]
        if e.kind in ('expense','capital_deployment','capital_return'):history_ids.add(e.key)
        if not start<=e.day<end:continue
        k={'income':'allocated','capital_deployment':'deployed','capital_return':'returned'}.get(e.kind,'costs' if e.kind=='expense' and o.classification=='web3_operating' else 'other' if e.kind=='expense' else None)
        if k:leaf_stats[l.category][k]+=l.delta if k in ('allocated','returned') else -l.delta
    for e in journal:
        o=e.reverses if e.kind=='correction_reversal' else e
        if o.kind=='income' and ((o.label_snapshot or {}).get('source_name') or '').casefold()=='trading profit' and start<=e.local_date<end:
            profits+=e.base_amount_minor*(-1 if e.kind=='correction_reversal' else 1)
    rows=[]
    for c in sorted((by[k] for k in leaf_stats),key=lambda c:(c.name,str(c.pk))):
        stats=leaf_stats[c.pk];bal=r['balances'].get(c.pk,0)
        rows.append(dict(name=c.name,archived=bool(c.archived_at),balance=fmt(bal),**{k:fmt(v) for k,v in stats.items()}))
    history=[]
    for e in journal:
        if e.pk not in history_ids or not start<=e.local_date<end:continue
        o=e.reverses if e.kind=='correction_reversal' else e
        sign=(1 if o.kind=='capital_return' else -1)*(-1 if e.kind=='correction_reversal' else 1)
        history.append(dict(id=e.pk,day=e.local_date,description=e.description,category=(o.label_snapshot or {}).get('category_name',o.category.name if o.category else ''),kind=e.kind.replace('_',' ') + (' · '+o.classification.replace('_',' ') if e.kind=='expense' and o.classification else ''),amount=fmt(sign*e.base_amount_minor),original=f'{e.original_quantity_text} {e.currency}',receipt='capital-receipt' if e.kind=='capital_return' else 'expense-receipt' if e.kind in ('expense','capital_deployment') else '',deployment=(o.label_snapshot or {}).get('deployment_id','')))
    sums={k:sum(v[k] for v in leaf_stats.values()) for k in ('allocated','deployed','returned','costs','other')}
    return dict(month=start.strftime('%Y-%m'),month_label=start.strftime('%B %Y'),today=today.strftime('%Y-%m'),balance=fmt(r['roles'].get('crypto',0)),cash=fmt(r['cash']),outstanding=fmt(principal['outstanding']),all_deployed=fmt(principal['deployed']),all_returned=fmt(principal['returned']),profits=fmt(profits),rows=rows,history=history,**{k:fmt(v) for k,v in sums.items()})
