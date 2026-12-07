from datetime import date
from uuid import uuid4
import pytest
from django.core.exceptions import ValidationError
from django.test import Client
from django.contrib.auth import get_user_model
from accounts.forms import SetupForm
from accounts.services import complete_setup
from finance.models import FinancialProfile,Category,FinancialEvent,LedgerEntry,IncomeSource
from targets import services as targets
from income import services as inc,posting
from income.confirmation import preview_income,confirm_income
from expenses import services as exp,forms,views
from html.parser import HTMLParser

pytestmark=pytest.mark.django_db

def profile(u):return FinancialProfile.objects.get(user=u)
def make(email):
    u=get_user_model().objects.create_user(email,'Noot-testing-18!')
    f=SetupForm(dict(base_currency='NGN',timezone='Africa/Lagos',living='25',crypto='30',debt='20',savings='10',rent='10',lifestyle='3',giving='2',priority1='savings',priority2='crypto',priority3='living',redirect_unused='on'))
    assert f.is_valid(),f.errors
    complete_setup(u,f.cleaned_data);return u
@pytest.fixture
def owner(monkeypatch,settings):
    settings.SECURE_SSL_REDIRECT=False
    for m in (targets,inc,posting,exp,forms,views):monkeypatch.setattr(m,'local_today',lambda p:date(2026,12,7))
    return make('day12@example.com')
def cat(u,code):return Category.objects.for_user(u).get(code=code)
def target(u,code,kind,subtype,amount):return targets.create_target(u,profile(u).revision,dict(category=str(cat(u,code).pk),name='Test '+code,kind=kind,subtype=subtype,amount=amount))
def fund(u,amount='200000'):
    d=dict(revision=profile(u).revision,local_date=date(2026,12,7),request_key=uuid4(),source=IncomeSource.objects.for_user(u).get(name='Web3 bounty'),description='Test win',notes='',currency='NGN',quantity=amount,rate='1')
    _,_,_,_,detail=preview_income(u,d);return confirm_income(u,detail[1])
def data(u,code='living',amount='30000',classification='living',**kw):return dict(revision=profile(u).revision,local_date=date(2026,12,7),request_key=uuid4(),category_id=str(cat(u,code).pk),classification=classification,description='Test expense',notes='',payment_method='Bank transfer',currency='NGN',quantity=amount,rate='1')|kw
def preview(u,*args,**kw):
    old,i,p,t=exp.preview_expense(u,data(u,*args,**kw));assert old is None;return i,p,t
def balance(u,code):return sum(LedgerEntry.objects.filter(event__user=u,category=cat(u,code)).values_list('signed_delta_minor',flat=True))

def test_funded_expense_and_retry(owner):
    fund(owner);i,p,t=preview(owner);assert p.spending.before==5_000_000 and p.spending.after==2_000_000
    assert FinancialEvent.objects.for_user(owner).count()==1
    e=exp.confirm_expense(owner,t);assert e.kind=='expense' and balance(owner,'living')==2_000_000
    assert list(e.entries.values_list('signed_delta_minor',flat=True))==[-3_000_000]
    assert exp.confirm_expense(owner,t).pk==e.pk and FinancialEvent.objects.for_user(owner).count()==2

def test_overspend_ack_no_other_bucket_debit(owner):
    fund(owner);before=balance(owner,'crypto');_,p,t=preview(owner,amount='60000');assert p.spending.category_shortfall==1_000_000
    with pytest.raises(ValidationError):exp.confirm_expense(owner,t)
    exp.confirm_expense(owner,t,True);assert balance(owner,'living')==-1_000_000 and balance(owner,'crypto')==before

def test_global_shortfall(owner):
    fund(owner);_,_,t=preview(owner,'giving','210000','giving');exp.confirm_expense(owner,t,True)
    _,p,t=preview(owner,amount='100');assert p.spending.category_shortfall==0 and p.spending.cash_shortfall>0
    with pytest.raises(ValidationError):exp.confirm_expense(owner,t)
    exp.confirm_expense(owner,t,True)

def test_debt_payment_and_cap(owner):
    t=target(owner,'debt','rolling','debt','500000');fund(owner);c=targets.latest_cycle(t)
    assert targets.state(c).paid==0 and targets.state(c).balance==4_000_000
    _,_,token=preview(owner,'debt','30000','debt_repayment');exp.confirm_expense(owner,token)
    s=targets.state(c);assert s.paid==3_000_000 and s.balance==1_000_000
    with pytest.raises(ValidationError):preview(owner,'debt','470001','debt_repayment')

def test_rent_payment_preserves_funding_history(owner):
    from targets.rent import contributions
    t=target(owner,'rent','annual','rent','900000');fund(owner);c=targets.latest_cycle(t);m=c.rent_months.get(month_index=1)
    before=contributions(m);_,_,token=preview(owner,'rent','10000','rent_payment');e=exp.confirm_expense(owner,token)
    assert e.entries.get().rent_month_id==m.pk and contributions(m)==before and targets.state(c).paid==1_000_000

def test_bill_paid_no_refunding(owner):
    t=target(owner,'living','monthly','bill','30000');fund(owner);c=targets.latest_cycle(t)
    _,_,token=preview(owner,'living','30000','bill_payment');exp.confirm_expense(owner,token)
    assert targets.state(c).paid==3_000_000 and targets.state(c).capacity==0

def test_savings_withdrawal_reopens(owner):
    t=target(owner,'savings','rolling','savings','20000');fund(owner);c=targets.latest_cycle(t)
    assert targets.state(c).capacity==0
    _,_,token=preview(owner,'savings','10000','savings_withdrawal');exp.confirm_expense(owner,token)
    assert targets.state(c).capacity==1_000_000 and targets.state(c).paid==0

def test_capital_classification(owner):
    fund(owner);_,_,token=preview(owner,'crypto','10000','capital_deployment');e=exp.confirm_expense(owner,token)
    assert e.kind=='capital_deployment' and e.entries.get().signed_delta_minor==-1_000_000
    _,_,token=preview(owner,'crypto','5000','web3_operating');assert exp.confirm_expense(owner,token).kind=='expense'

def test_cross_owner_tamper_and_stale(owner):
    other=make('day12other@example.com');_,_,t=preview(owner)
    with pytest.raises(ValidationError):exp.confirm_expense(other,t,True)
    with pytest.raises(ValidationError):exp.confirm_expense(owner,t+'x',True)
    with pytest.raises(ValidationError):exp.preview_expense(owner,data(owner,category_id=str(cat(other,'living').pk)))
    fund(owner)
    with pytest.raises(ValidationError):exp.confirm_expense(owner,t,True)

def test_wrong_class_and_foreign_date(owner):
    with pytest.raises(ValidationError):preview(owner,'living','100','debt_repayment')
    with pytest.raises(ValidationError):preview(owner,'living','100','bill_payment')
    with pytest.raises(ValidationError):preview(owner,local_date=date(2026,11,30))

def test_rollback(owner,monkeypatch):
    _,_,token=preview(owner);original=exp._checked;rev=profile(owner).revision
    def fail(obj):
        if isinstance(obj,LedgerEntry):raise ValidationError('Synthetic failure')
        return original(obj)
    monkeypatch.setattr(exp,'_checked',fail)
    with pytest.raises(ValidationError):exp.confirm_expense(owner,token,True)
    assert not FinancialEvent.objects.for_user(owner).exists() and profile(owner).revision==rev

class Parser(HTMLParser):
    token=None
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='input' and a.get('name')=='confirmation_token':self.token=a.get('value')

@pytest.mark.parametrize('layout',['desktop','mobile'])
def test_http(owner,client,layout):
    fund(owner);client.force_login(owner);d=data(owner);d.update(action='preview',parent=d.pop('category_id'),child='',local_date=d['local_date'].isoformat(),request_key=str(d['request_key']))
    url='/expenses/?layout='+layout;r=client.post(url,d);assert r.status_code==200
    parser=Parser();parser.feed(r.content.decode());assert parser.token
    r=client.post(url,dict(action='confirm',confirmation_token=parser.token));assert r.status_code==302
    assert b'Ledger debit reconciled' in client.get(r.url).content
    other=make('foreign@example.com');client.force_login(other);assert client.get(r.url).status_code==404

def test_csrf(owner):
    _,_,t=preview(owner);client=Client(enforce_csrf_checks=True);client.force_login(owner)
    assert client.post('/expenses/',dict(action='confirm',confirmation_token=t,acknowledge='yes')).status_code==403

def test_expired(owner,monkeypatch):
    _,_,t=preview(owner);monkeypatch.setattr(exp,'MAX_AGE',-1)
    with pytest.raises(ValidationError):exp.confirm_expense(owner,t,True)

def test_foreign_currency(owner):
    fund(owner);_,p,t=preview(owner,amount='10.25',currency='USD',rate='1600')
    e=exp.confirm_expense(owner,t);assert e.base_amount_minor==1_640_000 and e.fx_rate_text=='1600'

def test_goal_purchase(owner):
    t=target(owner,'lifestyle','one_time','purchase','6000');fund(owner);c=targets.latest_cycle(t)
    _,_,token=preview(owner,'lifestyle','6000','target_purchase');exp.confirm_expense(owner,token)
    assert targets.state(c).paid==600_000 and targets.state(c).capacity==0

def test_dependent_category_validation(owner):
    from budgets.services import checked
    parent=cat(owner,'living');other=cat(owner,'lifestyle')
    child=checked(Category(user=owner,parent=parent,code='test-food',name='Food test',role='living'))
    wrong=checked(Category(user=owner,parent=other,code='test-other',name='Other test',role='lifestyle'))
    d=data(owner);d.pop('category_id');d.update(parent=str(parent.pk),child=str(child.pk))
    f=forms.ExpenseForm(profile(owner),d);assert f.is_valid(),f.errors
    assert f.cleaned_data['category_id']==str(child.pk)
    f=forms.ExpenseForm(profile(owner),dict(d,child=str(wrong.pk)));assert not f.is_valid()
    f=forms.ExpenseForm(profile(owner),dict(d,child=''));assert not f.is_valid()
