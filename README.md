# Noot | Day 4 development foundation

Every win has a purpose. Private development starter for Version 1, not a deployed or functional financial app.

## Windows PowerShell quick start

Install Python 3.12 (64-bit) and Git. Open PowerShell in this folder. Use the virtual environment executable directly; activation is not required.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe scripts/init_env.py
.\.venv\Scripts\python.exe manage.py makemigrations accounts
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pip_audit
.\.venv\Scripts\python.exe -m pip freeze | Set-Content -Encoding ascii requirements-lock.txt
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

Open http://127.0.0.1:8000/ locally. No login or posting functionality is available. The preview returns 404 in non-debug mode. Do not expose Django's development server to the internet. Use browser responsive mode at widths 320, 390, 768, 1280 and 1440; inspect overflow, More navigation, keyboard focus and disabled posting buttons. The source screenshots and raw Stitch ZIP remain under design/, never under static/. Font binaries and HTMX/Plotly browser assets are not included; use fallbacks for the shell and install local licensed assets later. No CDN is required.

## Git

Create an empty private repository named noot on GitHub (do not initialise with a README). From this directory:

```powershell
git init -b main
git status --short --ignored
git check-ignore .env db.sqlite3 .venv/
git add .
git diff --cached --stat
git diff --cached --name-only
git commit -m "Day 4: establish Django development foundation"
git remote add origin https://github.com/YOUR_USERNAME/noot.git
git push -u origin main
```

Replace YOUR_USERNAME. Check the staged list before committing. Never commit credentials, .env, databases, customer data, or backups. Review the raw Stitch export before pushing; the supplied design samples are not live data. Do not push if tests or audit reveal blockers. If Git asks for identity, configure user.name and user.email locally (GitHub no-reply email is an option). GitHub authentication happens in your browser or credential manager.

## Scope and verification

This bundle contains the approved source documents, design references, shell templates, settings, and a custom email user model defined before the first migration. Generate and commit the accounts migration on your machine; do not migrate using a default user model. Day 5 implements the financial schema; Day 6 implements actual account flows. Day 4 does not deliver financial services, authentication UI or real chart data. Preview routes are deliberately separate from future authenticated routes. Django runtime checks, dependency audit and browser verification are pending on the owner's Windows machine: Django was unavailable in the packaging environment and installation failed. Python syntax and archive integrity can be checked independently. Requirements use bounded ranges, not a verified lock; freeze after installation. Production config is a starting point only; deployment, HTTPS infrastructure, authentication, rate limits, tenant isolation, backup and privacy controls are later gates. HSTS is limited to the current host pending deployment decisions. CSP will need deliberate revision for locally served chart assets and HTMX. Do not weaken it globally.

Read `docs/DAY_04_ACCEPTANCE.md` before closing Day 4.
