"""Fail-closed staging/production settings; never use for local development.

Activation requires owner-provided real HTTPS origin, SMTP credentials,
explicit persistence review and a single-instance SQLite hosting decision.
This is configuration preparation, not a claim of deployed production safety.
"""
from __future__ import annotations

import os
from pathlib import Path
from django.core.exceptions import ImproperlyConfigured

from .settings import *  # noqa: F401,F403
from deployment.gates import _strong_secret


def _bool(name: str, default: str = 'False') -> bool:
    raw = os.getenv(name, default).strip().lower()
    if raw not in ('true', 'false', '1', '0'):
        raise ImproperlyConfigured(f'{name} must be True/False.')
    return raw in ('true', '1')


if not _strong_secret(SECRET_KEY):
    raise ImproperlyConfigured('A separate, strong production Django secret is required.')
if DEBUG:
    raise ImproperlyConfigured('Production settings require DJANGO_DEBUG=False.')
if NOOT_ALLOW_REGISTRATION:
    raise ImproperlyConfigured('Public signup is disabled until a separate beta enrolment policy is approved.')
if NOOT_ENABLE_PREVIEW:
    raise ImproperlyConfigured('Stitch preview pages must be disabled in production.')
if not os.getenv('NOOT_PRODUCTION_DB_REVIEWED', '').lower() in ('1', 'true'):
    raise ImproperlyConfigured('Explicitly review persistent storage, backups and concurrency before staging.')

NOOT_PRODUCTION_DB_REVIEWED = True

# A production environment must supply a durable path outside the Git checkout.
# Existing Day 18 SQLite IMMEDIATE transaction semantics are preserved.
NOOT_SQLITE_PATH = os.getenv('NOOT_SQLITE_PATH', '').strip()
if not NOOT_SQLITE_PATH:
    raise ImproperlyConfigured('Provide NOOT_SQLITE_PATH for externally persisted SQLite beta storage.')
_db = Path(NOOT_SQLITE_PATH).expanduser()
if not _db.is_absolute():
    raise ImproperlyConfigured('NOOT_SQLITE_PATH must be absolute.')
_db = _db.resolve()
if _db == BASE_DIR.resolve() or BASE_DIR.resolve() in _db.parents:
    raise ImproperlyConfigured('Production database cannot live inside the application checkout.')
if not _db.parent.is_dir():
    raise ImproperlyConfigured('Create the persistent database directory with restricted permissions first.')
DATABASES = dict(DATABASES)
DATABASES['default'] = dict(DATABASES['default'], NAME=_db)

# A proxy MUST strip incoming client-supplied X-Forwarded-Proto and set its own.
# Never enable this flag on a server directly reachable by untrusted clients.
if _bool('NOOT_TRUSTED_HTTPS_PROXY'):
    if not _bool('NOOT_PROXY_HEADER_VERIFIED'):
        raise ImproperlyConfigured('Validate trusted proxy header stripping before enabling SSL forwarding.')
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

# These settings are explicit, so staging cannot silently inherit permissive dev values.
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SESSION_COOKIE_HTTPONLY = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = False
SECURE_HSTS_PRELOAD = False
X_FRAME_OPTIONS = 'DENY'
CSRF_TRUSTED_ORIGINS = [NOOT_PUBLIC_ORIGIN]
# Static assets must be served from STATIC_ROOT by a separate vetted static server.
STATIC_ROOT = BASE_DIR / 'staticfiles'
