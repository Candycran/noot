from datetime import date
from uuid import uuid4
import pytest
from django.contrib.auth import get_user_model
from accounts.forms import SetupForm
from accounts.services import complete_setup
from finance.models import FinancialProfile, Category, FinancialEvent, LedgerEntry, IncomeSource
from income import services as inc, posting
from income.confirmation import preview_income,confirm_income
from expenses import services as exp, forms, views
from targets import services as targets
from dashboard import services as dash
from django.core.exceptions import ValidationError

pytestmark=pytest.mark.django_db
DAY=date(2026,12,7)
def make(email):
    u=get_user_model().objects.create_user(email,'Noot-testing-18!')
    f=SetupForm(dict(base_currency='NGN',timezone='Africa/Lagos',living='25',crypto='30',debt='20',savings='10',rent='10',lifestyle='3',giving='2',priority1='savings',priority2='crypto',priority3='living',redirect_unused='on'))
    assert f.is_valid(),f.errors
    complete_setup(u,f.cleaned_data);return u

def p(u):return FinancialProfile.objects.get(user=u)
def cat(u,code):return Category.objects.for_user(u).get(code=code)
def target(u,code,kind,subtype,amount):return targets.create_target(u,p(u).revision,dict(category=str(cat(u,code).pk),name='Dashboard '+code,kind=kind,subtype=subtype,amount=amount))
def fund(u,amount='200000',description='Dashboard win'):
    d=dict(revision=p(u).revision,local_date=DAY,request_key=uuid4(),source=IncomeSource.objects.for_user(u).get(name='Web3 bounty'),description=description,notes='',currency='NGN',quantity=amount,rate='1')
    _,_,_,_,detail=preview_income(u,d);return confirm_income(u,detail[1])
def spend(u,code='living',amount='30000',classification='living',ack=False):
    d=dict(revision=p(u).revision,local_date=DAY,request_key=uuid4(),category_id=str(cat(u,code).pk),classification=classification,description='Dashboard expense',notes='',payment_method='Bank transfer',currency='NGN',quantity=amount,rate='1')
    _,_,_,token=exp.preview_expense(u,d);return exp.confirm_expense(u,token,ack)
def context(u,month=''):return dash.dashboard_context(p(u),month)['dashboard']
@pytest.fixture
def owner(monkeypatch,settings):
    settings.SECURE_SSL_REDIRECT=False
    for m in (targets,inc,posting,exp,forms,views,dash):monkeypatch.setattr(m,'local_today',lambda p:DAY)
    return make('day13@example.com')

@pytest.mark.parametrize('layout',['desktop','mobile'])
def test_empty(owner,client,layout):
    client.force_login(owner);r=client.get('/',{'layout':layout});assert r.status_code==200
    assert b'NGN 0.00' in r.content and b'No recorded transactions in this month.' in r.content and b'645,000' not in r.content
    assert b'Not calculated' not in r.content and 'no-store' in r['Cache-Control']

def test_actual_income_expense(owner):
    fund(owner);spend(owner);d=context(owner)
    assert d['cash']=='NGN 170,000.00' and d['income']=='NGN 200,000.00' and d['expenses']=='NGN 30,000.00'
    assert sum(r['value'] for r in d['allocation']['rows'])==20_000_000
    assert sum(r['value'] for r in d['expense_breakdown']['rows'])==3_000_000

def test_history(owner):
    fund(owner);d=context(owner,'2026-11');assert d['income']=='NGN 0.00' and d['cash']=='NGN 200,000.00' and not d['recent']

def test_overspend(owner):
    fund(owner);spend(owner,amount='60000',ack=True);d=context(owner)
    assert d['deficit']=='NGN 10,000.00' and d['available']=='NGN 0.00' and d['cash']=='NGN 140,000.00'

def test_deployment(owner):
    fund(owner);spend(owner,'crypto','10000','capital_deployment');spend(owner,'crypto','5000','web3_operating');d=context(owner)
    assert d['expenses']=='NGN 5,000.00' and d['deployed']=='NGN 10,000.00' and d['cash']=='NGN 185,000.00'

def test_debt_and_reserve(owner):
    target(owner,'debt','rolling','debt','500000');fund(owner,'500000');spend(owner,'debt','75000','debt_repayment');d=context(owner)
    assert d['debt']=='NGN 425,000.00' and d['debt_reserve']=='NGN 25,000.00'

def test_rent_and_bills(owner):
    target(owner,'rent','annual','rent','900000');target(owner,'living','monthly','bill','30000');fund(owner);spend(owner,'living','30000','bill_payment');d=context(owner)
    assert d['bills'][0]['payment']=='Paid' and d['rent']=='NGN 20,000.00'

def test_isolation(owner,client):
    other=make('other13@example.com');fund(other,description='PRIVATE_OTHER_USER');client.force_login(owner);r=client.get('/')
    assert r.status_code==200 and b'PRIVATE_OTHER_USER' not in r.content and context(owner)['cash']=='NGN 0.00'

def test_invalid_month(owner,client):
    client.force_login(owner);assert client.get('/',{'month':'2027-01'}).status_code==400;assert client.get('/',{'month':'invalid'}).status_code==400

def test_get_no_financial_writes(owner,client):
    fund(owner);rev=p(owner).revision;counts=(FinancialEvent.objects.count(),LedgerEntry.objects.count());client.force_login(owner)
    assert client.get('/').status_code==200 and p(owner).revision==rev and counts==(FinancialEvent.objects.count(),LedgerEntry.objects.count())

def test_reconciliation_error(owner,client):
    e=fund(owner);line=e.entries.first();LedgerEntry.objects.filter(pk=line.pk).update(signed_delta_minor=line.signed_delta_minor+1)
    client.force_login(owner);r=client.get('/');assert r.status_code==409 and b'Financial summary unavailable' in r.content
