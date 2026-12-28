"""Noot Day 21 acceptance CLI. Safe anonymous GETs and read-only host inspection.

Examples (Windows, from Noot project folder):
  python scripts/day21_verify.py --public
  python scripts/day21_verify.py --fingerprints
  python scripts/day21_verify.py --matrix

Examples (PythonAnywhere Bash, inside ~/noot):
  python scripts/day21_verify.py --host
  python scripts/day21_verify.py --fingerprints
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from deployment.day21_release import file_fingerprints, host_checks, public_checks, summarize_manual


def render(value: dict) -> None:
    print(json.dumps(value, indent=2, sort_keys=True))


def main() -> int:
    parser = argparse.ArgumentParser(description='Read-only Day 21 verification. Never opens registration.')
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--public', action='store_true', help='Probe anonymous live HTTPS from laptop.')
    mode.add_argument('--host', action='store_true', help='Inspect server without printing credentials/data.')
    mode.add_argument('--fingerprints', action='store_true', help='Print source file fingerprints.')
    mode.add_argument('--matrix', action='store_true', help='Summarize human-entered acceptance matrix.')
    args = parser.parse_args()
    if args.fingerprints:
        render({'fingerprints': file_fingerprints(ROOT)})
        return 0
    if args.public:
        value = public_checks()
        render(value)
        return 0 if all(s == 'passed' for s in value['checks'].values()) else 2
    if args.host:
        env_file = Path.home() / '.noot.env'
        if not env_file.is_file():
            print('Private configuration missing; stop. Do not generate/overwrite it here.')
            return 2
        from dotenv import load_dotenv
        def loader():
            load_dotenv(env_file, override=True)
            import os
            os.environ['DJANGO_SETTINGS_MODULE'] = 'config.production'
        value = host_checks(ROOT, Path.home(), loader)
        render(value)
        return 0 if all(s == 'passed' for s in value['checks'].values()) else 2
    path = ROOT / 'docs/DAY_21_ACCEPTANCE_MATRIX.csv'
    if not path.is_file():
        print('Acceptance matrix file missing.')
        return 2
    with path.open(encoding='utf-8', newline='') as f:
        rows = list(csv.DictReader(f))
    value = summarize_manual(rows)
    render(value)
    return 0 if not value['incomplete'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
