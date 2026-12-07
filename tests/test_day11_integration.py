"""End-to-end posting and rent lifecycle using isolated Django test databases."""
from datetime import date
from html.parser import HTMLParser
from uuid import uuid4
import pytest
from django.core.exceptions import ValidationError
from django.test import Client
from accounts.forms import SetupForm
from accounts.services import complete_setup
from django.contrib.auth import get_user_model
from finance.models import FinancialProfile,Category,IncomeSource,FinancialEvent,LedgerEntry,AllocationTrace
from targets import services as targets
from targets.rent import contributions
from income.confirmation import preview_income, confirm_income
from income import services as income_services, posting
from targets import views as target_views

pytestmark=pytest.mark.django_db

def profile(u): return FinancialProfile.objects.get(user=u)

def make_user(email):
    u=get_user_model().objects.create_user(email,'Noot-testing-18!')
    form=SetupForm(dict(base_currency='NGN',timezone='Africa/Lagos',living='25',crypto='30',debt='20',savings='10',rent='10',lifestyle='3',giving='2',priority1='savings',priority2='crypto',priority3='living',redirect_unused='on'))
    assert form.is_valid(),form.errors
    complete_setup(u,form.cleaned_data)
    return u

@pytest.fixture
def clock(monkeypatch,settings):
    settings.SECURE_SSL_REDIRECT=False
    today=[date(2026,12,6)]
    for m in (targets,income_services,posting,target_views): monkeypatch.setattr(m,'local_today',lambda p:today[0])
    return today

@pytest.fixture
def owner(clock): return make_user('day11@example.com')

def create(u,code='rent',kind='annual',subtype='rent',amount='900000'):
    c=Category.objects.for_user(u).get(code=code)
    return targets.create_target(u,profile(u).revision,dict(category=str(c.pk),name='Test '+code,kind=kind,subtype=subtype,amount=amount))

def data(u,amount='900000',**kw):
    p=profile(u)
    return dict(revision=p.revision,local_date=income_services.local_today(p),request_key=uuid4(),source=IncomeSource.objects.for_user(u).get(name='Web3 bounty'),description='Recorded win',notes='',currency='NGN',quantity=amount,rate='1')|kw

def preview(u,amount='900000'):
    old,p,i,plan,detail=preview_income(u,data(u,amount))
    assert old is None
    return plan,detail[1]

def rent_credit(event,t): return sum(event.entries.filter(category=t.category).values_list('signed_delta_minor',flat=True))

def test_rent_initial_schedule_and_read_only(owner,client):
    t=create(owner); c=targets.latest_cycle(t)
    assert c.rent_months.count()==12 and sum(c.rent_months.values_list('planned_minor',flat=True))==90_000_000
    client.force_login(owner); rev=profile(owner).revision
    r=client.get('/targets/?layout=mobile'); assert r.status_code==200 and b'Annual rent funding schedule' in r.content
    assert profile(owner).revision==rev and not FinancialEvent.objects.for_user(owner).exists()

@pytest.mark.parametrize('amount,carry,next_need',[('900000',1_500_000,6_000_000),('600000',-1_500_000,9_000_000)])
def test_rent_surplus_and_deficit(owner,clock,amount,carry,next_need):
    t=create(owner); c=targets.latest_cycle(t)
    # Default debt overflow should be absorbed by unlimited emergency savings.
    plan,token=preview(owner,amount); e=confirm_income(owner,token)
    assert rent_credit(e,t)==int(amount)*10
    m=c.rent_months.get(month_index=1); assert contributions(m)==int(amount)*10
    clock[0]=date(2027,1,6)
    targets.advance_periods(owner,profile(owner).revision)
    m.refresh_from_db(); n=c.rent_months.get(month_index=2)
    assert m.carry_out_minor==carry and n.carry_in_minor==carry
    assert n.planned_minor-n.carry_in_minor==next_need
    assert targets.advance_periods(owner,profile(owner).revision)==0
    assert FinancialEvent.objects.for_user(owner).count()==1


def test_exact_post_and_retry(owner):
    t=create(owner); plan,token=preview(owner,'10000000'); e=confirm_income(owner,token)
    assert rent_credit(e,t)==90_000_000
    assert sum(e.entries.values_list('signed_delta_minor',flat=True))==e.base_amount_minor
    assert sum(e.allocation_trace.values_list('amount_minor',flat=True))==e.base_amount_minor
    assert confirm_income(owner,token).pk==e.pk and FinancialEvent.objects.for_user(owner).count()==1
    assert all(x.rent_month_id for x in e.entries.filter(category=t.category))
    _,token2=preview(owner,'100000'); e2=confirm_income(owner,token2)
    assert rent_credit(e2,t)==0


def test_tampering_and_cross_account(owner):
    _,token=preview(owner);other=make_user('day11-other@example.com')
    with pytest.raises(ValidationError): confirm_income(other,token)
    with pytest.raises(ValidationError): confirm_income(owner,token+'x')
    assert not FinancialEvent.objects.exists()


def test_stale_target_preview(owner):
    _,token=preview(owner);create(owner)
    with pytest.raises(ValidationError): confirm_income(owner,token)
    assert not FinancialEvent.objects.exists()


def test_automatic_skipped_months(owner,clock):
    t=create(owner); c=targets.latest_cycle(t); clock[0]=date(2027,3,6)
    _,token=preview(owner,'900000')
    assert list(c.rent_months.order_by('month_index').values_list('carry_out_minor',flat=True))[:3]==[-7_500_000,-15_000_000,-22_500_000]
    m=c.rent_months.get(month_index=4);assert m.carry_in_minor==-22_500_000
    e=confirm_income(owner,token);assert e.entries.filter(category=t.category,rent_month=m).exists()


def test_overdue_rent_keeps_eligibility(owner,clock):
    t=create(owner); c=targets.latest_cycle(t); clock[0]=date(2027,12,6)
    _,token=preview(owner,'900000'); c.refresh_from_db()
    assert c.status=='overdue' and c.rent_months.filter(closed_funding_minor__isnull=False).count()==12
    e=confirm_income(owner,token)
    assert e.entries.filter(category=t.category,target_cycle=c,rent_month__isnull=True).exists()
    assert c.rent_months.get(month_index=12).carry_out_minor==-90_000_000
    with pytest.raises(ValidationError): targets.renew_annual(owner,profile(owner).revision,dict(target=str(t.pk),amount='900000'))


class TokenParser(HTMLParser):
    token=None
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='input' and a.get('name')=='confirmation_token': self.token=a.get('value')

@pytest.mark.parametrize('layout',['desktop','mobile'])
def test_http_preview_confirm_receipt(owner,client,layout):
    client.force_login(owner); d=data(owner);d.update(action='preview',source=str(d['source'].pk),local_date=d['local_date'].isoformat(),request_key=str(d['request_key']),revision=str(d['revision']))
    url='/income/?layout='+layout;r=client.post(url,d);assert r.status_code==200
    parser=TokenParser();parser.feed(r.content.decode());assert parser.token
    assert not FinancialEvent.objects.exists()
    r=client.post(url,dict(action='confirm',confirmation_token=parser.token)); assert r.status_code==302
    assert b'Recorded allocation trace' in client.get(r.url).content
    assert client.post(url,dict(action='confirm',confirmation_token=parser.token)).url==r.url
    assert FinancialEvent.objects.for_user(owner).count()==1


def test_confirmation_csrf(owner):
    _,token=preview(owner); c=Client(enforce_csrf_checks=True);c.force_login(owner)
    assert c.post('/income/',dict(action='confirm',confirmation_token=token)).status_code==403
    assert not FinancialEvent.objects.exists()


def test_legacy_schedule_initialized_on_preview(owner,clock):
    t=create(owner); c=targets.latest_cycle(t); c.rent_months.all().delete()
    clock[0]=date(2027,1,6)
    _,token=preview(owner,'900000')
    assert c.rent_months.count()==12
    assert c.rent_months.get(month_index=1).carry_out_minor==-7_500_000
    e=confirm_income(owner,token)
    assert e.entries.filter(category=t.category,rent_month=c.rent_months.get(month_index=2)).exists()


def test_paid_rent_does_not_erase_funding_and_can_renew(owner,clock):
    from budgets.services import checked
    t=create(owner); c=targets.latest_cycle(t)
    _,token=preview(owner,'10000000'); e=confirm_income(owner,token)
    assert rent_credit(e,t)==90_000_000
    m=c.rent_months.get(month_index=1)
    payment=checked(FinancialEvent(user=owner,kind='expense',local_date=clock[0],posting_seq=e.posting_seq+1,
        category=t.category,target_cycle=c,currency='NGN',original_quantity_text='900000',fx_rate_text='1',base_amount_minor=90_000_000,
        description='Synthetic actual rent payment',classification='rent_payment',request_key=uuid4(),request_hash='a'*64))
    checked(LedgerEntry(event=payment,category=t.category,target_cycle=c,rent_month=m,signed_delta_minor=-90_000_000,entry_kind='expense'))
    assert contributions(m)==90_000_000 and targets.state(c).capacity==0
    clock[0]=date(2027,12,6)
    targets.advance_periods(owner,profile(owner).revision)
    c.refresh_from_db();assert c.status=='closed'
    assert c.rent_months.get(month_index=12).carry_out_minor==0
    targets.renew_annual(owner,profile(owner).revision,dict(target=str(t.pk),amount='960000'))
    n=targets.latest_cycle(t);assert n.pk!=c.pk and n.planned_minor==96_000_000 and n.rent_months.count()==12
    assert n.opening_minor==0 and FinancialEvent.objects.for_user(owner).count()==2


def test_expired_confirmation(owner,monkeypatch):
    from income import confirmation
    _,token=preview(owner)
    monkeypatch.setattr(confirmation,'MAX_AGE',-1)
    with pytest.raises(ValidationError): confirm_income(owner,token)
    assert not FinancialEvent.objects.exists()


def test_http_confirmation_failure_rolls_back(owner,monkeypatch):
    _,token=preview(owner)
    original=posting._checked
    def fail(obj):
        if isinstance(obj,AllocationTrace): raise ValidationError('Synthetic trace write failure')
        return original(obj)
    monkeypatch.setattr(posting,'_checked',fail)
    rev=profile(owner).revision
    with pytest.raises(ValidationError): confirm_income(owner,token)
    assert not FinancialEvent.objects.exists() and not LedgerEntry.objects.exists()
    assert profile(owner).revision==rev
