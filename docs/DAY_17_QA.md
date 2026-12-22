# Day 17: Comprehensive QA and interface refinement

Baseline: accepted Day 16 patch, Noot V1 PRD, Day 2 architecture and test matrix, 24 original Stitch desktop/mobile exports. This patch replaces live templates and shared navigation assets only, plus a broken preview-link flag in `journal/views.py`. No financial engine, models, migrations or original Stitch exports are changed.

## Verification actually performed when building this package

- Reconstructed the Day 4 starter and Stitch correction, Days 5–16 patches and enable scripts. All enable scripts completed in the reconstruction.
- Existing standalone calculation regression: 249 passed, using Python with pytest, Pandas and Plotly in the build environment.
- Python compile and JS syntax checks for the Day 17 files.
- Synthetic Chromium DOM smoke: open More, contain focus and background interaction, wrap Shift+Tab/Tab, Escape closes and restores focus. This is **not** a Django page or cross-browser verification.
- Django is unavailable in the build environment. The 17 new cross-workflow/HTTP cases, 2 concurrent-posting cases, and 30 browser cases are authored but unexecuted locally. No claim of production readiness.

## How to run

Use a clean Day 16 commit and a disposable local development environment. Back up the development SQLite database with writers stopped. Copy the contents of `noot_day17_patch` into the project root; review changes before staging. No enable script needed. The tests use pytest-django test databases, not the development database. Keep screenshots private; only synthetic data is used by the automated browser tests. Do not run these tests against production or copy real account data to test fixtures.

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
.\.venv\Scripts\python.exe -m pytest tests/test_day17_journeys.py -v
.\.venv\Scripts\python.exe -m pytest -q
```

By default the browser and file-based race cases are skipped intentionally. Run them separately; skips in the opt-in runs are not acceptance.

```powershell
.\.venv\Scripts\python.exe -m playwright install chromium firefox webkit
$env:NOOT_QA_FILE_DB = '1'
try {
  .\.venv\Scripts\python.exe -m pytest --ds=config.qa_settings tests/test_day17_concurrency.py -v
  if ($LASTEXITCODE -ne 0) { throw 'Concurrency tests failed' }
  $env:NOOT_QA_BROWSER = '1'
  .\.venv\Scripts\python.exe -m pytest --ds=config.qa_settings tests/test_day17_browser.py -v
  if ($LASTEXITCODE -ne 0) { throw 'Browser tests failed' }
} finally {
  Remove-Item Env:NOOT_QA_FILE_DB -ErrorAction SilentlyContinue
  Remove-Item Env:NOOT_QA_BROWSER -ErrorAction SilentlyContinue
}
```

Use the project's normal `.env`; do not use production credentials. The opt-in QA settings generate a unique temporary directory with a separate SQLite test file (and a separate unused default DB path). Never use them for serving the real application. Do not use `--reuse-db` for the race run. If interrupted, clean only the identified `noot-day17-*` temporary test directory after the processes exit. The browser suite uses pytest-django's local live server. If Plotly is missing, rerun the already approved Day 14 enable script on the original development baseline or regenerate the asset with `plotly.offline.get_plotlyjs()` to `static/noot/vendor/plotly.min.js`; do not add an external CDN or weaken CSP. Playwright browser installs may require a network connection. Firefox/WebKit tests are not a substitute for physical Safari/mobile device acceptance.

## QA coverage and evidence

| Matrix ID | Acceptance activity | Evidence | Status before owner run |
|---|---|---|---|
| F01–F45 | Financial engines, exact conversion, split, capacity, carry, payment and correction checks | Existing Day 8–16 tests, test matrix and manual checks | 249 standalone tests passed; coverage of each exact matrix ID not independently certified |
| I01–I04 | Duplicate, rollback, stale preview and concurrent deposits | Existing tests + `test_day17_concurrency.py` | Race pending |
| I05–I07 | Account isolation, CSRF, escaped content, sign-in/reset/logout | Existing tests + `test_day17_journeys.py` | Django pending; production email pending |
| I08 | Backup/restart/restore | Isolated restore exercise, verify journal and row counts | Pending release gate |
| I09–I11 | Settings, mixed journal and report reconciliation, empty and signed adjustments | Existing tests + cross-workflow tests | Django pending |
| I12–I13 | All approved widths, keyboard focus, labels, chart tables, errors | `test_day17_browser.py` + physical device/manual review | Synthetic drawer only passed; actual browsers pending |
| I14 | 1,000 events per user, representative concurrent workload, p50/p95/errors, under 2s proposed target | Controlled benchmark on synthetic database | Pending performance gate |
| I15–I16 | Production deploy, real HTTPS/cookies, rate limit, dependencies, reproducible installation | Deployment checklist and clean environment | Pending release gate |
| I17 | Every Stitch screen and actual journey, no unsupported claims | Original/reference screenshots and manual comparison | Pending owner review |
| I18–I22 | Period rollover, overdue rent, locked currency, no fabricated debt, global shortfall | Existing Day 7–16 regression tests | Django pending |

## Screen review

Compare original previews at `/preview/<section>/?layout=desktop` and `?layout=mobile` with their functional equivalents. Sections: dashboard, income, expenses, budgets, targets, bills, capital, reports, settings, profile, auth, setup. Auth maps to `/login/`, `/register/`, `/password-reset/`; setup requires an authenticated account with incomplete onboarding. Financial History is an additional screen without an original Stitch preview, so compare shared navigation, colours, typography and spacing instead. No fictional data should appear on live pages. Original previews remain unchanged and development-only.

Browser screenshots: `test-results/day17/<engine>/<width>/`. Each matrix case captures all 11 authenticated workspaces; Chromium 390 and 1280 also capture original previews and registration/setup. Each journey captures income preview, expense preview, funded dashboard and funded reports. Review the paired screenshots; automatic geometry and label checks are not a pixel-diff or full accessibility audit.

Manual checks at 320, 390, 768, 1280, 1440 and on at least one real phone: all forms, confirmation warnings, long amounts/labels, keyboard focus order, screen-reader names and status, contrast, tables scroll inside their containers, mobile More dialog (Escape/focus restore), collapsed sidebar, chart tooltip/table correspondence, empty states, auth errors and password reset, no clipped buttons or unintentional page overflow. Inspect DevTools Console and Network, especially the three Plotly charts on a funded account; no script errors or CSP violations. Use zoom at 200%, high contrast where supported, and reduced motion. Screenshots alone cannot certify accessibility.

## Disposition log (fill after executing checks)

| Check or defect ID | Expected | Actual / evidence path | Severity | Owner disposition |
|---|---|---|---|---|
| | | | | |

Critical: lost/duplicated money, broken ownership, security exposure, incorrect financial obligations or irreconcilable ledger. High: broken core workflow, inaccessible navigation or unusable responsive page, data-loss/recovery failure. Medium/low: noncritical UI and usability issues. Stop acceptance for unresolved critical or high defects. Preserve failing output and reproduction steps; never suppress a financial or security assertion just to make tests pass.

## Remaining release gates

Day 17 is a QA checkpoint, not a production release. Need actual Django and three-browser results, full visual and accessibility acceptance, a reproducible clean install, isolated backup/restore, representative 1,000-event performance and contention measurements, security/deploy checks, SMTP/password-reset validation, persistent database decision, and final controlled-beta review. The earlier scope limitations (noncash capital-loss write-offs, arbitrary historical changes, internal reallocation, exports) are not implemented by this QA patch; review against the approved PRD before beta. No wallet, bank or real trading connections. Do not release if mandatory acceptance criteria fail.
