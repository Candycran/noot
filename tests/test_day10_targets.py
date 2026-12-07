from datetime import date
from uuid import uuid4
from types import SimpleNamespace
import pytest
from django.core.exceptions import ValidationError
from finance.models import Category, FinancialProfile, FinancialEvent, LedgerEntry, Target, TargetCycle
from budgets.services import checked
from targets import services as svc
from django.contrib.auth import get_user_model
from accounts.forms import SetupForm
from accounts.services import complete_setup

def make_user(email):
    user=get_user_model().objects.create_user(email,'Noot-testing-18!')
    form=SetupForm(dict(base_currency='NGN',timezone='Africa/Lagos',living='25',crypto='30',debt='20',savings='10',rent='10',lifestyle='3',giving='2',priority1='savings',priority2='crypto',priority3='living',redirect_unused='on'))
    assert form.is_valid(),form.errors
    complete_setup(user,form.cleaned_data)
    return user

pytestmark=pytest.mark.django_db

@pytest.fixture
def owner(settings,monkeypatch):
    settings.SECURE_SSL_REDIRECT=False
    monkeypatch.setattr(svc,'local_today',lambda p:date(2026,12,6))
    return make_user('day10@example.com')

def profile(u): return FinancialProfile.objects.get(user=u)

def create(u,code='living',kind='monthly',subtype='ordinary',amount='30000',**extra):
    p=profile(u); c=Category.objects.for_user(u).get(code=code)
    return svc.create_target(u,p.revision,dict(category=str(c.pk),name='Test '+code,kind=kind,subtype=subtype,amount=amount,**extra))

def entry(t,amount,kind,classification='',day=date(2026,12,6)):
    c=svc.latest_cycle(t); p=profile(t.user)
    e=checked(FinancialEvent(user=t.user,category=t.category,target_cycle=c,kind=kind,local_date=day,posting_seq=FinancialEvent.objects.for_user(t.user).count()+1,currency=p.base_currency,original_quantity_text=str(abs(amount)),fx_rate_text='1',base_amount_minor=abs(amount),description='Test synthetic entry',classification=classification,request_key=uuid4(),request_hash='a'*64))
    return checked(LedgerEntry(event=e,category=t.category,target_cycle=c,signed_delta_minor=amount,entry_kind='test'))

def test_create_no_cash(owner):
    t=create(owner);c=svc.latest_cycle(t)
    assert c.start_date==date(2026,12,1) and c.end_date_exclusive==date(2027,1,1)
    assert c.planned_minor==3_000_000 and svc.state(c).capacity==3_000_000
    assert not FinancialEvent.objects.for_user(owner).exists()

def test_duplicate_and_stale(owner):
    old=profile(owner).revision;create(owner)
    with pytest.raises(ValidationError): create(owner)
    with pytest.raises(ValidationError): svc.advance_periods(owner,old)
    assert Target.objects.for_user(owner).count()==1

def test_foreign_category(owner):
    other=make_user('day10-other@example.com');c=Category.objects.for_user(other).get(code='living')
    with pytest.raises(ValidationError): svc.create_target(owner,profile(owner).revision,dict(category=str(c.pk),name='Foreign',kind='monthly',subtype='ordinary',amount='10'))

def test_monthly_revision_and_skips(owner,monkeypatch):
    t=create(owner);c=svc.latest_cycle(t); entry(t,100_000,'opening_cash')
    svc.revise_target(owner,profile(owner).revision,dict(target=str(t.pk),amount='40000'))
    c.refresh_from_db(); assert c.planned_minor==3_000_000
    monkeypatch.setattr(svc,'local_today',lambda p:date(2027,2,5))
    assert svc.advance_periods(owner,profile(owner).revision)==2
    new=svc.latest_cycle(t); assert new.planned_minor==4_000_000 and new.carry_in_minor==100_000
    assert t.cycles.count()==3 and svc.state(new).capacity==3_900_000
    assert svc.advance_periods(owner,profile(owner).revision)==0
    assert FinancialEvent.objects.for_user(owner).count()==1

def test_paid_unfunded_bill(owner):
    t=create(owner,subtype='bill'); entry(t,-3_000_000,'expense','bill_payment')
    s=svc.state(svc.latest_cycle(t));assert s.capacity==0 and s.balance==-3_000_000 and s.payment_status=='Paid'

def test_debt_reserve_is_not_payment(owner):
    t=create(owner,'debt','rolling','debt','500000');entry(t,10_000_000,'opening_cash')
    s=svc.state(svc.latest_cycle(t));assert s.paid==0 and s.capacity==40_000_000
    entry(t,-10_000_000,'expense','debt_repayment');s=svc.state(svc.latest_cycle(t))
    assert s.paid==10_000_000 and s.capacity==40_000_000
    with pytest.raises(ValidationError):svc.revise_target(owner,profile(owner).revision,dict(target=str(t.pk),amount='600000'))

def test_savings_reopens(owner):
    t=create(owner,'savings','rolling','savings','1000');entry(t,100_000,'opening_cash');assert svc.state(svc.latest_cycle(t)).capacity==0
    entry(t,-20_000,'expense','ordinary');assert svc.state(svc.latest_cycle(t)).capacity==20_000

def test_annual_overdue(owner,monkeypatch):
    t=create(owner,'living','annual','bill','1000');monkeypatch.setattr(svc,'local_today',lambda p:date(2027,12,6))
    svc.advance_periods(owner,profile(owner).revision);assert svc.latest_cycle(t).status=='overdue' and t.cycles.count()==1

def test_explicit_completion(owner):
    t=create(owner,'crypto','one_time','purchase','1000');entry(t,100_000,'opening_cash')
    svc.complete_goal(owner,profile(owner).revision,dict(target=str(t.pk)))
    assert svc.latest_cycle(t).status=='closed' and svc.balance(t)==100_000
    assert FinancialEvent.objects.for_user(owner).count()==1

def test_adapter(owner):
    t=create(owner);p=profile(owner);leaves=list(Category.objects.for_user(owner).exclude(role='unallocated'))
    caps=svc.capacity_provider(p,SimpleNamespace(local_date=date(2026,12,6)),leaves)
    assert caps[str(t.category_id)].limit==3_000_000
    debt=next(c for c in leaves if c.role=='debt');assert caps[str(debt.pk)].limit==0
    crypto=next(c for c in leaves if c.role=='crypto');assert caps[str(crypto.pk)].limit is None

def test_rent_adapter_requires_funding_month(owner):
    t=create(owner,'rent','annual','rent','900000');p=profile(owner)
    c=svc.latest_cycle(t)
    cap=svc.capacity_provider(p,SimpleNamespace(local_date=date(2026,12,6)),[t.category])[str(t.category_id)]
    assert cap.limit==90_000_000 and cap.rent_month_id==str(c.rent_months.get(month_index=1).pk)
    c.rent_months.all().delete()
    with pytest.raises(ValidationError,match='rent schedule'):svc.capacity_provider(p,SimpleNamespace(local_date=date(2026,12,6)),[t.category])

def test_pages_read_only(owner,client):
    client.force_login(owner);t=create(owner);before=profile(owner).revision
    assert client.get('/targets/?layout=desktop').status_code==200
    assert client.get('/bills/?layout=mobile').status_code==200
    assert profile(owner).revision==before and t.cycles.count()==1

def test_negative_monthly_carry(owner,monkeypatch):
    t=create(owner);entry(t,-100_000,'expense','ordinary')
    monkeypatch.setattr(svc,'local_today',lambda p:date(2027,1,6))
    svc.advance_periods(owner,profile(owner).revision)
    c=svc.latest_cycle(t);assert c.carry_in_minor==-100_000 and svc.state(c).capacity==3_100_000
    assert FinancialEvent.objects.for_user(owner).count()==1


def test_priority_and_rolling_revision(owner):
    t=create(owner,'savings','rolling','savings','1000',priority='3')
    c=svc.latest_cycle(t);old=c.revision
    svc.revise_target(owner,profile(owner).revision,dict(target=str(t.pk),amount='2000',priority='2'))
    c.refresh_from_db();assert c.planned_minor==200_000 and c.revision.priority==2
    old.refresh_from_db();assert old.amount_minor==100_000 and old.priority==3


def test_plan_with_real_capacity(owner,monkeypatch):
    from income import services as inc, posting
    from finance.models import IncomeSource
    monkeypatch.setattr(inc,'local_today',lambda p:date(2026,12,6))
    monkeypatch.setattr(posting,'local_today',lambda p:date(2026,12,6))
    t=create(owner,amount='30000');p=profile(owner)
    p,i=inc.prepare_income(owner,dict(revision=p.revision,local_date=date(2026,12,6),request_key=uuid4(),source=IncomeSource.objects.for_user(owner).get(name='Web3 bounty'),description='Test real capacity',notes='',currency='NGN',quantity='800000',rate='1'))
    plan,_=posting.build_plan(p,i,svc.capacity_provider)
    assert sum(x.amount for x in plan.lines)==80_000_000
    assert sum(x.amount for x in plan.lines if x.destination==str(t.category_id))==3_000_000
    assert not FinancialEvent.objects.for_user(owner).exists()
