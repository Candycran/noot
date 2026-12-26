"""Opt-in, synthetic 1,000-event release benchmark on a throwaway test database.

This fixture uses bulk inserts ONLY to generate historical load. Actual new wins
are posted through the real confirmation service. Never use production data.
"""
import json
import math
import os
from pathlib import Path
from statistics import median
from time import perf_counter
from uuid import uuid4
from hashlib import sha256

import pytest
from django import get_version
from django.db import connection
from finance.models import (
    AllocationTrace, Category, FinancialEvent, FinancialProfile,
    IncomeSource, LedgerEntry,
)
from income.services import local_today
from income.confirmation import preview_income, confirm_income
from journal.services import validate_full_journal
from tests.test_day12_expenses import make

pytestmark = [
    pytest.mark.django_db(transaction=True),
    pytest.mark.skipif(os.getenv('NOOT_DAY18_BENCH') != '1', reason='Day 18 synthetic benchmark is opt-in.'),
]


# Original default rules with unconfigured Debt/Rent goals: unused shares reach Savings.
INCOME_LEAVES = (
    ('living', 25_000), ('crypto', 30_000), ('savings', 40_000),
    ('lifestyle', 3_000), ('giving', 2_000),
)


def seed_history(user, day):
    """Insert structurally reconciled historical traffic into TEST database only."""
    if 'test.sqlite3' not in str(connection.settings_dict['NAME']):
        raise AssertionError('Refusing to seed non-QA database.')
    p = FinancialProfile.objects.get(user=user)
    src = IncomeSource.objects.for_user(user).get(name='Web3 bounty')
    cats = {c.code: c for c in Category.objects.for_user(user)}
    original = []
    for i in range(1000):
        is_income = i < 300
        quantity = '1000' if is_income else '250'
        event = FinancialEvent(
            user=user, kind='income' if is_income else 'expense',
            local_date=day, posting_seq=i + 1,
            source=src if is_income else None,
            rule_set=p.active_rule_set if is_income else None,
            category=None if is_income else cats['living'],
            currency='NGN', original_quantity_text=quantity,
            fx_rate_text='1', base_amount_minor=100_000 if is_income else 25_000,
            description='Synthetic benchmark event', notes='',
            classification='' if is_income else 'living',
            request_key=uuid4(), request_hash=sha256(f'day18 synthetic {i}'.encode()).hexdigest(),
            label_snapshot={'source_name': 'Synthetic income'} if is_income else {'category_name':'Living Expenses'},
        )
        original.append(event)
    FinancialEvent.objects.bulk_create(original, batch_size=200)
    entries = []
    for i, e in enumerate(original):
        if i < 300:
            for code, amount in INCOME_LEAVES:
                entries.append(LedgerEntry(event=e, category=cats[code], signed_delta_minor=amount, entry_kind='allocation'))
        else:
            entries.append(LedgerEntry(event=e, category=cats['living'], signed_delta_minor=-25_000, entry_kind='expense'))
    LedgerEntry.objects.bulk_create(entries, batch_size=200)
    traces = []
    for i in range(300):
        for seq, (code, amount) in enumerate(INCOME_LEAVES, start=1):
            entry = entries[i*len(INCOME_LEAVES) + seq-1]
            traces.append(AllocationTrace(
                event=original[i], origin_leaf=cats[code], destination_leaf=cats[code],
                amount_minor=amount, reason='direct', sequence=seq, ledger_entry=entry,
            ))
    AllocationTrace.objects.bulk_create(traces, batch_size=200)
    assert FinancialEvent.objects.filter(user=user).count() == 1000
    assert LedgerEntry.objects.filter(event__user=user).count() == 2200
    validate_full_journal(user, p)


def _time(action):
    start = perf_counter()
    result = action()
    return perf_counter() - start, result


def _stats(values):
    ordered = sorted(values)
    return {'samples': len(values), 'p50_ms': round(median(ordered)*1000, 2),
            'p95_ms': round(ordered[math.ceil(0.95 * len(ordered))-1]*1000, 2),
            'max_ms': round(ordered[-1]*1000, 2)}


def test_one_thousand_events_real_workflows(client, settings):
    settings.SECURE_SSL_REDIRECT = False
    user = make('day18-benchmark@example.com')
    day = local_today(FinancialProfile.objects.get(user=user))
    seed_history(user, day)
    client.force_login(user)
    metrics = {'dashboard': [], 'analytics': [], 'new_income_confirmation': []}
    # Use 8 separate measurements; HTTP test client includes server work, not network latency.
    for i in range(8):
        elapsed, response = _time(lambda: client.get('/', {'layout': 'desktop'}))
        assert response.status_code == 200
        expected_cash = f'{125_000 + 100*i:,.2f}'.encode()
        assert expected_cash in response.content
        metrics['dashboard'].append(elapsed)
        elapsed, response = _time(lambda: client.get('/reports/', {'layout': 'desktop'}))
        assert response.status_code == 200
        assert expected_cash in response.content
        metrics['analytics'].append(elapsed)
        p = FinancialProfile.objects.get(user=user)
        raw = dict(revision=p.revision, local_date=day, request_key=uuid4(),
                   source=IncomeSource.objects.for_user(user).get(name='Web3 bounty'),
                   description='Synthetic benchmark new income', notes='',
                   currency='NGN', quantity='100', rate='1')
        _, _, _, _, detail = preview_income(user, raw)
        elapsed, new = _time(lambda: confirm_income(user, detail[1]))
        assert new.kind == 'income' and new.base_amount_minor == 10_000
        metrics['new_income_confirmation'].append(elapsed)
    validate_full_journal(user, FinancialProfile.objects.get(user=user))
    result = {
        'dataset': 'synthetic-only, 1000 bulk-seeded structurally reconciled events + 8 real postings',
        'privacy': 'no personal financial records',
        'db_engine': connection.vendor, 'django': get_version(), 'measures': {key:_stats(val) for key,val in metrics.items()},
        'proposed_target_ms': 2000,
        'errors': 0,
    }
    output = Path('test-results/day18/benchmark.json')
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print('\nDAY 18 measured benchmark (milliseconds):\n' + json.dumps(result, indent=2))
    slow = [name for name, data in result['measures'].items() if data['p95_ms'] >= 2000]
    assert not slow, 'Performance gate over proposed 2s p95 target: ' + ', '.join(slow)
