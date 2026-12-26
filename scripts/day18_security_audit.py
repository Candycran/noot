"""Day 18: read-only production security configuration review; no secrets printed.

Requires project Django environment; --production checks the settings as loaded,
never switches DEBUG or forges production secrets.
"""
from __future__ import annotations

import argparse
import json
from urllib.parse import urlsplit


def evaluate(settings) -> dict:
    hostnames = list(getattr(settings, 'ALLOWED_HOSTS', []) or [])
    origin = urlsplit(getattr(settings, 'NOOT_PUBLIC_ORIGIN', '') or '')
    checks = {
        'debug_disabled': not settings.DEBUG,
        'explicit_allowed_hosts': bool(hostnames) and '*' not in hostnames and all(not h.startswith('.') for h in hostnames),
        'https_public_origin': origin.scheme == 'https' and bool(origin.hostname) and origin.hostname in hostnames,
        'ssl_redirect_enabled': bool(getattr(settings, 'SECURE_SSL_REDIRECT', False)),
        'secure_session_cookie': bool(getattr(settings, 'SESSION_COOKIE_SECURE', False)),
        'secure_csrf_cookie': bool(getattr(settings, 'CSRF_COOKIE_SECURE', False)),
        'httponly_session': bool(getattr(settings, 'SESSION_COOKIE_HTTPONLY', False)),
        'hsts_enabled': int(getattr(settings, 'SECURE_HSTS_SECONDS', 0)) > 0,
        'content_type_nosniff': bool(getattr(settings, 'SECURE_CONTENT_TYPE_NOSNIFF', False)),
        'clickjacking_denied': getattr(settings, 'X_FRAME_OPTIONS', '') == 'DENY',
        'registration_explicitly_controlled': not bool(getattr(settings, 'NOOT_ALLOW_REGISTRATION', False)),
        'email_backend_not_console': 'console' not in str(getattr(settings, 'EMAIL_BACKEND', '')),
    }
    engine = settings.DATABASES['default']['ENGINE']
    observations = {
        'database_engine': 'SQLite' if engine.endswith('sqlite3') else 'PostgreSQL' if engine.endswith('postgresql') else 'Other',
        'sqlite_persistence_concurrency_review_required': engine.endswith('sqlite3'),
        'tls_proxy_and_certificate_live_test_required': True,
        'smtp_delivery_test_required': True,
        'backup_access_control_manual_review_required': True,
        'secrets_and_logging_manual_review_required': True,
    }
    # The purpose is to report actual configured evidence, not declare deployed HTTPS secure.
    return {'checks': checks, 'observations': observations, 'passed': sum(checks.values()), 'required': len(checks), 'production_settings_ready': all(checks.values())}


def main() -> int:
    parser = argparse.ArgumentParser(description='Inspect Noot security-related Django settings without exposing secrets.')
    parser.add_argument('--production', action='store_true', help='Require production-ready settings, without overriding them.')
    args = parser.parse_args()
    from config import settings
    result = evaluate(settings)
    result['environment'] = 'development' if settings.DEBUG else 'production_configuration'
    result['live_deployment_verified'] = False
    print(json.dumps(result, indent=2))
    if args.production and not result['production_settings_ready']:
        print('PRODUCTION CONFIGURATION: NOT READY')
        return 2
    if not args.production and settings.DEBUG:
        print('DEVELOPMENT SETTINGS: INSPECTED; production security remains unverified.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
