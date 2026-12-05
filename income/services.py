"""Read-only Day 8 income intent preparation. No journal writes here.
Day 9 must revalidate these inputs under the posting lock, allocate, and commit atomically.
"""
from dataclasses import dataclass
from datetime import date
from hashlib import sha256
import json
from uuid import UUID
from zoneinfo import ZoneInfo
from django.core.exceptions import ValidationError
from django.utils import timezone
from engine.money import Conversion, MoneyError, convert, split_minor, format_minor
from finance.models import Category, FinancialEvent, FinancialProfile, IncomeSource, RuleShare


@dataclass(frozen=True)
class IncomeIntent:
    user_id: str
    request_key: UUID
    revision: int
    rule_set_id: str
    rule_version: int
    local_date: date
    source_id: str
    source_name: str
    description: str
    notes: str
    conversion: Conversion

    @property
    def payload(self):
        # Only normalized client intent, not mutable labels or the active rule version.
        c = self.conversion
        return {'kind': 'income', 'local_date': self.local_date.isoformat(),
                'source_id': self.source_id, 'description': self.description,
                'notes': self.notes, 'currency': c.currency, 'quantity': c.quantity_text,
                'rate': c.rate_text, 'base_currency': c.base_currency,
                'minor_scale': c.minor_scale}

    @property
    def request_hash(self):
        return sha256(json.dumps(self.payload, sort_keys=True, separators=(',', ':'),
                                 ensure_ascii=False).encode('utf-8')).hexdigest()

    @property
    def label_snapshot(self):
        c = self.conversion
        return {'source_name': self.source_name, 'base_currency': c.base_currency,
                'minor_scale': c.minor_scale, 'rule_version': self.rule_version}


def local_today(profile):
    return timezone.localdate(timezone=ZoneInfo(profile.timezone))


def prepare_income(user, data):
    if not getattr(user, 'is_authenticated', False):
        raise ValidationError('Sign in first.')
    p = FinancialProfile.objects.for_user(user).filter(setup_complete=True).select_related('active_rule_set').first()
    if not p or not p.active_rule_set_id or p.active_rule_set.user_id != user.pk or p.active_rule_set.state != 'active':
        raise ValidationError('Complete financial setup and activate valid allocation rules first.')
    if type(data.get('revision')) is not int or data['revision'] != p.revision:
        raise ValidationError('Financial settings changed. Start a new preview.')
    today = local_today(p)
    tx_date = data.get('local_date')
    if type(tx_date) is not date or tx_date > today or (tx_date.year, tx_date.month) != (today.year, today.month):
        raise ValidationError('Choose a nonfuture date in the current local calendar month. Earlier periods are not supported in V1.')
    if not isinstance(data.get('request_key'), UUID):
        raise ValidationError('Invalid request identifier. Start a new preview.')
    # Never trust an IncomeSource instance or ID from another account.
    source_id = getattr(data.get('source'), 'pk', None)
    source = IncomeSource.objects.for_user(user).filter(pk=source_id, archived_at__isnull=True).first()
    if source is None:
        raise ValidationError('Choose one of your active income sources.')
    desc, notes = data.get('description'), data.get('notes', '')
    if not isinstance(desc, str) or not isinstance(notes, str) or not desc.strip() or len(desc) > 250 or len(notes) > 2000:
        raise ValidationError('Enter a description (maximum 250 characters) and optional notes (maximum 2,000 characters).')
    try:
        result = convert(data.get('currency'), data.get('quantity'), data.get('rate', ''), p.base_currency, p.minor_scale)
    except MoneyError as exc:
        raise ValidationError(str(exc)) from exc
    intent = IncomeIntent(str(user.pk), data['request_key'], p.revision, str(p.active_rule_set_id),
                          p.active_rule_set.version, tx_date, str(source.pk), source.name,
                          desc.strip(), notes.strip(), result)
    return p, intent


def preliminary_split(profile, intent):
    """Rule-only two-level projection. No capacity checks or redistribution yet."""
    if str(profile.user_id) != intent.user_id or str(profile.active_rule_set_id) != intent.rule_set_id:
        raise ValidationError('Financial rules changed. Start a new preview.')
    cats = list(Category.objects.filter(user_id=profile.user_id, archived_at__isnull=True).exclude(role='unallocated'))
    by_id = {c.pk: c for c in cats}
    shares = list(RuleShare.objects.filter(rule_set_id=intent.rule_set_id).order_by('tie_order','category_id'))
    if len(shares) != len(cats) or {s.category_id for s in shares} != set(by_id):
        raise ValidationError('The active allocation rules do not match active categories. Review Budgets & Allocations.')
    groups = {}
    for s in shares:
        c = by_id[s.category_id]
        if c.parent_id and (c.parent_id not in by_id or by_id[c.parent_id].parent_id):
            raise ValidationError('Invalid category hierarchy. Review Budgets & Allocations.')
        groups.setdefault(c.parent_id, []).append((c.pk, s.weight_bps, s.tie_order))
    def row(key, weight, amount, children=()):
        c = by_id[key]
        return {'name': c.name, 'role': c.role, 'percent': format_minor(weight, 2),
                'amount': format_minor(amount, intent.conversion.minor_scale), 'children': children}
    try:
        root_weights = groups.get(None, [])
        root_amounts = split_minor(intent.conversion.base_minor, root_weights)
        rows = []
        for key, w, _ in root_weights:
            children = groups.get(key, [])
            child_amounts = split_minor(root_amounts[key], children) if children else {}
            rows.append(row(key, w, root_amounts[key], [row(k, b, child_amounts[k]) for k, b, _ in children]))
    except MoneyError as exc:
        raise ValidationError(str(exc)) from exc
    if not FinancialProfile.objects.filter(user_id=profile.user_id, revision=intent.revision,
                                           active_rule_set_id=intent.rule_set_id).exists():
        raise ValidationError('Financial settings changed during the preview. Start a new preview.')
    return rows


def existing_income(user, intent):
    """Detect already used keys. Day 9 must perform duplicate lookup under the write
    lock BEFORE stale-state rejection; this read-only helper is not a posting guarantee."""
    if str(user.pk) != intent.user_id or not user.is_authenticated:
        raise ValidationError('Invalid income request owner.')
    event = FinancialEvent.objects.for_user(user).filter(request_key=intent.request_key).first()
    if event and (event.kind != 'income' or event.request_hash != intent.request_hash):
        raise ValidationError('This request identifier was already used for different data. Start a new preview.')
    return event
