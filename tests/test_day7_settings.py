import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import Client
from accounts.forms import SetupForm
from accounts.services import complete_setup
from budgets.services import save_rules, category_command, source_command, save_preferences, parse_bps
from finance.models import FinancialProfile, Category, IncomeSource, RuleSet, RuleShare, RedirectRule, AuditEvent, FinancialEvent, Target

pytestmark=pytest.mark.django_db

@pytest.fixture(autouse=True)
def local(settings):
    settings.SECURE_SSL_REDIRECT=False


def make_user(email):
    user=get_user_model().objects.create_user(email,'Noot-testing-18!')
    form=SetupForm(dict(base_currency='NGN',timezone='Africa/Lagos',living='25',crypto='30',debt='20',savings='10',rent='10',lifestyle='3',giving='2',priority1='savings',priority2='crypto',priority3='living',redirect_unused='on'))
    assert form.is_valid(),form.errors
    complete_setup(user,form.cleaned_data)
    return user

@pytest.fixture
def owner(): return make_user('day7@example.com')


def profile(u): return FinancialProfile.objects.get(user=u)


def form_data(u):
    p=profile(u); rule=p.active_rule_set
    data={'action':'save_rules','revision':str(p.revision),'global_route':''}
    for share in rule.shares.select_related('category'):
        c=share.category; data['share_'+c.code]=f'{share.weight_bps//100}.{share.weight_bps%100:02d}'
        if not c.children.exists(): data['route_'+c.code]=''
    for r in rule.redirects.select_related('origin_category','destination_leaf').order_by('rank'):
        key='route_'+r.origin_category.code if r.origin_category_id else 'global_route'
        data[key]=','.join(x for x in (data.get(key,''),r.destination_leaf.code) if x)
    return data

@pytest.mark.parametrize('raw,expected',[('0',0),('100',10000),('25.01',2501),('0.01',1)])
def test_exact_percent(raw,expected): assert parse_bps(raw)==expected

@pytest.mark.parametrize('raw',['-1','100.01','0.001','NaN','1e1','',None])
def test_bad_percent(raw):
    with pytest.raises(ValidationError): parse_bps(raw)


def test_versioning_and_noop(owner):
    p=profile(owner); old=p.active_rule_set; data=form_data(owner)
    assert save_rules(owner,p.revision,data).pk==old.pk
    data.update(share_living='30',share_crypto='25')
    new=save_rules(owner,p.revision,data); old.refresh_from_db(); p.refresh_from_db()
    assert new.version==2 and p.active_rule_set_id==new.pk and old.state=='retired'
    assert old.shares.get(category__code='living').weight_bps==2500
    assert new.shares.get(category__code='living').weight_bps==3000
    assert not FinancialEvent.objects.for_user(owner).exists()
    assert AuditEvent.objects.for_user(owner).filter(action='rules_activated').count()==1

@pytest.mark.parametrize('updates',[{'share_living':'24'},{'share_living':'26'},{'share_giving':'-1'},{'route_debt':'debt'},{'global_route':'savings,savings'},{'route_debt':'unknown'},{'route_savings':'debt','route_debt':'savings'}])
def test_invalid_rules_are_atomic(owner,updates):
    p=profile(owner); data=form_data(owner)|updates
    with pytest.raises(ValidationError): save_rules(owner,p.revision,data)
    p.refresh_from_db(); assert p.active_rule_set.version==1 and RuleSet.objects.for_user(owner).count()==1


def test_stale_form(owner):
    p=profile(owner); data=form_data(owner)
    save_rules(owner,p.revision,data|{'share_living':'30','share_crypto':'25'})
    with pytest.raises(ValidationError): save_rules(owner,p.revision,data)


def create_category(owner,name,parent='',role='other'):
    category_command(owner,profile(owner).revision,dict(action='category_create',name=name,parent=parent,role=role))
    return Category.objects.for_user(owner).get(name=name)


def test_new_root_and_archive(owner):
    c=create_category(owner,'Internet'); p=profile(owner)
    assert p.active_rule_set.shares.get(category=c).weight_bps==0
    category_command(owner,p.revision,dict(action='category_rename',code=c.code,name='Connectivity'))
    c.refresh_from_db(); assert c.name=='Connectivity'
    category_command(owner,profile(owner).revision,dict(action='category_archive',code=c.code))
    c.refresh_from_db(); assert c.archived_at and not profile(owner).active_rule_set.shares.filter(category=c).exists()
    assert RuleShare.objects.filter(category=c).exists()


def test_child_weights_and_route_remap(owner):
    old=profile(owner).active_rule_set
    a=create_category(owner,'Food','living'); b=create_category(owner,'Transport','living')
    p=profile(owner); assert p.active_rule_set.shares.get(category=a).weight_bps==10000
    assert p.active_rule_set.shares.get(category=b).weight_bps==0
    assert p.active_rule_set.redirects.filter(destination_leaf=a).exists()
    assert old.redirects.filter(destination_leaf__code='living').exists()
    data=form_data(owner); data['share_'+a.code]='70'; data['share_'+b.code]='30'
    new=save_rules(owner,p.revision,data); assert new.shares.get(category=b).weight_bps==3000
    with pytest.raises(ValidationError): save_rules(owner,profile(owner).revision,form_data(owner)|{'share_'+b.code:'31'})
    with pytest.raises(ValidationError): create_category(owner,'Third level',a.code)


def test_archive_guards(owner):
    with pytest.raises(ValidationError): category_command(owner,profile(owner).revision,dict(action='category_archive',code='living'))
    with pytest.raises(ValidationError): category_command(owner,profile(owner).revision,dict(action='category_archive',code='unallocated'))
    c=create_category(owner,'Future Goal')
    Target.objects.create(user=owner,category=c,kind='one_time',subtype='purchase',name='Laptop')
    with pytest.raises(ValidationError): category_command(owner,profile(owner).revision,dict(action='category_archive',code=c.code))
    with pytest.raises(ValidationError): create_category(owner,'Cannot split target',c.code)


def test_sources_and_cross_owner(owner):
    other=make_user('other-day7@example.com'); source=IncomeSource.objects.for_user(other).first()
    with pytest.raises(ValidationError): source_command(owner,profile(owner).revision,dict(action='source_rename',source=str(source.pk),name='Foreign'))
    source_command(owner,profile(owner).revision,dict(action='source_create',name='Consulting'))
    own=IncomeSource.objects.for_user(owner).get(name='Consulting')
    source_command(owner,profile(owner).revision,dict(action='source_rename',source=str(own.pk),name='Consultancy'))
    source_command(owner,profile(owner).revision,dict(action='source_archive',source=str(own.pk)))
    own.refresh_from_db(); assert own.name=='Consultancy' and own.archived_at
    with pytest.raises(ValidationError): source_command(owner,profile(owner).revision,dict(action='source_create',name='SALARY'))


def test_preferences(owner):
    save_preferences(owner,profile(owner).revision,dict(base_currency='USD',timezone='UTC'))
    assert profile(owner).base_currency=='USD'
    with pytest.raises(ValidationError): save_preferences(owner,profile(owner).revision,dict(base_currency='EUR',timezone='not-a-zone'))
    assert profile(owner).base_currency=='USD'


def test_transaction_rollback(owner,monkeypatch):
    p=profile(owner)
    def fail(*a,**kw): raise ValidationError('simulated failure')
    monkeypatch.setattr(AuditEvent,'save',fail)
    with pytest.raises(ValidationError): save_rules(owner,p.revision,form_data(owner)|{'share_living':'30','share_crypto':'25'})
    assert profile(owner).active_rule_set_id==p.active_rule_set_id and RuleSet.objects.for_user(owner).count()==1

@pytest.mark.parametrize('path',['/settings/','/budgets/'])
@pytest.mark.parametrize('layout',['desktop','mobile'])
def test_views_and_csrf(owner,client,path,layout):
    assert client.get(path).status_code==302
    client.force_login(owner); response=client.get(path,{'layout':layout})
    assert response.status_code==200 and f'data-live-variant="{layout}"'.encode() in response.content
    assert b'Save Rules' in response.content and b'Living Expenses' in response.content
    strict=Client(enforce_csrf_checks=True); strict.force_login(owner)
    assert strict.post(path,form_data(owner)).status_code==403


def test_post_errors_and_isolation(owner,client):
    other=make_user('another@example.com'); c=create_category(other,'Foreign private category')
    client.force_login(owner)
    assert b'Foreign private category' not in client.get('/budgets/').content
    assert client.post('/budgets/',form_data(owner)|{'share_living':'24'}).status_code==400
    assert client.post('/settings/',dict(action='category_rename',revision=profile(owner).revision,code=c.code,name='wrong')).status_code==400
    assert client.post('/budgets/',form_data(owner)|{'share_living':'30','share_crypto':'25'}).status_code==302
    assert profile(owner).active_rule_set.version==2
    assert profile(other).active_rule_set.version==2 # only its own category creation changed it
    assert profile(other).active_rule_set.shares.get(category__code='living').weight_bps==2500


def test_posted_history_and_currency_lock(owner):
    from datetime import date
    from uuid import uuid4
    p=profile(owner); old=p.active_rule_set
    event=FinancialEvent(user=owner,kind='income',local_date=date(2026,12,5),posting_seq=1,
        source=IncomeSource.objects.for_user(owner).first(),currency='NGN',original_quantity_text='100',fx_rate_text='1',base_amount_minor=10000,
        rule_set=old,description='Historical fixture',request_key=uuid4(),request_hash='a'*64)
    event.full_clean(); event.save()
    save_rules(owner,p.revision,form_data(owner)|{'share_living':'30','share_crypto':'25'})
    event.refresh_from_db(); assert event.rule_set_id==old.pk and event.base_amount_minor==10000
    with pytest.raises(ValidationError): save_preferences(owner,profile(owner).revision,dict(base_currency='USD',timezone='Africa/Lagos'))
    assert profile(owner).base_currency=='NGN'
