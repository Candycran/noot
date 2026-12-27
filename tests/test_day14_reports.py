import pytest
from finance.models import FinancialEvent,LedgerEntry
from analytics import services as reports
from tests.test_day13_dashboard import make,p,fund,spend,target,DAY,owner

pytestmark=pytest.mark.django_db

@pytest.fixture
def user(owner,monkeypatch):
    monkeypatch.setattr(reports,'local_today',lambda p:DAY)
    return owner

def context(u,a='',b=''):return reports.analytics_context(p(u),a,b)

@pytest.mark.parametrize('layout',['desktop','mobile'])
def test_empty(user,client,layout):
    client.force_login(user);r=client.get('/reports/',{'layout':layout})
    assert r.status_code == 200
    assert b'NGN 0.00' in r.content
    # The prior site-wide empty banner was intentionally removed to avoid a duplicate state.
    # The income-versus-expenses chart must still explain why its visual is empty.
    assert r.content.count(b'No net income or expense activity in this period.') == 1
    assert b'No recorded transactions yet' not in r.content
    assert 'no-store' in r['Cache-Control'] and b'plotly.min.js' in r.content

def test_reports_income_expense(user):
    fund(user);spend(user);ctx=context(user);r=ctx['analytics']
    assert r['income']=='NGN 200,000.00' and r['expenses']=='NGN 30,000.00' and r['cash']=='NGN 170,000.00'
    assert r['sources']['rows'][0]['name']=='Web3 bounty' and r['expense_ratio']=='15.00%'
    assert set(ctx['report_charts'])=={'trend','expenses','allocation'}
    assert sum(x['value'] for x in r['allocation']['rows'])==20_000_000

def test_period_filter(user):
    fund(user);r=context(user,'2026-11-01','2026-11-30')['analytics'];assert r['income']=='NGN 0.00' and r['cash']=='NGN 200,000.00'

def test_capital_not_expense(user):
    fund(user);spend(user,'crypto','10000','capital_deployment');spend(user,'crypto','5000','web3_operating');r=context(user)['analytics']
    assert r['deployed']=='NGN 10,000.00' and r['expenses']=='NGN 5,000.00'

def test_debt(user):
    target(user,'debt','rolling','debt','500000');fund(user,'500000');spend(user,'debt','75000','debt_repayment');r=context(user)['analytics']
    assert r['debt']=='NGN 425,000.00' and r['repaid']=='NGN 75,000.00'

def test_isolation(user,client):
    other=make('other14@example.com');fund(other,'999999');client.force_login(user);r=client.get('/reports/')
    assert r.status_code==200 and b'999,999' not in r.content and context(user)['analytics']['income']=='NGN 0.00'

def test_validation(user,client):
    client.force_login(user);assert client.get('/reports/',{'start':'2026-12-08','end':'2026-12-08'}).status_code==400

def test_read_only(user,client):
    fund(user);rev=p(user).revision;counts=(FinancialEvent.objects.count(),LedgerEntry.objects.count());client.force_login(user)
    assert client.get('/reports/').status_code==200 and p(user).revision==rev and counts==(FinancialEvent.objects.count(),LedgerEntry.objects.count())

def test_reconciliation_failure(user,client):
    e=fund(user);line=e.entries.first();LedgerEntry.objects.filter(pk=line.pk).update(signed_delta_minor=line.signed_delta_minor+1)
    client.force_login(user);r=client.get('/reports/');assert r.status_code==409 and b'Financial report unavailable' in r.content

def test_login_required(client):assert client.get('/reports/').status_code==302

def test_current_rule_comparison(user):
    fund(user);r=context(user)['analytics'];debt=next(x for x in r['comparison'] if 'Debt' in x['name'])
    assert debt['configured']=='20.00%' and debt['actual']=='0.00%'
