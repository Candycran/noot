"""Pure security configuration contract tests; never read production credentials."""
from types import SimpleNamespace
from scripts.day18_security_audit import evaluate


def config(**changes):
    base = dict(DEBUG=False, ALLOWED_HOSTS=['example.org'], NOOT_PUBLIC_ORIGIN='https://example.org',
                SECURE_SSL_REDIRECT=True, SESSION_COOKIE_SECURE=True,
                CSRF_COOKIE_SECURE=True, SESSION_COOKIE_HTTPONLY=True,
                SECURE_HSTS_SECONDS=3600, SECURE_CONTENT_TYPE_NOSNIFF=True,
                X_FRAME_OPTIONS='DENY', NOOT_ALLOW_REGISTRATION=False,
                EMAIL_BACKEND='django.core.mail.backends.smtp.EmailBackend',
                DATABASES={'default': {'ENGINE': 'django.db.backends.postgresql'}})
    base.update(changes)
    return SimpleNamespace(**base)


def test_production_baseline_ready():
    state = evaluate(config())
    assert state['production_settings_ready'] and state['passed'] == state['required']
    assert state['observations']['tls_proxy_and_certificate_live_test_required']


def test_debug_not_ready():
    assert not evaluate(config(DEBUG=True))['production_settings_ready']


def test_insecure_host_not_ready():
    assert not evaluate(config(ALLOWED_HOSTS=['*']))['production_settings_ready']


def test_no_https_origin_not_ready():
    assert not evaluate(config(NOOT_PUBLIC_ORIGIN='http://example.org'))['production_settings_ready']


def test_cookies_not_secure():
    assert not evaluate(config(CSRF_COOKIE_SECURE=False, SESSION_COOKIE_SECURE=False))['production_settings_ready']


def test_console_email_not_ready():
    assert not evaluate(config(EMAIL_BACKEND='django.core.mail.backends.console.EmailBackend'))['production_settings_ready']


def test_registration_open_not_ready():
    assert not evaluate(config(NOOT_ALLOW_REGISTRATION=True))['production_settings_ready']


def test_sqlite_requires_concurrency_review():
    p=evaluate(config(DATABASES={'default': {'ENGINE': 'django.db.backends.sqlite3'}}))
    assert p['observations']['sqlite_persistence_concurrency_review_required']
    assert not p['live_deployment_verified'] if 'live_deployment_verified' in p else True
