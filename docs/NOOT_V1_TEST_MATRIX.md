# Noot V1 | Financial and release test matrix

Day 2 • Acceptance fixtures, not executed application tests. Currency is NGN unless specified; all figures below are fictional. Amounts in prose are major units unless explicitly marked minor units. Use separate isolated test users and transactions for each case. Expected values assume the proposed policies in the technical architecture are accepted.

## A. Financial engine fixtures

| ID | Setup and action | Expected result | PRD mapping |
|---|---|---|---|
| F01 | 500 USDC at 1,600 NGN/USDC, all seven defaults eligible with sufficient cap | 800,000 total; living 200,000, crypto 240,000, debt 160,000, emergency 80,000, rent 80,000, lifestyle 24,000, giving 16,000 | FR-06–12 |
| F02 | 1 minor unit, 50/50 split, A before B in tie order | A=1, B=0; no lost money | FR-12, NFR-02 |
| F03 | 101 minor units, weights 3333/3333/3334, A before B | A=34, B=33, C=34; total 101 | FR-12 |
| F04 | 100,000 living share, food 60%, electricity 40%, no caps | 60,000 and 40,000; parent total 100,000, not 200,000 | FR-09 |
| F05 | 30,000 data target, 25,000 reserve, proposed 10,000, emergency eligible | Data receives 5,000; emergency receives 5,000 | FR-10–11 |
| F06 | Debt complete, proposed 20,000; emergency needs 8,000; rent eligible | Debt 0; emergency 8,000; rent 12,000 | FR-11,16 |
| F07 | Two buckets direct shares 60 and 40; A capped at 0, B cap 50; route A→B | B direct 40 then redirected 10; unallocated 50 | FR-08–12 |
| F08 | All configured eligible destinations capped; overflow 12,000 | Unallocated 12,000; no loss or infinite loop | FR-11–12 |
| F09 | Negative weight, 99%/101% totals, invalid child sum, self or cyclic explicit route | Reject activation; previous valid rule set remains active | FR-03–04 |
| F10 | Rate missing, zero, negative, NaN, infinity, over precision; negative/zero income | Reject; no event or allocation saved | FR-06–07, NFR-02 |
| F11 | Same-currency 100.005 with input scale 2 | Reject excess input precision; same-currency 100.01 posts 10001 minor units at rate 1 | FR-07 |
| F12 | Foreign conversion exact result 100.005 NGN | Round half up to 100.01 NGN once | FR-07,12 |
| F13 | Post 500 USDC at 1,600, change future rate to 1,700 | Original 800,000 unchanged; new 500 USDC posts 850,000 | FR-05,07,29 |
| F14 | Post with original 25% living rule, activate 20% later with valid balancing changes | Prior share remains 25%; subsequent uses 20% | FR-05 |
| F15 | Monthly food funded 50,000; record 30,000 food expense | Available 20,000; spend 30,000; parent aggregate once | FR-13,19–21 |
| F16 | Monthly bill target 30,000, reserve 30,000; pay 30,000 | Paid=30,000; reserve=0; capacity=0 in same cycle; next month capacity=30,000 | FR-14,22 |
| F17 | Monthly bill target 30,000, reserve 0; pay 30,000 with acknowledgement | Paid=30,000; signed balance=-30,000; same-cycle cap 0, warning visible; next month capacity=60,000 | FR-14,21–22 |
| F18 | Monthly target 30,000, unspent reserve 10,000 at close | New cycle paid=0, carry=10,000, new funding need=20,000; cash unchanged | FR-14,29 |
| F19 | Monthly target 30,000, signed balance -5,000; new cycle | Carry=-5,000, new need=30,000, capacity=35,000 | FR-14,21 |
| F20 | Annual rent 900,000; first month contribution 90,000 | Carry +15,000; next monthly need 60,000; reserve 90,000 | FR-15 |
| F21 | Annual rent 900,000; first month contribution 60,000 | Carry -15,000; next monthly need 90,000; reserve 60,000 | FR-15 |
| F22 | Annual rent 900,000; month 1 funding 240,000, month 2 and 3 no contributions | Carry after months 1/2/3 = +165,000/+90,000/+15,000; month 4 need 60,000; reserve remains 240,000 | FR-15,29 |
| F23 | Annual rent 900,000; contribution 0 for three months | Carry after month 3=-225,000; month 4 need 300,000; reserve 0 | FR-15,29 |
| F24 | Annual rent 900,000, reserve 890,000; proposed 80,000 | Rent takes 10,000; 70,000 redirected or unallocated; no more than annual need | FR-10–11,15 |
| F25 | Annual target 100 minor units across 12 months | First four months 9 minor units, next eight 8; total 100 | FR-15, NFR-02 |
| F26 | Annual rent fully funded 900,000; record annual payment 900,000 | Reserve 0; paid 900,000; annual capacity 0; no duplicate funding | FR-15,20 |
| F27 | Debt initial 500,000, allocate 100,000 then pay 100,000 | Before payment liability 500,000, reserve 100,000, need 400,000; after payment liability 400,000, reserve 0, need 400,000 | FR-16,20 |
| F28 | Debt outstanding 20,000, reserve 20,000; repay 20,000 | Debt complete, reserve 0, allocation cap 0; later share redirects | FR-16,11 |
| F29 | Debt outstanding 20,000; debt repayment entry 25,000 | Reject classification exceeding liability; user can split excess into separate actual expense | FR-16,19–20 |
| F30 | Emergency target 300,000; reserve 300,000 then record 50,000 withdrawal spent | Cap first 0, after withdrawal reserve 250,000 and cap 50,000 | FR-16 |
| F31 | Laptop target 400,000; reserve 400,000; purchase 400,000 | Funded then completed; cap 0 both before and after purchase; history retained | FR-17–18 |
| F32 | Food balance 5,000; spend 7,000 | Warning and explicit confirmation; after post balance -2,000, cash reduces 7,000; other buckets unchanged | FR-21 |
| F33 | Spendable positive balances 70,000; protected 50,000; deficit -20,000 | Recorded cash 100,000, protected 50,000, available to spend 50,000 | FR-26,30 |
| F34 | Opening cash 100,000, existing debt 50,000, no income | Cash 100,000; income 0; debt 50,000; simple net recorded position 50,000 | FR-30 |
| F35 | Web3 reserve 100,000; deploy 60,000, pay 5,000 gas | Reserve 35,000; deployment 60,000 separate from expense 5,000; cash reduces 65,000 | FR-25,30 |
| F36 | Return 60,000 deployed principal and receive 10,000 realised profit | Principal credited to Web3, not allocated as win; only 10,000 recorded as income and percentage allocated | FR-25,30 |
| F37 | Reverse valid current-period expense of 20,000 and replace with 15,000 | Exact +20,000 reversal and -15,000 replacement; net expense 15,000, audit retained | NFR-03, FR-29 |
| F38 | Reverse 100,000 income with several allocation lines | Each original line negated, net income and net final allocation zero; no recalculation under new rules; deficit if funds already spent | FR-05,12,29 |
| F39 | Try same reversal twice or reverse closed-cycle event | Reject; no duplicated cash adjustment | NFR-03, FR-29 |
| F40 | Month boundary at local midnight and repeated cycle initialization | One new cycle only; old data unchanged; no cash movement | FR-14,29 |
| F41 | Existing monthly target 30,000, change to 40,000 midmonth | Current cycle retains 30,000; next cycle target 40,000 | FR-01,05,14 |
| F42 | Fully configured account with no income during month | No synthetic records; actual zero period income; obligations and prior history remain | FR-26,29 |
| F43 | Giving set to zero, other allocations sum to 100% | Valid; no giving allocation; other buckets follow rules | FR-02–03,24 |
| F44 | 500 USDC historical record with current rule and rate changed, view previous month | Historical amount, original rule, final allocation and source still intact | FR-05,07,29 |
| F45 | Initial account, no targets/income, valid custom allocation | Zero dashboard, no fake data; allocation works for uncapped categories | FR-26,30 |

Property tests: split conservation over random positive integers and valid weight sets; never accept above finite capacity; every allocation terminates and all final entries have valid tenant and leaf; zero-sum reallocation never changes cash; repeat equivalent inputs/state/rule order yields identical plans; signed ledger total equals event cash change; monthly/annual transitions create no ledger credits. Test large bounds and rejection of overflow before persistence. Test first-pass order invariance where direct shares are independent, and documented stable tie order where remainder/overflow competes.

## B. Database, integration, security and browser tests

| ID | Test | Expected outcome | PRD mapping |
|---|---|---|---|
| I01 | Submit identical idempotency key twice; then different payload with same key | One financial event; same receipt for identical input; conflict for altered payload | NFR-03 |
| I02 | Force write exception between event and last allocation line | Entire transaction rolls back; no orphan entry/trace | FR-12, NFR-03 |
| I03 | Concurrent income requests competing for remaining 5,000 cap | Sum accepted never exceeds 5,000; remainder redirected; retry without duplication if lock timeout | FR-10, NFR-03,05 |
| I04 | Preview, change rule/expense/target concurrently, then confirm | Refreshed preview required if stale; no incorrect posting | FR-03,12,21 |
| I05 | User A requests B's transaction, category, target, rule or report via normal/HTMX paths | No data leak or cross-user write; 404/403 consistently | NFR-04 |
| I06 | Invalid CSRF token; unauthenticated route; malicious HTML in description | Write denied; protected route inaccessible; stored text escaped | NFR-04 |
| I07 | Sign-up, login, logout, reset password and session expiration | Secure flows; valid tokens only; old invalid sessions inaccessible as applicable | NFR-04 |
| I08 | Database restart, backup then restore into isolated instance | Same row counts, ledger totals, history and user ownership; no unprotected backup | NFR-03,05 |
| I09 | Add valid income source, bill and subcategory in Settings | Usable in correct dropdown; invalid parent/child rejected; referenced categories cannot be silently deleted | FR-01,19,22–23 |
| I10 | Dashboard and reports for mixed income, expenses, correction, opening and deployment | Totals match exact journal; configured and actual allocation charts differ when redirected; historical period filter does not change current balance | FR-26–30 |
| I11 | No income or expenses, or corrections leave zero/negative net chart data | Accurate empty/adjustment view; no fabricated or negative doughnut slice | FR-28 |
| I12 | Full setup and record income/expense on desktop/mobile at 320/390/768/1280/1440 | Complete workflow; no page overflow; accessible mobile More navigation | NFR-01,06 |
| I13 | Keyboard-only use, visible focus, error announcements, chart textual data and colour-independent status | Usable controls and understandable feedback | NFR-06 |
| I14 | Typical dataset: 1,000 transactions/user, representative beta concurrency, documented hardware | Target <2 seconds for standard pages/posts excluding external network; record percentiles and failures, not just mean | NFR-08 |
| I15 | Production deploy check, HTTPS, secure cookies, allowed hosts, secrets, dependencies, rate limit, cache headers | No unresolved critical/high issue; no debug trace or secrets exposed | NFR-04,05,07 |
| I16 | Reproduce environment from pinned dependencies, run migrations and automated tests | Clean reproducible startup and migrations; documented commands | NFR-07 |
| I17 | Review every approved screen and user journey; no false 2FA, automatic payments or wallet claims | UI matches actual supported functionality; no hidden scope expansion | FR-26–28, NFR-06 |
| I18 | Run month change after app idle for several months; rerun transition | Every period closed/opened once; no duplicate cash; correct cumulative rent carry | FR-14–15,29 |
| I19 | Attempt annual rollover with rent still owed | Overdue obligation remains visible and eligible; no duplicated annual liability or automatic forgiveness | FR-15 |
| I20 | Try change base currency after first posting | Rejected with explanation; historical currency unchanged | FR-07,29 |
| I21 | Setup with no debt/rent; adjust valid allocation or route unused shares explicitly | No fabricated liability; setup can complete | FR-01–04,30 |
| I22 | Trigger expense warning for globally insufficient cash even if selected envelope positive | Warning and acknowledgement required; recorded cash and shortfall remain accurate | FR-21,30 |

## C. Release gates

- All FR-01–30 and NFR-01–08 accepted against the PRD and implementation specification.
- All required automated tests and manual desktop/mobile acceptance journeys pass; no critical/high severity financial or security defects remain.
- Production database persistent, access controlled, backup and restore verified; load and concurrency measured before selecting SQLite or PostgreSQL.
- Historical reporting, current cash, target funding and actual payment balances reconcile exactly.
- Deployment documented, beta access controlled and no unfinished feature represented as operational.

These are requirements for future execution. No test in this document has been run against a working Noot application.
