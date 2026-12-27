"""Day 20 read-only source and controlled-beta evidence checks.

This module never authenticates users, posts financial events, opens a beta,
changes Django settings, or declares live deployment ready from local tests.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
from pathlib import Path

CRITICAL_FILES = (
    'static/noot/brand/noot-collapse-mark.svg',
    'static/noot/stitch/auth-polish.css',
    'static/noot/stitch/pre20.css',
    'static/noot/stitch/pre20.js',
    'targets/forms.py',
    'targets/validation.py',
)

RELEASE_FILES = CRITICAL_FILES + (
    'config/production.py',
    'deployment/gates.py',
    '.github/workflows/noot-ci.yml',
    'scripts/day18_backup_restore.py',
    'scripts/day19_preflight.py',
    'tests/test_day17_browser.py',
    'tests/test_day17_concurrency.py',
    'tests/test_pre20_reconciliation.py',
    'tests/test_pre20_history_labels.py',
    'deployment/day20_release.py',
    'scripts/day20_verify.py',
    'tests/test_day20_release.py',
    'docs/DAY_20_CONTROLLED_BETA.md',
)

# These cannot be verified by a developer-laptop test suite.
LIVE_GATES = (
    'reviewed_staging_host_and_private_beta_access',
    'real_https_certificate_redirect_and_proxy_headers',
    'production_settings_check_deploy',
    'secure_cookies_csrf_and_host_header_probe',
    'staging_static_assets_and_plots',
    'staging_password_reset_email_delivery',
    'persistent_host_volume_reboot_test',
    'encrypted_off_host_backup_and_isolated_restore',
    'production_like_concurrency_and_response_time',
    'hosted_login_financial_journey_and_logout',
    'external_mobile_keyboard_and_screen_reader_review',
    'restricted_registration_and_privacy_review',
    'monitoring_incident_and_rollback_rehearsal',
    'owner_signoff_no_critical_or_high_severity_defects',
)


def _git(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(['git', '-C', str(root), *args], capture_output=True,
                          text=True, encoding='utf-8', errors='replace', check=False)


def _is_sensitive_tracked(path: str) -> bool:
    name = Path(path).name.lower()
    if name in ('.env.example', 'production.env.example') or name.endswith('.env.example'):
        return False
    if name == '.env' or name.startswith('.env.') or name.endswith(('.sqlite3', '.db', '.pem', '.key', '.p12', '.pfx')):
        return True
    if name in ('db.sqlite3', 'id_rsa', 'id_ed25519'):
        return True
    return False


def inspect_git(root: Path) -> dict:
    """Inspect staged/committed project completeness, without reading secrets."""
    root = Path(root).resolve()
    rev = _git(root, 'rev-parse', '--show-toplevel')
    if rev.returncode:
        return {'git_repository': False, 'source_complete': False,
                'problem': 'Not a Git checkout; cannot verify the release candidate.'}
    root = Path(rev.stdout.strip()).resolve()
    tracked = _git(root, 'ls-files', '-z')
    if tracked.returncode:
        return {'git_repository': True, 'source_complete': False,
                'problem': 'Unable to inspect tracked files.'}
    tracked_names = set(filter(None, tracked.stdout.split('\0')))
    missing = [name for name in RELEASE_FILES if name not in tracked_names or
               not (root / name).is_file() or (root / name).stat().st_size == 0]
    suspicious = sorted(name for name in tracked_names if _is_sensitive_tracked(name))
    staged = _git(root, 'diff', '--cached', '--quiet')
    unstaged = _git(root, 'diff', '--quiet')
    head = _git(root, 'rev-parse', 'HEAD')
    branch = _git(root, 'branch', '--show-current')
    clean = staged.returncode == 0 and unstaged.returncode == 0
    hashes = {}
    for name in RELEASE_FILES:
        if name not in missing:
            hashes[name] = hashlib.sha256((root / name).read_bytes()).hexdigest()
    return {
        'git_repository': True,
        'branch': branch.stdout.strip() if branch.returncode == 0 else '',
        'commit': head.stdout.strip() if head.returncode == 0 else '',
        'uncommitted_tracked_changes': not clean,
        'missing_required_tracked_files': missing,
        'sensitive_paths_tracked': suspicious,
        'required_file_sha256': hashes,
        'source_complete': not missing and not suspicious and clean and head.returncode == 0,
    }


def empty_live_gates() -> dict:
    return {key: {'status': 'unverified', 'evidence': ''} for key in LIVE_GATES}


def summarize(local_runs: dict | None, live_gates: dict | None,
              source: dict) -> dict:
    """Never interpret unspecified or self-reported evidence as live verification."""
    local_runs = local_runs or {}
    live_gates = live_gates or {}
    required_local = ('django_check', 'migration_check', 'regression',
                      'financial_audit', 'static_assets', 'browser', 'concurrency')
    local_passed = all(local_runs.get(k, {}).get('status') == 'passed' for k in required_local)
    # A local tool cannot verify HTTPS, backup operations, beta authorization, or owner approval.
    return {
        'source_complete': bool(source.get('source_complete')),
        'local_verification_complete': local_passed,
        'local_missing': [k for k in required_local if local_runs.get(k, {}).get('status') != 'passed'],
        'live_gate_status': {key: live_gates.get(key, {'status': 'unverified'}).get('status', 'unverified')
                             for key in LIVE_GATES},
        'hosted_beta_approved': False,
        'public_release_approved': False,
        'note': ('Local tests and recorded evidence alone cannot certify hosted security, '
                 'recovery or beta release. Owner must review operational evidence.'),
    }


def safe_write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + '\n', encoding='utf-8')


def pytest_summary(output: str) -> dict:
    """Return only aggregate test counts; discard captured test output."""
    result: dict[str, int] = {}
    # pytest format: "597 passed, 33 skipped in 261.52s".
    for value, label in re.findall(r'(\d+)\s+(passed|failed|skipped|error|errors)', output[-6000:]):
        result[label] = int(value)
    return result
