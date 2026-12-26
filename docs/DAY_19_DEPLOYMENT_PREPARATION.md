# Noot V1 | Day 19: staging and production deployment preparation

**Scope:** Owner-accepted Day 18 source plus the Day 19 patch. This is a preparation milestone. It does **not** deploy a service or authorize public access. The source PRD (NFR-03..08 and release gates) is the authority. Do not invent a domain, hosting provider, SMTP credentials, database volume, or final release status.

## Evidence available from Day 18

User-provided PowerShell results dated 26 December 2026:
- 17 standalone backup/security tests passed, four Django journal tests passed.
- Regression suite: **505 passed, 33 skipped**. The skipped cases include 30 opt-in browser tests, two concurrency tests and the opt-in 1,000-event benchmark. Those skip counts are not success evidence for the skipped tests.
- Owner's isolated backup/restore: PASS (`restore_verified: true`, `source_unchanged_by_tool: true`). Financial audit: 4/4 accounts reconciled.
- Opt-in synthetic benchmark: 1,000 bulk-seeded reconciled events, eight real income postings, p95 dashboard **128.00 ms**, analytics **472.73 ms**, income confirmation **97.02 ms**, zero errors. Local test-client timings exclude TLS, network, multiuser contention and production storage.
- The standalone `python scripts/day18_security_audit.py` failed because `config` was not on `sys.path`. Day 19 replaces the script with a direct-invocation fix without weakening its checks. Development `manage.py check --deploy` reported expected warnings for HTTPS/security settings.
- Day 18 was pushed on `day-18-performance-security-recovery` at `7715c0b`; commit not shown merged into `main` in that log. `day17-browser-results.txt` remained untracked. Day 17's last reported browser pass was **20/30**; a complete passing rerun was not provided.

## Included files

- `config/production.py` – separate fail-closed deployment settings. It inherits and tightens current Django 5.2 settings, uses an owner-reviewed persistent external SQLite path, requires existing SMTP and an HTTPS origin, disables registration and preview. **Not a PostgreSQL migration**.
- `config/health.py` – anonymous `GET/HEAD /health/` endpoint, read-only `SELECT 1`, 200 or 503, no configuration detail or private data. `scripts/enable_day19.py` installs the route idempotently.
- `deployment/gates.py` – pure nonsecret configuration review, keeping unverified live operations separate.
- `scripts/day19_preflight.py` – read-only CLI for current loaded settings; `--strict` fails on missing configuration. It never marks live deployment approved.
- `scripts/day19_static.py` – checks Noot's six essential local JS/CSS assets and optionally generates Plotly's pinned installed distribution without a CDN.
- `scripts/day18_security_audit.py` – corrected Windows direct invocation path, same existing checks.
- `requirements-production.txt` – production WSGI server dependency for Windows-friendly hosting (**Waitress**), without committing secrets or auto-deploying.
- `.github/workflows/noot-ci.yml` – read-only GitHub Actions regression on push/PR. Uses random CI-only Django secret; **does not run opt-in browser or concurrent load cases**.
- `production.env.example` – unfilled configuration template. Do not commit a populated copy.
- `tests/test_day19_gate.py`, `tests/test_day19_health.py`, `tests/test_day19_production.py` – pure checks and opt-in staging configuration tests.

## Step 0: Git preservation and branching

The uploaded Day 18 log shows the Day 18 branch pushed, not merged. After confirming the Day 18 source and tests, on Windows PowerShell:

```powershell
git status
# Keep day17-browser-results.txt private and untracked.
# To ignore it without changing shared .gitignore:
Add-Content .git/info/exclude "day17-browser-results.txt"
git switch main
git pull --ff-only origin main
git merge --ff-only day-18-performance-security-recovery
git push origin main
git switch -c day-19-deployment-preparation
```

If merge is not fast-forward, STOP rather than forcing. If you made legitimate uncommitted changes, reconcile them before switching branches. Preserve database and backup copies off-repository.

## Step 1: Apply patch and verify

Extract archive and copy contents **inside** `noot_day19_patch` to repository root (beside `manage.py`). Then:

```powershell
python scripts/enable_day19.py
python scripts/enable_day19.py  # idempotent; should not change it twice
git diff config/urls.py
git diff --stat
python manage.py check
python manage.py makemigrations --check --dry-run
python -m pytest tests/test_day19_gate.py tests/test_day19_health.py tests/test_day19_production.py -v
python -m pytest -q
```

The production settings subprocess tests use temporary fake hostnames and SMTP values only as an **import check**, never as a server to deploy. They do not contact those hosts.

## Step 2: Verify static files

```powershell
python scripts/day19_static.py --generate-plotly
python scripts/day18_security_audit.py
python scripts/day19_preflight.py
```

Development-mode preflight **will report configuration NOT READY**. That is expected. Do not change development `.env` to fake a pass or disable CSP checks. A complete staging `collectstatic` must use an independently configured staging host:

```powershell
# With REAL staging environment loaded outside Git and with persistent DB directory created:
$env:DJANGO_SETTINGS_MODULE = 'config.production'
python manage.py check --deploy
python manage.py collectstatic --noinput
python scripts/day19_preflight.py --strict
# Clear process override after testing.
Remove-Item Env:DJANGO_SETTINGS_MODULE
```

No real staging configuration has been supplied, so these strict commands are **instructions for later verified staging**, not a test that should pass on a developer laptop today. Do not create `.env.production` inside the repository. The production module reads environment variables from OS/secret manager; avoid copying `production.env.example` into `.env` inadvertently.

### Persistent SQLite beta precautions

The existing model uses SQLite IMMEDIATE transactions and exact integer ledgers. A controlled *single-instance* beta MAY use SQLite only after measuring contention, backup consistency, durable volume persistence, restore and file permissions on the chosen host. `NOOT_PRODUCTION_DB_REVIEWED=True` is an operator attestation, not measured evidence. SQLite does not provide a shared multi-server production database or high-concurrency capacity guarantee. **Do not assume PostgreSQL compatibility**: migration requires its own concurrency, transaction and reconciliation tests before changing engines. The Day 18 local eight-sample timing benchmark is not evidence for public load or platform persistence.

### Production HTTPS proxy and WSGI

Use a trusted reverse proxy to terminate TLS, redirect all plain HTTP to HTTPS and serve assets from `STATIC_ROOT`. Ensure the app listens only on a private port. The optional `NOOT_TRUSTED_HTTPS_PROXY=True` is permitted only if the proxy **removes inbound user-controlled `X-Forwarded-Proto` headers** and sets its own verified value. Set `NOOT_PROXY_HEADER_VERIFIED=True` only after confirming this, otherwise production settings intentionally refuse the proxy setting. A wrong proxy configuration can bypass Django's `request.is_secure()` assumptions.

Use a real WSGI/ASGI server rather than `runserver`, which is intended only for development. For instance, once HTTPS reverse proxy and secure environment are established, Waitress can bind to localhost:

```powershell
python -m pip install -r requirements-production.txt
waitress-serve --listen=127.0.0.1:8000 --threads=2 config.wsgi:application
```

This command is **not a recommendation to expose port 8000 publicly**, and threaded production readiness requires separate contention tests. The final server choice depends on the selected hosting provider. Do not host from a laptop or deploy with test credentials.

## Step 3: Live staging verification: separate manual gates

Check all, using a genuinely external browser/device and host:

- [ ] Real DNS and certificate trust chain, HTTPS redirect, HSTS only after HTTPS works.
- [ ] Secure session/CSRF cookies, CSRF on posting, no source maps or secrets leaked.
- [ ] Insecure Host-header attempts denied at reverse proxy and in Django.
- [ ] Actual SMTP password-reset delivery from an approved sender and sender-domain alignment.
- [ ] Registration policy enforced (closed unless separately approved beta invitation flow).
- [ ] Static CSS/JS, local Plotly charts, `collectstatic`, 404/403/500 templates work with `DEBUG=False`.
- [ ] Authenticated complete journey: setup, income, expense, capital, corrections, reporting, logout.
- [ ] HTTPS browser QA across all required widths; the missing Day 17 clean 30/30 evidence must be resolved.
- [ ] Recover from encrypted off-device backup into isolated production-like environment; audit journal after restore.
- [ ] Production-like concurrent writes, SQLite lock time and zero double postings on durable storage.
- [ ] Error monitoring configured to exclude secrets, user finance amounts and email addresses.
- [ ] Document rollback plan, backup retention, data deletion and incident contacts.

Never mark live checks passed merely because `manage.py check --deploy` passes or a mock test asserts flags.

## Step 4: Stage and commit

```powershell
git add config/urls.py config/health.py config/production.py
git add deployment/ scripts/enable_day19.py scripts/day19_preflight.py scripts/day19_static.py
git add scripts/day18_security_audit.py
git add tests/test_day19_gate.py tests/test_day19_health.py tests/test_day19_production.py
git add requirements-production.txt production.env.example
git add .github/workflows/noot-ci.yml docs/DAY_19_DEPLOYMENT_PREPARATION.md
git diff --cached --check
git diff --cached --stat
git commit -m "Day 19: prepare fail-closed staging configuration and release gates"
git push -u origin day-19-deployment-preparation
git status
```

**Milestone acceptance is not authorization to launch publicly.** Day 20 verifies actual target-host readiness, Day 21 records beta release decision after all mandatory gates.
