# Day 11: Annual rent and live income posting

## Apply

Back up SQLite with all writers stopped. Merge Day 10, branch `day-11-rent-and-posting`, copy the patch contents to the root containing manage.py, and run `python scripts/enable_day11.py`. No migration/dependency changes are expected. The patch replaces Day 9 posting and Day 10 target services/views and the two live content templates; it does not replace the original Stitch references. Review local modifications before copying. The two old test files update only superseded Day 8 preview and Day 10 rent guard assertions.

## Rent policy

The twelve planned amounts sum exactly to the annual amount in minor units. Allocate the integer remainder to earliest months. Opening reserve enters first-month carry once. `carry_out = carry_in + net_new_funding - planned`. `effective_need = max(0, planned - carry_in)`. Contributions are attributed allocation credits and matching reversals, plus attributed opening/reallocation movements if implemented later. Actual rent payments affect the annual liability and reserve, not the funding milestone contribution counter. Future milestone carry is unknown until the earlier period ends. Monthly schedule need is informational; annual capacity is the remaining unpaid amount less positive reserve plus deficit recovery while unpaid. No rollover creates cash.

Existing Day 10 rent targets are initialized by explicit Update funding periods or income preview. Closing elapsed months and initializing schedules are idempotent under the existing owner lock. Ordinary GETs are read-only. Unpaid annual obligations remain overdue and eligible for funding; subsequent overdue credits reference the annual cycle without a closed monthly attribution. Renewal is available after the previous annual cycle closes as paid and the new cycle start has no activity. Rolling unpaid rent into a new obligation is not implemented; retain overdue state instead. Actual expense/repayment workflows, opening balance and corrections are not available publicly today. The existing restriction against new targets with already-attributed current-cycle activity remains.

## Posting

POST preview validates the income and financial revision, advances elapsed periods under the same owner lock, and recalculates the final allocation. It may write period metadata but cannot write financial events, credits or traces. The server signs the exact intent and plan with a 15-minute expiry; the token is not encrypted, must stay in the submitting browser, and must never be logged/shared. No arbitrary capacity or amount from a confirmation POST is used. The confirmation form shows the exact snapshot. Editing the separate income form requires another preview. Confirm POST verifies signature and owner and calls the existing atomic posting service, which revalidates rules, date, revision, capacity, plan, reconciliation and idempotency. The same unexpired confirmation token returns the original receipt after a successful submission. If confirmation is uncertain and the token expired, inspect Income History before creating a new request. A new request ID can legitimately create another win. Do not assume all duplicate amounts are errors. The existing Day 9 stale checks reject changes after preview; re-preview rather than silently changing a user's confirmed allocation. This is local-development posting, not a production release.

## Checks

`python -m pytest tests/test_day11_rent_math.py -q` (23 cases)
`python -m pytest tests/test_day11_integration.py -v` (15 integration cases; run locally)
`python -m pytest -q`
`python manage.py check`
`python manage.py makemigrations --check --dry-run`
`python -m pip check`
`python -m pip_audit`

Standalone regression suite Day 8–11: 136 passed in authoring environment. Django is not installed in that environment; database/HTTP/visual verification not performed. Before accepting, use a disposable test account, create debt/savings/rent and monthly targets before first win, inspect final allocations, confirm once and repeat the same token, verify receipt and journal conservation, inspect rent month progress, test staleness and account isolation. Actual multi-connection contention testing and production deployment checks remain outstanding. Do not use real financial records until accepted. Dashboard and expense pages still pending later milestones.
