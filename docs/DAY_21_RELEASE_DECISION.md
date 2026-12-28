# Noot V1 | Day 21 release decision record

**Current status:** Private technical preview deployed to `https://nootfinance.pythonanywhere.com/` according to owner. Public registration remains disabled.

**Decision:** PUBLIC RELEASE: **NOT APPROVED**. Do not use this free, single-worker SQLite configuration for unrestricted access by external users who will enter real financial information. Passing the automated checks below is insufficient to change that decision.

## Evidence recorded before Day 21

- Owner reported successful appearance of hosted website, 28 December 2026.
- Day 20 source preflight and all local groups passed on commit `22829e6` according to owner output.
- Pre-Day-20 597 Django regression tests, 30 cross-browser, 2 concurrency passed; 4/4 existing account audits passed. These were performed locally, not on the hosting platform.
- PythonAnywhere hosted: 4 initial migrations applied; `collectstatic` copied 26 files; storage review PASS; production Django check 2 non-blocking HSTS subdomain/preload warnings; admin email correction verified; owner reports URL works.
- No evidence yet for password-reset delivery, production cookie tests, off-host encrypted backups, isolated restoration, live multi-user isolation or sustainable public capacity.
- The running server used the storage-review script fix uploaded directly to PythonAnywhere. Include that fix in GitHub source before marking release source reproducible.
- The source arrived at PythonAnywhere as GitHub's branch ZIP because the repository is private; the hosted directory is **not** a Git checkout. Confirm source fingerprints against the corresponding local Git checkout.

## Decision criteria

**Private preview with synthetic information:** Possible after the required hosted smoke checks pass, with access restricted to the project owner and explicit permission to use synthetic data only.

**Public, real-user release:** Blocked until an operator has demonstrated tested backups/restore, confidential data protection, proper user enrollment and isolation, sustained hosting capacity, monitoring, incident response and a database/deployment strategy suitable for real financial records. A free account with 1 web worker and 512 MiB storage may not meet those requirements.

## Final sign-off

- Owner acceptance: **Pending**
- Unresolved critical/high bugs: **Unverified**
- Hosted backup recovery: **Unverified**
- Production security review: **Unverified**
- Final release verdict: **Private preview in testing / no public release**
- Day 21 source commit/branch: **Pending**

Keep this file honest. Do not convert tests marked `not_run` to `passed` without actually performing the test and recording non-sensitive evidence.
