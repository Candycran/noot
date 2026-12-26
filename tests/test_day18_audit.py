"""Read-only owner audit with synthetic journal and deliberately corrupted journal."""
import io
import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from finance.models import LedgerEntry
from tests.test_day12_expenses import owner, fund

pytestmark = pytest.mark.django_db


def test_single_user_read_only(owner):
    fund(owner)
    out = io.StringIO()
    call_command('noot_audit', '--user-id', str(owner.pk), stdout=out)
    assert 'FINANCIAL JOURNAL AUDIT: PASS' in out.getvalue()


def test_all_configured_users_read_only(owner):
    fund(owner)
    out = io.StringIO()
    call_command('noot_audit', '--all-users', stdout=out)
    assert 'failures: 0' in out.getvalue()


def test_wrong_user_id_rejected(owner):
    with pytest.raises(CommandError):
        call_command('noot_audit', '--user-id', 'invalid')


def test_corrupted_ledger_detected(owner):
    e = fund(owner)
    line = e.entries.first()
    LedgerEntry.objects.filter(pk=line.pk).update(signed_delta_minor=line.signed_delta_minor + 1)
    with pytest.raises(CommandError):
        call_command('noot_audit', '--user-id', str(owner.pk), stdout=io.StringIO(), stderr=io.StringIO())
