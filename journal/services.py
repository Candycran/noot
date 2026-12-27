"""Owner-locked opening cash and append-only corrections. No direct browser plans trusted."""
from datetime import date
from hashlib import sha256
import json
from uuid import UUID, uuid5
from django.contrib.auth import get_user_model
from django.core import signing
from django.core.exceptions import ValidationError
from django.db import connection, transaction
from django.db.models import Max, Q
from engine.money import convert, format_minor, MoneyError
from engine.journal_math import opposite
from engine.reconcile_math import reconcile
from engine.dashboard_math import SIGNS, ReportError, Envelope, Event, Entry, report
from finance.models import FinancialEvent, FinancialProfile, Category, LedgerEntry, Target, AuditEvent
from income.services import local_today, prepare_income
from income.posting import _checked, build_plan, post_income
from targets.services import locked, latest_cycle, state, capacity_provider
from capital.services import capital_journal
from expenses import services as exp

SALT='noot.journal.confirmation.v1'
KINDS=('income','expense','opening_cash','capital_deployment','capital_return')


def profile(user):
    p=FinancialProfile.objects.for_user(user).filter(setup_complete=True).first()
    if not p:raise ValidationError('Complete financial setup first.')
    return p


def owner_lock(user):
    if not user.is_authenticated or connection.vendor not in ('sqlite','postgresql') or (connection.vendor=='sqlite' and connection.settings_dict.get('OPTIONS',{}).get('transaction_mode')!='IMMEDIATE'):
        raise ValidationError('Financial writes require the configured transactional database.')
    get_user_model().objects.select_for_update().get(pk=user.pk)


def digest(data):
    return sha256(json.dumps(data,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()


def key(value):
    try:return UUID(str(value))
    except (ValueError,TypeError,AttributeError) as exc:raise ValidationError('Invalid transaction reference.') from exc


def sequence(user):return (FinancialEvent.objects.for_user(user).aggregate(n=Max('posting_seq'))['n'] or 0)+1


def bump(p,event,action):
    _checked(AuditEvent(user=p.user,action=action,entity_type='FinancialEvent',entity_id=str(event.pk),revision_ref=str(event.reverses_id or '')))
    p.revision+=1;p.full_clean();p.save(update_fields=['revision'])


def current_day(p,day):
    today=local_today(p)
    if day>today or day.replace(day=1)!=today.replace(day=1):raise ValidationError('Only the current open local calendar month can be changed.')
    return today


def validate_cycle(line, today):
    c=line.target_cycle
    t=Target.objects.for_user(line.event.user).filter(category=line.category,archived_at__isnull=True).first()
    if t:
        latest=latest_cycle(t)
        if not c or not latest or c.pk!=latest.pk:raise ValidationError('A later target or funding cycle depends on this balance. Controlled reconciliation is required.')
    if c and (not t or c.target_id!=t.pk or c.status=='closed' or (c.status=='open' and c.end_date_exclusive and c.end_date_exclusive<=today)):
        raise ValidationError('A closed, elapsed or archived target cycle cannot be corrected.')
    if line.rent_month_id and (line.rent_month.closed_funding_minor is not None or line.rent_month.end_date_exclusive<=today):raise ValidationError('A closed or elapsed rent month cannot be corrected.')


def original_rows(user,p,e):
    today=current_day(p,e.local_date)
    if e.kind not in KINDS or FinancialEvent.objects.for_user(user).filter(reverses=e).exists():raise ValidationError('This record is not eligible for reversal or is already reversed.')
    rows=list(e.entries.select_related('category','target_cycle__target','rent_month','event').order_by('pk'))
    try:opposite(e.kind,e.base_amount_minor,[l.signed_delta_minor for l in rows])
    except ValueError as exc:raise ValidationError(str(exc)) from exc
    if e.kind!='income' and (len(rows)!=1 or rows[0].category_id!=e.category_id or rows[0].target_cycle_id!=e.target_cycle_id):raise ValidationError('Original event attribution does not reconcile.')
    if e.kind=='income':
        traces=list(e.allocation_trace.select_related('ledger_entry','origin_leaf','destination_leaf'))
        if len(traces)!=len(rows) or {x.ledger_entry_id for x in traces}!={l.pk for l in rows} or any(x.origin_leaf.user_id!=user.pk or x.destination_leaf.user_id!=user.pk or x.destination_leaf_id!=x.ledger_entry.category_id or x.amount_minor!=x.ledger_entry.signed_delta_minor for x in traces):raise ValidationError('Original income trace does not reconcile.')
    for l in rows:
        if l.category.user_id!=user.pk or l.category.archived_at or l.category.children.exists() or l.reverses_entry_id:raise ValidationError('Original category is unavailable for correction.')
        validate_cycle(l,today)
    if e.kind=='capital_deployment':
        _,s=capital_journal(user)
        if s['remaining'].get(str(e.pk))!=e.base_amount_minor:raise ValidationError('Reverse dependent principal returns before reversing this deployment.')
    return rows


def adjust_initial_rent(cycle, month, delta):
    # Initial reserve is carry-in, not a new monthly contribution. Never edit a closed row.
    if month.month_index!=1 or month.closed_funding_minor is not None or cycle.status!='open':
        raise ValidationError('Initial rent reserve is already locked.')
    cycle.opening_minor+=delta;cycle.carry_in_minor+=delta;month.carry_in_minor+=delta
    cycle.full_clean();cycle.save(update_fields=['opening_minor','carry_in_minor'])
    month.full_clean();month.save(update_fields=['carry_in_minor'])


def reverse_event(user,p,d):
    e=FinancialEvent.objects.for_user(user).filter(pk=key(d['event'])).first()
    if not e:raise ValidationError('Choose a transaction belonging to your account.')
    rows=original_rows(user,p,e)
    if d['quantity'] and e.kind not in ('income','expense'):raise ValidationError('Atomic replacement is supported for income and expense records only.')
    replacement_key=str(uuid5(key(d['key']),'replacement')) if d['quantity'] else ''
    r=_checked(FinancialEvent(user=user,kind='correction_reversal',local_date=e.local_date,posting_seq=sequence(user),source_id=e.source_id,category_id=e.category_id,target_cycle_id=e.target_cycle_id,rule_set_id=e.rule_set_id,currency=e.currency,original_quantity_text=e.original_quantity_text,fx_rate_text=e.fx_rate_text,base_amount_minor=e.base_amount_minor,description='Reversal: '+e.description[:240],notes=d['reason'],payment_method=e.payment_method,classification=e.classification,reverses=e,request_key=key(d['key']),request_hash=digest(d),label_snapshot=dict(e.label_snapshot or {},correction_reason=d['reason'],replacement_key=replacement_key)))
    for l in rows:
        _checked(LedgerEntry(event=r,category=l.category,target_cycle_id=l.target_cycle_id,rent_month_id=l.rent_month_id,signed_delta_minor=-l.signed_delta_minor,entry_kind='reversal',reverses_entry=l))
        if e.kind=='opening_cash' and l.entry_kind=='opening_reserve' and l.rent_month_id:
            adjust_initial_rent(l.target_cycle,l.rent_month,-l.signed_delta_minor)
    bump(p,r,'transaction_reversed')
    capital_journal(user)
    for cy in {l.target_cycle for l in rows if l.target_cycle_id}:
        s=state(cy)
        if cy.target.subtype in ('debt','rent','bill','purchase') and s.paid>cy.planned_minor:raise ValidationError('Correction would invalidate target payments.')
    replacement=None
    if replacement_key:
        base=dict(revision=p.revision,local_date=e.local_date,request_key=key(replacement_key),description=e.description,notes=e.notes,currency=e.currency,quantity=d['quantity'],rate=d['rate'] or e.fx_rate_text)
        if e.kind=='income':
            fresh,i=prepare_income(user,dict(base,source=e.source));plan,_=build_plan(fresh,i,capacity_provider)
            replacement=post_income(user,i,plan,capacity_provider=capacity_provider)
        else:
            i=exp.prepare(user,p,dict(base,category_id=str(e.category_id),classification=e.classification,payment_method=e.payment_method))
            plan=exp.plan_for(user,p,i);replacement=exp._post(user,i,plan,True)
    return r,replacement


def opening_event(user,p,d):
    # Opening cash represents pre-existing funds, never a late top-up.
    if FinancialEvent.objects.for_user(user).exclude(Q(kind='opening_cash')|Q(kind='correction_reversal',reverses__kind='opening_cash')).exists():raise ValidationError('Opening cash is available only before the first ordinary financial transaction.')
    c=Category.objects.for_user(user).filter(pk=key(d['category']),archived_at__isnull=True).first()
    if not c or c.children.exists() or (c.parent_id and c.parent.archived_at):raise ValidationError('Choose an active terminal category.')
    day=date.fromisoformat(d['day']);today=current_day(p,day)
    if FinancialEvent.objects.for_user(user).filter(kind='opening_cash',category=c,reversal__isnull=True).exists():raise ValidationError('This category already has an opening entry. Reverse it before entering a corrected opening balance.')
    t=Target.objects.for_user(user).filter(category=c,archived_at__isnull=True).first();cy=latest_cycle(t) if t else None
    if t and (not cy or cy.status!='open' or day<cy.start_date or (cy.end_date_exclusive and today>=cy.end_date_exclusive)):raise ValidationError('Opening cash requires an eligible open target cycle.')
    month=None
    if t and t.subtype=='rent':
        month=cy.rent_months.filter(month_index=1,start_date__lte=day,end_date_exclusive__gt=day,closed_funding_minor__isnull=True).first()
        if not month:raise ValidationError('Opening rent cash can only be entered during the first open funding month.')
    try:conv=convert(p.base_currency,d['quantity'],'1',p.base_currency,p.minor_scale)
    except MoneyError as exc:raise ValidationError(str(exc)) from exc
    e=_checked(FinancialEvent(user=user,kind='opening_cash',category=c,target_cycle=cy,local_date=day,posting_seq=sequence(user),currency=p.base_currency,original_quantity_text=conv.quantity_text,fx_rate_text='1',base_amount_minor=conv.base_minor,description='Opening cash',notes=d['reason'],classification='opening_cash',request_key=key(d['key']),request_hash=digest(d),label_snapshot={'category_name':c.name,'base_currency':p.base_currency,'minor_scale':p.minor_scale}))
    _checked(LedgerEntry(event=e,category=c,target_cycle=cy,rent_month=month,signed_delta_minor=conv.base_minor,entry_kind='opening_reserve' if month else 'opening_cash'))
    if month:adjust_initial_rent(cy,month,conv.base_minor)
    bump(p,e,'opening_cash_posted');return e,None


def reconcile_existing_cash(user,p,d):
    """Owner-locked, current-day recorded-vs-verified adjustment.

    Do not backdate or classify as earned income. We cannot verify an external
    bank/wallet balance: the user must attest to their evidence. Reject repeated
    reference identifiers and do not credit a balance that is already recorded.
    """
    if d.get('action') != 'reconcile' or d.get('owner') != str(user.pk):
        raise ValidationError('Invalid reconciliation request.')
    raw_reference=d.get('source_reference')
    if not isinstance(raw_reference,str):
        raise ValidationError('Provide a text reference for the balance you checked.')
    ref=raw_reference.strip()
    if not 4 <= len(ref) <= 120 or d.get('attested') is not True:
        raise ValidationError('Provide an external balance reference and confirm that these funds are not already counted in Noot.')
    category=Category.objects.for_user(user).filter(pk=key(d.get('category')),archived_at__isnull=True).select_related('parent').first()
    if not category or category.children.exists() or (category.parent_id and category.parent.archived_at):
        raise ValidationError('Choose an active terminal category that holds the existing cash.')
    today=local_today(p)
    if d.get('day') != today.isoformat():
        raise ValidationError('Reconciliation uses today’s verified balance. It cannot be backdated to a closed period.')
    for snap in FinancialEvent.objects.for_user(user).filter(kind='opening_cash',reversal__isnull=True).values_list('label_snapshot',flat=True):
        if ((snap or {}).get('reconciliation_ref') or '').casefold()==ref.casefold():
            raise ValidationError('This balance reference was used for an existing cash reconciliation. Review Financial History before continuing.')
    try: verified=convert(p.base_currency,d.get('quantity'),'1',p.base_currency,p.minor_scale).base_minor
    except MoneyError as exc:raise ValidationError('Enter the currently verified cash amount in your reporting currency.') from exc
    recorded=sum(LedgerEntry.objects.filter(event__user=user,category=category).values_list('signed_delta_minor',flat=True))
    try:diff=reconcile(recorded,verified)
    except ValueError as exc:raise ValidationError(str(exc)) from exc
    target=Target.objects.for_user(user).filter(category=category,archived_at__isnull=True).first()
    cycle=latest_cycle(target) if target else None
    rent_month=None
    if target:
        if not cycle or cycle.status!='open' or cycle.start_date>today or (cycle.end_date_exclusive and cycle.end_date_exclusive<=today):
            raise ValidationError('This target funding period is closed or expired. Advance or reconcile its target history before adding existing cash.')
        if target.subtype=='rent':
            if cycle.rent_months.filter(end_date_exclusive__lte=today,closed_funding_minor__isnull=True).exists():
                raise ValidationError('Advance elapsed rent funding months before reconciling the current reserve.')
            rent_month=cycle.rent_months.filter(start_date__lte=today,end_date_exclusive__gt=today,closed_funding_minor__isnull=True).first()
            if rent_month is None:
                raise ValidationError('The current rent funding month is not open. Advance the annual schedule first.')
    # Store the *difference*, never the entered balance, as the ledger credit.
    amount=str(__import__('decimal').Decimal(diff.difference).scaleb(-p.minor_scale))
    conv=convert(p.base_currency,amount,'1',p.base_currency,p.minor_scale)
    event=_checked(FinancialEvent(
        user=user,kind='opening_cash',category=category,target_cycle=cycle,
        local_date=today,posting_seq=sequence(user),currency=p.base_currency,
        original_quantity_text=conv.quantity_text,fx_rate_text='1',base_amount_minor=diff.difference,
        description='Previously unrecorded existing cash',notes=d['reason'],
        classification='late_cash_reconciliation',request_key=key(d['key']),request_hash=digest(d),
        label_snapshot={'category_name':category.name,'base_currency':p.base_currency,'minor_scale':p.minor_scale,
                        'reconciliation_ref':ref,'verified_balance_minor':diff.verified,
                        'recorded_before_minor':diff.recorded,'adjustment_minor':diff.difference,
                        'attested_existing_funds':True}))
    _checked(LedgerEntry(event=event,category=category,target_cycle=cycle,rent_month=rent_month,
                          signed_delta_minor=diff.difference,entry_kind='opening_cash'))
    bump(p,event,'late_cash_reconciled')
    return event,None


def execute(user,p,d):
    return opening_event(user,p,d) if d['action']=='opening' else reconcile_existing_cash(user,p,d) if d['action']=='reconcile' else reverse_event(user,p,d)


def outcome(user,e,replacement):
    events=[x for x in (e,replacement) if x]
    rows=[]
    for x in events:
        for l in x.entries.select_related('category').order_by('category_id','signed_delta_minor','target_cycle_id','rent_month_id','entry_kind'):
            rows.append(dict(kind=x.kind,category=str(l.category_id),name=l.category.name,delta=l.signed_delta_minor,cycle=str(l.target_cycle_id or ''),month=str(l.rent_month_id or '')))
    balances={}
    for cid in {l['category'] for l in rows}:
        balances[cid]=sum(LedgerEntry.objects.filter(event__user=user,category_id=cid).values_list('signed_delta_minor',flat=True))
    cash=sum(LedgerEntry.objects.filter(event__user=user).values_list('signed_delta_minor',flat=True))
    return dict(rows=rows,balances=balances,cash=cash,replacement_amount=replacement.base_amount_minor if replacement else 0)


def existing(user,d):
    e=FinancialEvent.objects.for_user(user).filter(request_key=key(d['key'])).first()
    if not e:return None
    if e.request_hash!=digest(d) or e.kind!=('opening_cash' if d['action'] in ('opening','reconcile') else 'correction_reversal'):raise ValidationError('Request key already used for different data.')
    if d['quantity'] and d['action']=='reverse' and not FinancialEvent.objects.for_user(user).filter(request_key=uuid5(key(d['key']),'replacement')).exists():raise ValidationError('Correction receipt is incomplete.')
    validate_journal_links(user)
    return e


@transaction.atomic
def preview(user,d):
    owner_lock(user);p=locked(user,d['revision'])
    if d['owner']!=str(user.pk):raise ValidationError('Invalid owner.')
    if FinancialEvent.objects.for_user(user).filter(request_key=key(d['key'])).exists():raise ValidationError('This request was already posted. Check Financial History.')
    # Trial execution exercises the real posting services; savepoint is always rolled back.
    with transaction.atomic():
        e,replacement=execute(user,p,d);result=outcome(user,e,replacement)
        validate_full_journal(user,p)
        transaction.set_rollback(True)
    return result,signing.dumps({'intent':d,'result':result},salt=SALT,compress=True)


@transaction.atomic
def confirm(user,token,ack):
    if not isinstance(token,str) or not token or len(token)>200000:raise ValidationError('Confirm a valid preview first.')
    try: payload=signing.loads(token,salt=SALT,max_age=900);d=payload['intent'];expected=payload['result']
    except (signing.BadSignature,KeyError,ValueError,TypeError) as exc:raise ValidationError('Preview is invalid or expired. Check Financial History before starting again.') from exc
    if d['owner']!=str(user.pk):raise ValidationError('This preview belongs to another account.')
    owner_lock(user)
    old=existing(user,d)
    if old:return old
    if ack is not True:raise ValidationError('Acknowledge the displayed financial changes before confirming.')
    p=locked(user,d['revision']);e,replacement=execute(user,p,d)
    if outcome(user,e,replacement)!=expected:raise ValidationError('Financial impact changed. Generate a fresh preview.')
    validate_full_journal(user,p)
    return e


def validate_journal_links(user):
    """Exact reversal identity (in addition to the reporting engine's net checks)."""
    for r in FinancialEvent.objects.for_user(user).filter(kind='correction_reversal').select_related('reverses').prefetch_related('entries'):
        o=r.reverses
        if not o or o.user_id!=user.pk or o.kind not in KINDS or (r.local_date,r.currency,r.original_quantity_text,r.fx_rate_text,r.base_amount_minor,r.category_id,r.target_cycle_id,r.source_id,r.rule_set_id)!=(o.local_date,o.currency,o.original_quantity_text,o.fx_rate_text,o.base_amount_minor,o.category_id,o.target_cycle_id,o.source_id,o.rule_set_id):raise ValidationError('Reversal metadata does not match original event.')
        old={l.pk:l for l in o.entries.all()};new=list(r.entries.all())
        if not old or len(new)!=len(old) or {l.reverses_entry_id for l in new}!=set(old):raise ValidationError('Reversal ledger links are incomplete.')
        for l in new:
            a=old[l.reverses_entry_id]
            if (l.category_id,l.target_cycle_id,l.rent_month_id,l.signed_delta_minor)!=(a.category_id,a.target_cycle_id,a.rent_month_id,-a.signed_delta_minor):raise ValidationError('Reversal ledger does not exactly negate the original.')
        ref=(r.label_snapshot or {}).get('replacement_key')
        if ref:
            replacement=FinancialEvent.objects.for_user(user).filter(request_key=key(ref),kind=o.kind,local_date=o.local_date).first()
            if not replacement or replacement.posting_seq<=r.posting_seq:raise ValidationError('Replacement event is missing or invalid.')
    capital_journal(user)


def validate_full_journal(user,p):
    validate_journal_links(user)
    cats=list(Category.objects.for_user(user));parents={c.parent_id for c in cats if c.parent_id}
    if not parents.issubset({c.pk for c in cats}):raise ValidationError('Invalid journal category hierarchy.')
    rows=list(FinancialEvent.objects.for_user(user).select_related('reverses'))
    events=[Event(e.pk,e.reverses.kind if e.kind=='correction_reversal' else e.kind,e.local_date,e.base_amount_minor,e.kind=='correction_reversal') for e in rows]
    if any(e.day>local_today(p) for e in events):raise ValidationError('Future-dated journal entry requires reconciliation.')
    entries=[Entry(*r) for r in LedgerEntry.objects.filter(event__user=user).values_list('event_id','category_id','signed_delta_minor')]
    from engine.target_math import add_months
    today=local_today(p)
    try:report([Envelope(c.pk,c.parent_id or c.pk,c.role,c.spendable) for c in cats if c.pk not in parents],events,entries,today.replace(day=1),add_months(today.replace(day=1),1))
    except ReportError as exc:raise ValidationError(str(exc)) from exc
