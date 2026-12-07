# Day 14: Analytics & Reports

## Installation

Copy the patch into the accepted Day 13 repository. Run `python scripts/enable_day14.py` using the project's virtual environment. This installs a reproducible local Plotly JS bundle from the installed Plotly package and wires the existing protected `/reports/` workspace. The generated bundle is ignored by Git. Run the same script before `collectstatic` on each clean deployment or after updating Plotly. No migration, dependency addition, financial journal writes, or original Stitch preview changes are required.

## Reporting contract

- Default range: first day of the month five months before today through today, in the financial profile's timezone. Custom dates inclusive, at most 366 days, no future dates; comparison is the immediately preceding equal number of calendar days. First/last monthly rows can be partial.
- Uses the Day 13 reconciler on all user journal events and ledger rows. Pandas groups Python integer minor units without coercing totals to float or int64; compare aggregation against journal totals. Corrections net on their recorded dates, using original event kind and source/classification. Opening cash, internal reallocations and deployed/returned principal do not enter income or ordinary expense totals.
- Recorded income and expense, source and classification breakdowns, actual final allocation, Web3 allocated, qualifying debt payments, rent additions and savings movements are selected-range measures. Savings closing balance includes pre-range movements and is a signed historical ledger balance; current cash, safe spending and current open target state are independent of the report range. Historical Funding Cycles is a monthly journal summary, not immutable target revision or cycle snapshots.
- Source names are grouped by saved posting label; historical and new labels after a rename can be separate. Major-category report labels use current names; receipts preserve prior labels. Current allocation rule version is a reference baseline, not the rule version used by all historical wins. Zero/negative denominators show not applicable; negative pie categories render signed tables only. Charts use presentation-only numbers; exact amounts appear in hover labels and tables. No fabricated activity for empty periods.
- Plotly JavaScript is served locally; no CDN or remote reporting service. The report response alone permits inline CSS needed by Plotly; executable script restrictions remain `script-src 'self'` (no inline JS or unsafe-eval). Exact tables remain available without JS or if charts fail. This scoped CSP change is a deliberate implementation decision and requires browser/security acceptance. Do not relax script CSP to troubleshoot a chart.
- This is a local development milestone. Full Django runtime/browser verification, load testing, returned capital workflow, historical target-revision reporting and complete correction workflows remain outstanding.

## Acceptance

1. `python manage.py check`, `python manage.py makemigrations --check --dry-run`, `python -m pip check`.
2. `python -m pytest tests/test_day14_analytics_math.py -v` (28 cases); `python -m pytest tests/test_day14_reports.py -v` (12 cases); `python -m pytest -q`.
3. Create a disposable account with default setup; record NGN 200,000 income and NGN 30,000 living expense. Reports: income 200,000, expenses 30,000, ratio 15%, cash 170,000, actual allocation 200,000. Without debt or rent targets and with the default fallback to savings, crypto allocation 60,000, debt repayment zero. Filter a month without records: period amounts zero, cash unchanged. Check same-length comparison dates.
4. In the browser Network tab check local `plotly.min.js` and `day14.js` load with HTTP 200. Check trend and doughnut hover text and no CSP/script errors; do not weaken CSP if the bundle fails. Verify correct layout, keyboard access to filters and exact tables at 320, 390, 768, 1280 and 1440 pixels. Original design references `/preview/reports/?layout=desktop` and `?layout=mobile` remain unchanged. Charts are optional enhancement; tables are mandatory.
5. Confirm other users' data is absent and report GETs do not advance targets or change financial events, ledger or profile revision. Verify SQLite integrity and foreign keys. Check repository diff and commit Day 14 files; generated vendor bundle and database should not be staged.

## Verification in authoring environment

Reconstructed previous patch sequence through Day 13. 206 standalone tests passed including 28 new analytics cases and 2,000 randomized grouped amounts. Python compilation, JS syntax, template control-block checks and configuration script repeatability passed. Pandas 2.2.3 and Plotly 6.5.2 were available here. Django and pytest-django were not installed, and the local Chromium HTTP test was blocked by environment policy; no full Django or browser test result is claimed. Your installed Plotly version generates its matching JS bundle on your PC.
