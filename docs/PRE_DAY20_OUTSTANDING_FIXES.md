# Noot V1 | Pre-Day-20 outstanding fixes

## Scope and safety

This patch is based on the supplied Day 4–19 implementation archives. It is a focused correction, not a replacement application or a UI redesign. There are no migrations or new third-party dependencies. Do **not** apply it to uncommitted work: stage existing changes and commit or stash safely, then run `git apply --check` first. Database backups and existing transactions are preserved.

## Issue-by-issue disposition

| # | User-reported item | Code path and correction |
|---|---|---|
| 1 | Target creation failure | `targets/forms.py`, `targets/views.py`, `targets/services.py`: owner-scoped form and pre-save constraints with clear error reporting; duplicate target detection. |
| 2 | Target type/frequency validation | `targets/validation.py`: one compatibility policy matching the existing `Target` model check constraint. Monthly/annual for bills; rolling for debt/savings; annual for rent; one-time for purchases. |
| 3 | User-friendly messages | Field-level messages, preservation of entered target values, top-level error alerts, and errors before any target is saved. |
| 4 | Large transparent logo | Replace opaque, widescreen `brand-521a53c620fa.png` with the approved transparent SVG wordmark already in `static/noot/brand/noot-wordmark.svg`. |
| 5 | Static sidebar | Desktop sidebar uses sticky, viewport-height internal scrolling. |
| 6 | Persistent header | Desktop header uses sticky positioning; mobile header retains its sticky positioning. |
| 7 | Profile icon | Accessible profile-icon links in desktop header, desktop sidebar and mobile header/drawer. |
| 8 | Collapsed sidebar | Stable 72px width via CSS, all icon links preserved, button title/ARIA and expanded state updated; labels hidden only within sidebar. |
| 9 | Active navigation highlighting | Server-derived `aria-current="page"` for desktop and mobile routes; matching active-state CSS. |
| 10 | Duplicate empty states | Dashboard breakdown uses a single empty message. Target cards no longer repeat the empty table. Analytics global empty announcement removed while section-specific messages remain. |
| 11 | Autofill in dark mode | Browser autofill text, caret, background and focus contrast corrected. |
| 12 | Previously unrecorded existing cash after posting | New **balance reconciliation** action in the append-only journal. User enters verified current category cash, an evidence reference, a reason and explicit attestation. The transaction posts only `verified - recorded`, never the full verified figure, as `opening_cash` classified `late_cash_reconciliation`. This does not reallocate income or represent earnings. |
| 13 | Annual rent funding table | Rent cards span the full available grid; readable column names, exact currency strings, keyboard-scrollable horizontal table, sticky month and tabular numerals. |
| 14 | Chart styling and animation | Existing Plotly charts have improved lines/markers/hover styling; doughnut and dashboard bar transitions respect reduced motion. |
| 15 | Dashboard financial visualisations | Added exact net cash movement and constituent movements for the selected period. Source remains the reconciled journal, not current rule percentages. |
| 16 | Test E debt repayment correction | Integration test creates debt target, posts income and repayment, reconciles previously omitted cash and performs an append-only repayment correction, asserting actual liability, cash reserve and journal integrity. |

## Late cash reconciliation policy

The legacy **initial opening cash** action remains restricted to an account that has not posted ordinary transactions. This new action covers missing previously held money *after* transactions are present.

1. Select an owned, active, terminal financial category. For example, Debt Repayment.
2. Consult your actual bank statement or cash count. Enter the **verified current category cash** in the account's reporting currency, not the sum of all prior deposits and not an investment market value.
3. Provide a unique balance reference (statement date or other identifiable record), an explanation and an explicit attestation that the cash is not recorded elsewhere in Noot.
4. The application reads the category's net ledger balance under the existing financial owner/revision lock, checks the reference has not been used for an active reconciliation and calculates the **positive** gap. Zero or negative gaps are rejected with an explanation.
5. The preview executes the real transaction inside a rolled-back savepoint. The signed confirmation applies an `opening_cash` event (classification `late_cash_reconciliation`) and the exact difference as a positive category entry. The event retains the evidence reference, previous recorded balance and verified balance in `label_snapshot`.
6. The transaction has **no IncomeSource, RuleSet or AllocationTrace** and does not affect earned income or the allocation percentages. It uses today's local date. The current target and rent funding month must be open if the chosen category has a target. Reversals remain available under the existing correction restrictions.
7. Repeating the same verified balance cannot add a duplicate credit because the current ledger already equals that balance. Reusing the evidence reference is blocked until any original reconciliation has been reversed.

**Limit:** Noot does not access a bank or wallet statement and therefore cannot independently prove that a manually stated balance is genuine. Reconciliation prevents mathematical double posting of the same verified balance, but the user is responsible for verifying the external balance and not entering the same money in multiple categories. This is an explicit V1 limitation, not a claim of automatic financial verification.

### Example: late debt reserve and corrected repayment (Test E)

- Create a rolling debt target of NGN 500,000, before recording other financial activity.
- Post NGN 200,000 income. The default debt allocation is NGN 40,000.
- Record a NGN 30,000 actual debt repayment, leaving a NGN 10,000 debt reserve and NGN 470,000 outstanding liability.
- Confirm the **current actual debt-category reserve** is NGN 110,000, of which NGN 100,000 was never recorded in Noot.
- Enter `110000` as the verified current balance in Financial History -> Add previously unrecorded existing cash. The journal must post only NGN 100,000, not NGN 110,000.
- Correct the earlier NGN 30,000 repayment to NGN 20,000 using its receipt. The journal reverses the original NGN 30,000 and posts a replacement NGN 20,000.
- **Expected:** actually repaid NGN 20,000; outstanding debt NGN 480,000; debt-category cash reserve NGN 120,000. Earned income remains NGN 200,000. Journal links reconcile.

## Local acceptance checks

Run with the development server stopped and the existing `.venv` active:

```powershell
python manage.py check
python manage.py makemigrations --check --dry-run
python -m pytest tests/test_pre20_reconcile_math.py -v
python -m pytest tests/test_pre20_targets.py tests/test_pre20_reconciliation.py -v
python -m pytest -q
python manage.py noot_audit --all-users --reports
```

Use a disposable test account for the manual validation. Check Targets, Bills, both Financial History views, Dashboard, Analytics and profile/navigation at widths 320, 390, 768, 1280 and 1440. Check `Tab`, `Shift+Tab`, and Escape with the collapsed sidebar/mobile drawer. Verify reduced motion and dark-mode saved/autofilled values.

Do not treat `505 passed` from Day 18 as verification for this new patch. It must be retested. Day 17 browser failures must also be resolved or documented before accepting Day 20.

## Release decision

This patch does not create a public deployment, enable real wallet connectivity or modify the production security settings. Proceed to Day 20 only after the financial correction tests, regression, data-recovery plan and the outstanding browser acceptance evidence have been reviewed.
