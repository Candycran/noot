"""Noot Day 19 read-only configuration review, not live production approval.

    python scripts/day19_preflight.py
    DJANGO_SETTINGS_MODULE=config.production python scripts/day19_preflight.py --strict

Never outputs private environment variables, credentials or financial records.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
if str(PROJECT) not in sys.path:
    sys.path.insert(0, str(PROJECT))

from deployment.gates import inspection


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--strict', action='store_true', help='Nonzero exit if configuration checks fail.')
    args = parser.parse_args()
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
    from django.conf import settings
    result = inspection(settings, module_name=os.environ['DJANGO_SETTINGS_MODULE'],
                        approvals={'reviewed': os.getenv('NOOT_RELEASE_CHECKLIST_REVIEWED') == 'true'})
    print(json.dumps(result, indent=2))
    if not result['configuration_ready']:
        print('CONFIGURATION NOT READY: this is not approval to deploy.')
        return 2 if args.strict else 0
    print('CONFIGURATION CHECKS PASSED; live operations and beta approval remain unverified.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
