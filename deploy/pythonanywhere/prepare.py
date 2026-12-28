"""Create a private PythonAnywhere configuration for Noot, without modifying Django code.

Run on PythonAnywhere only. No credentials are printed or transmitted by this script.
"""
from __future__ import annotations

import argparse
from contextlib import closing
from getpass import getpass
import os
from pathlib import Path
import re
import secrets
import sqlite3
import sys
import tempfile

REPO = Path(__file__).resolve().parents[2]
ENV_FILE = Path.home() / '.noot.env'
DB_DIR = Path.home() / 'noot_data'


def account_domain(username: str, region: str) -> str:
    if not re.fullmatch(r'[a-z][a-z0-9-]{2,30}', username):
        raise ValueError('Use your actual PythonAnywhere username (lowercase letters, digits, hyphens).')
    if region not in {'us', 'eu'}:
        raise ValueError('Region must be us or eu.')
    return f'{username}.pythonanywhere.com' if region == 'us' else f'{username}.eu.pythonanywhere.com'


def _linux_host_only() -> None:
    if not sys.platform.startswith('linux'):
        raise SystemExit('Run this setup only in your PythonAnywhere Bash console, not Windows PowerShell.')
    if REPO != Path.home() / 'noot' or not (REPO / 'manage.py').is_file():
        raise SystemExit('First clone the Noot GitHub repository into ~/noot on PythonAnywhere.')


def _write_new_secret_file(path: Path, content: str) -> None:
    descriptor = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, 'w', encoding='utf-8') as target:
        target.write(content)
    path.chmod(0o600)


def _check_gmail(address: str, password: str) -> None:
    if not re.fullmatch(r'[a-zA-Z0-9._%+\-]+@(gmail\.com|googlemail\.com)', address):
        raise ValueError('Use the full Gmail address for SMTP. No other SMTP provider was configured.')
    if not re.fullmatch(r'[a-zA-Z0-9]{16}', password.replace(' ', '')):
        raise ValueError('Enter the 16-character Gmail app password, not your regular Google password.')


def prepare() -> None:
    _linux_host_only()
    if ENV_FILE.exists():
        raise SystemExit('Private configuration already exists. No file was replaced.')
    username = input('PythonAnywhere username (from your account page): ').strip().lower()
    region = input('Account region [us/eu], default us: ').strip().lower() or 'us'
    domain = account_domain(username, region)
    if Path.home().name.lower() != username:
        raise SystemExit('Username does not match your PythonAnywhere home directory. Stopped.')
    print('Planned site: https://' + domain)
    print('Gmail must have 2-Step Verification and an available app password.')
    address = input('Gmail address used to send password-reset emails: ').strip().lower()
    app_password = getpass('Gmail 16-character APP PASSWORD (input hidden): ').replace(' ', '')
    _check_gmail(address, app_password)
    if input('Type CREATE to save the private configuration: ').strip() != 'CREATE':
        raise SystemExit('No configuration was written.')
    DB_DIR.mkdir(mode=0o700, exist_ok=True)
    DB_DIR.chmod(0o700)
    # Keep the storage review flag OFF until the explicit, separate review step.
    values = {
        'DJANGO_SETTINGS_MODULE': 'config.production',
        'DJANGO_DEBUG': 'False',
        'DJANGO_SECRET_KEY': secrets.token_urlsafe(64),
        'DJANGO_ALLOWED_HOSTS': domain,
        'NOOT_PUBLIC_ORIGIN': 'https://' + domain,
        'NOOT_ALLOW_REGISTRATION': 'False',
        'NOOT_ENABLE_PREVIEW': 'False',
        'NOOT_EMAIL_HOST': 'smtp.gmail.com',
        'NOOT_EMAIL_PORT': '587',
        'NOOT_EMAIL_USER': address,
        'NOOT_EMAIL_PASSWORD': app_password,
        'NOOT_FROM_EMAIL': address,
        'NOOT_PRODUCTION_DB_REVIEWED': 'False',
        'NOOT_SQLITE_PATH': str(DB_DIR / 'noot_beta.sqlite3'),
        'NOOT_TRUSTED_HTTPS_PROXY': 'False',
        'NOOT_PROXY_HEADER_VERIFIED': 'False',
        'NOOT_RELEASE_CHECKLIST_REVIEWED': 'false',
    }
    for value in values.values():
        if '\n' in value or '\r' in value:
            raise SystemExit('Invalid configuration input.')
    _write_new_secret_file(ENV_FILE, ''.join(f'{k}={v}\n' for k, v in values.items()))
    print('Private config saved at ~/.noot.env (mode 600). Secrets NOT displayed.')
    print('Public account registration is CLOSED. Storage review must be completed next.')


def storage_review() -> None:
    _linux_host_only()
    if not ENV_FILE.is_file():
        raise SystemExit('Run prepare.py first.')
    text = ENV_FILE.read_text(encoding='utf-8')
    if 'NOOT_PRODUCTION_DB_REVIEWED=False\n' not in text:
        raise SystemExit('Storage flag is not in the expected state. No changes made.')
    if not DB_DIR.is_dir() or DB_DIR.resolve().is_relative_to(REPO.resolve()):
        raise SystemExit('Storage directory missing or incorrectly located.')
    if DB_DIR.stat().st_mode & 0o077:
        raise SystemExit('Storage directory is not private; expected mode 700.')
    # This checks only SQLite write/backup/recovery on the selected file system,
    # not persistence after host restart or an off-host recovery rehearsal.
    with tempfile.TemporaryDirectory(dir=DB_DIR) as temp:
        trial = Path(temp) / 'trial.sqlite3'
        copy = Path(temp) / 'copy.sqlite3'
        # sqlite3 connection context managers commit/rollback transactions, but
        # DO NOT close the connection. Explicitly close all handles before the
        # TemporaryDirectory cleans up files, especially on hosted storage.
        with closing(sqlite3.connect(trial)) as source:
            with source:
                source.execute('CREATE TABLE smoke (value TEXT NOT NULL)')
                source.execute('INSERT INTO smoke VALUES (?)', ('test',))
            with closing(sqlite3.connect(copy)) as backup:
                source.backup(backup)
        with closing(sqlite3.connect(copy)) as restored:
            if restored.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
                raise SystemExit('Local SQLite backup integrity check failed.')
            if restored.execute('SELECT value FROM smoke').fetchone()[0] != 'test':
                raise SystemExit('Local SQLite backup restore check failed.')
    print('Single-worker SQLite write and local backup/restore probe: PASS.')
    print('Still NOT verified: host restart persistence, off-device encrypted backups,')
    print('external beta security, capacity, and recovery after host failure.')
    print('Use this only for your own PRIVATE technical preview, not public financial users.')
    if input('Type PRIVATE-PREVIEW-ONLY to acknowledge these limitations: ').strip() != 'PRIVATE-PREVIEW-ONLY':
        raise SystemExit('Storage review not acknowledged. No configuration changed.')
    replacement = text.replace('NOOT_PRODUCTION_DB_REVIEWED=False\n', 'NOOT_PRODUCTION_DB_REVIEWED=True\n', 1)
    # Atomic write; retain restrictive permissions. Caller owns private ~/.noot.env.
    temporary = ENV_FILE.with_name('.noot.env.tmp')
    try:
        _write_new_secret_file(temporary, replacement)
        os.replace(temporary, ENV_FILE)
    finally:
        if temporary.exists():
            temporary.unlink()
    print('Private preview storage review recorded. Public release is NOT approved.')


def main() -> None:
    parser = argparse.ArgumentParser(description='Prepare private PythonAnywhere settings for Noot.')
    parser.add_argument('--review-storage', action='store_true')
    args = parser.parse_args()
    storage_review() if args.review_storage else prepare()


if __name__ == '__main__':
    main()
