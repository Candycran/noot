"""Opt-in browser acceptance using pytest-django's isolated live server.
No developer or production accounts are used. Screenshots contain synthetic data.
"""
import os
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

import pytest
from finance.models import FinancialEvent, LedgerEntry
from django.contrib.auth import get_user_model
from django.db import connections
from tests.test_day12_expenses import make

pytestmark = [pytest.mark.django_db(transaction=True), pytest.mark.skipif(
    os.environ.get('NOOT_QA_BROWSER') != '1', reason='Opt in to browser QA after installing Playwright browsers.')]
ENGINES = ('chromium', 'firefox', 'webkit')
WIDTHS = (320, 390, 768, 1280, 1440)
ROUTES = ('/', '/income/', '/expenses/', '/budgets/', '/targets/', '/bills/',
          '/capital/', '/reports/', '/settings/', '/profile/', '/history/')
PASSWORD = 'Noot-testing-18!'

@pytest.fixture
def browser_config(settings):
    settings.DEBUG = True
    settings.NOOT_ALLOW_REGISTRATION = True
    settings.NOOT_ENABLE_PREVIEW = True
    settings.SECURE_SSL_REDIRECT = False
    settings.SESSION_COOKIE_SECURE = False
    settings.CSRF_COOKIE_SECURE = False
    settings.ALLOWED_HOSTS = ['localhost', '127.0.0.1', 'testserver']
    settings.EMAIL_BACKEND = 'django.core.mail.backends.locmem.EmailBackend'

@pytest.fixture
def launch(browser_config, live_server):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        def open_browser(engine, width):
            browser = getattr(pw, engine).launch()
            page = browser.new_page(viewport={'width': width, 'height': 900}, reduced_motion='reduce')
            page.set_default_timeout(15000)
            return browser, page
        yield live_server.url, open_browser


def db_call(operation):
    """Run and evaluate ORM work outside Playwright's running event loop.

    The browser suite uses transaction=True and the isolated, file-backed
    SQLite QA database, so the worker and live server see committed changes.
    Never return an unevaluated QuerySet from the worker.
    """
    def run():
        try:
            return operation()
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=1) as executor:
        return executor.submit(run).result()


def go(page, base, route, width):
    layout = 'mobile' if width < 1024 else 'desktop'
    response = page.goto(base + route + '?layout=' + layout, wait_until='domcontentloaded')
    assert response is not None and response.status == 200, route
    page.locator(f'body[data-live-variant="{layout}"]').wait_for()
    page.locator('#noot-main').wait_for()
    # All assertions below depend on the rendered workspace, not remote font/image load.
    # The response, live layout, and main content have already been verified.


def assert_layout(page, route):
    result = page.evaluate('''() => ({width:document.documentElement.clientWidth, scroll:document.documentElement.scrollWidth,
        missing:[...document.querySelectorAll('main input:not([type=hidden]),main select,main textarea')]
          .filter(x=>x.getClientRects().length && !x.labels?.length && !x.getAttribute('aria-label') && !x.getAttribute('aria-labelledby'))
          .map(x=>x.name||x.id||x.tagName)})''')
    assert result['scroll'] <= result['width'] + 2, (route, result)
    assert not result['missing'], (route, result['missing'])


def capture(page, engine, width, name):
    path = Path('test-results/day17') / engine / str(width)
    path.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(path / f'{name}.png'), full_page=True, animations='disabled')



def focus_state(page):
    return page.evaluate('''() => {
        const active = document.activeElement;
        const skip = document.querySelector('.noot-skip-link');
        const describe = e => e ? {tag: e.tagName, id: e.id,
            className: typeof e.className === 'string' ? e.className : '',
            href: e.getAttribute('href'), tabIndex: e.tabIndex} : null;
        const r = skip && skip.getBoundingClientRect();
        return {documentFocused: document.hasFocus(), active: describe(active),
            skip: skip ? {...describe(skip), inert: !!skip.closest('[inert]'),
                display: getComputedStyle(skip).display,
                visibility: getComputedStyle(skip).visibility,
                rect: {x:r.x,y:r.y,width:r.width,height:r.height}} : null};
    }''')


def webkit_focus_controls(page):
    # An independent page distinguishes the engine's keyboard defaults from
    # the application's hidden-until-focused skip link. This is diagnostic only.
    from playwright.sync_api import expect
    results = []
    for hidden in (False, True):
        for key in ('Tab', 'Alt+Tab'):
            # browser.new_page creates its own context. page.context.new_page()
            # is disallowed for the owner context created by browser.new_page().
            control = page.context.browser.new_page()
            try:
                control.goto('about:blank')
                css = (
                    '<style>.noot-skip-link{position:fixed;top:8px;left:8px;'
                    'transform:translateY(-180%);padding:12px 16px;}'
                    '.noot-skip-link:focus{transform:translateY(0);}</style>'
                    if hidden else ''
                )
                control.set_content(css + '<a class="noot-skip-link" href="#main">Skip to main content</a>'
                                    '<button type="button">Next control</button>'
                                    '<main id="main" tabindex="-1">Content</main>')
                control.bring_to_front()
                before = focus_state(control)
                control.keyboard.press(key)
                try:
                    expect(control.locator('.noot-skip-link')).to_be_focused(timeout=1500)
                    reached = True
                except AssertionError:
                    reached = False
                results.append(dict(hidden=hidden, key=key, reached=reached,
                                    before=before, after=focus_state(control)))
            finally:
                control.close()
    page.bring_to_front()
    return results


def keyboard_skip_link(page, base, width, engine):
    # Reload from a neutral document so history/restored focus cannot affect
    # the first Tab. Every attempt must reach the skip link by keyboard.
    from playwright.sync_api import expect
    attempts = []
    keys = ('Tab', 'Alt+Tab') if engine == 'webkit' else ('Tab',)
    for key in keys:
        page.goto('about:blank')
        go(page, base, '/', width)
        page.bring_to_front()
        skip = page.locator('.noot-skip-link')
        assert skip.count() == 1 and skip.get_attribute('href') == '#noot-main'
        assert skip.get_attribute('tabindex') == '0', 'Skip link must be explicitly keyboard-focusable'
        before = focus_state(page)
        page.keyboard.press(key)
        try:
            expect(skip).to_be_focused(timeout=2000)
        except AssertionError:
            attempts.append(dict(key=key, before=before, after=focus_state(page)))
            continue
        # Confirm that the real skip link moves focus to the actual main
        # content when activated by keyboard, not by a programmatic focus.
        page.keyboard.press('Enter')
        try:
            expect(page.locator('#noot-main')).to_be_focused(timeout=2000)
        except AssertionError as exc:
            raise AssertionError('Skip link was reached with ' + key
                                 + ' but Enter did not focus #noot-main: '
                                 + json.dumps(focus_state(page))) from exc
        return key, ('Alt+Shift+Tab' if key == 'Alt+Tab' else 'Shift+Tab')

    result = {'engine':engine, 'width':width, 'attempts':attempts}
    if engine == 'webkit':
        result['controls'] = webkit_focus_controls(page)
    raise AssertionError('Keyboard skip link was not reached: '
                         + json.dumps(result, ensure_ascii=False))



def login(page, base, width, email):
    go(page, base, '/login/', width)
    page.locator('[name=username]').fill(email)
    page.locator('[name=password]').fill(PASSWORD)
    page.get_by_role('button', name='Sign In to Noot', exact=True).click()
    page.wait_for_url(lambda url: url.split('?')[0].rstrip('/') == base.rstrip('/'))
    go(page, base, '/', width)


@pytest.mark.parametrize('engine', ENGINES)
@pytest.mark.parametrize('width', WIDTHS)
def test_workspace_matrix(launch, engine, width):
    base, open_browser = launch
    user = db_call(lambda: make(f'qa17-{uuid4().hex}@example.com'))
    browser, page = open_browser(engine, width)
    errors = []
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    try:
        login(page, base, width, user.email)
        for route in ROUTES:
            go(page, base, route, width)
            name = route.strip('/') or 'dashboard'
            capture(page, engine, width, 'empty-' + name)
            assert_layout(page, route)
            assert page.title().endswith('| Noot'), route
        if engine == 'chromium' and width in (390, 1280):
            layout = 'mobile' if width < 1024 else 'desktop'
            for section in ('dashboard','income','expenses','budgets','targets','bills','capital','reports','settings','profile','auth','setup'):
                r = page.goto(f'{base}/preview/{section}/?layout={layout}', wait_until='domcontentloaded')
                assert r is not None and r.status == 200
                page.locator(f'body[data-preview-variant="{layout}"]').wait_for()
                capture(page, engine, width, 'stitch-' + section)
        tab_key, reverse_tab_key = keyboard_skip_link(page, base, width, engine)
        from playwright.sync_api import expect
        if width < 1024:
            opener = page.locator('#open-more-menu')
            opener.click()
            drawer = page.locator('#more-menu-drawer')
            assert drawer.is_visible() and opener.get_attribute('aria-expanded') == 'true'
            expect(page.locator('#close-more-menu')).to_be_focused(timeout=2000)
            page.keyboard.press(reverse_tab_key)
            assert drawer.evaluate('(e)=>e.contains(document.activeElement)')
            page.keyboard.press(tab_key)
            expect(page.locator('#close-more-menu')).to_be_focused(timeout=2000)
            page.keyboard.press('Escape')
            expect(drawer).to_be_hidden(timeout=2000)
            expect(opener).to_be_focused(timeout=2000)
        else:
            page.locator('#sidebar-toggle').click()
            assert page.locator('#desktop-sidebar').get_by_role('link', name='Income Log', exact=True).is_visible()
        assert not errors, errors
        assert not db_call(lambda: FinancialEvent.objects.for_user(user).exists())
    finally:
        browser.close()


@pytest.mark.parametrize('engine', ENGINES)
@pytest.mark.parametrize('width', WIDTHS)
def test_registration_income_expense_reports(launch, engine, width):
    base, open_browser = launch
    browser, page = open_browser(engine, width)
    email = f'qa17-flow-{uuid4().hex}@example.com'
    errors = []
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    try:
        go(page, base, '/register/', width)
        if engine == 'chromium' and width in (390, 1280):
            capture(page, engine, width, 'live-auth')
        page.locator('[name=full_name]').fill('Synthetic QA User')
        page.locator('[name=email]').fill(email)
        page.locator('[name=password1]').fill(PASSWORD)
        page.locator('[name=password2]').fill(PASSWORD)
        page.get_by_role('button', name='Create Account', exact=True).click()
        page.wait_for_url('**/setup/**')
        go(page, base, '/setup/', width)
        if engine == 'chromium' and width in (390, 1280):
            capture(page, engine, width, 'live-setup')
        page.locator('[name=base_currency]').select_option('NGN')
        page.locator('[name=timezone]').select_option('Africa/Lagos')
        page.locator('#live-next').click()
        page.locator('#live-next').click()
        page.locator('[name=redirect_unused]').check()
        page.locator('#live-finish').click()
        page.wait_for_url(lambda url: url.split('?')[0].rstrip('/') == base.rstrip('/'))
        user = db_call(lambda: get_user_model().objects.get(email=email))
        go(page, base, '/income/', width)
        form = page.locator('#record-win-form')
        form.locator('[name=source]').select_option(label='Web3 bounty')
        form.locator('[name=description]').fill('Synthetic QA income')
        form.locator('[name=quantity]').fill('200000')
        form.locator('[name=currency]').select_option('NGN')
        form.locator('button[type=submit]').click()
        button = page.get_by_role('button', name='Record Win', exact=True)
        button.wait_for()
        capture(page, engine, width, 'income-preview')
        assert not db_call(lambda: FinancialEvent.objects.for_user(user).exists())
        button.click()
        page.wait_for_url(lambda url: '/income/' in url and len(url.split('?')[0].rstrip('/').split('/')[-1]) == 36)
        assert db_call(lambda: FinancialEvent.objects.for_user(user).filter(kind='income').count()) == 1
        go(page, base, '/expenses/', width)
        form = page.locator('#expense-form')
        form.locator('[name=parent]').select_option(label='Living Expenses')
        form.locator('[name=classification]').select_option('living')
        form.locator('[name=payment_method]').select_option('Bank transfer')
        form.locator('[name=quantity]').fill('30000')
        form.locator('[name=description]').fill('Synthetic QA expense')
        form.locator('button[type=submit]').click()
        button = page.get_by_role('button', name='Record Expense', exact=True)
        button.wait_for()
        capture(page, engine, width, 'expense-preview')
        button.click()
        page.wait_for_url(lambda url: '/expenses/' in url and len(url.split('?')[0].rstrip('/').split('/')[-1]) == 36)
        assert db_call(lambda: FinancialEvent.objects.for_user(user).count()) == 2
        assert db_call(lambda: sum(LedgerEntry.objects.filter(event__user=user).values_list('signed_delta_minor', flat=True))) == 17_000_000
        go(page, base, '/', width)
        assert 'NGN 170,000.00' in page.locator('main').inner_text()
        capture(page, engine, width, 'funded-dashboard')
        go(page, base, '/reports/', width)
        assert 'NGN 170,000.00' in page.locator('main').inner_text()
        from playwright.sync_api import expect
        expect(page.locator('[data-report-chart].js-plotly-plot')).to_have_count(3, timeout=15000)
        capture(page, engine, width, 'funded-reports')
        assert not errors, errors
        page.get_by_role('button', name='Sign Out', exact=True).click()
        page.wait_for_url('**/login/**')
    finally:
        browser.close()
