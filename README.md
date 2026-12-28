<div align="center">

<img src="static/noot/brand/noot-wordmark.svg" alt="Noot" width="210">

# Make every win count.

**A personal finance workspace designed for irregular income.**

Record income when it arrives, allocate it across your priorities, and follow the movement of your money from one place.

[Explore the interface](#interface) · [What Noot does](#features) · [Run locally](#running-locally) · [Tests](#testing)

</div>

> **Release status:** Noot V1 is an owner-operated technical preview. The [hosted sign-in page](https://nootfinance.pythonanywhere.com/) is available, but public registration is closed. Do not enter real financial information or treat this build as a production financial service.

## Interface

The images below were rendered from Noot's Django templates with **fictional demonstration records**, not an actual user's financial data. They illustrate the desktop and mobile layouts; no third-party banking or wallet connection is implied.

![Noot financial dashboard showing available cash, recent income and spending, allocation and a six-month activity chart](docs/screenshots/dashboard.jpg)

<p align="center"><em>The financial overview prioritises available cash, recent activity and the next action.</em></p>

<table>
<tr>
<td width="60%"><img src="docs/screenshots/income.jpg" alt="Noot income workspace with record-keeping controls and recent entries" width="100%"></td>
<td width="40%"><img src="docs/screenshots/dashboard-mobile.jpg" alt="Noot mobile dashboard" width="100%"></td>
</tr>
<tr>
<td><sub><strong>Income workspace</strong> · Record and review income.</sub></td>
<td><sub><strong>Mobile view</strong> · The same financial overview in a smaller layout.</sub></td>
</tr>
</table>

<details>
<summary>See the sign-in screen</summary>

![Noot desktop sign-in screen](docs/screenshots/login.jpg)

</details>

## Features

Noot treats recorded income as money to assign, rather than money to spend before it arrives.

- **Income recording and allocation.** Record receipts in a base reporting currency, capture source and exchange-rate information, and distribute each eligible win according to configurable percentages.
- **Budgets and reserves.** Monitor living costs, savings, debt, rent, lifestyle and giving alongside a dedicated Web3 allocation.
- **Targets and bills.** Track funding progress, payments, recurring obligations and outstanding amounts without losing their relationship to the underlying ledger.
- **Expenses and financial history.** Record ordinary spending, inspect transactions and correct entries through the application's journal workflows.
- **Reports.** Explore monthly trends, spending categories, allocation comparisons and account-level summaries.
- **Web3 capital records.** Distinguish deployed principal, returns and operating costs from ordinary income and expenses. This is record-keeping, **not** wallet integration or live asset valuation.

The dashboard is deliberately restrained: consistent spacing, fewer decorative icons, immediate access to the main recording actions, and expandable details for less frequently needed figures.

## How the accounting works

Financial events are recorded in a user-scoped journal. The application uses decimal-safe amounts and integer minor units for monetary calculations, validates allocation percentages, and separates ordinary expenses from capital deployment. Financial summaries are derived from recorded activity; they are **not verified bank balances**.

User accounts and their financial records are scoped separately. Several sensitive operations use revision checks, confirmation steps, ownership validation and audit records. These controls still require hosted security and recovery testing before unrestricted external use.

## Technology

| Layer | Implementation |
| --- | --- |
| Server | Python 3.13 and Django 5.2 |
| Data | Django ORM and SQLite in the current private preview |
| Financial calculations | Application domain modules under `engine/` |
| Visualisation | Plotly and application-rendered charts |
| Interface | Django templates, CSS and JavaScript |
| Quality checks | Pytest, Django system checks and release verification scripts |
| Current hosting | PythonAnywhere, single-worker owner preview |

The application does **not** claim bank synchronization, an investment recommendation engine, or public production readiness.

## Running locally

Python 3.13 and Git are recommended. Work in a new checkout or a backed-up project folder. Keep private `.env` files and local databases on your own machine. Do not commit them.

**Windows PowerShell**

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe scripts/init_env.py
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe scripts/day19_static.py --generate-plotly
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py runserver
```

**Linux / macOS**

```bash
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python scripts/init_env.py
python manage.py migrate
python scripts/day19_static.py --generate-plotly
python manage.py check
python manage.py runserver
```

Open `http://127.0.0.1:8000/`. Local development may permit test account registration. New registration is disabled in the hosted private preview.

`init_env.py` creates a local `.env` file when one is not already present. SQLite data, backups, virtual environments and generated Plotly bundles must remain untracked. **The full-workspace replacement ZIP retains these private local files for personal restoration; do not publish or attach that ZIP to a public GitHub release.** GitHub should receive only reviewed, tracked source changes.

## Testing

```bash
python -m pytest -q
python manage.py check
python manage.py makemigrations --check --dry-run
python scripts/day18_security_audit.py
python scripts/repository_check.py
```

Tests use isolated accounts and database fixtures. Additional browser, load, production and financial recovery checks are documented in `docs/`; successful unit tests do not establish public-release safety. GitHub Actions runs the core suite for changes proposed through Git.

## Project structure

```text
accounts/            Authentication, account setup and access controls
analytics/           Reporting calculations and chart generation
budgets/             Allocation and budget workflows
capital/             Web3 capital recording
config/              Django application and environment settings
dashboard/           Financial overview
engine/              Monetary and financial calculation modules
expenses/            Expense workflows
finance/             Shared financial models and ledger
income/              Income recording and posting
journal/             Financial history and corrections
targets/             Targets, debt and recurring bills
templates/           Desktop/mobile application layouts
static/              Stylesheets, scripts and brand assets
tests/               Automated test suite
docs/                Architecture, design, release records and screenshots
deploy/              PythonAnywhere configuration helpers
scripts/             Maintenance and verification commands
```

## Hosting and privacy

The live preview uses private settings outside the Git checkout and a SQLite database outside the application source directory. Its deployment requires explicit configuration, a controlled storage review and separately verified static serving. See [deployment and rollback instructions](docs/PYTHONANYWHERE_DEPLOYMENT.md) and the [release decision record](docs/DAY_21_RELEASE_DECISION.md).

Public source visibility is **not** the same as permission to register users. Registration remains closed while backup recovery, operational capacity and a public-user security review remain incomplete.

Please do not commit `.env`, `.noot.env`, SQLite databases, private credentials, backups or real account information. See [Security](SECURITY.md) for reporting and disclosure guidance.

## Full-workspace replacement and safe publication

This particular **private replacement archive** contains the original `.git` history, `.env`, `db.sqlite3`, Windows `.venv` and local development assets. They are preserved so the owner can restore the project in its original location without a special installer. The full archive is **not a public-source distribution**, because it contains local configuration and database records. Inspect `git status`, the staged diff and repository history before changing GitHub visibility. Git ignores the private files but cannot automatically protect against secrets committed in older revisions.

The original Stitch source export is retained under `design/` for reference. The running dashboard uses Noot's implemented templates and assets; the Stitch design-preview link has been removed from the live workspace layouts.

## Project status and rights

Noot V1 is a working personal project under continuing validation. The repository is shared to demonstrate its design and implementation. **No open-source licence has been granted** in this repository; please seek permission before reusing its code or design assets.
