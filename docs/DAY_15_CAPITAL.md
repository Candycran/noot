# Day 15: Web3 Capital

Apply this patch on the accepted Day 14 checkpoint. Run `python scripts/enable_day15.py` after copying the files. It updates URLs, both workspace templates, live layout protection, the category archive guard, and Dashboard/Analytics integration. No schema or dependency changes.

## Accounting policy

Capital deployment and Web3 operating expenses continue to be posted using Expense Log. A deployment reduces cash and increases tracked outstanding principal at reporting-currency cost. A return is a `capital_return` cash credit to the original crypto leaf, not income. It creates no allocation trace. Each return must identify its original deployment (immutable ID stored in the event snapshot); cumulative net returns cannot exceed that deployment's original reporting-currency cost. No transfer of actual money occurs.

Enter only actual principal returned. If proceeds exceed remaining cost, split the receipt into principal returned and separately recorded actual profit using Income Log and its existing Trading profit source. This is manual bookkeeping, not automated gain calculation; two postings are separate transactions. Use the same reporting currency basis and consistent manually entered FX rate. The capital summary's trading-profit source figure counts the saved label Trading profit only, not arbitrary custom/renamed sources. No unrealised gains, wallet data, valuation or realised loss write-off. A partially recovered or lost position remains outstanding at recorded cost until a separately approved reconciliation policy exists. Do not invent a return, expense, or income to close it. A loss write-off is a noncash change, not an expense debit to tracked cash. Previously archived deployment categories with outstanding principal require controlled reconciliation; the patch does not reactivate them automatically.

## Invariants

- One linked deployment per return; correct owner, category, eligible date, positive exact converted amount, no return above outstanding cost. A deployment can predate the current month, but new return dates must be in the open local month and not before deployment.
- Signed previews expire in 900 seconds. Recalculate under the existing financial lock and reject stale state. An identical confirmation returns the same receipt before revision validation. Check history if a confirmation expires or the outcome is uncertain.
- Return event, ledger credit, audit and revision commit atomically. Day 15 introduces no correction endpoint. The principal calculation validates reversals for the future correction milestone; a deployment with dependent returns must not be reversed before its returns.
- Dashboard and Analytics reconcile linked capital history; principal returns count as cash inflows, not wins or allocation credits. Selected-month metrics are independent of current cash and all-time principal.
- Capital history includes crypto leaf outflows and returns, paginated at 20 entries. The original Stitch previews remain unchanged; live content adapts the cards, capital buckets and operating ledger for actual data and the return form.

## Verification

Standalone suite: `python -m pytest tests/test_day15_capital_math.py -q` (23 cases). Django integration: `python -m pytest tests/test_day15_capital.py -v` (15 cases). Run full pytest suite, manage.py check, makemigrations --check --dry-run, pip check, pip_audit and SQLite integrity checks. Test the desktop/mobile `/capital/` page, partial and full returns, over-return, duplicate confirmation, historical filters and receipt ownership. No Django runtime or browser rendering has been verified by the patch author. Concurrency testing remains a release gate.
