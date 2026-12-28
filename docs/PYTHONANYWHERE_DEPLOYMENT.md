# PythonAnywhere deployment and rollback

**Audience:** Noot repository owner. **Current environment:** `nootfinance.pythonanywhere.com` on PythonAnywhere Free, with the application under `/home/nootfinance/noot`.

## What must remain private

- `/home/nootfinance/.noot.env` holds the production secret and SMTP configuration; never include it in Git or a release archive.
- The production SQLite path is supplied by `NOOT_SQLITE_PATH` and must remain outside the checkout. Never delete or overwrite the database when replacing source files.
- The original Django WSGI file lives under `/var/www/`; it is configured in the PythonAnywhere Web tab and is not a Git repository file.
- `/home/nootfinance/noot/staticfiles` is generated with `collectstatic`; it is not the application database.

## Controlled source update

1. Finish the local test suite and inspect the Git diff. Take a local backup, excluding private material from the public archive.
2. Keep public registration closed. In PythonAnywhere, complete the hosted backup and isolated restore checks before updating the application. Do not continue if recovery is unverified.
3. Upload the approved **source-only** ZIP through PythonAnywhere's Files tab. Extract it into a **new staging directory**, not directly over the running application.
4. Review the new source for compatibility with the existing Python 3.13 virtual environment and current database migrations. Confirm the private `.noot.env` is untouched and the production database path remains unchanged.
5. Copy or switch only the approved code into the application directory using an explicit, tested rollback plan. Do **not** delete `~/noot` indiscriminately.
6. In PythonAnywhere Bash, activate the existing virtual environment and run:

   ```bash
   cd ~/noot
   source ~/.virtualenvs/noot/bin/activate
   python -m pip install --no-cache-dir -r requirements.txt
   python scripts/day19_static.py --generate-plotly
   python deploy/pythonanywhere/manage_private.py check --deploy
   python deploy/pythonanywhere/manage_private.py migrate --plan
   python deploy/pythonanywhere/manage_private.py collectstatic --noinput
   ```

7. Apply migrations **only after** reviewing the plan, verifying the database backup and approving schema changes. The current repository cleanup includes no intended schema migration.
8. In the Web tab, check that the virtual environment is `/home/nootfinance/.virtualenvs/noot`, `/static/` maps to `/home/nootfinance/noot/staticfiles`, and Force HTTPS remains enabled. Then reload the web application.
9. Re-test anonymous sign-in, existing owner sign-in, logout, restricted registration, chart and static assets, and data persistence across a reload. Inspect the error log before calling the update complete.

## Rollback

Preserve the known-good source snapshot before switching files. If application checks or smoke tests fail, restore that snapshot, regenerate static files and reload the web application. **Do not roll back the database by copying an older SQLite file over an active database.** Database recovery must follow a separately validated restoration procedure, with all writers stopped and an off-host backup available.

## Free plan notice

PythonAnywhere Free currently specifies one worker and a one-month web-app expiry/renewal cycle. Renew the website from the Web tab as required. This is free hosting with operational limitations, not a permanent availability guarantee.

Official references: [Deploy an existing Django project](https://help.pythonanywhere.com/pages/DeployExistingDjangoProject), [Static files](https://help.pythonanywhere.com/pages/DjangoStaticFiles/), [Reloading a web app](https://help.pythonanywhere.com/pages/ReloadWebApp/), [Free account features](https://help.pythonanywhere.com/pages/FreeAccountsFeatures/).
