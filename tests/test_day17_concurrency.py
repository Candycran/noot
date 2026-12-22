"""Two independent connections contend for one user. Use the QA file database."""
import os
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import connection, connections, close_old_connections
from finance.models import FinancialEvent, LedgerEntry
from income.confirmation import confirm_income, preview_income
from tests.test_day11_integration import owner, clock, create, data, profile

pytestmark = [pytest.mark.django_db(transaction=True), pytest.mark.skipif(
    os.environ.get('NOOT_QA_FILE_DB') != '1', reason='Run with isolated QA file database (see Day 17 guide).')]


def race(user, tokens):
    assert connection.vendor == 'sqlite' and 'noot-day17-' in str(connection.settings_dict['NAME'])
    barrier = Barrier(2)
    def worker(token):
        close_old_connections()
        try:
            u = get_user_model().objects.get(pk=user.pk)
            barrier.wait(timeout=10)
            try:
                return ('posted', str(confirm_income(u, token).pk))
            except ValidationError as exc:
                msg = ' '.join(exc.messages).lower()
                if not any(word in msg for word in ('busy', 'changed', 'stale', 'refresh', 'outdated', 'revision')):
                    raise
                return ('retry', msg)
        finally:
            connections.close_all()
    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(worker, tokens))
    return results


def token(user, amount='100000', **changes):
    old, _, _, _, detail = preview_income(user, data(user, amount, **changes))
    assert old is None
    return detail[1]


def test_same_confirmation_concurrent(owner):
    t = token(owner)
    results = race(owner, [t, t])
    assert any(s == 'posted' for s, _ in results)
    e = confirm_income(owner, t)  # Same request key is safe to retry.
    assert FinancialEvent.objects.for_user(owner).count() == 1
    assert sum(e.entries.values_list('signed_delta_minor', flat=True)) == e.base_amount_minor
    assert all(ref == str(e.pk) for status, ref in results if status == 'posted')


def test_distinct_confirmations_competing_for_capacity(owner):
    t = create(owner, 'savings', 'rolling', 'savings', '5000')
    a = token(owner, request_key=uuid4())
    b = token(owner, request_key=uuid4())
    results = race(owner, [a, b])
    assert sum(s == 'posted' for s, _ in results) == 1
    assert FinancialEvent.objects.for_user(owner).count() == 1
    # Fresh preview for a distinct new intended win after the losing request was rejected.
    confirm_income(owner, token(owner))
    assert FinancialEvent.objects.for_user(owner).count() == 2
    reserve = sum(LedgerEntry.objects.filter(event__user=owner, category=t.category).values_list('signed_delta_minor', flat=True))
    assert reserve == 500_000
    for event in FinancialEvent.objects.for_user(owner):
        assert sum(event.entries.values_list('signed_delta_minor', flat=True)) == event.base_amount_minor
