"""Generate local Plotly distribution from the installed package and inspect assets.

The generated vendor file is deliberately ignored by Git. No internet/CDN
script and no runtime secret is used. Run before collectstatic.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

PROJECT = Path(__file__).resolve().parent.parent
if str(PROJECT) not in sys.path:
    sys.path.insert(0, str(PROJECT))
SRC = PROJECT / 'static'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--generate-plotly', action='store_true', help='Generate local asset from installed Plotly.')
    args = parser.parse_args()
    if args.generate_plotly:
        from plotly.offline import get_plotlyjs
        destination = SRC / 'noot/vendor/plotly.min.js'
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(get_plotlyjs(), encoding='utf-8')
        print('Locally installed Plotly JS asset generated.')
    from deployment.gates import inspect_assets
    assets = inspect_assets(SRC)
    for asset, exists in assets.items():
        print(('OK  ' if exists else 'MISSING  ') + asset)
    if not all(assets.values()):
        print('STATIC PRECHECK: FAIL')
        return 2
    print('STATIC PRECHECK: PASS (not proof of deployed static serving).')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
