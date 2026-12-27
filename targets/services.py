"""Target commands and read-only capacity adapter, including annual rent schedules.
All commands share the Day 7/9 owner lock. GET never advances periods.
"""
from datetime import date
from django.core.exceptions import ValidationError
from django.db import transaction, connection
from django.db.models import Q
from django.utils import timezone
from budgets.services import lock_profile, checked, audit
from engine.target_math import funding, month_start, add_months
from engine.allocation import Capacity
from engine.money import convert, MoneyError, MAX_MINOR
from finance.models import Category, Target, TargetRevision, TargetCycle, LedgerEntry, FinancialProfile
from income.services import local_today
from .validation import validate_combination

# Contract for Day 12: only qualifying expense classifications count as payment.
PAYMENT_CLASSES = {'ordinary': {'ordinary','living','lifestyle','giving','target_purchase'},
                   'bill': {'bill_payment'}, 'debt': {'debt_repayment'},
                   'purchase': {'target_purchase'}, 'rent': {'rent_payment'}, 'savings': set()}


def owned_entries(target):
    return LedgerEntry.objects.filter(category=target.category, event__user_id=target.user_id)


def balance(target, before=None):
    qs=owned_entries(target)
    if before: qs=qs.filter(event__local_date__lt=before)
    return sum(qs.values_list('signed_delta_minor',flat=True))


def paid(cycle, before=None):
    qs=owned_entries(cycle.target).filter(target_cycle=cycle).select_related('event','event__reverses')
    if before: qs=qs.filter(event__local_date__lt=before)
    amount=0
    for line in qs:
        event=line.event
        original=event.reverses if event.kind=='correction_reversal' else event
        if original and original.user_id==cycle.target.user_id and original.kind=='expense' and original.classification in PAYMENT_CLASSES[cycle.target.subtype]:
            amount-=line.signed_delta_minor
    if amount < 0: raise ValidationError('Invalid net payment history.')
    return amount


def state(cycle, before=None):
    b=balance(cycle.target,before)
    try: return funding(cycle.planned_minor,paid(cycle,before),b,cycle.target.subtype,closed=cycle.status=='closed')
    except ValueError as exc: raise ValidationError(str(exc)) from exc


def latest_cycle(target):
    return target.cycles.select_related('revision','target','target__category').order_by('-start_date').first()


def revision_for(target, day):
    return target.revisions.filter(start_date__lte=day).order_by('-revision').first()


def next_end(kind,start):
    return add_months(start,1 if kind=='monthly' else 12) if kind in ('monthly','annual') else None


def make_cycle(target, rev, start, opening):
    return checked(TargetCycle(target=target,revision=rev,start_date=start,end_date_exclusive=next_end(target.kind,start),opening_minor=opening,carry_in_minor=opening,planned_minor=rev.amount_minor))


def money(p, raw):
    try: return convert(p.base_currency,raw,'1',p.base_currency,p.minor_scale).base_minor
    except MoneyError as exc: raise ValidationError(str(exc)) from exc


def locked(user, revision):
    if connection.vendor not in ('sqlite','postgresql') or (connection.vendor=='sqlite' and connection.settings_dict.get('OPTIONS',{}).get('transaction_mode')!='IMMEDIATE'):
        raise ValidationError('Financial writes require the configured transactional database.')
    return lock_profile(user,revision)


def bump(p, action, target, ref=''):
    p.revision+=1; p.full_clean(); p.save(update_fields=['revision'])
    audit(p,action,'Target',target.pk,ref)


def close_cycle(cycle, before=None, *, explicit=False):
    s=state(cycle,before)
    cycle.close_snapshot={'name':cycle.target.name,'planned_minor':s.planned,'paid_minor':s.paid,'balance_minor':s.balance,
                          'carry_out_minor':s.balance,'explicit_completion':explicit}
    cycle.status='closed'; checked(cycle)
    return s.balance


def active_target(p, ident):
    try: target=Target.objects.for_user(p.user).filter(pk=ident,archived_at__isnull=True).first()
    except (ValueError,ValidationError): target=None
    if not target: raise ValidationError('Select an active target belonging to your account.')
    return target


def priority_value(raw):
    try: n=int(raw)
    except (TypeError,ValueError): raise ValidationError('Enter a whole-number priority.')
    if not 1<=n<=10000: raise ValidationError('Priority must be between 1 and 10000.')
    return n


def due_value(raw,start):
    if not raw: return None
    try: due=date.fromisoformat(raw)
    except (ValueError,TypeError): raise ValidationError('Enter a valid due date.')
    if due<start: raise ValidationError('Due date must not precede the cycle start.')
    return due


@transaction.atomic
def create_target(user, revision, data):
    p=locked(user,revision); today=local_today(p)
    try: c=Category.objects.for_user(user).get(pk=data.get('category'),archived_at__isnull=True)
    except (Category.DoesNotExist,ValueError,ValidationError): raise ValidationError('Select your own active leaf category.')
    kind=data.get('kind'); subtype=data.get('subtype'); name=(data.get('name') or '').strip()
    if not name: raise ValidationError('Enter a name for your target.')
    if len(name)>120: raise ValidationError('Target name must be 120 characters or fewer.')
    validate_combination(c.role,subtype,kind)
    if Target.objects.for_user(user).filter(category=c,archived_at__isnull=True).exists():
        raise ValidationError('This category already has an active target. Edit it, or create a separate subcategory for another goal.')
    start=month_start(today) if kind in ('monthly','annual') else today
    due=due_value(data.get('due_date'),start)
    end=next_end(kind,start)
    if due and end and due>=end: raise ValidationError('Due date must fall inside the first funding cycle.')
    # No retroactive attribution: target creation with earlier entries in the initial cycle needs reconciliation.
    prior=LedgerEntry.objects.filter(category=c,event__user=user,event__local_date__gte=start)
    if prior.exclude(Q(event__kind='opening_cash')|Q(event__kind='correction_reversal',event__reverses__kind='opening_cash')).exists():
        raise ValidationError('This category already contains transactions during this funding period. Choose a new subcategory or reconcile its history before creating a target.')
    target=checked(Target(user=user,category=c,kind=kind,subtype=subtype,name=name))
    rev=checked(TargetRevision(target=target,revision=1,amount_minor=money(p,data.get('amount')),start_date=start,due_date=due,frequency=kind,priority=priority_value(data.get('priority',1)),effective_at=timezone.now(),annual_advance_allowed=kind=='annual'))
    # Existing opening cash predates target creation and belongs to initial reserve.
    opening=balance(target,before=start)+sum(prior.values_list('signed_delta_minor',flat=True))
    cycle=make_cycle(target,rev,start,opening)
    if subtype=='rent':
        from .rent import schedule
        schedule(cycle)
    bump(p,'target_created',target,rev.pk)
    return target


@transaction.atomic
def revise_target(user, revision, data):
    p=locked(user,revision); t=active_target(p,data.get('target')); c=latest_cycle(t); today=local_today(p)
    if not c or c.status=='closed': raise ValidationError('This target is closed. Use renewal for annual obligations.')
    if t.kind=='annual': raise ValidationError('Annual amount changes require explicit renewal.')
    if t.kind=='monthly' and c.end_date_exclusive<=today: raise ValidationError('Advance periods before editing.')
    n=money(p,data.get('amount')); old=t.revisions.order_by('-revision').first(); priority=priority_value(data.get('priority',old.priority))
    if t.subtype=='debt' and n!=c.planned_minor and owned_entries(t).exists(): raise ValidationError('Debt liability cannot be edited after financial activity; use a future correction workflow.')
    start=c.end_date_exclusive if t.kind=='monthly' else today
    if t.kind=='monthly' and old.start_date==start and old.amount_minor==n and old.priority==priority: return t
    if t.kind!='monthly' and c.planned_minor==n and c.revision.priority==priority: return t
    # Preserve date anchor for recurring due-day display. Revision due date must not precede start.
    due=None
    if old.due_date and t.kind=='monthly': due=start.replace(day=min(old.due_date.day, (add_months(start,1)-start).days))
    rev=checked(TargetRevision(target=t,revision=old.revision+1,amount_minor=n,start_date=start,due_date=due,frequency=t.kind,priority=priority,effective_at=timezone.now()))
    if t.kind!='monthly':
        c.revision=rev; c.planned_minor=n; checked(c)
    bump(p,'target_revised',t,rev.pk)
    return t


@transaction.atomic
def advance_periods(user, revision):
    p=locked(user,revision); today=local_today(p); changed=0
    for t in Target.objects.for_user(user).filter(archived_at__isnull=True).order_by('pk'):
        c=latest_cycle(t)
        if not c: raise ValidationError('Target is missing its funding cycle.')
        if t.subtype=='rent':
            from .rent import advance
            changed+=advance(c,today)
            continue
        if t.kind=='monthly':
            while c.status=='open' and c.end_date_exclusive<=today:
                boundary=c.end_date_exclusive
                opening=close_cycle(c,boundary)
                rev=revision_for(t,boundary)
                c=make_cycle(t,rev,boundary,opening); changed+=1
        elif t.kind=='annual' and c.status!='closed' and c.end_date_exclusive<=today:
            if state(c).paid>=c.planned_minor:
                close_cycle(c); changed+=1
            elif c.status!='overdue':
                c.status='overdue'; checked(c); changed+=1
    if changed:
        p.revision+=1; p.full_clean(); p.save(update_fields=['revision'])
        audit(p,'target_periods_advanced','FinancialProfile',p.pk,changed)
    return changed


@transaction.atomic
def complete_goal(user, revision, data):
    p=locked(user,revision); t=active_target(p,data.get('target')); c=latest_cycle(t)
    if t.kind!='one_time' or not c or c.status!='open' or state(c).remaining!=0 or state(c).balance<0:
        raise ValidationError('Only a fully funded one-time goal can be explicitly completed.')
    close_cycle(c,explicit=True); bump(p,'target_completed',t,c.pk)
    return t


@transaction.atomic
def renew_annual(user,revision,data):
    p=locked(user,revision); t=active_target(p,data.get('target')); c=latest_cycle(t); start=month_start(local_today(p))
    if t.kind!='annual' or not c or c.status!='closed' or start<c.end_date_exclusive:
        raise ValidationError('Only a closed annual target can be renewed here.')
    old=t.revisions.order_by('-revision').first(); due=due_value(data.get('due_date'),start)
    if due and due>=add_months(start,12): raise ValidationError('Due date must be within the new annual cycle.')
    if owned_entries(t).filter(event__local_date__gte=start).exists(): raise ValidationError('New-cycle activity requires reconciliation.')
    rev=checked(TargetRevision(target=t,revision=old.revision+1,amount_minor=money(p,data.get('amount')),start_date=start,due_date=due,frequency='annual',priority=priority_value(data.get('priority',old.priority)),effective_at=timezone.now(),annual_advance_allowed=True))
    new=make_cycle(t,rev,start,balance(t,before=start))
    if t.subtype=='rent':
        from .rent import schedule
        schedule(new)
    bump(p,'target_renewed',t,rev.pk)
    return t


def capacity_provider(profile,intent,leaves):
    """Read-only capacity adapter for live posting, including rent month attribution."""
    today=local_today(profile); result={}
    for leaf in leaves:
        if leaf.user_id!=profile.user_id: raise ValidationError('Invalid category owner.')
        t=Target.objects.filter(user_id=profile.user_id,category=leaf,archived_at__isnull=True).first()
        key=str(leaf.pk)
        if not t:
            result[key]=Capacity(0 if leaf.role in ('debt','rent') else None); continue
        c=latest_cycle(t)
        if not c: raise ValidationError('Missing target funding cycle.')
        if c.status=='closed': result[key]=Capacity(0); continue
        if c.start_date>intent.local_date or intent.local_date>today: raise ValidationError('Income date is outside the current funding cycle.')
        if c.status=='open' and c.end_date_exclusive and c.end_date_exclusive<=today: raise ValidationError('Advance target periods before previewing income.')
        s=state(c)
        if s.capacity>MAX_MINOR: raise ValidationError('Funding capacity exceeds supported amount.')
        rent_month_id=None
        if t.subtype=='rent':
            if c.status=='overdue':
                if intent.local_date<c.end_date_exclusive: raise ValidationError('Rent funding month is closed.')
            else:
                m=c.rent_months.filter(start_date__lte=intent.local_date,end_date_exclusive__gt=intent.local_date,closed_funding_minor__isnull=True).first()
                if not m: raise ValidationError('Advance the rent schedule before allocating.')
                rent_month_id=str(m.pk)
        result[key]=Capacity(s.capacity,str(c.pk),rent_month_id)
    return result
