"""Read-only Noot release preflight, without leaking secrets or private data.

This module NEVER concludes a live service is safe based only on settings.
It returns configuration readiness, separate from operational release gates.
"""
from __future__ import annotations

import os
from pathlib import Path
from urllib.parse import urlsplit


REQUIRED_ASSETS = (
    'noot/stitch/live.css',
    'noot/stitch/live.js',
    'noot/stitch/day14.js',
    'noot/stitch/day14.css',
    'noot/stitch/day15.css',
    'noot/vendor/plotly.min.js',
)


def inspect_assets(static_directory: str | Path) -> dict[str, bool]:
    root = Path(static_directory)
    return {name: (root / name).is_file() and (root / name).stat().st_size > 0
            for name in REQUIRED_ASSETS}


def inspection(settings, *, module_name: str = '', asset_inventory: dict | None = None,
               approvals: dict | None = None) -> dict:
    """Inspect live settings without ever serialising confidential values.

    ``approvals`` and ``asset_inventory`` allow unit testing without Django.
    No boolean approval implies the physical infrastructure is really safe.
    """
    if asset_inventory is None:
        static_dir = Path(getattr(settings, 'BASE_DIR', '.')) / 'static'
        asset_inventory = inspect_assets(static_dir)
    approvals = approvals or {}
    allowed_hosts = list(getattr(settings, 'ALLOWED_HOSTS', []) or [])
    origin_raw = getattr(settings, 'NOOT_PUBLIC_ORIGIN', '') or ''
    origin = urlsplit(origin_raw)
    try:
        valid_port = origin.port in (None, 443)
    except ValueError:
        valid_port = False
    normalized_origin = bool(origin.scheme == 'https' and origin.hostname and valid_port
                             and not origin.username and not origin.password
                             and not origin.path and not origin.query and not origin.fragment)
    database = getattr(settings, 'DATABASES', {}).get('default', {})
    engine = database.get('ENGINE', '')
    sqlite = engine.endswith('.sqlite3')
    postgres = engine.endswith('.postgresql')
    password = database.get('PASSWORD', '')
    # Caution: no automatic acknowledgement from environment values alone.
    checks = {
        'production_settings_module': module_name == 'config.production',
        'debug_disabled': not bool(getattr(settings, 'DEBUG', True)),
        'strong_secret_configured': _strong_secret(getattr(settings, 'SECRET_KEY', '')),
        'specific_allowed_hosts': bool(allowed_hosts) and all(
            host != '*' and not host.startswith('.') and '://' not in host and '/' not in host
            for host in allowed_hosts),
        'canonical_https_origin': normalized_origin and origin.hostname in allowed_hosts,
        'ssl_redirect': bool(getattr(settings, 'SECURE_SSL_REDIRECT', False)),
        'secure_session_cookie': bool(getattr(settings, 'SESSION_COOKIE_SECURE', False)),
        'secure_csrf_cookie': bool(getattr(settings, 'CSRF_COOKIE_SECURE', False)),
        'httponly_session_cookie': bool(getattr(settings, 'SESSION_COOKIE_HTTPONLY', False)),
        'hsts_enabled': int(getattr(settings, 'SECURE_HSTS_SECONDS', 0)) > 0,
        'preview_disabled': not bool(getattr(settings, 'NOOT_ENABLE_PREVIEW', False)),
        'registration_closed': not bool(getattr(settings, 'NOOT_ALLOW_REGISTRATION', True)),
        'smtp_backend_configured': 'smtp.EmailBackend' in str(getattr(settings, 'EMAIL_BACKEND', ''))
            and all(bool(getattr(settings, name, '')) for name in (
                'EMAIL_HOST', 'EMAIL_HOST_USER', 'EMAIL_HOST_PASSWORD', 'DEFAULT_FROM_EMAIL')),
        'required_static_assets': all(asset_inventory.values()),
        'approved_database_deployment': bool(getattr(settings, 'NOOT_PRODUCTION_DB_REVIEWED', False)),
        'persistent_database_path': _database_path_safe(settings, database) if sqlite else postgres,
        'release_gate_documents_reviewed': bool(approvals.get('reviewed', False)),
    }
    # External evidence cannot be inferred by configuration files.
    operational = {
        'dns_and_live_https_test': False,
        'external_smtp_delivery_test': False,
        'off_device_encrypted_backup_test': False,
        'production_recovery_rehearsal': False,
        'browser_qa_30_of_30': False,
        'production_like_concurrency_test': False,
        'hosted_beta_user_journey': False,
    }
    return {
        'settings_checks': checks,
        'assets_present': asset_inventory,
        'configuration_ready': all(checks.values()),
        'operational_gates': operational,
        'operational_verified': False,
        'production_release_approved': False,
        'database_kind': 'sqlite' if sqlite else 'postgresql' if postgres else 'other',
        'remaining_configuration_checks': [key for key, ok in checks.items() if not ok],
    }


def _strong_secret(value: str) -> bool:
    # Django's own production checks remain authoritative. Never print a key.
    return (isinstance(value, str) and len(value) >= 50 and len(set(value)) >= 8
            and not value.startswith('django-insecure-'))


def _database_path_safe(settings, config: dict) -> bool:
    """Restrict single-instance beta SQLite to explicit reviewed persistent path.

    A path outside the checkout is necessary, NOT sufficient, for persistence.
    """
    if not getattr(settings, 'NOOT_PRODUCTION_DB_REVIEWED', False):
        return False
    path = config.get('NAME')
    root = getattr(settings, 'BASE_DIR', None)
    if not path or not root:
        return False
    p = Path(path).expanduser()
    if not p.is_absolute():
        return False
    p = p.resolve()
    r = Path(root).resolve()
    if p == r or r in p.parents:
        return False
    return p.parent.is_dir()
