"""Internal Day 9 posting boundary. Not connected to a public route.
The mandatory capacity_provider is a trusted server-side adapter. Day 10/11
must implement production funding state, period advancement and confirmation.
Never supply capacity/plan from an untrusted browser request.
"""
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import connection, transaction, OperationalError
from django.db.models import Max
from engine.allocation import Node, Capacity, allocate
from engine.money import MoneyError
from finance.models import (AllocationTrace, AuditEvent, Category, FinancialEvent,
                            FinancialProfile, IncomeSource, LedgerEntry, Target, TargetCycle, RentMonth)
from .services import IncomeIntent, prepare_income, local_today


def build_plan(profile, intent, capacity_provider):
    """Read-only plan builder. Posting calls it again inside its write lock."""
    if (str(profile.user_id) != intent.user_id or profile.revision != intent.revision
            or str(profile.active_rule_set_id) != intent.rule_set_id):
        raise ValidationError('Financial state changed. Start a new preview.')
    rules = profile.active_rule_set
    if rules.user_id != profile.user_id or rules.state != 'active':
        raise ValidationError('Invalid active rule set.')
    categories = list(Category.objects.filter(user_id=profile.user_id, archived_at__isnull=True))
    by_id = {str(c.pk): c for c in categories if c.role != 'unallocated'}
    fallback = [c for c in categories if c.role == 'unallocated' and c.parent_id is None]
    if len(fallback) != 1:
        raise ValidationError('Missing unique unallocated category.')
    nonleaves = set(str(pk) for pk in Category.objects.filter(parent_id__in=[c.pk for c in categories]).values_list('parent_id', flat=True))
    leaves = {k:c for k,c in by_id.items() if k not in nonleaves}
    if str(fallback[0].pk) in nonleaves:
        raise ValidationError('Unallocated category must be terminal.')
    shares = list(rules.shares.all())
    if len(shares) != len(by_id) or {str(s.category_id) for s in shares} != set(by_id):
        raise ValidationError('Active rules do not match active categories.')
    nodes = [Node(str(s.category_id), str(by_id[str(s.category_id)].parent_id) if by_id[str(s.category_id)].parent_id else None,
                  s.weight_bps, s.tie_order) for s in shares]
    routes = {}
    for rule in rules.redirects.order_by('rank', 'destination_leaf_id'):
        origin = str(rule.origin_category_id) if rule.origin_category_id else None
        routes.setdefault(origin, []).append(str(rule.destination_leaf_id))
    # Provider must read current state, including target eligibility and period attribution.
    # It must not write financial data. Missing capacities are rejected rather than assumed unlimited.
    caps = capacity_provider(profile, intent, tuple(leaves.values()))
    if set(caps) != set(leaves):
        raise ValidationError('Target capacity state is incomplete.')
    for key, cap in caps.items():
        if not isinstance(cap, Capacity):
            raise ValidationError('Invalid target capacity.')
        category = leaves[key]
        target = Target.objects.filter(category=category, user_id=profile.user_id, archived_at__isnull=True).first()
        if cap.cycle_id:
            cycle = TargetCycle.objects.filter(pk=cap.cycle_id, target=target, status__in=('open','overdue')).first() if target else None
            if not cycle or cap.limit is None or cycle.revision.target_id != cycle.target_id or cycle.start_date > local_today(profile):
                raise ValidationError('Invalid or stale target cycle attribution.')
            if cycle.status == 'open' and cycle.end_date_exclusive and cycle.end_date_exclusive <= local_today(profile):
                raise ValidationError('Advance the target period before posting.')
            if cycle.target.subtype == 'rent' and not cap.rent_month_id and not (cycle.status=='overdue' and cycle.end_date_exclusive and intent.local_date>=cycle.end_date_exclusive):
                raise ValidationError('Rent allocations require a funding month.')
            if cap.rent_month_id and not RentMonth.objects.filter(pk=cap.rent_month_id, annual_cycle=cycle, closed_funding_minor__isnull=True, start_date__lte=intent.local_date, end_date_exclusive__gt=intent.local_date).exists():
                raise ValidationError('Invalid rent month attribution.')
        elif cap.limit != 0 and (target or category.role in ('debt','rent')):
            raise ValidationError('Obligation allocations require an eligible target cycle.')
    try:
        plan = allocate(intent.conversion.base_minor, nodes, caps, routes, str(fallback[0].pk))
    except MoneyError as exc:
        raise ValidationError(str(exc)) from exc
    if {key for key,_ in plan.initial} != set(leaves):
        raise ValidationError('Invalid terminal category structure.')
    labels = {str(c.pk):c.name for c in categories}
    return plan, labels


def _checked(obj):
    obj.full_clean()
    obj.save(force_insert=True)
    return obj


def _existing(user, intent):
    event = FinancialEvent.objects.for_user(user).filter(request_key=intent.request_key).first()
    if event is None:
        return None
    if (event.kind != 'income' or event.request_hash != intent.request_hash
            or event.source is None or event.source.user_id != user.pk
            or event.rule_set is None or event.rule_set.user_id != user.pk):
        raise ValidationError('This request key belongs to different transaction data.')
    entries = {x.pk:x for x in event.entries.select_related('category')}
    traces = list(event.allocation_trace.select_related('origin_leaf','destination_leaf'))
    if (not entries or len(traces) != len(entries) or {x.ledger_entry_id for x in traces} != set(entries)
        or sum(x.amount_minor for x in traces) != event.base_amount_minor
        or any(x.amount_minor <= 0 or x.origin_leaf.user_id != user.pk or x.destination_leaf.user_id != user.pk
               or entries[x.ledger_entry_id].category.user_id != user.pk
               or entries[x.ledger_entry_id].category_id != x.destination_leaf_id
               or entries[x.ledger_entry_id].signed_delta_minor != x.amount_minor for x in traces)):
        raise ValidationError('Existing income does not have a reconciled allocation receipt.')
    return event


def post_income(user, intent, confirmed_plan, *, capacity_provider):
    """Retry-safe internal entry point; no network or HTTP side effects."""
    try:
        return _post_income(user, intent, confirmed_plan, capacity_provider=capacity_provider)
    except OperationalError as exc:
        # The inner atomic block has already exited. Never retry a different key.
        if connection.vendor == 'sqlite' and ('locked' in str(exc).lower() or 'busy' in str(exc).lower()):
            raise ValidationError('Financial database is busy. Retry using the same request identifier.') from exc
        raise


@transaction.atomic
def _post_income(user, intent, confirmed_plan, *, capacity_provider):
    """Commit trusted server-prepared intent and confirmed Plan atomically.
    Not an HTTP handler. No default capacity provider. All production posting must
    share this lock protocol and supply fresh target state (Day 10/11).
    """
    if not getattr(user,'is_authenticated',False) or not isinstance(intent,IncomeIntent) or intent.user_id != str(user.pk):
        raise ValidationError('Invalid income request owner.')
    if connection.vendor == 'sqlite' and connection.settings_dict.get('OPTIONS',{}).get('transaction_mode') != 'IMMEDIATE':
        raise ValidationError('SQLite financial writes require IMMEDIATE transactions.')
    if connection.vendor not in ('sqlite','postgresql'):
        raise ValidationError('Unsupported financial database backend.')
    get_user_model().objects.select_for_update().get(pk=user.pk)
    # Duplicate lookup BEFORE revision/date/source validation; retries can return an old receipt.
    existing = _existing(user, intent)
    if existing is not None:
        return existing
    profile = FinancialProfile.objects.for_user(user).select_for_update().filter(setup_complete=True).first()
    if not profile:
        raise ValidationError('Complete financial setup first.')
    source = IncomeSource.objects.for_user(user).filter(pk=intent.source_id,archived_at__isnull=True).first()
    c = intent.conversion
    fresh_profile, fresh = prepare_income(user, dict(revision=intent.revision, local_date=intent.local_date,
        request_key=intent.request_key, source=source, description=intent.description, notes=intent.notes,
        currency=c.currency, quantity=c.quantity_text, rate=c.rate_text))
    if fresh.request_hash != intent.request_hash or fresh.conversion != c or fresh.rule_set_id != intent.rule_set_id or fresh.rule_version != intent.rule_version:
        raise ValidationError('Income or financial configuration changed. Start a new preview.')
    plan, labels = build_plan(fresh_profile, fresh, capacity_provider)
    if plan != confirmed_plan:
        raise ValidationError('Allocation changed. Confirm a refreshed preview before posting.')
    seq = (FinancialEvent.objects.for_user(user).aggregate(n=Max('posting_seq'))['n'] or 0) + 1
    snapshot = dict(fresh.label_snapshot, category_labels=labels)
    event = _checked(FinancialEvent(user=user,kind='income',local_date=fresh.local_date,posting_seq=seq,
        source_id=fresh.source_id,currency=c.currency,original_quantity_text=c.quantity_text,fx_rate_text=c.rate_text,
        base_amount_minor=c.base_minor,rule_set_id=fresh.rule_set_id,description=fresh.description,notes=fresh.notes,
        request_key=fresh.request_key,request_hash=fresh.request_hash,label_snapshot=snapshot))
    for number,line in enumerate(plan.lines,1):
        credit = _checked(LedgerEntry(event=event,category_id=line.destination,target_cycle_id=line.cycle_id,
            rent_month_id=line.rent_month_id,signed_delta_minor=line.amount,entry_kind='allocation'))
        _checked(AllocationTrace(event=event,origin_leaf_id=line.origin,destination_leaf_id=line.destination,
            amount_minor=line.amount,reason=line.reason,sequence=number,ledger_entry=credit))
    _checked(AuditEvent(user=user,action='income_posted',entity_type='FinancialEvent',entity_id=str(event.pk),revision_ref=str(fresh.rule_set_id)))
    profile.revision += 1
    profile.full_clean()
    profile.save(update_fields=['revision'])
    if _existing(user, fresh).pk != event.pk:
        raise ValidationError('Posting reconciliation failed.')
    return event
