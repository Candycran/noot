"""Ensure simultaneous Financial History forms have unique accessible labels.

The opening-cash and late-existing-cash forms deliberately use identical POST
field names, but must have distinct DOM IDs so <label for=...> remains valid.
"""
from uuid import uuid4

import pytest
from tests.test_day12_expenses import owner, profile, fund

pytestmark = pytest.mark.django_db
_FIELDS = ('category', 'day', 'quantity', 'reason')


def assert_labeled_reconciliation(html, has_opening):
    assert 'data-existing-cash-reconciliation' in html
    for name in _FIELDS:
        reconcile_id = f'id_reconcile_{name}'
        assert html.count(f'id="{reconcile_id}"') == 1, reconcile_id
        assert html.count(f'for="{reconcile_id}"') == 1, reconcile_id
        opening_id = f'id_{name}'
        assert html.count(f'id="{opening_id}"') == int(has_opening), opening_id
        assert html.count(f'for="{opening_id}"') == int(has_opening), opening_id
    # The evidence field exists only in the reconciliation form.
    assert html.count('id="id_reconcile_source_reference"') == 1
    assert html.count('for="id_reconcile_source_reference"') == 1


@pytest.mark.parametrize('layout', ('desktop', 'mobile'))
def test_empty_history_both_forms_have_distinct_labels(owner, client, layout):
    client.force_login(owner)
    response = client.get('/history/', {'layout': layout})
    assert response.status_code == 200
    html = response.content.decode()
    assert 'Preview opening cash' in html
    assert_labeled_reconciliation(html, has_opening=True)


@pytest.mark.parametrize('layout', ('desktop', 'mobile'))
def test_invalid_reconciliation_post_preserves_distinct_labels(owner, client, layout):
    client.force_login(owner)
    response = client.post(f'/history/?layout={layout}', {
        'action': 'reconcile',
        'revision': str(profile(owner).revision),
        'request_key': str(uuid4()),
        'category': '',
        'day': '2026-12-07',
        'quantity': '',
        'reason': 'Checking existing funds',
        'source_reference': '',
    })
    assert response.status_code == 400
    assert_labeled_reconciliation(response.content.decode(), has_opening=True)


def test_reconciliation_labels_after_income_already_recorded(owner, client):
    fund(owner)
    client.force_login(owner)
    response = client.get('/history/', {'layout': 'desktop'})
    assert response.status_code == 200
    html = response.content.decode()
    assert 'Preview opening cash' not in html
    assert_labeled_reconciliation(html, has_opening=False)


def test_id_change_does_not_change_post_field_names(owner):
    from journal.views import JournalForm
    form = JournalForm(profile(owner), auto_id='id_reconcile_%s')
    assert form['category'].html_name == 'category'
    assert form['quantity'].html_name == 'quantity'
    assert form['reason'].html_name == 'reason'
    assert form['category'].id_for_label == 'id_reconcile_category'
