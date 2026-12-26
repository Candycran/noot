"""Standalone recovery tests: disposable SQLite fixtures only, no Django required."""
from pathlib import Path
from contextlib import closing
import sqlite3
import pytest

from scripts.day18_backup_restore import backup_and_verify, RecoveryError, _snapshot_details


def fixture_db(folder: Path, *, wal=False) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    src = folder / 'source.sqlite3'
    with closing(sqlite3.connect(src)) as con:
        con.execute('PRAGMA foreign_keys=ON')
        if wal:
            con.execute('PRAGMA journal_mode=WAL')
        con.execute('CREATE TABLE parent(id INTEGER PRIMARY KEY, label TEXT)')
        con.execute('CREATE TABLE child(id INTEGER PRIMARY KEY, parent_id INTEGER REFERENCES parent(id))')
        con.executemany('INSERT INTO parent VALUES(?, ?)', [(i, f'row {i}') for i in range(1, 13)])
        con.executemany('INSERT INTO child VALUES(?, ?)', [(i, i) for i in range(1, 13)])
        con.commit()
    return src


def test_backup_and_isolated_restore(tmp_path):
    source = fixture_db(tmp_path / 'app')
    result = backup_and_verify(source, tmp_path / 'private')
    assert result['restore_verified'] and result['table_count'] == 2
    assert result['record_count'] == 24
    assert Path(result['backup_path']).is_file()
    assert len(result['sha256']) == 64


def test_backup_does_not_modify_source(tmp_path):
    source = fixture_db(tmp_path / 'app')
    before = source.read_bytes()
    backup_and_verify(source, tmp_path / 'outside')
    assert source.read_bytes() == before


def test_wal_mode(tmp_path):
    source = fixture_db(tmp_path / 'app', wal=True)
    result = backup_and_verify(source, tmp_path / 'elsewhere')
    assert result['record_count'] == 24


def test_unique_non_overwriting_snapshots(tmp_path):
    source = fixture_db(tmp_path / 'app')
    one = backup_and_verify(source, tmp_path / 'elsewhere')
    two = backup_and_verify(source, tmp_path / 'elsewhere')
    assert one['backup_path'] != two['backup_path']
    assert Path(one['backup_path']).is_file()


def test_reject_backup_inside_application_directory(tmp_path):
    source = fixture_db(tmp_path / 'app')
    with pytest.raises(RecoveryError, match='outside'):
        backup_and_verify(source, tmp_path / 'app' / 'backups')


def test_reject_missing_database(tmp_path):
    with pytest.raises(FileNotFoundError):
        backup_and_verify(tmp_path / 'missing.sqlite3', tmp_path / 'outside')


def test_reject_corrupt_sqlite(tmp_path):
    source = tmp_path / 'corrupt.sqlite3'
    source.write_bytes(b'not actually a SQLite database')
    with pytest.raises((sqlite3.DatabaseError, RecoveryError)):
        backup_and_verify(source, tmp_path / 'outside')


def test_snapshot_detects_fk_violations(tmp_path):
    source = fixture_db(tmp_path / 'app')
    with closing(sqlite3.connect(source)) as db:
        db.execute('PRAGMA foreign_keys=OFF')
        db.execute('INSERT INTO child(id, parent_id) VALUES(123, 9999)')
        db.commit()
    with pytest.raises(RecoveryError, match='foreign_key_check'):
        _snapshot_details(source)


def test_recovery_does_not_expose_content_in_result(tmp_path):
    source = fixture_db(tmp_path / 'app')
    result = backup_and_verify(source, tmp_path / 'outside')
    assert 'row 1' not in repr(result)
    assert 'table_count' in result and 'restore_verified' in result
