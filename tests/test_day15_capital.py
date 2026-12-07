from datetime import date
from uuid import uuid4
import pytest
from django.core.exceptions import ValidationError
from finance.models import FinancialEvent,FinancialProfile,LedgerEntry,IncomeSource
from capital import services as cap,forms
from income import services as inc,posting
from income.confirmation import preview_income,confirm_income
from dashboard import services as dash
from analytics import services as analytics
from targets import services as targets
from expenses import services as exp
from tests.test_day12_expenses import owner,make,fund,preview,profile,balance,cat,Parser

pytestmark=pytest.mark.django_db
DAY=date(2026,12,7)
@pytest.fixture
def user(owner,monkeypatch):
    for m in (cap,forms,dash,analytics):monkeypatch.setattr(m,'local_today',lambda p:DAY)
    return owner

def deploy(u,amount='10000'):
    fund(u);_,_,token=preview(u,'crypto',amount,'capital_deployment');return exp.confirm_expense(u,token)
def data(u,e,amount='4000',**kw):return dict(revision=profile(u).revision,request_key=uuid4(),deployment=e.pk,local_date=DAY,currency='NGN',quantity=amount,rate='1',description='Returned principal',notes='')|kw
def ret(u,e,amount='4000',**kw):
    _,_,_,token=cap.preview_return(u,data(u,e,amount,**kw));return cap.confirm_return(u,token)

def test_partial_return_and_reports(user):
    e=deploy(user);r=ret(user,e);assert r.kind=='capital_return' and r.entries.get().signed_delta_minor==400000 and not r.allocation_trace.exists()
    assert balance(user,'crypto')==5400000
    assert cap.capital_journal(user)[1]['outstanding']==600000
    d=dash.dashboard_context(profile(user))['dashboard'];assert d['income']=='NGN 200,000.00' and d['expenses']=='NGN 0.00' and d['cash']=='NGN 194,000.00' and d['outstanding_principal']=='NGN 6,000.00'
    a=analytics.analytics_context(profile(user))['analytics'];assert a['income']=='NGN 200,000.00' and a['returned']=='NGN 4,000.00'

def test_full_return_and_cap(user):
    e=deploy(user);ret(user,e,'10000');assert cap.capital_journal(user)[1]['outstanding']==0
    with pytest.raises(ValidationError):ret(user,e,'1')

def test_excess_and_wrong_date(user):
    e=deploy(user)
    with pytest.raises(ValidationError):ret(user,e,'10000.01')
    with pytest.raises(ValidationError):ret(user,e,local_date=date(2026,12,6))

def test_repeat_and_stale(user):
    e=deploy(user);_,_,_,t=cap.preview_return(user,data(user,e));_,_,_,other=cap.preview_return(user,data(user,e))
    r=cap.confirm_return(user,t);assert cap.confirm_return(user,t).pk==r.pk
    with pytest.raises(ValidationError):cap.confirm_return(user,other)
    assert FinancialEvent.objects.for_user(user).filter(kind='capital_return').count()==1

def test_cross_owner_and_tampering(user):
    e=deploy(user);other=make('day15other@example.com');_,_,_,t=cap.preview_return(user,data(user,e))
    with pytest.raises(ValidationError):cap.confirm_return(other,t)
    with pytest.raises(ValidationError):cap.confirm_return(user,t+'x')
    with pytest.raises(ValidationError):cap.preview_return(other,data(other,e))

def test_exact_foreign_conversion(user):
    e=deploy(user);r=ret(user,e,'2.5',currency='USDC',rate='1600');assert r.base_amount_minor==400000

def test_profit_separate(user):
    e=deploy(user);ret(user,e,'10000');d=dict(revision=profile(user).revision,local_date=DAY,request_key=uuid4(),source=IncomeSource.objects.for_user(user).get(name='Trading profit'),description='Actual profit',notes='',currency='NGN',quantity='2000',rate='1')
    _,_,_,_,detail=preview_income(user,d);confirm_income(user,detail[1]);c=cap.capital_context(profile(user),'');assert c['profits']=='NGN 2,000.00' and c['outstanding']=='NGN 0.00' and c['all_returned']=='NGN 10,000.00'

def test_rollback(user,monkeypatch):
    e=deploy(user);_,_,_,t=cap.preview_return(user,data(user,e));rev=profile(user).revision;original=cap._checked
    def fail(obj):
        if isinstance(obj,LedgerEntry):raise ValidationError('Synthetic failure')
        return original(obj)
    monkeypatch.setattr(cap,'_checked',fail)
    with pytest.raises(ValidationError):cap.confirm_return(user,t)
    assert not FinancialEvent.objects.for_user(user).filter(kind='capital_return').exists() and profile(user).revision==rev

def test_corrupt_link(user):
    e=deploy(user);r=ret(user,e);FinancialEvent.objects.filter(pk=r.pk).update(label_snapshot={})
    with pytest.raises(ValidationError):cap.capital_journal(user)

def test_history_read_only(user,client):
    e=deploy(user);ret(user,e);rev=profile(user).revision;client.force_login(user);resp=client.get('/capital/',{'month':'2026-11'});assert resp.status_code==200 and b'No capital movements in this period.' in resp.content;assert profile(user).revision==rev

@pytest.mark.parametrize('layout',['desktop','mobile'])
def test_http(user,client,layout):
    e=deploy(user);client.force_login(user);d=data(user,e);d.update(action='preview',local_date=DAY.isoformat(),deployment=str(e.pk),request_key=str(d['request_key']));url='/capital/?layout='+layout
    resp=client.post(url,d);assert resp.status_code==200;parser=Parser();parser.feed(resp.content.decode());assert parser.token
    resp=client.post(url,dict(action='confirm',confirmation_token=parser.token));assert resp.status_code==302 and b'Ledger credit reconciled' in client.get(resp.url).content
    other=make('day15http'+layout+'@example.com');client.force_login(other);assert client.get(resp.url).status_code==404

def test_csrf(user):
    from django.test import Client
    client=Client(enforce_csrf_checks=True);client.force_login(user);assert client.post('/capital/',{'action':'confirm'}).status_code==403

def test_archive_outstanding(user):
    from budgets.services import category_command
    deploy(user)
    with pytest.raises(ValidationError,match='outstanding deployed principal'):
        category_command(user,profile(user).revision,dict(action='category_archive',code='crypto'))

def test_empty(user,client):
    client.force_login(user);resp=client.get('/capital/')
    assert resp.status_code==200 and b'NGN 0.00' in resp.content and b'No capital movements in this period.' in resp.content
