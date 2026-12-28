"""Guardrails for the opt-in, presentation-only Noot Improvements patch."""
from pathlib import Path
import re
import pytest
from tests.test_day13_dashboard import owner  # noqa: F401  original isolated owner fixture

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = (ROOT / 'templates/dashboard/dashboard_content.html').read_text(encoding='utf-8')
STYLES = (ROOT / 'static/noot/stitch/improvements.css').read_text(encoding='utf-8')


def test_new_styles_only_loaded_for_real_dashboard():
    for layout in ('desktop', 'mobile'):
        text = (ROOT / f'templates/live/workspace-{layout}.html').read_text(encoding='utf-8')
        assert "{% if section == 'dashboard' %}<link rel=\"stylesheet\" href=\"/static/noot/stitch/improvements.css\"/>{% endif %}" in text
        assert 'data-noot-section="{{ section }}"' in text
        assert text.index('/static/noot/stitch/pre20.css') < text.index('/static/noot/stitch/improvements.css')


def test_consistent_spacing_and_responsive_navigation():
    for rule in ('--nd-space-1: 8px', '--nd-space-2: 16px', '--nd-space-3: 24px',
                 '@media (max-width:1023px)', 'noot-sidebar-collapsed'):
        assert rule.replace(' ', '') in STYLES.replace(' ', '')
    assert 'body[data-noot-section="dashboard"]' in STYLES


def test_primary_actions_before_balances_and_icons_reduced():
    assert TEMPLATE.index('class="nd-primary-actions"') < TEMPLATE.index('class="nd-summary"')
    assert TEMPLATE.count('Record a Win') == 1
    assert TEMPLATE.count('Add Expense') == 1
    assert 'account_balance_wallet' not in TEMPLATE
    assert not re.search(r'[\U0001F300-\U0001FAFF]', TEMPLATE)


def test_secondary_values_remain_reachable_and_are_not_deleted():
    for value in ('dashboard.available', 'dashboard.cash', 'dashboard.protected',
                  'dashboard.unallocated', 'dashboard.position', 'dashboard.deficit',
                  'dashboard.flow.income', 'dashboard.flow.expense', 'dashboard.flow.net',
                  'dashboard.deployed', 'dashboard.returned', 'dashboard.outstanding_principal',
                  'dashboard.debt_reserve', 'dashboard.savings', 'dashboard.rent'):
        assert value in TEMPLATE
    assert 'View balance breakdown' in TEMPLATE
    assert 'Financial position and reserves' in TEMPLATE
    assert 'Recorded Cash Movement' in TEMPLATE
    assert TEMPLATE.count('<details') >= 4


def test_chart_has_readable_legend_accessible_table_and_titles():
    for phrase in ('nd-chart-legend', '<title>{{ r.month }} income:',
                   '<title>{{ r.month }} expenses:', 'scope="col"', 'scope="row"',
                   '<caption>Monthly income and expenses', 'Report month'):
        assert phrase in TEMPLATE
    assert 'dashboard.signed_trend' in TEMPLATE
    assert 'Net negative adjustments' in TEMPLATE


@pytest.mark.django_db
@pytest.mark.parametrize('layout', ['desktop', 'mobile'])
def test_dashboard_renders_with_existing_routes_and_empty_state(owner, client, layout):
    client.force_login(owner)
    response = client.get('/', {'layout': layout})
    assert response.status_code == 200
    html = response.content.decode('utf-8')
    assert 'Financial overview' in html
    assert 'View balance breakdown' in html
    assert 'noot/stitch/improvements.css' in html
    assert 'Record a Win' in html and 'Add Expense' in html
    assert 'No recorded transactions in this month.' in html
    assert 'No open targets.' in html
    assert 'no-store' in response['Cache-Control']


@pytest.mark.django_db
def test_other_sections_do_not_load_dashboard_refinement(owner, client):
    client.force_login(owner)
    response = client.get('/income/', {'layout': 'desktop'})
    assert response.status_code == 200
    assert b'improvements.css' not in response.content


@pytest.mark.django_db
@pytest.mark.parametrize('layout', ['desktop', 'mobile'])
def test_private_preview_shows_create_account_action_without_enabling_registration(client,settings,layout):
    settings.NOOT_ALLOW_REGISTRATION = False
    response = client.get('/login/', {'layout': layout})
    assert response.status_code == 200
    html = response.content.decode('utf-8')
    assert 'Create Account' in html
    assert 'noot-auth-signup-closed' in html
    assert 'aria-disabled="true"' in html
    assert "Account creation is closed during Noot&#x27;s private preview." in html or "Account creation is closed during Noot's private preview." in html
    assert client.get('/register/', {'layout': layout}).status_code == 404


@pytest.mark.django_db
@pytest.mark.parametrize('layout', ['desktop', 'mobile'])
def test_local_registration_link_preserved(client,settings,layout):
    settings.NOOT_ALLOW_REGISTRATION = True
    response = client.get('/login/', {'layout': layout})
    assert response.status_code == 200
    html = response.content.decode('utf-8')
    assert 'Create Account' in html
    assert '/register/?layout=' + layout in html
    assert 'noot-auth-signup-closed' not in html
    assert client.get('/register/', {'layout': layout}).status_code == 200


@pytest.mark.django_db
@pytest.mark.parametrize('layout', ['desktop', 'mobile'])
def test_stitch_preview_link_absent_even_in_local_preview(owner,client,settings,layout):
    settings.DEBUG = True
    settings.NOOT_ENABLE_PREVIEW = True
    client.force_login(owner)
    html = client.get('/', {'layout': layout}).content.decode('utf-8')
    assert 'View approved Stitch design' not in html
    assert 'preview/dashboard/' not in html
    assert 'Financial overview' in html
