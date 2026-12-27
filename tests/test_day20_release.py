"""Standalone safety regression checks for Day 20 release-candidate tooling."""
import json
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from deployment.day20_release import (CRITICAL_FILES, LIVE_GATES, empty_live_gates,
                                     inspect_git, pytest_summary, safe_write_json, summarize,
                                     _is_sensitive_tracked)


def git(root, *args):
    return subprocess.run(['git', '-C', str(root), *args], capture_output=True, text=True, check=True)


@pytest.fixture
def repo(tmp_path):
    git(tmp_path, 'init', '-q')
    git(tmp_path, 'config', 'user.email', 'test@example.com')
    git(tmp_path, 'config', 'user.name', 'Noot Test')
    (tmp_path / 'README.md').write_text('Test', encoding='utf-8')
    git(tmp_path, 'add', 'README.md')
    git(tmp_path, 'commit', '-qm', 'initial')
    return tmp_path


def test_repo_requires_critical_files(repo):
    assert inspect_git(repo)['source_complete'] is False
    assert set(CRITICAL_FILES).issubset(set(inspect_git(repo)['missing_required_tracked_files']))


def test_untracked_asset_is_not_a_release(repo):
    p = repo / CRITICAL_FILES[0]
    p.parent.mkdir(parents=True)
    p.write_text('<svg/>', encoding='utf-8')
    assert CRITICAL_FILES[0] in inspect_git(repo)['missing_required_tracked_files']


def test_uncommitted_staged_files_do_not_count_as_release(repo):
    p = repo / CRITICAL_FILES[0]
    p.parent.mkdir(parents=True)
    p.write_text('<svg/>', encoding='utf-8')
    git(repo, 'add', str(p.relative_to(repo)))
    assert inspect_git(repo)['uncommitted_tracked_changes'] is True


def test_dirty_tracked_source_does_not_count(repo):
    (repo / 'README.md').write_text('Changed', encoding='utf-8')
    assert inspect_git(repo)['uncommitted_tracked_changes'] is True


def test_secret_path_filter():
    assert _is_sensitive_tracked('.env')
    assert _is_sensitive_tracked('.env.production')
    assert _is_sensitive_tracked('db.sqlite3')
    assert _is_sensitive_tracked('secret.pem')
    assert not _is_sensitive_tracked('production.env.example')
    assert not _is_sensitive_tracked('static/noot/stitch/pre20.css')


def test_local_success_does_not_approve_live_release():
    all_local = {name: {'status': 'passed'} for name in (
        'django_check', 'migration_check', 'regression', 'financial_audit',
        'static_assets', 'browser', 'concurrency')}
    result = summarize(all_local, {}, {'source_complete': True})
    assert result['local_verification_complete']
    assert not result['hosted_beta_approved']
    assert not result['public_release_approved']
    assert all(value == 'unverified' for value in result['live_gate_status'].values())


def test_skipped_local_command_is_not_a_pass():
    assert not summarize({'regression': {'status': 'passed'}}, {},
                         {'source_complete': True})['local_verification_complete']


def test_missing_source_blocks_ready():
    result = summarize({}, {}, {'source_complete': False})
    assert not result['source_complete']
    assert not result['hosted_beta_approved']


def test_gates_unverified_by_default():
    value = empty_live_gates()
    assert set(value) == set(LIVE_GATES)
    assert all(item['status'] == 'unverified' and item['evidence'] == '' for item in value.values())


def test_aggregate_test_counts_only():
    results = pytest_summary('bad trace email@example.com\\n597 passed, 33 skipped in 200s')
    assert results == {'passed': 597, 'skipped': 33}
    assert 'email' not in str(results)


def test_safe_write_json(tmp_path):
    path = tmp_path / 'private' / 'out.json'
    safe_write_json(path, {'ok': False})
    assert json.loads(path.read_text(encoding='utf-8')) == {'ok': False}


def test_no_repo_blocks_without_exception(tmp_path):
    result = inspect_git(tmp_path)
    assert not result['git_repository']
    assert not result['source_complete']
