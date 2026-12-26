from datetime import date
from uuid import uuid4
import pytest
from django.core.exceptions import ValidationError
from finance.models import FinancialEvent, LedgerEntry, FinancialProfile, AuditEvent
from journal import services as svc
from expenses import services as exp
from targets import services as targets
from capital import services as cap
from tests.test_day12_expenses import owner, make, profile, cat, target, fund, preview, balance, Parser
from tests.test_day15_capital import data as return_data

pytestmark=pytest.mark.django_db
DAY=date(2026,12,7)
@pytest.fixture
def user(owner,monkeypatch):
    monkeypatch.setattr(svc,'local_today',lambda p:DAY)
    monkeypatch.setattr(cap,'local_today',lambda p:DAY)
    return owner

def data(u,e=None,**kwargs):
    return dict(owner=str(u.pk),action='reverse' if e else 'opening',revision=profile(u).revision,key=str(uuid4()),event=str(e.pk) if e else '',category='' if e else str(cat(u,'living').pk),day='' if e else DAY.isoformat(),quantity='' if e else '100000',rate='',reason='Test correction')|kwargs

def record(u,e=None,**kw):
    _,token=svc.preview(u,data(u,e,**kw));return svc.confirm(u,token,True)

def expense(u,code='living',amount='30000',classification='living'):
    _,_,t=preview(u,code,amount,classification);return exp.confirm_expense(u,t,True)

def test_opening_and_retry(user):
    d=data(user);before=profile(user).revision;plan,t=svc.preview(user,d)
    assert plan['cash']==10000000 and not FinancialEvent.objects.for_user(user).exists() and profile(user).revision==before
    e=svc.confirm(user,t,True);assert e.kind=='opening_cash' and balance(user,'living')==10000000 and svc.confirm(user,t,True).pk==e.pk
    assert not e.allocation_trace.exists() and not FinancialEvent.objects.for_user(user).filter(kind='income').exists()

def test_opening_restricted(user):
    record(user);fund(user)
    with pytest.raises(ValidationError):record(user,category=str(cat(user,'crypto').pk))

def test_duplicate_opening(user):
    record(user)
    with pytest.raises(ValidationError):record(user)

def test_rent_opening_before_target(user):
    record(user,category=str(cat(user,'rent').pk),quantity='75000');t=target(user,'rent','annual','rent','900000');c=targets.latest_cycle(t)
    assert c.opening_minor==7500000 and targets.state(c).balance==7500000
    assert c.rent_months.get(month_index=1).carry_in_minor==7500000

def test_expense_reversal(user):
    fund(user);e=expense(user);r=record(user,e)
    assert r.reverses_id==e.pk and r.entries.get().reverses_entry_id==e.entries.get().pk and balance(user,'living')==5000000
    assert FinancialEvent.objects.for_user(user).count()==3

def test_expense_atomic_replacement(user):
    fund(user);e=expense(user,amount='50000');r=record(user,e,quantity='35000')
    replacement=FinancialEvent.objects.for_user(user).get(request_key=r.label_snapshot['replacement_key'])
    assert replacement.base_amount_minor==3500000 and balance(user,'living')==1500000
    assert FinancialEvent.objects.for_user(user).count()==4

def test_income_replacement(user):
    e=fund(user);r=record(user,e,quantity='100000');assert r.entries.count()==e.entries.count()
    assert sum(LedgerEntry.objects.filter(event__user=user).values_list('signed_delta_minor',flat=True))==10000000

def test_invalid_replacement_rolls_back(user):
    e=fund(user);before=profile(user).revision;n=AuditEvent.objects.for_user(user).count()
    with pytest.raises(ValidationError):record(user,e,quantity='0')
    assert FinancialEvent.objects.for_user(user).count()==1 and profile(user).revision==before and AuditEvent.objects.for_user(user).count()==n

def test_debt_reversal(user):
    t=target(user,'debt','rolling','debt','500000');fund(user);e=expense(user,'debt','30000','debt_repayment');record(user,e)
    assert targets.state(targets.latest_cycle(t)).paid==0 and balance(user,'debt')==4000000

def test_closed_period_rejected(user,monkeypatch):
    e=fund(user);monkeypatch.setattr(svc,'local_today',lambda p:date(2027,1,1))
    with pytest.raises(ValidationError):record(user,e)

def test_dependent_principal(user):
    fund(user);e=expense(user,'crypto','10000','capital_deployment');_,_,_,token=cap.preview_return(user,return_data(user,e));r=cap.confirm_return(user,token)
    with pytest.raises(ValidationError):record(user,e)
    record(user,r);record(user,e);assert cap.capital_journal(user)[1]['outstanding']==0

def test_cross_owner_stale_and_tamper(user):
    other=make('day16other@example.com');e=fund(user);_,token=svc.preview(user,data(user,e))
    with pytest.raises(ValidationError):svc.confirm(other,token,True)
    with pytest.raises(ValidationError):svc.confirm(user,token+'x',True)
    expense(user)
    with pytest.raises(ValidationError):svc.confirm(user,token,True)

def test_ack_and_double_reversal(user):
    e=fund(user);_,token=svc.preview(user,data(user,e))
    with pytest.raises(ValidationError):svc.confirm(user,token,False)
    r=svc.confirm(user,token,True);assert svc.confirm(user,token,True).pk==r.pk
    with pytest.raises(ValidationError):record(user,e)

def test_http_history_owner(user,client):
    e=fund(user);client.force_login(user);assert client.get('/history/').status_code==200
    assert client.get(f'/history/{e.pk}/').status_code==200
    other=make('day16http@example.com');client.force_login(other);assert client.get(f'/history/{e.pk}/').status_code==404

def test_preview_post_http(user,client):
    client.force_login(user);d=data(user);payload=dict(action='opening',revision=d['revision'],request_key=d['key'],category=d['category'],day=d['day'],quantity=d['quantity'],reason=d['reason'])
    response=client.post('/history/?layout=mobile',payload);assert response.status_code==200
    parser=Parser();parser.feed(response.content.decode());assert parser.token
    response=client.post('/history/',dict(action='confirm',confirmation_token=parser.token,acknowledged='on'));assert response.status_code==302
    assert b'Opening cash' in client.get(response.url).content

def test_rent_opening_after_target_and_reversal(user):
    from targets.rent import contributions
    t=target(user,'rent','annual','rent','900000');c=targets.latest_cycle(t)
    e=record(user,category=str(cat(user,'rent').pk),quantity='75000');c.refresh_from_db();m=c.rent_months.get(month_index=1)
    assert c.opening_minor==7500000 and m.carry_in_minor==7500000 and contributions(m)==0
    record(user,e);c.refresh_from_db();m.refresh_from_db();assert c.opening_minor==0 and m.carry_in_minor==0 and contributions(m)==0

def test_replacement_confirm_rollback(user,monkeypatch):
    e=fund(user);_,token=svc.preview(user,data(user,e,quantity='100000'));before=profile(user).revision
    def fail(*args,**kwargs):raise ValidationError('Synthetic replacement failure')
    monkeypatch.setattr(svc,'post_income',fail)
    with pytest.raises(ValidationError):svc.confirm(user,token,True)
    assert FinancialEvent.objects.for_user(user).count()==1 and profile(user).revision==before
