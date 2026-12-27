"""Read-only Day 20 local beta verification. Never performs deployment or writes to the ledger.

Examples:
    python scripts/day20_verify.py --preflight
    python scripts/day20_verify.py --run-local
    python scripts/day20_verify.py --run-browser
    python scripts/day20_verify.py --run-concurrency
    python scripts/day20_verify.py --report
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
if str(PROJECT) not in sys.path:
    sys.path.insert(0, str(PROJECT))

from deployment.day20_release import (empty_live_gates, inspect_git, pytest_summary,
                                     safe_write_json, summarize)

RESULT = PROJECT / 'test-results' / 'day20'
RUNS = RESULT / 'local-runs.json'
LIVE = RESULT / 'hosted-gates.json'


def read_json(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        value = json.loads(path.read_text(encoding='utf-8'))
    except (ValueError, OSError):
        raise SystemExit(f'Invalid saved evidence file: {path.name}')
    if not isinstance(value, dict):
        raise SystemExit(f'Invalid evidence structure: {path.name}')
    return value


def run_check(key: str, command: list[str], env: dict[str, str]) -> dict:
    print(f'Running {key}: {" ".join(command)}', flush=True)
    before = time.monotonic()
    try:
        completed = subprocess.run(command, cwd=PROJECT, env=env,
                                   capture_output=True, text=True,
                                   encoding='utf-8', errors='replace', check=False)
        code = completed.returncode
        counts = pytest_summary(completed.stdout + '\n' + completed.stderr)
    except OSError:
        code = 127
        counts = {}
    expected_count = {'browser': 30, 'concurrency': 2}
    required_passes = expected_count.get(key)
    count_ok = True
    if required_passes is not None:
        count_ok = (counts.get('passed') == required_passes and
                    counts.get('failed', 0) == 0 and counts.get('skipped', 0) == 0)
    elif key == 'regression':
        count_ok = counts.get('passed', 0) >= 597 and counts.get('failed', 0) == 0
    passed = code == 0 and count_ok
    result = {'status': 'passed' if passed else 'failed',
              'exit_code': code, 'elapsed_seconds': round(time.monotonic() - before, 2),
              'checked_at_utc': datetime.now(timezone.utc).isoformat(), 'counts': counts}
    if not count_ok:
        result['reason'] = 'Expected test counts not confirmed.'
    # Do not persist command output containing tracebacks, emails or financial amounts.
    print(f'{key}: {result["status"].upper()} (exit {code})', flush=True)
    if not passed:
        print('Run the shown command directly to inspect the underlying error or skipped cases.', flush=True)
    return result


def run_group(which: str) -> int:
    source = inspect_git(PROJECT)
    if not source.get('source_complete'):
        print('STOP: required source files are uncommitted, absent, or tracked secrets were detected.')
        print('Missing tracked files:', ', '.join(source.get('missing_required_tracked_files', [])) or 'none')
        print('Tracked changes:', source.get('uncommitted_tracked_changes', False))
        print('Sensitive tracked paths:', ', '.join(source.get('sensitive_paths_tracked', [])) or 'none')
        return 2
    previous = read_json(RUNS)
    saved = previous.get('runs', {}) if previous.get('source_commit') == source['commit'] else {}
    python = sys.executable
    env = dict(os.environ)
    if which == 'local':
        commands = {
            'django_check': [python, 'manage.py', 'check'],
            'migration_check': [python, 'manage.py', 'makemigrations', '--check', '--dry-run'],
            'regression': [python, '-m', 'pytest', '-q'],
            'financial_audit': [python, 'manage.py', 'noot_audit', '--all-users', '--reports'],
            'static_assets': [python, 'scripts/day19_static.py', '--generate-plotly'],
        }
    elif which == 'browser':
        env['NOOT_QA_FILE_DB'] = '1'
        env['NOOT_QA_BROWSER'] = '1'
        commands = {'browser': [python, '-m', 'pytest', '--ds=config.qa_settings',
                                'tests/test_day17_browser.py', '-v', '--tb=short']}
    elif which == 'concurrency':
        env['NOOT_QA_FILE_DB'] = '1'
        commands = {'concurrency': [python, '-m', 'pytest', '--ds=config.qa_settings',
                                    'tests/test_day17_concurrency.py', '-v']}
    else:
        raise ValueError('Unknown verification group')
    failed = False
    for key, command in commands.items():
        result = run_check(key, command, env)
        saved[key] = result
        failed = failed or result['status'] != 'passed'
    # Commit identity prevents showing evidence for an outdated source revision.
    evidence = {'source_commit': source['commit'], 'runs': saved}
    safe_write_json(RUNS, evidence)
    print(f'Aggregate evidence saved locally to {RUNS.relative_to(PROJECT)}')
    return 1 if failed else 0


def main() -> int:
    parser = argparse.ArgumentParser(description='Day 20 local beta gates, never public deployment.')
    options = parser.add_mutually_exclusive_group(required=True)
    options.add_argument('--preflight', action='store_true')
    options.add_argument('--run-local', action='store_true')
    options.add_argument('--run-browser', action='store_true')
    options.add_argument('--run-concurrency', action='store_true')
    options.add_argument('--report', action='store_true')
    args = parser.parse_args()
    source = inspect_git(PROJECT)
    if args.preflight:
        safe = {k: v for k, v in source.items() if k != 'required_file_sha256'}
        print(json.dumps(safe, indent=2))
        if source.get('source_complete'):
            print('SOURCE PREFLIGHT: PASS (does not authorize hosting)')
            return 0
        print('SOURCE PREFLIGHT: FAIL. Correct Git before beta verification.')
        return 2
    if args.run_local:
        return run_group('local')
    if args.run_browser:
        return run_group('browser')
    if args.run_concurrency:
        return run_group('concurrency')
    evidence = read_json(RUNS)
    runs = evidence.get('runs', {}) if evidence.get('source_commit') == source.get('commit') else {}
    if not LIVE.exists():
        safe_write_json(LIVE, empty_live_gates())
    live = read_json(LIVE)
    report = {'commit': source.get('commit'), 'branch': source.get('branch'),
              'source_manifest': source.get('required_file_sha256', {}),
              'local_gate_results': runs,
              'readiness': summarize(runs, live, source)}
    safe_write_json(RESULT / 'release-candidate-report.json', report)
    print(json.dumps(report['readiness'], indent=2))
    print('Report written to test-results/day20/release-candidate-report.json')
    print('Hosted beta approval remains pending independent operational verification.')
    return 0 if source.get('source_complete') and report['readiness']['local_verification_complete'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
