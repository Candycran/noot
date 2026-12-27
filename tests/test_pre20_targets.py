"""Target validation, readable errors and rent schedule renderings."""
from datetime import date
import pytest
from django.core.exceptions import ValidationError
from finance.models import FinancialEvent, Target
from targets.forms import TargetCreationForm
from targets.validation import ALLOWED_KINDS, validate_combination
from targets import services as targets
from tests.test_day12_expenses import owner, profile, cat

pytestmark=pytest.mark.django_db

def payload(user,role='debt',subtype='debt',kind='rolling',amount='500000'):
    return dict(name='Debt funding',category=str(cat(user,role).pk),kind=kind,subtype=subtype,amount=amount,priority='1',due_date='')

def test_model_combinations_all_supported(owner):
    for subtype,kinds in ALLOWED_KINDS.items():
        role=next((x for x in ('rent','debt','savings') if x==subtype),'living')
        for kind in kinds:
            assert validate_combination(role,subtype,kind)

def test_invalid_frequency_raises_before_financial_write(owner):
    initial=profile(owner).revision
    with pytest.raises(ValidationError,match='Debt targets use Rolling'):
        targets.create_target(owner,initial,payload(owner,kind='monthly'))
    assert Target.objects.for_user(owner).count()==0 and profile(owner).revision==initial

def test_rent_category_rejects_ordinary_type(owner):
    with pytest.raises(ValidationError,match='reserved for rent'):
        targets.create_target(owner,profile(owner).revision,payload(owner,'rent','ordinary','annual'))
    assert not Target.objects.for_user(owner).exists()

def test_target_creation_valid_debt(owner):
    t=targets.create_target(owner,profile(owner).revision,payload(owner))
    assert t.kind=='rolling' and t.subtype=='debt' and targets.latest_cycle(t).planned_minor==50_000_000
    assert not FinancialEvent.objects.for_user(owner).exists()

def test_form_chooses_account_categories(owner):
    f=TargetCreationForm(profile(owner),'targets',payload(owner))
    assert f.is_valid(),f.errors
    assert f.cleaned_data['category'].user_id==owner.pk

def test_form_rejects_incompatible_pair(owner):
    f=TargetCreationForm(profile(owner),'targets',payload(owner,kind='monthly'))
    assert not f.is_valid()
    assert 'subtype' in f.errors

def test_form_rejects_bad_amount(owner):
    f=TargetCreationForm(profile(owner),'targets',payload(owner,amount='0'))
    assert not f.is_valid()
    assert 'amount' in f.errors

def test_form_disallows_bill_for_rent(owner):
    f=TargetCreationForm(profile(owner),'bills',payload(owner,'rent','bill','annual'))
    assert not f.is_valid()

def test_duplicate_target_explains_remedy(owner):
    targets.create_target(owner,profile(owner).revision,payload(owner))
    with pytest.raises(ValidationError,match='already has an active target'):
        targets.create_target(owner,profile(owner).revision,payload(owner))

def test_target_http_validation_and_layout(owner,client):
    client.force_login(owner)
    p=profile(owner)
    response=client.post('/targets/?layout=desktop',dict(payload(owner,kind='monthly'),revision=str(p.revision),action='create'))
    assert response.status_code==400
    assert b'compatible frequency' in response.content
    assert not Target.objects.for_user(owner).exists()
    response=client.post('/targets/?layout=desktop',dict(payload(owner),revision=str(p.revision),action='create'))
    assert response.status_code==302
    assert Target.objects.for_user(owner).count()==1

def test_rent_schedule_headers_and_currency(owner,client):
    targets.create_target(owner,profile(owner).revision,payload(owner,'rent','rent','annual','900000'))
    client.force_login(owner)
    page=client.get('/targets/?layout=desktop').content.decode()
    assert 'day10-rent-schedule' in page and 'day10-rent-table' in page
    assert 'Annual rent funding milestones in NGN' in page
    assert 'Remaining milestone' in page and 'NGN 75,000.00' in page
