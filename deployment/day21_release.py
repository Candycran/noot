"""Day 21 final hosted acceptance checks. Read-only: no app writes or public release toggles.

All output is limited to status/metadata. Never export secrets, user profiles or financial entries.
"""
from __future__ import annotations

from hashlib import sha256
import json
import os
from pathlib import Path
import ssl
import stat
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

ORIGIN = "https://nootfinance.pythonanywhere.com"
CORE_PATHS = (
    "config/settings.py", "config/production.py", "config/urls.py",
    "deploy/pythonanywhere/prepare.py", "deploy/pythonanywhere/manage_private.py",
    "journal/services.py", "targets/forms.py", "targets/validation.py",
    "templates/live/auth-desktop.html", "templates/live/workspace-desktop.html",
    "static/noot/stitch/pre20.css", "static/noot/stitch/pre20.js",
    "deployment/day20_release.py",
)
# Do not automatically enroll users or assert broad public-release readiness.
PROHIBITED_AUTO_APPROVAL = ("public_release_approved", "external_financial_users_approved")


def file_fingerprints(root: Path) -> dict:
    root = Path(root)
    entries = {}
    for name in CORE_PATHS:
        path = root / name
        entries[name] = sha256(path.read_bytes()).hexdigest()[:16] if path.is_file() else None
    return entries


def _validate_origin(origin: str) -> str:
    parsed = urlsplit(origin)
    if (parsed.scheme != "https" or parsed.netloc != "nootfinance.pythonanywhere.com"
            or parsed.path not in ("", "/") or parsed.query or parsed.fragment):
        raise ValueError("Only Noot's expected HTTPS host can be probed by this script.")
    return ORIGIN


def _fetch(url: str, *, max_bytes: int = 8192, timeout: int = 12) -> dict:
    """GET one public URL with normal TLS verification, never credentials."""
    req = Request(url, headers={"User-Agent": "Noot-Day21-SafeAcceptance/1.0"})
    with urlopen(req, timeout=timeout, context=ssl.create_default_context()) as response:
        return {
            "status": response.status,
            "final_url": response.geturl(),
            "type": response.headers.get("Content-Type", "").lower(),
            "cache": response.headers.get("Cache-Control", "").lower(),
            "hsts": bool(response.headers.get("Strict-Transport-Security")),
            "nosniff": response.headers.get("X-Content-Type-Options", "").lower() == "nosniff",
            "frame_denied": response.headers.get("X-Frame-Options", "").lower() in ("deny", "sameorigin"),
            "body": response.read(max_bytes),
        }


def public_checks(origin: str = ORIGIN, fetch=None) -> dict:
    """Public, anonymous reads only. Nothing submits forms or touches financial records."""
    origin = _validate_origin(origin)
    fetch = fetch or _fetch
    checks = {}
    detail = {}
    cases = (
        ("health", "/health/"),
        ("login", "/login/"),
        ("anonymous_home", "/"),
        ("static_css", "/static/noot/stitch/live.css"),
        ("static_js", "/static/noot/stitch/live.js"),
    )
    for key, path in cases:
        try:
            response = fetch(origin + path)
            status = response["status"]
            final_url = response["final_url"]
            content_type = response["type"]
            good_tls = urlsplit(final_url).scheme == "https"
            if key == "health":
                try:
                    decoded = json.loads(response["body"].decode("utf-8"))
                except (ValueError, UnicodeDecodeError):
                    decoded = None
                ok = (status == 200 and good_tls and decoded == {"status": "ok"}
                      and "no-store" in response["cache"])
            elif key == "anonymous_home":
                ok = (status == 200 and good_tls
                      and urlsplit(final_url).path.startswith("/login/"))
            elif key == "login":
                ok = status == 200 and good_tls and "text/html" in content_type
            elif key == "static_css":
                ok = status == 200 and good_tls and "css" in content_type
            else:
                ok = status == 200 and good_tls and ("javascript" in content_type or "ecmascript" in content_type)
            checks[key] = "passed" if ok else "failed"
            # No response body, cookies, tokens, user details or URLs with query strings.
            detail[key] = {"http_status": status, "https": good_tls}
            if key == "login":
                checks["login_hsts_header"] = "passed" if response["hsts"] else "needs_review"
                checks["login_nosniff_header"] = "passed" if response["nosniff"] else "needs_review"
                checks["login_frame_header"] = "passed" if response["frame_denied"] else "needs_review"
        except Exception as exc:
            # Exception names only; don't include URLs, query strings or server error bodies.
            checks[key] = "failed"
            detail[key] = {"error_type": type(exc).__name__}
    return {"checks": checks, "details": detail,
            "public_release_approved": False,
            "note": "Anonymous HTTP checks cannot establish privacy, backup recovery or public release safety."}


def host_checks(root: Path, home: Path, env_loader=None) -> dict:
    """Safe single-worker read-only hosted checks with secrets never displayed."""
    import django
    from django.conf import settings
    from django.db import connections
    if env_loader is not None:
        env_loader()
    django.setup()
    checks = {}
    private = Path(home) / '.noot.env'
    database = Path(str(settings.DATABASES["default"]["NAME"]))
    checks['private_env_exists'] = private.is_file()
    checks['private_env_permissions'] = bool(private.is_file() and not
        (stat.S_IMODE(private.stat().st_mode) & 0o077))
    checks['production_settings'] = os.getenv('DJANGO_SETTINGS_MODULE') == 'config.production'
    checks['registration_closed'] = not settings.NOOT_ALLOW_REGISTRATION
    checks['debug_disabled'] = not settings.DEBUG
    checks['session_cookie_secure'] = bool(settings.SESSION_COOKIE_SECURE)
    checks['csrf_cookie_secure'] = bool(settings.CSRF_COOKIE_SECURE)
    checks['ssl_redirect'] = bool(settings.SECURE_SSL_REDIRECT)
    checks['database_file_exists'] = database.is_file()
    checks['database_outside_checkout'] = database.is_absolute() and root.resolve() not in database.resolve().parents
    checks['database_directory_private'] = bool(database.parent.is_dir() and not
        (stat.S_IMODE(database.parent.stat().st_mode) & 0o077))
    checks['static_css_present'] = (root / 'staticfiles/noot/stitch/live.css').is_file()
    checks['static_js_present'] = (root / 'staticfiles/noot/stitch/live.js').is_file()
    checks['static_plotly_present'] = (root / 'staticfiles/noot/vendor/plotly.min.js').is_file()
    try:
        with connections['default'].cursor() as cursor:
            cursor.execute('SELECT 1')
            checks['database_readable'] = cursor.fetchone()[0] == 1
    except Exception:
        checks['database_readable'] = False
    return {"checks": {name: "passed" if flag else "failed" for name, flag in checks.items()},
            "public_release_approved": False,
            "note": "Host checks do not test encrypted off-host backups, email delivery or multi-user isolation."}


def summarize_manual(rows: list[dict]) -> dict:
    """Summarize owner-entered checklist without granting permission to go public."""
    statuses = {r.get('gate', ''): r.get('status', 'not_run').strip().lower() for r in rows}
    valid = {'not_run', 'passed', 'failed', 'blocked'}
    if not statuses or any(status not in valid for status in statuses.values()):
        raise ValueError('Invalid acceptance matrix statuses.')
    return {
        'counts': {s: list(statuses.values()).count(s) for s in sorted(valid)},
        'incomplete': sorted(k for k, v in statuses.items() if v != 'passed'),
        'hosted_private_preview_review_complete': all(v == 'passed' for v in statuses.values()),
        'public_release_approved': False,
        'note': 'A checklist is self-reported evidence, not authorization for public financial users.'
    }
