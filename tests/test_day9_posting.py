"""Database integration contract. All posting here uses synthetic test state.
There is deliberately no production capacity provider or posting URL in Day 9.
"""
from dataclasses import replace
from uuid import uuid4
import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.utils import timezone
from accounts.forms import SetupForm
from accounts.services import complete_setup
from engine.allocation import Capacity, Plan
from finance.models import (AllocationTrace, AuditEvent, Category, FinancialEvent,
                            FinancialProfile, IncomeSource, LedgerEntry, Target, TargetRevision, TargetCycle)
from income.services import prepare_income, local_today
from income.posting import build_plan, post_income

pytestmark = pytest.mark.django_db


def make_user(email):
    user=get_user_model().objects.create_user(email,'Noot-testing-18!')
    form=SetupForm(dict(base_currency='NGN',timezone='Africa/Lagos',living='25',crypto='30',debt='20',savings='10',rent='10',lifestyle='3',giving='2',priority1='savings',priority2='crypto',priority3='living',redirect_unused='on'))
    assert form.is_valid(),form.errors
    complete_setup(user,form.cleaned_data)
    return user


@pytest.fixture
def owner(settings):
    settings.SECURE_SSL_REDIRECT=False
    return make_user('day9@example.com')


def intent_for(user, **updates):
    profile=FinancialProfile.objects.get(user=user)
    data=dict(revision=profile.revision, local_date=local_today(profile),request_key=uuid4(),
              source=IncomeSource.objects.for_user(user).get(name='Web3 bounty'),
              description='Day 9 test win',notes='',currency='USDC',quantity='500',rate='1600')
    return prepare_income(user,data|updates)


def synthetic_capacity(profile,intent,leaves):
    # Simulates an account with no debt/rent target. Not a production adapter.
    return {str(c.pk):Capacity(0 if c.role in ('debt','rent') else None) for c in leaves}


def plan_for(profile,intent,provider=synthetic_capacity):
    return build_plan(profile,intent,provider)[0]


def counts(user):
    return (FinancialEvent.objects.for_user(user).count(),LedgerEntry.objects.filter(event__user=user).count(),
            AllocationTrace.objects.filter(event__user=user).count(),AuditEvent.objects.for_user(user).count(),
            FinancialProfile.objects.get(user=user).revision)


def test_post_exact_ledger_trace_and_snapshot(owner,client):
    p,i=intent_for(owner); plan=plan_for(p,i)
    before=counts(owner)
    assert before==counts(owner)
    e=post_income(owner,i,plan,capacity_provider=synthetic_capacity)
    assert e.base_amount_minor==80_000_000 and e.posting_seq==1
    assert e.request_hash==i.request_hash and e.rule_set_id==p.active_rule_set_id
    assert e.original_quantity_text=='500' and e.fx_rate_text=='1600'
    assert sum(x.signed_delta_minor for x in e.entries.all())==80_000_000
    assert sum(x.amount_minor for x in e.allocation_trace.all())==80_000_000
    assert e.entries.count()==e.allocation_trace.count()==len(plan.lines)
    amounts={}
    for line in e.entries.select_related('category'):
        amounts[line.category.code]=amounts.get(line.category.code,0)+line.signed_delta_minor
    assert amounts==dict(living=20_000_000,crypto=24_000_000,savings=32_000_000,lifestyle=2_400_000,giving=1_600_000)
    assert counts(owner)[-2:]==(before[-2]+1,before[-1]+1)
    assert e.label_snapshot['source_name']=='Web3 bounty'
    assert e.label_snapshot['category_labels'][str(Category.objects.for_user(owner).get(code='living').pk)]=='Living Expenses'
    # Existing Day 8 receipt uses persisted trace, not the current allocation rules.
    client.force_login(owner)
    r=client.get(f'/income/{e.pk}/')
    assert r.status_code==200 and b'800,000.00' in r.content
    assert b'complete reconciled allocation trace is not available' not in r.content


def test_idempotent_retry_after_revision_and_archival(owner):
    p,i=intent_for(owner); plan=plan_for(p,i)
    e=post_income(owner,i,plan,capacity_provider=synthetic_capacity)
    source=e.source; source.archived_at=timezone.now(); source.save(update_fields=['archived_at'])
    after=counts(owner)
    def must_not_run(*args): raise AssertionError('duplicate retry must not recalculate')
    assert post_income(owner,i,plan,capacity_provider=must_not_run).pk==e.pk
    assert counts(owner)==after


def test_conflicting_request_key(owner):
    p,i=intent_for(owner); plan=plan_for(p,i)
    post_income(owner,i,plan,capacity_provider=synthetic_capacity)
    after=counts(owner)
    p2,j=intent_for(owner,request_key=i.request_key,quantity='501')
    with pytest.raises(ValidationError): post_income(owner,j,plan_for(p2,j),capacity_provider=synthetic_capacity)
    assert counts(owner)==after


def test_changed_capacity_requires_confirmation(owner):
    p,i=intent_for(owner); plan=plan_for(p,i); before=counts(owner)
    def changed(profile,intent,leaves):
        return {str(c.pk):Capacity(0 if c.role in ('debt','rent','savings') else None) for c in leaves}
    with pytest.raises(ValidationError,match='refreshed preview'):
        post_income(owner,i,plan,capacity_provider=changed)
    assert counts(owner)==before


def test_stale_distinct_intent_and_sequence(owner):
    p,i=intent_for(owner); _,j=intent_for(owner)
    plan=plan_for(p,i); plan_j=plan_for(p,j)
    post_income(owner,i,plan,capacity_provider=synthetic_capacity)
    before=counts(owner)
    with pytest.raises(ValidationError): post_income(owner,j,plan_j,capacity_provider=synthetic_capacity)
    assert counts(owner)==before
    p2,k=intent_for(owner)
    assert post_income(owner,k,plan_for(p2,k),capacity_provider=synthetic_capacity).posting_seq==2


def test_rollback_mid_trace(owner,monkeypatch):
    p,i=intent_for(owner); plan=plan_for(p,i); before=counts(owner)
    from income import posting
    real=posting._checked
    def fail(obj):
        if isinstance(obj,AllocationTrace): raise RuntimeError('synthetic failure')
        return real(obj)
    monkeypatch.setattr(posting,'_checked',fail)
    with pytest.raises(RuntimeError,match='synthetic failure'):
        post_income(owner,i,plan,capacity_provider=synthetic_capacity)
    assert counts(owner)==before


def test_cross_user_intent_and_receipt(owner,client):
    p,i=intent_for(owner); plan=plan_for(p,i)
    other=make_user('day9-other@example.com')
    before=counts(other)
    with pytest.raises(ValidationError): post_income(other,i,plan,capacity_provider=synthetic_capacity)
    assert counts(other)==before
    e=post_income(owner,i,plan,capacity_provider=synthetic_capacity)
    client.force_login(other)
    assert client.get(f'/income/{e.pk}/').status_code==404


def test_missing_capacity_and_obligation_without_target(owner):
    p,i=intent_for(owner); before=counts(owner)
    with pytest.raises(ValidationError): build_plan(p,i,lambda *args:{})
    with pytest.raises(ValidationError): build_plan(p,i,lambda p,i,leaves:{str(c.pk):Capacity(None) for c in leaves})
    assert counts(owner)==before


def test_reject_fabricated_conversion(owner):
    p,i=intent_for(owner); plan=plan_for(p,i); before=counts(owner)
    bad=replace(i,conversion=replace(i.conversion,base_minor=123))
    with pytest.raises(ValidationError): post_income(owner,bad,plan,capacity_provider=synthetic_capacity)
    assert counts(owner)==before


def test_no_posting_route(owner,client):
    p,i=intent_for(owner); before=counts(owner); client.force_login(owner)
    result=client.post('/income/',dict(action='post',request_key=str(i.request_key)))
    assert result.status_code==400
    assert counts(owner)==before


def test_target_cycle_attribution(owner):
    p,i=intent_for(owner); savings=Category.objects.for_user(owner).get(code='savings')
    t=Target.objects.create(user=owner,category=savings,kind='rolling',subtype='savings',name='Synthetic goal')
    rev=TargetRevision.objects.create(target=t,revision=1,amount_minor=15_000_000,start_date=local_today(p),frequency='rolling',effective_at=timezone.now())
    cycle=TargetCycle.objects.create(target=t,revision=rev,start_date=local_today(p),planned_minor=15_000_000)
    def provider(profile,intent,leaves):
        caps=synthetic_capacity(profile,intent,leaves)
        caps[str(savings.pk)]=Capacity(15_000_000,str(cycle.pk))
        return caps
    plan=plan_for(p,i,provider)
    e=post_income(owner,i,plan,capacity_provider=provider)
    assert sum(x.signed_delta_minor for x in e.entries.filter(category=savings))==15_000_000
    assert all(x.target_cycle_id==cycle.pk for x in e.entries.filter(category=savings))
    assert not e.entries.exclude(category=savings).filter(target_cycle__isnull=False).exists()


def test_duplicate_corrupt_receipt_refused(owner):
    p,i=intent_for(owner); plan=plan_for(p,i)
    e=post_income(owner,i,plan,capacity_provider=synthetic_capacity)
    e.allocation_trace.first().delete()  # deliberately corrupt test fixture
    before=counts(owner)
    with pytest.raises(ValidationError,match='reconciled'):
        post_income(owner,i,plan,capacity_provider=synthetic_capacity)
    assert counts(owner)==before


def test_sqlite_lock_failure_is_retryable(owner,monkeypatch):
    from django.db import connection, OperationalError
    from income import posting
    if connection.vendor != 'sqlite': pytest.skip('SQLite lock handling')
    p,i=intent_for(owner); plan=plan_for(p,i); before=counts(owner)
    def busy(*args,**kwargs): raise OperationalError('database is locked')
    monkeypatch.setattr(posting,'_post_income',busy)
    with pytest.raises(ValidationError,match='same request identifier'):
        post_income(owner,i,plan,capacity_provider=synthetic_capacity)
    assert counts(owner)==before
