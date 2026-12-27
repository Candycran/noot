"""Test E: reconciled pre-existing reserves after activity, safe debt corrections."""
from datetime import date
from uuid import uuid4
import pytest
from django.core.exceptions import ValidationError
from finance.models import FinancialEvent, AuditEvent
from journal import services as journal
from journal import views as journal_views
from targets import services as targets
from tests.test_day12_expenses import owner, profile, cat, fund, target, preview, balance, exp, make

pytestmark=pytest.mark.django_db
DAY=date(2026,12,7)

@pytest.fixture
def user(owner,monkeypatch):
    monkeypatch.setattr(journal,'local_today',lambda p:DAY)
    monkeypatch.setattr(journal_views.svc,'local_today',lambda p:DAY)
    return owner

def payload(u,code='debt',quantity='110000',reference='statement-2026-12-07',**extra):
    return dict(owner=str(u.pk),action='reconcile',revision=profile(u).revision,
        key=str(uuid4()),category=str(cat(u,code).pk),event='',day=DAY.isoformat(),
        quantity=quantity,rate='',reason='Existing cash I had before Noot, independently checked.',
        source_reference=reference,attested=True)|extra

def reconcile_post(u,**kwargs):
    d=payload(u,**kwargs);before=profile(u).revision
    projected,token=journal.preview(u,d)
    assert profile(u).revision==before
    assert not FinancialEvent.objects.for_user(u).filter(classification='late_cash_reconciliation').exists()
    e=journal.confirm(u,token,True)
    return e,token

def test_e_debt_repayment_correction_after_late_cash(user):
    t=target(user,'debt','rolling','debt','500000')
    fund(user)
    _,_,token=preview(user,'debt','30000','debt_repayment')
    repayment=exp.confirm_expense(user,token)
    assert balance(user,'debt')==1_000_000
    rec,_=reconcile_post(user)
    assert rec.base_amount_minor==10_000_000
    assert balance(user,'debt')==11_000_000
    assert targets.state(targets.latest_cycle(t)).paid==3_000_000
    correction=dict(owner=str(user.pk),action='reverse',revision=profile(user).revision,
        key=str(uuid4()),category='',event=str(repayment.pk),day='',quantity='20000',rate='',reason='Corrected actual repayment')
    _,signed=journal.preview(user,correction)
    journal.confirm(user,signed,True)
    s=targets.state(targets.latest_cycle(t))
    assert s.paid==2_000_000 and s.balance==12_000_000
    assert s.planned-s.paid==48_000_000
    assert not FinancialEvent.objects.for_user(user).filter(kind='income',classification='late_cash_reconciliation').exists()
    journal.validate_full_journal(user,profile(user))

def test_reconcile_calculates_only_difference(user):
    fund(user)
    before=balance(user,'living')
    e,token=reconcile_post(user,code='living',quantity='95000',reference='living-verified-2026')
    assert e.base_amount_minor==9_500_000-before
    assert balance(user,'living')==9_500_000
    assert e.classification=='late_cash_reconciliation' and not e.allocation_trace.exists()
    assert journal.confirm(user,token,True).pk==e.pk

def test_repeated_verified_balance_rejected(user):
    fund(user)
    reconcile_post(user,code='living',quantity='95000',reference='living-statement-one')
    before=FinancialEvent.objects.for_user(user).count()
    with pytest.raises(ValidationError,match='not above'):
        reconcile_post(user,code='living',quantity='95000',reference='living-statement-two')
    assert FinancialEvent.objects.for_user(user).count()==before

def test_repeated_external_reference_rejected(user):
    fund(user)
    reconcile_post(user,code='living',quantity='95000',reference='statement-unique')
    with pytest.raises(ValidationError,match='reference was used'):
        reconcile_post(user,code='living',quantity='96000',reference='STATEMENT-UNIQUE')

def test_must_attest(user):
    fund(user)
    with pytest.raises(ValidationError,match='confirm'):
        journal.preview(user,payload(user,attested=False))

def test_reconcile_not_backdated(user):
    fund(user)
    with pytest.raises(ValidationError,match='cannot be backdated'):
        journal.preview(user,payload(user,day='2026-12-06'))

def test_foreign_category_rejected(user):
    other=make('pre20other@example.com');fund(user)
    with pytest.raises(ValidationError):
        journal.preview(user,payload(user,category=str(cat(other,'living').pk)))

def test_stale_preview_prevents_double_post(user):
    fund(user)
    d=payload(user,code='living',quantity='95000')
    _,token=journal.preview(user,d)
    fund(user)
    with pytest.raises(ValidationError):journal.confirm(user,token,True)
    assert not FinancialEvent.objects.for_user(user).filter(classification='late_cash_reconciliation').exists()

def test_reconcile_does_not_count_as_income(user):
    fund(user)
    count=FinancialEvent.objects.for_user(user).filter(kind='income').count()
    e,_=reconcile_post(user,code='living',quantity='95000')
    assert FinancialEvent.objects.for_user(user).filter(kind='income').count()==count
    assert e.kind=='opening_cash'

def test_rent_reconciliation_uses_open_month(user):
    t=target(user,'rent','annual','rent','900000')
    fund(user)
    before=balance(user,'rent')
    e,_=reconcile_post(user,code='rent',quantity='120000',reference='rent-verified-12')
    row=e.entries.get()
    assert row.rent_month_id==targets.latest_cycle(t).rent_months.get(month_index=1).pk
    assert e.base_amount_minor==12_000_000-before
    from targets.rent import contributions
    assert contributions(row.rent_month)==e.base_amount_minor+2_000_000 # original 10% funding of NGN 200,000

def test_signed_preview_rejects_unacknowledged(user):
    fund(user)
    _,token=journal.preview(user,payload(user,code='living',quantity='95000'))
    with pytest.raises(ValidationError):journal.confirm(user,token,False)
    assert not FinancialEvent.objects.for_user(user).filter(classification='late_cash_reconciliation').exists()
