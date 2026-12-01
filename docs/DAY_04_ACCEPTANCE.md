# Day 4 acceptance gate

## Local verification (all pending)

- Python 3.12 environment exists; dependency install and pip check succeed.
- Generated accounts/0001_initial.py references custom email user; migrate succeeds before any financial tables are introduced.
- `manage.py check` passes; `makemigrations --check --dry-run` reports no changes.
- All three foundation tests pass; pip-audit findings are investigated (no known unresolved critical/high issues in the selected dependencies).
- Local dashboard matches Stitch with visibly labelled fictional balances in development only. All 24 exported layouts load; no external JavaScript; finance and authentication submissions unavailable; unknown preview route returns 404. Google Fonts and Material Symbols are permitted only on preview responses.
- Desktop and responsive widths 320/390/768/1280/1440: no horizontal page overflow, More menu works, all navigation reachable, tab focus visible, no misleading action buttons. Compare layout against Stitch now; verify approved typography and logo; no generic substitute shell. Full financial binding remains scheduled for Days 13–16.
- .env, database and virtual environment ignored. Git repository private; first commit and push confirmed.

Provide `python --version` from venv, migration/check/test output, pip-audit result, responsive screenshots, git status and short commit ID. Do not provide .env contents, database, access tokens or passwords. Day 4 remains open until evidence is reviewed. The 67 Day 2 scenarios are specifications, not executed results.
