import re
import pytest
from django.contrib.auth import get_user_model
from django.core import mail
from django.core.exceptions import ValidationError
from django.urls import reverse
from django.test import Client
from finance.models import FinancialProfile, Category, RuleSet, RuleShare, RedirectRule, FinancialEvent, AuditEvent
from accounts.forms import SetupForm
from accounts.services import complete_setup
from accounts.models import AuthThrottle

pytestmark=pytest.mark.django_db
PASSWORD='A-test-password!4182'

def registration(email='alpha@example.com'):
    return dict(full_name='Alpha Test',email=email,password1=PASSWORD,password2=PASSWORD)

def setup_data(**changes):
    return dict(base_currency='NGN',timezone='Africa/Lagos',living='25',crypto='30',debt='20',savings='10',rent='10',lifestyle='3',giving='2',priority1='savings',priority2='crypto',priority3='living',redirect_unused='on') | changes

@pytest.fixture(autouse=True)
def config(settings):
    settings.NOOT_ALLOW_REGISTRATION=True
    settings.SECURE_SSL_REDIRECT=False
    settings.EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend'
    settings.NOOT_PUBLIC_ORIGIN=''

@pytest.fixture
def account(client):
    assert client.post(reverse('register'),registration()).url==reverse('setup')
    return get_user_model().objects.get(email='alpha@example.com')

@pytest.mark.parametrize('section',['dashboard','income','expenses','budgets','targets','bills','capital','reports','settings','profile'])
def test_anonymous_cannot_open_workspace(client,section):
    url=reverse('dashboard') if section=='dashboard' else reverse('workspace',args=[section])
    response=client.get(url)
    assert response.status_code==302 and response.url.startswith('/login/')

@pytest.mark.parametrize('layout',['desktop','mobile'])
def test_registration_login_setup_shell(client,layout):
    assert f'data-live-variant="{layout}"'.encode() in client.get(reverse('register'),{'layout':layout}).content
    response=client.post(reverse('register'),registration(' ALPHA@EXAMPLE.COM '))
    assert response.status_code==302 and response.url==reverse('setup')
    user=get_user_model().objects.get(email='alpha@example.com')
    assert user.check_password(PASSWORD) and user.password!=PASSWORD
    assert not FinancialProfile.objects.get(user=user).setup_complete
    assert client.get(reverse('dashboard')).url==reverse('setup')
    response=client.get(reverse('setup'),{'layout':layout})
    assert response.status_code==200 and b'Giving' in response.content and b'Debt Repayment' in response.content
    assert client.post(reverse('setup'),setup_data()).url==reverse('dashboard')
    profile=FinancialProfile.objects.get(user=user)
    assert profile.setup_complete and profile.active_rule_set.state=='active'
    assert Category.objects.for_user(user).count()==8
    assert sum(profile.active_rule_set.shares.values_list('weight_bps',flat=True))==10000
    assert profile.active_rule_set.redirects.count()==9
    assert not FinancialEvent.objects.for_user(user).exists()
    response=client.get(reverse('dashboard'),{'layout':layout})
    assert response.status_code==200 and b'645,000' not in response.content and b'ZKsync' not in response.content
    assert b'No recorded transactions in this month.' in response.content
    assert b'Not calculated' not in response.content
    assert client.get(reverse('logout')).status_code==405
    assert client.post(reverse('logout')).url==reverse('login')
    assert client.get(reverse('dashboard')).status_code==302
    assert client.post(reverse('login'),{'username':'ALPHA@EXAMPLE.COM','password':PASSWORD}).url==reverse('dashboard')

@pytest.mark.parametrize('changes',[{'living':'24'},{'living':'26'},{'living':'25.001'},{'giving':'-2'},{'redirect_unused':''},{'priority2':'savings'},{'timezone':'invalid-zone'}])
def test_setup_rejects_invalid_values_without_writes(client,account,changes):
    response=client.post(reverse('setup'),setup_data(**changes))
    assert response.status_code==200 and b'Please review' in response.content
    assert not RuleSet.objects.for_user(account).exists()
    assert not Category.objects.for_user(account).exists()
    assert not FinancialProfile.objects.get(user=account).setup_complete

def test_setup_without_debt_rent_and_repeat(client,account):
    values=setup_data(debt='0',rent='0',living='55',redirect_unused='')
    assert client.post(reverse('setup'),values).status_code==302
    assert client.post(reverse('setup'),values).status_code==302
    assert RuleSet.objects.for_user(account).count()==1
    assert AuditEvent.objects.for_user(account).filter(action='setup_completed').count()==1

def test_setup_atomic_rollback(account,monkeypatch):
    form=SetupForm(setup_data()); assert form.is_valid(),form.errors
    def fail(*a,**kw): raise ValidationError('forced failure')
    monkeypatch.setattr(AuditEvent,'save',fail)
    with pytest.raises(ValidationError): complete_setup(account,form.cleaned_data)
    assert not RuleSet.objects.for_user(account).exists()
    assert not Category.objects.for_user(account).exists()
    assert not FinancialProfile.objects.get(user=account).setup_complete

def test_invalid_registration_and_duplicate(client,account):
    client.post(reverse('logout'))
    response=client.post(reverse('register'),registration('ALPHA@example.com'))
    assert response.status_code==200 and get_user_model().objects.count()==1
    response=client.post(reverse('register'),registration('beta@example.com')|{'password1':'123','password2':'123'})
    assert response.status_code==200 and get_user_model().objects.count()==1

def test_csrf_required_for_account_writes(client,account):
    strict=Client(enforce_csrf_checks=True); strict.force_login(account)
    assert strict.post(reverse('setup'),setup_data()).status_code==403
    assert strict.post(reverse('logout')).status_code==403
    anonymous=Client(enforce_csrf_checks=True)
    for name in ('login','register','password_reset'):
        assert anonymous.post(reverse(name),registration()).status_code==403

def test_two_account_isolation(client,account):
    client.post(reverse('setup'),setup_data())
    own=FinancialProfile.objects.get(user=account)
    other=get_user_model().objects.create_user('beta@example.com',PASSWORD,first_name='Beta Private')
    other_form=SetupForm(setup_data(base_currency='USD',living='55',debt='0',rent='0',redirect_unused=''))
    assert other_form.is_valid(),other_form.errors
    complete_setup(other,other_form.cleaned_data)
    for path in ('/profile/','/settings/','/budgets/','/'):
        response=client.get(path+'?user_id='+str(other.pk))
        assert response.status_code==200 and b'beta@example.com' not in response.content and b'Beta Private' not in response.content
    assert b'2500 bps' in client.get('/budgets/').content
    client.force_login(other)
    assert b'5500 bps' in client.get('/budgets/').content
    assert b'alpha@example.com' not in client.get('/profile/').content
    assert own.user_id!=other.pk

def test_throttle_invalid_login(client):
    for _ in range(8): assert client.post(reverse('login'),{'username':'unknown@example.com','password':'bad'}).status_code==200
    response=client.post(reverse('login'),{'username':'unknown@example.com','password':'bad'})
    assert response.status_code==429 and int(response['Retry-After'])>0
    assert not AuthThrottle.objects.filter(key__contains='unknown').exists()

def test_password_reset_valid_and_single_use(client,account):
    client.post(reverse('logout'))
    assert client.post(reverse('password_reset'),{'email':'alpha@example.com'}).url==reverse('password_reset_done')
    assert len(mail.outbox)==1
    path=re.search(r'http://testserver(/reset/[^\s]+)',mail.outbox[0].body).group(1)
    confirm=client.get(path)
    assert confirm.status_code==302 and 'set-password' in confirm.url
    page=client.get(confirm.url); assert page.status_code==200 and b'Choose a new password' in page.content
    new='New-strong-test-pass!872'
    response=client.post(confirm.url,{'new_password1':new,'new_password2':new})
    assert response.status_code==302 and response.url==reverse('password_reset_complete')
    account.refresh_from_db(); assert account.check_password(new)
    assert b'invalid or expired' in client.get(path).content
    assert client.post(reverse('password_reset'),{'email':'absent@example.com'}).url==reverse('password_reset_done')
    assert len(mail.outbox)==1

def test_registration_gate(client,settings):
    settings.NOOT_ALLOW_REGISTRATION=False
    assert client.get(reverse('register')).status_code==404
    assert client.post(reverse('register'),registration()).status_code==404

def test_preview_is_separate_and_production_blocked(client,settings):
    settings.DEBUG=True; settings.NOOT_ENABLE_PREVIEW=True
    assert b'Fictional sample data' in client.get('/preview/dashboard/').content
    assert client.get('/').status_code==302
    settings.DEBUG=False
    assert client.get('/preview/dashboard/').status_code==404
