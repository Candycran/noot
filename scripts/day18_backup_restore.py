"""Day 18: create and verify a SQLite online snapshot, then restore to isolation.

Never overwrites the source database or restores into it.  Requires no Django.
Usage: python scripts/day18_backup_restore.py --source db.sqlite3
"""
from __future__ import annotations

import argparse
from contextlib import closing
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import sqlite3
import tempfile
from uuid import uuid4


class RecoveryError(RuntimeError):
    pass


def _file_hash(filename: Path) -> str:
    h = sha256()
    with filename.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def _snapshot_details(filename: Path) -> dict:
    if not filename.is_file():
        raise RecoveryError('Snapshot file is missing.')
    with closing(sqlite3.connect(filename.as_uri() + '?mode=ro', uri=True, timeout=15)) as db:
        db.execute('PRAGMA busy_timeout=15000')
        integrity = db.execute('PRAGMA integrity_check').fetchall()
        if integrity != [('ok',)]:
            raise RecoveryError('SQLite integrity_check failed.')
        fk_error = db.execute('PRAGMA foreign_key_check').fetchone()
        if fk_error is not None:
            raise RecoveryError('SQLite foreign_key_check failed.')
        names = [row[0] for row in db.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
        counts = {}
        for name in names:
            quoted = '"' + name.replace('"', '""') + '"'
            counts[name] = db.execute(f'SELECT COUNT(*) FROM {quoted}').fetchone()[0]
        return {'tables': counts, 'row_total': sum(counts.values())}


def backup_and_verify(source: str | Path, backup_dir: str | Path) -> dict:
    source = Path(source).expanduser().resolve(strict=True)
    backup_dir = Path(backup_dir).expanduser().resolve()
    if not source.is_file() or source.suffix.lower() not in ('.sqlite3', '.db', '.sqlite'):
        raise RecoveryError('Choose an existing SQLite database file.')
    if backup_dir == source.parent or source.parent in backup_dir.parents:
        raise RecoveryError('Backups must be placed outside the application/database directory.')
    if source == backup_dir:
        raise RecoveryError('Source and destination must differ.')
    backup_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    final = backup_dir / f'noot-{stamp}-{uuid4().hex[:10]}.sqlite3'
    pending = backup_dir / (final.name + '.pending')
    if pending.exists() or final.exists():
        raise RecoveryError('Backup file name already exists.')
    try:
        # SQLite's backup API takes a consistent snapshot even in WAL mode.
        with closing(sqlite3.connect(source.as_uri() + '?mode=ro', uri=True, timeout=20)) as original:
            original.execute('PRAGMA busy_timeout=20000')
            with closing(sqlite3.connect(pending)) as destination:
                original.backup(destination, pages=256, sleep=0.1)
                destination.commit()
        _snapshot_details(pending)
        os.chmod(pending, 0o600)
        os.replace(pending, final)
        backup_hash = _file_hash(final)
        before = _snapshot_details(final)
        with tempfile.TemporaryDirectory(prefix='noot-day18-restore-') as temporary:
            restored = Path(temporary) / 'restored.sqlite3'
            # An isolated restore. Never replace db.sqlite3 or the live database.
            shutil.copyfile(final, restored)
            if backup_hash != _file_hash(restored):
                raise RecoveryError('Restored file digest does not match backup.')
            after = _snapshot_details(restored)
            if before != after:
                raise RecoveryError('Restored database record counts differ.')
        return {
            'backup_path': str(final),
            'sha256': backup_hash,
            'table_count': len(before['tables']),
            'record_count': before['row_total'],
            'restore_verified': True,
            'source_unchanged_by_tool': True,
            'note': 'SQLite structural/foreign-key integrity and isolated byte-for-byte restore verified. Run noot_audit for financial semantics.',
        }
    finally:
        if pending.exists():
            pending.unlink()


def main() -> int:
    parser = argparse.ArgumentParser(description='Verify a non-destructive Noot SQLite backup and isolated restore.')
    parser.add_argument('--source', type=Path, default=Path('db.sqlite3'))
    parser.add_argument('--backup-dir', type=Path, default=Path.home() / 'Noot-Backups')
    args = parser.parse_args()
    try:
        result = backup_and_verify(args.source, args.backup_dir)
    except (OSError, sqlite3.Error, RecoveryError) as exc:
        print('RECOVERY CHECK FAILED:', str(exc))
        return 2
    # No user emails, financial descriptions, or transaction rows are printed.
    print(json.dumps(result, indent=2))
    print('BACKUP/ISOLATED RESTORE: PASS')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
