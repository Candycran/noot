"""Read-only repository hygiene checks for a public source release.

This is a precautionary check, not a comprehensive security audit.
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SECRET_NAMES = ('.env', '.noot.env', 'db.sqlite3', 'credentials.json', 'service-account.json')
SCREENSHOTS = ('login.jpg', 'dashboard.jpg', 'dashboard-mobile.jpg', 'income.jpg')


def main() -> int:
    problems = []
    for name in ('README.md', 'SECURITY.md', 'docs/PYTHONANYWHERE_DEPLOYMENT.md'):
        if not (ROOT / name).is_file():
            problems.append(f'Missing document: {name}')
    readme = (ROOT / 'README.md').read_text(encoding='utf-8') if (ROOT / 'README.md').exists() else ''
    for name in SCREENSHOTS:
        rel = f'docs/screenshots/{name}'
        if not (ROOT / rel).is_file() or rel not in readme:
            problems.append(f'Missing/unlinked screenshot: {rel}')
    for layout in ('desktop', 'mobile'):
        p = ROOT / f'templates/live/workspace-{layout}.html'
        if not p.is_file():
            problems.append(f'Missing workspace template: {layout}')
        elif 'View approved Stitch design' in p.read_text(encoding='utf-8'):
            problems.append(f'Development preview link still visible in: {layout}')
    for path in (ROOT / 'noot_improvements',):
        if path.exists():
            problems.append(f'Obsolete patch/export still in source: {path.relative_to(ROOT)}')
    if (ROOT / '.git').is_dir():
        proc = subprocess.run(['git', '-C', str(ROOT), 'ls-files', '-z'], capture_output=True)
        if proc.returncode == 0:
            tracked = [Path(x.decode('utf-8', errors='replace')) for x in proc.stdout.split(b'\x00') if x]
            for path in tracked:
                if not (ROOT / path).exists():
                    continue  # deletion pending in Git index is not a leaked file
                segments = {part.lower() for part in path.parts}
                if any(part in segments for part in ('.venv', 'venv', 'backups', '__pycache__', 'staticfiles')):
                    problems.append(f'Local/generated directory tracked: {path}')
                if path.name.lower() in SECRET_NAMES or re.search(r'(?i)\.(?:sqlite3|db|pem|key|p12)$', path.name):
                    problems.append(f'Potential private file tracked: {path}')
    print('Public source hygiene: ' + ('FAIL' if problems else 'PASS'))
    for problem in problems:
        print(' - ' + problem)
    print('Reminder: this owner backup retains .env, db.sqlite3 and .venv; do not publish the full ZIP.')
    print('Inspect staged changes, historical commits, hosting secrets and rights to design assets before making GitHub public.')
    return 2 if problems else 0


if __name__ == '__main__':
    raise SystemExit(main())
