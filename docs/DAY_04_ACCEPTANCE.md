# Day 4 acceptance gate

## Local verification (all pending)

- Python 3.12 environment exists; dependency install and pip check succeed.
- Generated accounts/0001_initial.py references custom email user; migrate succeeds before any financial tables are introduced.
- `manage.py check` passes; `makemigrations --check --dry-run` reports no changes.
- All three foundation tests pass; pip-audit findings are investigated (no known unresolved critical/high issues in the selected dependencies).
- Local dashboard loads with no fictional balances or external CDN requests; preview routes show explicitly unavailable functionality; unknown preview route returns 404.
- Desktop and responsive widths 320/390/768/1280/1440: no horizontal page overflow, More menu works, all navigation reachable, tab focus visible, no misleading action buttons. Font fallbacks and provisional logo documented; full UI fidelity deferred to Days 13–16.
- .env, database and virtual environment ignored. Git repository private; first commit and push confirmed.

Provide `python --version` from venv, migration/check/test output, pip-audit result, responsive screenshots, git status and short commit ID. Do not provide .env contents, database, access tokens or passwords. Day 4 remains open until evidence is reviewed. The 67 Day 2 scenarios are specifications, not executed results.
