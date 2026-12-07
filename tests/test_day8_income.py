from datetime import timedelta
from uuid import uuid4
import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import Client
from accounts.forms import SetupForm
from accounts.services import complete_setup
from finance.models import FinancialProfile, FinancialEvent, IncomeSource, LedgerEntry, AllocationTrace, AuditEvent, Category
from income.services import local_today, prepare_income, preliminary_split, existing_income

pytestmark=pytest.mark.django_db

@pytest.fixture(autouse=True)
def local(settings):
    settings.SECURE_SSL_REDIRECT=False


def make_user(email):
    u=get_user_model().objects.create_user(email,'Noot-testing-18!')
    form=SetupForm(dict(base_currency='NGN',timezone='Africa/Lagos',living='25',crypto='30',debt='20',savings='10',rent='10',lifestyle='3',giving='2',priority1='savings',priority2='crypto',priority3='living',redirect_unused='on'))
    assert form.is_valid(),form.errors
    complete_setup(u,form.cleaned_data)
    return u

@pytest.fixture
def owner(): return make_user('day8@example.com')


def data(user):
    p=FinancialProfile.objects.get(user=user)
    return dict(action='preview',local_date=local_today(p).isoformat(),source=str(IncomeSource.objects.for_user(user).get(name='Web3 bounty').pk),description='Example bounty',currency='USDC',quantity='500.00',rate='1600',notes='',request_key=str(uuid4()),revision=str(p.revision))


def intent_for(user, **updates):
    from income.forms import IncomePreviewForm
    p=FinancialProfile.objects.get(user=user)
    f=IncomePreviewForm(p,data(user)|updates)
    assert f.is_valid(),f.errors
    return prepare_income(user,f.cleaned_data)


def test_anonymous_and_incomplete_setup(client):
    assert client.get('/income/').status_code==302
    u=get_user_model().objects.create_user('notsetup@example.com','Noot-testing-18!')
    client.force_login(u)
    assert client.get('/income/').url=='/setup/'


@pytest.mark.parametrize('layout',['desktop','mobile'])
def test_income_get_and_preview(client,owner,layout):
    client.force_login(owner)
    url='/income/?layout='+layout
    r=client.get(url)
    assert r.status_code==200 and b'Preview Win' in r.content and b'No recorded wins found' in r.content
    assert b'810,000' not in r.content and b'ZKsync Bug Bounty Payout' not in r.content
    before=AuditEvent.objects.for_user(owner).count()
    p=FinancialProfile.objects.get(user=owner)
    d=data(owner)
    r=client.post(url,d)
    assert r.status_code==200 and b'800,000.00' in r.content and b'200,000.00' in r.content
    assert b'Final allocation after target checks and redistribution' in r.content
    assert b'confirmation_token' in r.content and d['request_key'].encode() in r.content
    assert client.post(url,d).status_code==200
    assert not FinancialEvent.objects.for_user(owner).exists()
    assert not LedgerEntry.objects.filter(event__user=owner).exists()
    assert not AllocationTrace.objects.filter(event__user=owner).exists()
    assert AuditEvent.objects.for_user(owner).count()==before
    p2=FinancialProfile.objects.get(user=owner)
    assert p2.revision==p.revision and p2.active_rule_set_id==p.active_rule_set_id


@pytest.mark.parametrize('updates',[{'rate':''},{'quantity':'-1'},{'quantity':'0'},{'quantity':'NaN'},{'currency':'DOGE'},{'request_key':'bad'},{'action':'post'},{'revision':'9999'},{'description':''}])
def test_invalid_preview_no_write(client,owner,updates):
    client.force_login(owner)
    r=client.post('/income/',data(owner)|updates)
    assert r.status_code==400 and not FinancialEvent.objects.for_user(owner).exists()


def test_future_and_closed_month(client,owner):
    client.force_login(owner); p=FinancialProfile.objects.get(user=owner); today=local_today(p)
    for date in (today+timedelta(days=1),today.replace(day=1)-timedelta(days=1)):
        assert client.post('/income/',data(owner)|{'local_date':date.isoformat()}).status_code==400


def test_source_isolation_and_archival(client,owner):
    other=make_user('foreign@example.com')
    s=IncomeSource.objects.for_user(other).get(name='Web3 bounty'); s.name='Secret foreign source'; s.save()
    client.force_login(owner)
    assert b'Secret foreign source' not in client.get('/income/').content
    assert client.post('/income/',data(owner)|{'source':str(s.pk)}).status_code==400
    own=IncomeSource.objects.for_user(owner).get(name='Web3 bounty')
    from django.utils import timezone
    own.archived_at=timezone.now(); own.save()
    assert client.post('/income/',data(owner)).status_code==400


def test_intent_identity_and_snapshot(owner):
    p,a=intent_for(owner,quantity='500.00',rate='1600.00')
    _,b=intent_for(owner,quantity='500',rate='1600',request_key=str(a.request_key))
    assert a.request_hash==b.request_hash and a.request_key==b.request_key
    assert a.label_snapshot=={'source_name':'Web3 bounty','base_currency':'NGN','minor_scale':2,'rule_version':1}
    _,c=intent_for(owner,quantity='501',request_key=str(a.request_key))
    assert c.request_hash!=a.request_hash
    assert len(preliminary_split(p,a))==7


def posted_fixture(user, description='Historical example'):
    # Synthetic database fixture only; Day 8 has no posting route.
    p,i=intent_for(user,description=description)
    c=i.conversion
    event=FinancialEvent(user=user,kind='income',local_date=i.local_date,posting_seq=1,source_id=i.source_id,currency=c.currency,original_quantity_text=c.quantity_text,fx_rate_text=c.rate_text,base_amount_minor=c.base_minor,rule_set_id=i.rule_set_id,description=i.description,notes=i.notes,request_key=i.request_key,request_hash=i.request_hash,label_snapshot=i.label_snapshot)
    event.full_clean(); event.save()
    leaf=Category.objects.for_user(user).get(code='living')
    credit=LedgerEntry(event=event,category=leaf,signed_delta_minor=c.base_minor,entry_kind='allocation'); credit.full_clean(); credit.save()
    trace=AllocationTrace(event=event,origin_leaf=leaf,destination_leaf=leaf,amount_minor=c.base_minor,reason='direct',sequence=1,ledger_entry=credit); trace.full_clean(); trace.save()
    return event,i


def test_history_receipt_and_key_collision(client,owner):
    event,intent=posted_fixture(owner)
    assert existing_income(owner,intent).pk==event.pk
    _,changed=intent_for(owner,quantity='501',request_key=str(intent.request_key))
    with pytest.raises(ValidationError): existing_income(owner,changed)
    other=make_user('other-history@example.com'); foreign,_=posted_fixture(other,'Foreign hidden transaction')
    src=event.source; src.name='Renamed current source'; src.save()
    client.force_login(owner)
    r=client.get('/income/?q=Historical')
    assert b'Historical example' in r.content and b'Foreign hidden transaction' not in r.content
    r=client.get(f'/income/{event.pk}/')
    assert r.status_code==200 and b'Web3 bounty' in r.content and b'800,000.00' in r.content
    assert b'complete reconciled allocation trace is not available' not in r.content
    assert client.get(f'/income/{foreign.pk}/').status_code==404
    assert b'Historical example' not in client.get('/income/?q=unmatched').content
    assert b'Historical example' not in client.get('/income/?source_filter='+str(foreign.source_id)).content


def test_csrf(owner):
    c=Client(enforce_csrf_checks=True); c.force_login(owner)
    assert c.post('/income/',data(owner)).status_code==403
