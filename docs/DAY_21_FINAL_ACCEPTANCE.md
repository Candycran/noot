# Noot V1 | Day 21 final acceptance and go/no-go review

**What this kit does:** Adds read-only hosted checks, a manual acceptance matrix, the final decision record, and a correction synced from the PythonAnywhere storage-review fix. No app logic, financial records, migration or signup setting is modified.

**Production address:** https://nootfinance.pythonanywhere.com/

## Step A: On Windows, install in the project checkout

Extract ZIP. Copy contents of `noot_day21_patch` into your Noot root next to manage.py. Use branch `day-21-final-acceptance` created from current `main` after Day 20 has been merged. Do not copy `.noot.env` or SQLite databases into Git.

From PowerShell with the Noot virtual environment active:

    git status
    git switch main
    git pull --ff-only origin main
    git switch -c day-21-final-acceptance
    python -m pytest tests/test_day21_release.py -v
    python scripts/day21_verify.py --fingerprints
    python scripts/day21_verify.py --public

`--public` only makes anonymous HTTPS GET requests to the exact Noot domain. It does not log in, send an email, write transactions or change the application. A failed public test may reflect outbound network restrictions; read its *safe* summary, then inspect website manually. The anonymous home redirect test verifies `/` leads to `/login/` when logged out. Header warnings need manual investigation, not arbitrary disabling of HTTPS policy.

## Step B: PythonAnywhere host read-only verification

PythonAnywhere received the source as GitHub ZIP, so there is no Git repository in `~/noot`. Upload the Day 21 ZIP via PythonAnywhere Files into `/home/nootfinance/` and in Bash:

    cd ~
    mkdir -p ~/noot_day21_upload
    unzip -q -o ~/Noot_Day_21_Final_Acceptance_Patch.zip -d ~/noot_day21_upload
    cp -a ~/noot_day21_upload/noot_day21_patch/. ~/noot/
    cd ~/noot
    source ~/.virtualenvs/noot/bin/activate
    python scripts/day21_verify.py --host
    python scripts/day21_verify.py --fingerprints

This does not replace WSGI, the live database, or `.noot.env`. It puts the same fixed storage script into the GitHub version. `--host` loads the private config locally, prints only safe boolean checks and runs `SELECT 1` against the existing database. No user financial data is queried or displayed. **Do not paste `.noot.env` or Django secrets into chat.**

Compare the fingerprints printed by Windows and PythonAnywhere. Matching files must have identical 16-character hash fragments. If any differ or say null, stop and reconcile before claiming reproducible deployment. In particular, check that `deployment/day20_release.py` is present: if absent, the Day 20 branch was not merged into the GitHub `main` used for the ZIP.

## Step C: Manual hosted checks, only fictional amounts

Use `docs/DAY_21_ACCEPTANCE_MATRIX.csv`. Complete and mark each item `passed`, `failed` or `blocked` and add short non-sensitive notes. Do not save screenshots of personal financial data or real authentication secrets. If you test password reset, use only your own account and do not send reset links or tokens into chat.

- Log out, open the site in a private window on phone and desktop. Confirm the homepage asks for login. Try using private dashboard URL while logged out.
- Log into the administrator account; use an entirely fictional income, expense and target. Verify reflected amounts in Dashboard, Financial History and Analytics; verify logout.
- Test the existing-cash and debt-correction workflow with invented values in a separate test target; do not add real investment or banking information.
- Verify registration is closed. Do not change `NOOT_ALLOW_REGISTRATION` to True merely to test signup.
- Request a password reset for the test/admin email; check the actual email was received and the link works. Confirm secure sessions/cookies in developer tools without copying cookie values.
- In PythonAnywhere's Web tab press Reload once while signed out, then check that the previous fictional record still exists; record only an aggregate result, no values.
- Arrange an encrypted backup **off PythonAnywhere** and restore it to a **separate isolated database copy**, then perform `noot_audit`. The earlier SQLite `--review-storage` probe is not an off-host recovery test. Do not overwrite the running database, use a production database as an ad-hoc restore target, or copy backups into a public/GitHub folder.
- On mobile, check 320/390 width, labels, collapsed sidebar and charts. Check keyboard use and focus. Review Web tab error logs for errors, avoiding publication of personal details.

## Step D: Record decision

On Windows, after editing the CSV statuses (keep CSV in your branch):

    python scripts/day21_verify.py --matrix

A nonzero exit code means some checks remain incomplete. The script never approves public registration even if every row is marked passed, because a manually edited file cannot establish audited security and operations.

## Step E: GitHub checkpoint

After standalone tests and review:

    git add deployment/day21_release.py scripts/day21_verify.py tests/test_day21_release.py
    git add deploy/pythonanywhere/prepare.py docs/DAY_21_FINAL_ACCEPTANCE.md
    git add docs/DAY_21_ACCEPTANCE_MATRIX.csv docs/DAY_21_RELEASE_DECISION.md
    git diff --cached --check
    git diff --cached --stat
    git commit -m "Day 21: record hosted acceptance and release decision"
    git push -u origin day-21-final-acceptance

Keep the branch until the hosted acceptance evidence is reviewed and checked, then merge into `main` by normal fast-forward/PR practice. The local GitHub commit does not update PythonAnywhere automatically because the repository is private and the host uses a ZIP copy.

## Final distinctions

- **Website online** is a hosting milestone, not security sign-off.
- **Private technical preview** means owner-only access and invented amounts; registration closed.
- **Public availability** means external users can open the login page; it does not authorize real financial data use.
- **Public product launch** needs verified privacy, durability, recovery and capacity. Do not promise a free single-worker host will meet it.

Provider free tier: 1 web app, 1 worker, 512 MiB storage, monthly renewal. See https://help.pythonanywhere.com/pages/FreeAccountsFeatures/.
