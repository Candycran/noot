import uuid
from datetime import date

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.utils import timezone

from finance.models import (FinancialProfile, Category, IncomeSource, RuleSet, RuleShare,
    RedirectRule, Target, TargetRevision, TargetCycle, RentMonth, FinancialEvent,
    LedgerEntry, AllocationTrace, AuditEvent)

pytestmark = pytest.mark.django_db


@pytest.fixture
def setup():
    user = get_user_model().objects.create_user('schema@example.test', 'test-only-password')
    other = get_user_model().objects.create_user('other@example.test', 'test-only-password')
    cat = Category.objects.create(user=user, code='rent', name='Rent', role='rent')
    foreign = Category.objects.create(user=other, code='rent', name='Rent', role='rent')
    rules = RuleSet.objects.create(user=user, version=1, state='active', activated_at=timezone.now())
    source = IncomeSource.objects.create(user=user,name='Bounty')
    return user, other, cat, foreign, rules, source


def event(setup, **changes):
    user, _, cat, _, rules, source = setup
    values = dict(user=user, kind='income', local_date=date(2026,12,4), posting_seq=1,
                  source=source, currency='USDC', original_quantity_text='500', fx_rate_text='1600',
                  base_amount_minor=80000000, rule_set=rules, description='Test bounty',
                  request_key=uuid.uuid4(), request_hash='a'*64)
    values.update(changes)
    return FinancialEvent(**values)


def reject_db(obj):
    with pytest.raises(IntegrityError), transaction.atomic():
        obj.save(force_insert=True)


def test_profile_and_owner_scope(setup):
    user, other, _, _, rules, _ = setup
    p = FinancialProfile(user=user, active_rule_set=rules, setup_complete=True)
    p.full_clean(); p.save()
    assert FinancialProfile.objects.for_user(user).get() == p
    assert not FinancialProfile.objects.for_user(other).exists()
    assert not Category.objects.for_user(user).filter(user=other).exists()
    reject_db(FinancialProfile(user=user))


def test_foreign_profile_rule_rejected(setup):
    _, other, _, _, rules, _ = setup
    with pytest.raises(ValidationError):
        FinancialProfile(user=other, active_rule_set=rules).full_clean()


def test_category_depth_and_owner(setup):
    user, _, cat, foreign, _, _ = setup
    child = Category(user=user, parent=cat, code='rent-child', name='Child', role='rent')
    child.full_clean(); child.save()
    for parent in (child, foreign):
        with pytest.raises(ValidationError):
            Category(user=user,parent=parent,code='invalid',name='Invalid',role='rent').full_clean()
    reject_db(Category(user=user,code='rent',name='Duplicate',role='rent'))


def test_single_unallocated(setup):
    user, *_ = setup
    Category.objects.create(user=user, code='unallocated',name='Unallocated',role='unallocated',spendable=True)
    reject_db(Category(user=user,code='another',name='Another',role='unallocated'))


def test_unique_source_name(setup):
    user, *_ = setup
    reject_db(IncomeSource(user=user,name='BOUNTY'))


def test_rule_constraints(setup):
    user, _, cat, foreign, rules, _ = setup
    reject_db(RuleSet(user=user, version=2,state='active',activated_at=timezone.now()))
    reject_db(RuleSet(user=user, version=1))
    reject_db(RuleShare(rule_set=rules,category=cat,weight_bps=10001,tie_order=1))
    with pytest.raises(ValidationError):
        RuleShare(rule_set=rules,category=foreign,weight_bps=10000,tie_order=1).full_clean()
    RuleShare.objects.create(rule_set=rules,category=cat,weight_bps=10000,tie_order=1)
    reject_db(RuleShare(rule_set=rules,category=cat,weight_bps=0,tie_order=2))


def test_redirect_constraints(setup):
    user, _, cat, foreign, rules, _ = setup
    dest = Category.objects.create(user=user,code='savings',name='Savings',role='savings')
    RedirectRule.objects.create(rule_set=rules,destination_leaf=cat,rank=1)
    reject_db(RedirectRule(rule_set=rules,destination_leaf=dest,rank=1))
    reject_db(RedirectRule(rule_set=rules,destination_leaf=cat,rank=2))
    reject_db(RedirectRule(rule_set=rules,origin_category=cat,destination_leaf=cat,rank=1))
    with pytest.raises(ValidationError):
        RedirectRule(rule_set=rules,destination_leaf=foreign,rank=2).full_clean()


def target_fixture(setup):
    user, _, cat, *_ = setup
    t = Target.objects.create(user=user,category=cat,kind='annual',subtype='rent',name='Annual rent')
    r = TargetRevision.objects.create(target=t,revision=1,amount_minor=90000000,start_date=date(2026,1,1),frequency='annual',effective_at=timezone.now(),annual_advance_allowed=True)
    c = TargetCycle.objects.create(target=t,revision=r,start_date=date(2026,1,1),end_date_exclusive=date(2027,1,1),planned_minor=r.amount_minor)
    return t,r,c


def test_target_revision_and_cycle(setup):
    t,r,c = target_fixture(setup)
    reject_db(Target(user=t.user,category=t.category,kind='annual',subtype='rent',name='Second'))
    reject_db(TargetRevision(target=t,revision=2,amount_minor=0,start_date=date(2027,1,1),frequency='annual',effective_at=timezone.now()))
    reject_db(TargetCycle(target=t,revision=r,start_date=c.start_date,end_date_exclusive=c.end_date_exclusive,planned_minor=r.amount_minor))
    with pytest.raises(ValidationError):
        TargetCycle(target=t,revision=r,start_date=date(2026,2,1),end_date_exclusive=date(2027,2,1),planned_minor=r.amount_minor).full_clean()


def test_rent_schedule_constraints(setup):
    _,_,c = target_fixture(setup)
    args=dict(annual_cycle=c,start_date=date(2026,1,1),end_date_exclusive=date(2026,2,1),planned_minor=7500000)
    m=RentMonth(month_index=1,**args); m.full_clean(); m.save()
    reject_db(RentMonth(month_index=13,**args))
    reject_db(RentMonth(month_index=1,**args))
    assert m.planned_minor == 7500000


def test_event_exact_money_and_duplicate_keys(setup):
    e=event(setup); e.full_clean(); e.save()
    e.refresh_from_db()
    assert e.base_amount_minor == 80000000 and e.fx_rate_text == '1600'
    reject_db(event(setup,posting_seq=2,request_key=e.request_key))
    reject_db(event(setup,base_amount_minor=0,posting_seq=2))
    reject_db(event(setup))


@pytest.mark.parametrize('value',['NaN','Infinity','1e3','0','-1','0.1234567890123456789'])
def test_bad_decimal_text(setup,value):
    with pytest.raises(ValidationError):
        event(setup,original_quantity_text=value).full_clean()


def test_event_cross_owner(setup):
    _,_,_,foreign,*_ = setup
    with pytest.raises(ValidationError):
        event(setup,category=foreign).full_clean()


def test_ledger_trace_and_protected_history(setup):
    _,_,cat,foreign,*_ = setup
    e=event(setup); e.full_clean(); e.save()
    line=LedgerEntry(event=e,category=cat,signed_delta_minor=e.base_amount_minor,entry_kind='allocation')
    line.full_clean(); line.save()
    trace=AllocationTrace(event=e,origin_leaf=cat,destination_leaf=cat,amount_minor=e.base_amount_minor,reason='direct',sequence=1,ledger_entry=line)
    trace.full_clean(); trace.save()
    reject_db(LedgerEntry(event=e,category=cat,signed_delta_minor=0,entry_kind='allocation'))
    with pytest.raises(ValidationError):
        LedgerEntry(event=e,category=foreign,signed_delta_minor=1,entry_kind='allocation').full_clean()
    with pytest.raises(ProtectedError):
        e.delete()
    with pytest.raises(ProtectedError):
        cat.delete()


def test_reversal_unique_and_exact_line(setup):
    _,_,cat,*_ = setup
    e=event(setup); e.save()
    line=LedgerEntry.objects.create(event=e,category=cat,signed_delta_minor=e.base_amount_minor,entry_kind='allocation')
    rev=event(setup,kind='correction_reversal',posting_seq=2,reverses=e); rev.full_clean(); rev.save()
    reject_db(event(setup,kind='correction_reversal',posting_seq=3,reverses=e))
    with pytest.raises(ValidationError):
        LedgerEntry(event=rev,category=cat,signed_delta_minor=-1,entry_kind='reversal',reverses_entry=line).full_clean()
    reversal_line=LedgerEntry(event=rev,category=cat,signed_delta_minor=-e.base_amount_minor,entry_kind='reversal',reverses_entry=line)
    reversal_line.full_clean(); reversal_line.save()


def test_currency_lock_and_audit(setup):
    user,*_ = setup
    p=FinancialProfile.objects.create(user=user)
    e=event(setup); e.save()
    p.base_currency='USD'
    with pytest.raises(ValidationError): p.full_clean()
    a=AuditEvent.objects.create(user=user,action='test',entity_type='event',entity_id=str(e.pk))
    assert AuditEvent.objects.for_user(user).get()==a


def test_atomic_rollback(setup):
    _,_,cat,*_ = setup
    e=event(setup)
    with pytest.raises(IntegrityError), transaction.atomic():
        e.save()
        LedgerEntry.objects.create(event=e,category=cat,signed_delta_minor=0,entry_kind='allocation')
    assert not FinancialEvent.objects.filter(pk=e.pk).exists()
