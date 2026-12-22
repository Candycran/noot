"""Cross-workflow release checks; pytest-django creates an isolated database."""
from datetime import date
from uuid import uuid4

import pytest
from django.core.exceptions import ValidationError
from django.test import Client

from analytics import services as reports
from capital import services as capital
from dashboard import services as dashboard
from expenses import services as expenses
from finance.models import FinancialEvent, LedgerEntry
from journal import services as journal
from tests.test_day12_expenses import owner, make, fund, preview, profile, cat, target, balance
from tests.test_day15_capital import data as return_data
from tests.test_day16_journal import data as journal_data

pytestmark = pytest.mark.django_db
DAY = date(2026, 12, 7)
ROUTES = ('/', '/income/', '/expenses/', '/budgets/', '/targets/', '/bills/',
          '/capital/', '/reports/', '/settings/', '/profile/', '/history/')

@pytest.fixture
def user(owner, monkeypatch):
    for module in (reports, capital, dashboard, journal):
        monkeypatch.setattr(module, 'local_today', lambda p: DAY)
    return owner


def correction(user, event=None, **changes):
    _, token = journal.preview(user, journal_data(user, event, **changes))
    return journal.confirm(user, token, True)


def record_expense(user, code='living', amount='50000', classification='living', **kwargs):
    _, _, token = preview(user, code, amount, classification, **kwargs)
    return expenses.confirm_expense(user, token, True)


def test_full_mixed_journal_reconciles(user, client):
    opening = correction(user)
    income = fund(user)
    original = record_expense(user)
    reversal = correction(user, original, quantity='35000')
    deployment = record_expense(user, 'crypto', '10000', 'capital_deployment')
    _, _, _, token = capital.preview_return(user, return_data(user, deployment))
    returned = capital.confirm_return(user, token)
    assert opening.kind == 'opening_cash' and reversal.reverses_id == original.pk
    assert capital.confirm_return(user, token).pk == returned.pk
    assert FinancialEvent.objects.for_user(user).count() == 7
    assert sum(LedgerEntry.objects.filter(event__user=user).values_list('signed_delta_minor', flat=True)) == 25_900_000
    assert balance(user, 'living') == 11_500_000
    assert balance(user, 'crypto') == 5_400_000
    journal.validate_full_journal(user, profile(user))
    d = dashboard.dashboard_context(profile(user))['dashboard']
    a = reports.analytics_context(profile(user))['analytics']
    for report in (d, a):
        assert report['cash'] == 'NGN 259,000.00'
        assert report['income'] == 'NGN 200,000.00'
        assert report['expenses'] == 'NGN 35,000.00'
    assert d['outstanding_principal'] == 'NGN 6,000.00'
    assert a['returned'] == 'NGN 4,000.00'
    assert sum(x['value'] for x in d['allocation']['rows']) == income.base_amount_minor
    assert sum(x['value'] for x in a['expense_breakdown']['rows']) == 3_500_000
    client.force_login(user)
    assert client.get('/').status_code == 200
    assert client.get('/reports/').status_code == 200
    assert client.get(f'/history/{original.pk}/').status_code == 200


@pytest.mark.parametrize('layout', ['desktop', 'mobile'])
def test_all_workspaces_read_only_and_no_cache(user, client, settings, layout):
    settings.DEBUG = True
    settings.NOOT_ENABLE_PREVIEW = True
    fund(user)
    client.force_login(user)
    before = (profile(user).revision, FinancialEvent.objects.count(), LedgerEntry.objects.count())
    for route in ROUTES:
        response = client.get(route, {'layout': layout})
        assert response.status_code == 200, route
        assert 'no-store' in response['Cache-Control'], route
        assert 'frame-ancestors' in response['Content-Security-Policy'], route
        assert b'id="noot-main"' in response.content, route
        assert b'Skip to main content' in response.content, route
        if route == '/history/':
            assert b'/preview/journal/' not in response.content
    assert before == (profile(user).revision, FinancialEvent.objects.count(), LedgerEntry.objects.count())


@pytest.mark.parametrize('route', ROUTES)
def test_all_private_routes_require_login(client, route, settings):
    settings.SECURE_SSL_REDIRECT = False
    response = client.get(route)
    assert response.status_code == 302 and response.url.startswith('/login/')


def test_cross_account_receipts_and_csrf(user, settings):
    settings.SECURE_SSL_REDIRECT = False
    inc = fund(user)
    exp = record_expense(user)
    dep = record_expense(user, 'crypto', '10000', 'capital_deployment')
    _, _, _, token = capital.preview_return(user, return_data(user, dep))
    ret = capital.confirm_return(user, token)
    other = make('day17-isolation@example.com')
    client = Client(enforce_csrf_checks=True)
    client.force_login(other)
    for path in (f'/income/{inc.pk}/', f'/expenses/{exp.pk}/', f'/capital/{ret.pk}/', f'/history/{inc.pk}/'):
        assert client.get(path).status_code == 404, path
    client.force_login(user)
    before = FinancialEvent.objects.count()
    for path in ('/income/', '/expenses/', '/capital/', '/history/', '/settings/', '/targets/', '/logout/'):
        assert client.post(path, {'action': 'confirm'}).status_code == 403, path
    assert FinancialEvent.objects.count() == before


def test_user_text_is_escaped(user, client):
    fund(user)
    marker = '<script>qa_probe_17()</script>'
    event = record_expense(user, amount='100', description=marker)
    client.force_login(user)
    response = client.get(f'/expenses/{event.pk}/')
    assert response.status_code == 200
    assert marker.encode() not in response.content
    assert b'&lt;script&gt;qa_probe_17()&lt;/script&gt;' in response.content


def test_debt_payment_and_reversal_consistent(user):
    debt = target(user, 'debt', 'rolling', 'debt', '500000')
    fund(user, '500000')
    exp = record_expense(user, 'debt', '75000', 'debt_repayment')
    correction(user, exp, quantity='50000')
    from targets.services import latest_cycle, state
    current = state(latest_cycle(debt))
    assert current.paid == 5_000_000 and current.balance == 5_000_000
    assert dashboard.dashboard_context(profile(user))['dashboard']['debt'] == 'NGN 450,000.00'
    assert reports.analytics_context(profile(user))['analytics']['repaid'] == 'NGN 50,000.00'
