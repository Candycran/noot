# Noot V1 | Day 20: Controlled beta verification

**Purpose:** Prepare a reproducible release candidate from the accepted, committed
pre-Day-20 branch; obtain local test evidence; document the remaining live-host checks.
**Not included:** Automatic public deployment, SMTP provisioning, DNS setup, real user
invitation, database conversion, speculative pass marks or changes to financial engines.

## Starting evidence (provided by project owner, 27 December 2026)

- Pre-Day-20 branch `fix/pre-day20-outstanding-issues` was merged and pushed to `main`
  at `dec6d27`.
- Full suite: 597 passed, 33 skipped. Separate browser suite: 30 passed.
- Separate concurrency tests: 2 passed. Journal: 4 of 4 users reconciled.
- **Release-blocking Git omission:** Six required files remained untracked after that
  merge: `targets/forms.py`, `targets/validation.py`, `static/noot/brand/noot-collapse-mark.svg`,
  `static/noot/stitch/auth-polish.css`, `static/noot/stitch/pre20.css`,
  `static/noot/stitch/pre20.js`. These MUST be committed before any Day 20 work.
- Earlier local 1,000-event benchmark and isolated backup restore passed. Neither
  proves external platform persistence, HTTPS or production-like concurrent traffic.

## Gate A: Commit pre-Day-20 dependencies

From an activated PowerShell virtual environment, on `main`:

```powershell
git add targets/forms.py targets/validation.py
git add static/noot/brand/noot-collapse-mark.svg
git add static/noot/stitch/auth-polish.css static/noot/stitch/pre20.css static/noot/stitch/pre20.js
git diff --cached --check
git diff --cached --stat
git commit -m "Include missing target validation and UI assets"
git push origin main
git status
```

Confirm all six paths appear in `git ls-files` and no unintended sensitive files are
tracked. Do not remove or overwrite these dependencies. Create a fresh
`day-20-controlled-beta-verification` branch from the corrected `main`.

## Gate B: Install Day 20 read-only verification tools

Extract the ZIP, then copy **the contents** of `noot_day20_patch` into the repository
root beside `manage.py`. Added files are:

- `deployment/day20_release.py`: source manifest, tracked-file and secret-path checks,
  explicitly unverified operational gates.
- `scripts/day20_verify.py`: local Django, audit, static, browser and concurrency checks.
  It records status, durations and aggregate test counts, never private stdout.
- `tests/test_day20_release.py`: source gating and evidence regression tests.
- `docs/DAY_20_CONTROLLED_BETA.md`, `docs/DAY_20_BETA_MATRIX.csv`,
  `docs/DAY_20_ISSUE_LOG.csv`: instructions and manual beta evidence.

Run `python -m pytest tests/test_day20_release.py -v` and `python manage.py check`.
Then stage and commit all six new Day 20 files, and push the Day 20 branch.
The source preflight checks the **committed** tree and deliberately fails if source
changes have not been committed.

## Gate C: Re-run local verification on the release-candidate commit

```powershell
python scripts/day20_verify.py --preflight
python scripts/day20_verify.py --run-local
python scripts/day20_verify.py --run-browser
python scripts/day20_verify.py --run-concurrency
python scripts/day20_verify.py --report
```

Each verification is independent, uses the active Python virtual environment and
should be allowed to finish before the next starts. Browser and concurrency tests
use the isolated QA file database and subprocess-only environment variables.
The tool does not write financial events to the user's ordinary database; its
journal audit is read-only. The ordinary `pytest -q` suite may create test databases
as usual. The `--run-local` command can take several minutes.

The report is saved in `test-results/day20/release-candidate-report.json` and contains
file hashes, exit codes, aggregate test counts and gate statuses. It does **not**
include credentials, private bank records or raw test stdout. Keep any other logs
and backups private; do not upload them to the repository.

**Important:** A passing local report **does not authorize a hosted beta**. The
`hosted_beta_approved` field remains false until independent operational review.

## Gate D: Controlled staging on a chosen host

Day 19 intentionally used fail-closed production settings. There is no approved
hosting provider, DNS name, persistent volume or SMTP service in the current owner
evidence. Do not invent these or deploy an open signup form.

Once a **real** staging host is chosen and protected, verify and record evidence for:

1. Host selection, private beta access and restricted registration.
2. Production environment separated from the code checkout, no committed secrets,
   validated HTTPS certificate, HTTP-to-HTTPS redirects and trusted proxy headers.
3. `python manage.py check --deploy --settings=config.production` with real staging
   environment, not disposable example credentials.
4. Correct HTTPS host rejection, secure session and CSRF cookies, no previews, CSP
   and cross-user authorization behaviour.
5. `collectstatic` and real CSS/JS/chart rendering under `DEBUG=False`.
6. Password-reset email actually delivered from approved SMTP, with no password or
   secret in logs.
7. Persistent database surviving host restart/redeploy, actual application data
   preserved, secure volume permissions.
8. Encrypted off-device backup, isolated restore on staging-like storage and a
   post-restore financial audit. Never restore over active user data for a test.
9. Production-like simultaneous income confirmations and SQLite lock behaviour;
   validate idempotency, zero lost/double postings and measured p95 latency.
10. A complete test-account journey: register by approved private mechanism,
    login, setup, income, allocation, expense, target, debt correction, journal,
    dashboard/reports and logout. Use synthetic balances only.
11. Real phones and keyboard/screen-reader accessibility, plus at least desktop
    Chromium/Firefox/WebKit. Recheck the targeted UI fixes.
12. Logs and incident alerts without secret values or personal financial data.
13. A demonstrated rollback plan and named owner approval with no unresolved
    critical or high-severity security/accounting defects.

Record decisions in `DAY_20_BETA_MATRIX.csv` and issues in `DAY_20_ISSUE_LOG.csv`.
Do not enter real personal data or credentials into these files.

## Day 20 exit criteria

- Gate A source completeness confirmed on the remote Git branch.
- Gate B regression suite and Day 20 read-only tests pass.
- Gate C local report includes all seven required local checks at the same commit.
- Gate D hosted checks actually evidenced for a private beta, or explicitly remain
  **unverified** with blockers carried into the Day 21 go/no-go review.
- No public signup, real-user financial onboarding or broad launch without approvals.

Django deployment guidance (version 5.2):
https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/
