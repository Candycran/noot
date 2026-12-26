# Noot V1 | Day 18: Performance, security and verified recovery

Baseline: owner-accepted Day 17 source, Noot V1 PRD NFR-02..08, Day 2 architecture, and test matrix I08, I14, I15. Day 18 is measurement and verification, not a production deployment. There are no schema migrations, financial writes, or changes to the UI in this patch.

## First: resolve the missing Day 16 files in the Git working tree

The user's Day 17 commit (`0aa6def`) was pushed, but `git status` displayed uncommitted `targets/services.py`, receipt template changes and untracked Day 16 financial journal implementation files. **Do not switch to `main` or Day 18 until those changes are tracked and committed**. Stage those named files explicitly (never `git add .` blindly), check the diff, commit and push on the Day 17 branch. Keep `day17-browser-results.txt` private and untracked. Then merge Day 17 into main and create the Day 18 branch. A clean pushed commit is not proof that all application files are versioned.

Day 17's last *visible* browser test output had 20 passed and 10 failed. The user's subsequent acceptance does not independently verify a clean 30/30 rerun. Record actual new acceptance evidence; do not mark browser compatibility passed by inference.

## Files

- `scripts/day18_backup_restore.py`: SQLite online backup with Python's built-in backup API, full integrity/foreign-key checks, unique non-overwriting backup file outside application tree, SHA-256 and isolated byte-for-byte restore. Read-only against source. Not a substitute for off-machine encrypted backup and periodically rehearsed recovery.
- `scripts/day18_security_audit.py`: read-only settings inspection; does not print environment secrets and explicitly states that deployed HTTPS/SMTP/proxy operation remains unverified.
- `finance/management/commands/noot_audit.py`: owner-scoped journal audit via existing `validate_full_journal`, optionally comparing Dashboard and Analytics. Never modifies posted events.
- `tests/test_day18_backup_restore.py`, `tests/test_day18_security_audit.py`: standalone safety tests.
- `tests/test_day18_audit.py`: Django integration tests, including intentionally corrupted ledger data.
- `tests/test_day18_benchmark.py`: opt-in isolated test database, 1,000 synthetic events, 8 *real* confirmation calls and 8 Django test-client GET requests each for dashboard/reports. Bulk fixture creation is not a benchmark of posting throughput or real concurrent user load.

## Basic checks (PowerShell, in project root)

```powershell
python -m pytest tests/test_day18_backup_restore.py tests/test_day18_security_audit.py -v
python manage.py check
python manage.py makemigrations --check --dry-run
python -m pytest tests/test_day18_audit.py -v
python -m pytest -q
```

The standard suite skips opt-in benchmarks. Do not misinterpret a skipped benchmark as a pass.

## Non-destructive backup and isolated restore

Stop local test scripts and make a separate manual copy of `db.sqlite3` with the server stopped. Then:

```powershell
python scripts/day18_backup_restore.py --source db.sqlite3 --backup-dir "$HOME\Noot-Backups"
```

The tool uses SQLite's online backup API to create a consistent snapshot, even for a WAL-mode database. It checks `PRAGMA integrity_check`, `PRAGMA foreign_key_check`, checks row counts and SHA-256 against a restored copy in an isolated temporary directory. It never restores into the original source. The backup contains sensitive financial data: store outside the Git repo with OS account permissions, restrict backup access, arrange encrypted/off-device copies under owner control, and confirm deletion/retention policy. File permission hardening on Windows requires checking NTFS ACLs separately.

Check logical financial semantics separately, after confirming journal files are committed:

```powershell
python manage.py noot_audit --all-users --reports
```

`noot_audit` queries user-scoped records. It may report failing internal user IDs and failure types, but does not print emails or transaction descriptions. Do not use on live production as a substitute for an approved maintenance window, since SQLite IMMEDIATE read transactions can contend with writes.

## Opt-in 1,000-event performance test (isolated QA database ONLY)

```powershell
$env:NOOT_QA_FILE_DB = '1'
$env:NOOT_DAY18_BENCH = '1'
try {
  python -m pytest --ds=config.qa_settings tests/test_day18_benchmark.py -v -s
  if ($LASTEXITCODE -ne 0) { throw 'Benchmark or performance gate failed' }
} finally {
  Remove-Item Env:NOOT_QA_FILE_DB -ErrorAction SilentlyContinue
  Remove-Item Env:NOOT_DAY18_BENCH -ErrorAction SilentlyContinue
}
```

Read `test-results/day18/benchmark.json`. The benchmark creates 1,000 simulated events with valid journal relationships in an isolated test database, measures 8 HTTP test-client dashboard/report requests and 8 real new-income confirmations, reports p50/p95/max/errors and asserts **proposed p95 under 2,000 ms**. This is a *local* representative check and omits real network, TLS, proxy, external email, concurrent production contention and background activity. Measure those separately before deciding SQLite is suitable for beta. A failing threshold is not a reason to relax the limit or weaken financial validation. Document machine, disk, Python/Django versions and QA data shape.

## Production security configuration (NOT the development .env)

```powershell
python scripts/day18_security_audit.py
python manage.py check --deploy
```

Development-mode failures/warnings are expected and **are not a reason to change the local development environment to production values**. In a separately configured production-like staging environment with actual staging secrets and HTTPS origin:

```powershell
python scripts/day18_security_audit.py --production
python manage.py check --deploy
```

The settings audit checks DEBUG, explicit hostnames, HTTPS canonical origin, redirect, secure cookies, HttpOnly, HSTS, nosniff, frame denial, registration control and SMTP backend choice. It cannot verify real TLS certificates, reverse-proxy headers, external SMTP delivery, account lockouts, data-at-rest encryption, vulnerability inventory, backup permissions, full privacy controls or operational monitoring. Review those manually. Do not expose `.env` or credentials in screenshots or Git commits. Confirm production secret is not shared with development.

## Final release gates

- [ ] Day 16 missing files safely committed and pushed, Day 17 merged on main.
- [ ] Day 17 browser suite actually passes 30/30, or outstanding failures are tracked and resolved before beta.
- [ ] All Day 18 standalone, Django and full regression tests pass.
- [ ] Owner-scoped read-only journal audit passes with no unexplained mismatches.
- [ ] Backup and isolated restore pass, and an offsite protected backup strategy is documented.
- [ ] Opt-in 1,000-event benchmark produces measured p50/p95 and no errors. Investigate any p95 >=2,000 ms.
- [ ] Concurrent write testing on isolated persistent QA database passes and measured throughput/lock contention is documented.
- [ ] Production-style `check --deploy` and security audit pass in staging; real HTTPS/SMTP/session flows are manually verified.
- [ ] No critical or high severity defect remains open.
- [ ] SQLite vs PostgreSQL decision based on measured contention, hosting persistence and backup requirements.

Accepting Day 18 is a *checkpoint*, not a declaration that Noot is safe to release publicly. The final production and controlled-beta gates remain Days 19–21.
