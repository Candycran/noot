# Noot | Version 1 technical architecture

Day 2 deliverable • Proposed implementation specification • 29 November 2026

Baseline: approved Noot V1 PRD and the project owner's *Detailed Procedure of How the Financial Operating System Works*. The approved Stitch screens are the presentation reference. This document resolves implementation details provisionally; the policies in section 11 require owner confirmation before coding the affected services. No application has been implemented or tested yet.

## 1. Scope and architecture

Build a responsive authenticated web application, not a native app, wallet, exchange or payment system. Manual recording of actual income and expenses, automatic allocation, targets, redistribution and reporting constitute the complete V1 financial scope. The system tracks recorded money, not externally verified bank or wallet balances. No wallet connection, live trading, automatic transfers, AI, offline sync or subscription billing.

Use one modular Django application: Python 3.12, Django 5.2 LTS, Django templates, custom CSS, HTMX, minimal vanilla JS, Pandas, Plotly, SQLite for development and limited beta, pytest/pytest-django and Playwright. Pin compatible supported patch versions at environment setup. PostgreSQL is a migration option and must be used if beta concurrency or hosting constraints make SQLite unsafe. Streamlit and NumPy are not direct application dependencies; no separate REST API or React build is necessary. Use a custom Django user model before first migration, with unique normalized email and Django password hashing. A Django form/view is the transport, not the business logic. All calculations run in services callable independently by tests.

```mermaid
flowchart TD
    U[Desktop and mobile browsers] --> V[Django views and templates / HTMX]
    V --> A[Authentication and user-scoped validation]
    A --> S[Financial command services]
    A --> R[Reporting queries]
    S --> E[Decimal conversion, allocation, target and rollover engine]
    E --> D[(SQLite financial journal and configuration)]
    R --> D
    R --> P[Pandas summaries and Plotly charts]
    P --> V
```

Service boundary: command services alone write financial records. Selectors and reporting functions are read-only, except an explicit idempotent period initialization/closure command before reporting. HTML GET requests do not post money or mutate configuration. Never let browser-provided values determine a converted amount, target capacity, ownership, or allocation result. Charts and previews are projections, not the source of truth.

## 2. Information architecture and user flows

| Screen / URL | Main functionality | PRD coverage |
|---|---|---|
| `/accounts/signup/`, `/accounts/login/`, `/accounts/password-reset/` | Registration, login, reset; profile under settings | NFR-04 |
| `/setup/` | Base currency, sources, default categories, rules, targets, priorities; resume draft | FR-01–05, 13 |
| `/` | Available spending, current balances, period totals, charts, target progress, recent records | FR-26–30 |
| `/income/`, `/income/new/`, `/income/<id>/` | Record a Win, preview, confirmation/receipt, history and filters | FR-06–12 |
| `/expenses/`, `/expenses/new/`, `/expenses/<id>/` | Expense form, dependent categories, balance preview, warning and history | FR-19–21 |
| `/budgets/` | Buckets, subcategories, allocation settings link, balances and configured doughnut | FR-01–05, 08–09, 23–25 |
| `/targets/`, `/targets/<id>/` | All target types, debt, rent, reserves and progress; edit definitions in Settings | FR-13–18 |
| `/bills/` | Recurring funding and payment status; record payment via expense form | FR-22 |
| `/capital/` | Web3 reserved funds, deployment/use and operating costs | FR-25 |
| `/reports/` | Income and expense trend, actual breakdown, historical cycles and progress | FR-28–30 |
| `/settings/` | Sources, currency, categories, weights, priorities, target definitions, account preferences | FR-01–05, 13, 22–24 |

Desktop: approved sidebar with quick actions in header. Mobile: Home, Income, Expenses, Targets, More; More exposes all secondary screens and Settings. Onboarding uses the approved three-step visual direction: currency, allocations, priorities/targets. Setup is incomplete until a valid rule set is active; zero balances and no targets are legitimate. Do not require debt or rent from users who have none. If targets are not configured, ordinary uncapped allocations still work. New accounts contain no fictional transactions. Protect any route that reads or writes user financial data.

```mermaid
flowchart TD
    A[Sign up or sign in] --> B{Setup complete?}
    B -->|No| C[Currency and categories]
    C --> D[Allocation rules total 100 percent]
    D --> E[Targets and ordered priorities]
    E --> F[Dashboard]
    B -->|Yes| F
    F --> G[Record a win]
    G --> H[Validate and preview conversion and allocation]
    H --> I[Confirm and atomically post]
    I --> F
    F --> J[Record expense or bill payment]
    J --> K[Validate category and warn if short]
    K --> L[Confirm and atomically post]
    L --> F
    F --> M[Settings]
    M --> N[Validate and activate rule revision]
    N --> F
```

Income preview and expense preview use the same service logic as posting but do not write. Submit with an idempotency key and a revision/state token. Re-read live balances under a write transaction; if projected allocations or warning status changed, show the refreshed preview and require confirmation. Duplicate identical submissions return the existing receipt, while the same key with a different payload is rejected. Dashboard refreshes from committed data only. POST for activation, changes, correction and posting, CSRF-protected. Use redirect-after-POST or equivalent HTMX response to avoid accidental replay.

## 3. Data architecture

### 3.1 Conventions and money

UUID public identifiers, Django internal user identifier, timezone-aware UTC timestamps, user-selected IANA timezone for financial periods (proposed default Africa/Lagos for NGN onboarding, otherwise explicitly select timezone). Store a separate local transaction date and posted timestamp. Base currency is fiat in V1, with explicit minor unit scale (NGN/USD 2). Source assets may be fiat or crypto. Each original quantity and exchange rate is stored as a canonical decimal string (no exponent, no float; precision limit documented and validated, e.g. quantity up to 18 fractional places for ETH and rate up to 18). Validate finite, positive numbers and bounded magnitudes, reject unsupported currency precision. Use signed 64-bit integer base-currency minor units, check magnitude and aggregate overflow; perform authoritative arithmetic with Python integers/Decimal at sufficient context precision (e.g. 80 digits given input bounds). Round base conversion once, ROUND_HALF_UP, to minor unit. Use exact integer basis points for percentages, 10,000 = 100%, and accept at most two decimal percentage places. SQLite DecimalField is not used for authoritative monetary storage because SQLite decimal handling can involve binary floating point.

A category tree has one bucket level and optional subcategories. Only terminal leaf accounts hold balances. Unallocated is a reserved system leaf outside user percentages. If a category already has postings, do not convert a funded leaf into a parent or move its children silently; require explicit migration or keep its existing identity. Archive rather than delete used categories and retain snapshots. Each leaf is classified spendable or protected (user-defined within allowed role defaults); all goal reserves and Web3 capital are protected by default. One active target per leaf; separate targets require separate leaves (prevents double attribution).

### 3.2 Entity relationship diagram

```mermaid
erDiagram
    USER ||--|| FINANCIAL_PROFILE : owns
    USER ||--o{ CATEGORY : defines
    CATEGORY o|--o{ CATEGORY : parent
    USER ||--o{ INCOME_SOURCE : defines
    USER ||--o{ RULE_SET : versions
    RULE_SET ||--o{ RULE_SHARE : contains
    CATEGORY ||--o{ RULE_SHARE : receives
    RULE_SET ||--o{ REDIRECT_RULE : defines
    USER ||--o{ TARGET : owns
    CATEGORY ||--o{ TARGET : funds
    TARGET ||--o{ TARGET_REVISION : versions
    TARGET ||--o{ TARGET_CYCLE : tracks
    TARGET_REVISION ||--o{ TARGET_CYCLE : governs
    USER ||--o{ FINANCIAL_EVENT : posts
    RULE_SET o|--o{ FINANCIAL_EVENT : applies
    FINANCIAL_EVENT ||--o{ LEDGER_ENTRY : produces
    CATEGORY ||--o{ LEDGER_ENTRY : receives
    TARGET_CYCLE o|--o{ LEDGER_ENTRY : attributes
    FINANCIAL_EVENT ||--o{ ALLOCATION_TRACE : explains
    USER ||--o{ AUDIT_EVENT : owns
```

### 3.3 Logical tables (implementation contract)

All tables containing tenant data are reachable from user ownership. For tables with both a user FK and a related object FK, the command service verifies their ownership matches; do not rely on a UUID for authorisation. Index common `(user, local_date)`, `(user, status)`, `(category, cycle)`, `(target, start_date)` lookups. Use protected foreign keys for referenced history, explicit constraints and migrations. Django handles auth/session tables.

| Table | Core fields | Constraints / notes |
|---|---|---|
| `accounts_user` | id, email, password hash, is_active, created_at | Unique normalized email; no passwords in logs |
| `financial_profile` | user_id, base_currency, minor_scale, timezone, setup_complete, active_rule_set_id, revision | One per user; lock base currency after first posting; revision increments on financial/settings changes |
| `category` | id, user_id, parent_id nullable, code, name, role, spendable, archived_at | Unique stable code per user, max depth 2, system unallocated protected from deletion; targets and postings only at leaves |
| `income_source` | id, user_id, name, archived_at | Unique normalized name per user; archive referenced records |
| `rule_set` | id, user_id, version, state (draft/active/retired), activated_at, created_at | Unique user/version, at most one active via constraint or pointer; activated revision immutable |
| `rule_share` | id, rule_set_id, category_id, weight_bps, tie_order | Unique rule/category; 0–10000; major bucket weights sum to 10000, each active split sums to 10000; aggregate validation in activation service |
| `redirect_rule` | id, rule_set_id, origin_category_id nullable, destination_leaf_id, rank | Unique rank and destination within route; null origin = global fallback; same user, no self-route; reject explicit directed cycles; no repeat visit |
| `target` | id, user_id, category_id, kind (monthly/annual/rolling/one_time), subtype (ordinary/bill/debt/savings/rent/purchase), name, archived_at | One active target per leaf; compatible kinds/subtypes |
| `target_revision` | id, target_id, revision, amount_minor, start_date, due_date nullable, frequency, priority, effective_at, annual_advance_allowed | Positive amount; immutable revision, version unique; changes scheduled as described below |
| `target_cycle` | id, target_id, revision_id, start_date, end_date_exclusive nullable, status, opening_minor, carry_in_minor, planned_minor, close_snapshot nullable | Unique target/start, nonoverlap, closed snapshots immutable; annual monthly schedule uses child rows below |
| `rent_month` | id, annual_cycle_id, month_index, start_date, end_date_exclusive, planned_minor, carry_in_minor, closed_funding_minor nullable, carry_out_minor nullable | Unique annual cycle/month index, 1–12; annual monthly planned amounts sum exactly to annual target |
| `financial_event` | id, user_id, kind, local_date, posted_at, posting_seq, source_id nullable, category_id nullable, target_cycle_id nullable, currency, original_quantity_text, fx_rate_text, base_amount_minor, rule_set_id nullable, description, notes, payment_method nullable, classification, reverses_id nullable, request_key, request_hash | Positive amount for income/expense/opening; reversal sign derived from kind and referenced event; unique user/request_key and user/posting_seq; at most one reversal per event; immutable posted records |
| `ledger_entry` | id, event_id, category_id, target_cycle_id nullable, rent_month_id nullable, signed_delta_minor, entry_kind, reverses_entry_id nullable | Signed leaf balance movement; no zero lines; corrections negate exact entries; one expense debit, one or more allocation credits; no parent monetary rows |
| `allocation_trace` | id, event_id, origin_leaf_id, destination_leaf_id, amount_minor, reason, sequence, ledger_entry_id | Positive normal allocation trace (reversal linked through event/entry); one trace per final portion, original origin retained; reasons direct/capped/redirect/unallocated |
| `audit_event` | id, user_id, action, entity_type, entity_id, created_at, revision_ref | Append-only metadata for financial and security-relevant changes; omit secrets and unnecessary private values |

`financial_event.kind`: income, expense, opening_cash, correction_reversal, capital_deployment (classified cash outflow via Expense Log), capital_return (classified inflow), internal_reallocation (only explicit authorised movement, if needed for opening/expense funding, no separate product screen). Opening liability is the initial amount in a debt target revision, not cash or income. Cash opening entries may be assigned to a leaf to represent an existing reserve; do not invent cash to match an existing liability. Target cycle snapshots and rent month close rows are derived period records, never a second source of money. Persist exact category/rule identities; rename labels with versioned snapshots on posted records/revisions where historical names matter. Keep an archived label available for reporting.

## 4. Ledger and financial calculation rules

### 4.1 Source of truth and balances

Use a small append-only envelope journal, not a full banking ledger. For each event, sum of signed leaf deltas equals the change in recorded cash: income/opening/capital return positive, expense/capital deployment negative, internal reallocations zero, reversals exact negatives. Parent balance is sum of descendants, never parent plus child allocations. Unallocated is visible and does not represent an extra asset. Funding cycles do not create cash and do not reset physical/recorded envelope balance to zero.

Let `B(l)` be cumulative signed ledger entries for leaf l. `C = sum(B(l))` is recorded cash, which can be negative if the user records outflows greater than recorded inflows. `P = sum(max(0,B(l)))` over protected leaves. `S = sum(max(0,B(l)))` over spendable leaves (unallocated included only if marked spendable; proposed default yes, shown separately). Safe available spend = `max(0, min(S, C-P))`. This conservatively reserves protected money and recognises deficits in any envelope. Show cash, total protected, unallocated, and negative bucket balances separately; do not hide a shortfall by flooring every display. A positive envelope is not proof of actual money in a bank or wallet. Net recorded cash = opening cash + recorded inflows - recorded outflows plus corrections. Net financial position in V1 = recorded cash minus outstanding recorded debt, with deployed capital disclosed separately (no price valuation or claim of verified net worth). Allocations, savings earmarks and reserve movements do not change C.

### 4.2 Conversion and rounding

`base_minor = ROUND_HALF_UP(original_quantity * rate * 10**minor_scale)`; same base currency rate must equal 1. Reject missing/zero rate for foreign currency or result rounding to zero. User enters rate in base units per source unit, historical rate is immutable. Example 500 USDC × 1,600 NGN/USDC = 800,000 NGN = 80,000,000 kobo (illustrative rate).

Split integer amount A across integer weights w with sum 10,000. Compute `q,r = divmod(A*w,10000)` for each; assign q then distribute leftover units to highest remainder, ties by saved tie_order then stable id. Repeat for optional child splits. Never independently round all allocations upward. Every split exactly conserves A. Reject zero/negative income, invalid amounts and invalid rules.

## 5. Allocation and redistribution service

### 5.1 Deterministic allocation

1. Authenticate owner; validate current setup, date, original amount, currency and rate; convert once. Retrieve active immutable rule set. Open/advance required periods as a separate idempotent command; lock state for posting and verify no stale period.
2. Split base amount among major buckets, then split configured child categories to terminal leaves. Record origin and initial proposed share in the calculation result.
3. **First pass:** allocate every leaf its direct share up to capacity using the current state. Update working balances/capacities in memory. Store all excess in a queue sorted by saved rule order. This ensures a redirected share cannot consume space reserved for another category's own direct share before it is evaluated.
4. **Second pass:** process each excess origin in stable order. Traverse its explicit ordered destination list followed by remaining global ordered destinations, or only global destinations if no explicit route exists. Skip self, archived or ineligible leaves and any previously visited leaf in that origin's traversal. Apply min(remaining, destination capacity). Recompute capacity after each placement. Do not recursively invoke another route: process the origin's flat chain to completion. Do not route to uncapped buckets unless explicitly configured; they accept all remaining overflow. Any residual enters the unallocated system leaf.
5. Assert all positive lines sum exactly to base_minor and all destinations are owned active leaves. Persist event, final signed credits, trace and audit in one database transaction. Retain historical rule and rate snapshots. Return the same allocation result in the receipt, not a newly calculated approximation.

Target capacity is defined in section 6. A leaf with no active target is uncapped for ordinary allocations. An explicitly completed goal remains closed to direct allocations until replaced with a new valid target. Zero allocation does not disable a leaf as a redistribution destination. A rule can specify a sibling as first destination; default is no automatic sibling redistribution unless configured, then global priorities. If the source has explicit destinations, follow them then the remaining global destinations, deduplicated. A cyclic explicit configuration is rejected during activation even though execution is bounded.

```text
allocate(event, state, rules):
    total = convert(event)
    proposed = split_into_leaf_minor_units(total, rules)
    final, overflow = [], []
    for leaf, share in stable_order(proposed):
        accepted = min(share, capacity(leaf, state))
        credit_working_state(leaf, accepted, final, origin=leaf)
        overflow.append((leaf, share - accepted))
    for origin, remaining in overflow:
        for dest in unique_ordered_destinations(origin, rules):
            if remaining == 0: break
            if dest == origin or not eligible(dest): continue
            accepted = min(remaining, capacity(dest, state))
            credit_working_state(dest, accepted, final, origin=origin)
            remaining -= accepted
        credit_working_state(UNALLOCATED, remaining, final, origin=origin)
    assert sum(line.amount_minor for line in final) == total
    return final
```

Only positive amounts create ledger/trace lines. Rule changes apply to later postings, not past transactions. Preview is non-authoritative until posting. Priority order controls overflow, not the initial percentage split. Defaults: Living 2500 bps, Crypto 3000, Debt 2000, Emergency 1000, Rent 1000, Lifestyle 300, Giving 200. Categories can be renamed/added; giving can be zero. For users with no debt or rent obligation, default debt/rent allocation must be explicitly redirected or configured to another eligible purpose before setup is accepted; mark unused obligation leaves ineligible even when no target is configured, rather than inventing debt/rent.

## 6. Target and funding cycle logic

### 6.1 Monthly and recurring obligations

Monthly period is first local calendar day through next month's first day (exclusive). Let T be target amount, P_paid be cumulative qualifying paid/spent in current cycle net of corrections, B be current signed envelope balance. `funding_need = max(0, T - P_paid - max(B,0))`. For an unpaid target with negative B, direct/redirect allocation first heals its existing shortfall, then funds need; capacity = funding_need + max(0,-B), unless target is already fulfilled by actual payment, in which case capacity is zero for that cycle and any deficit is separately disclosed. No silent debit from another bucket. At next cycle, signed envelope balance carries intact and new paid counter starts at zero; opening balances recorded for historical views without new journal credits. Thus positive prior reserves reduce new need and negative prior shortfalls require recovery before new funding. A bill can be fully funded but unpaid, partially paid or paid. Paying from an already funded envelope must not make the same bill eligible again: paid 30,000 + remaining reserve 0 still fulfils a 30,000 target. If paid from an unfunded envelope, status paid and cash deficit remain visible; any later recovery occurs via new-cycle funding or explicitly approved reallocation. Distinguish ordinary budget spending from bill payment using classification; no automatic payment.

Recurring bills with quarterly/yearly frequency: model as dated nonmonthly obligation with a cycle per configured frequency, preserving historical payment status; for annual rent use special schedule below. V1 supports monthly, annual and explicit quarterly frequencies only if the owner confirms; default monthly and annual cover source examples. For non-rent annual bills, use the same annual funding schedule if gradual funding is configured. No automatic payment, no external billing feed.

### 6.2 Annual rent schedule and carry-forward

Set annual target T and explicit annual start at a local month boundary, with 12 consecutive calendar-month periods and due date. For a midyear setup, use the next configured cycle start or the current month's first day and a user-entered opening rent reserve; never invent elapsed funding. Split T by 12 with integer remainder placed in earliest months so sum = T. For month k, `C_in` signed prior surplus (positive) or deficit (negative). `scheduled_need_k = max(0, planned_k - C_in)`. Track net new rent contributions `F_k` from final posted rent allocations and reversals; include opening rent reserve once as initial `C_in` (not F). At close `C_out = C_in + F_k - planned_k`; do not discard surplus exceeding one month. Carry `C_out` into next month. Example 900,000 / 12 = 75,000; month 1 contribution 90,000 creates +15,000 carry, next need 60,000. Month 1 contribution 60,000 creates -15,000 carry, next need 90,000. No income creates deficit rather than a fake cash entry.

Annual capacity before each allocation = `max(0, T - paid_this_annual_cycle - max(B,0))` plus any recoverable negative balance while unpaid, capped so no extra positive reserves beyond remaining annual obligation. Permit funding in advance from rent's designated share and configured redirects up to this annual cap, even if monthly milestone reached. Actual annual payment consumes B and reduces unpaid obligation. Do not subtract annual payment again from cumulative funding schedule: F is net funding, separate from P_paid. Track remaining scheduled milestone separately from annual outstanding funding and actual payment. Stop automatic rent allocations when annual obligation paid; show any deficit or remaining excess separately. Annual close requires explicit confirmation of unpaid obligations and their continuation into a new cycle; carry recorded reserves, do not silently forgive unpaid rent or automatically increase annual debt. If annual period expires with unpaid rent, mark overdue and keep that target eligible under remaining annual cap until user records payment or explicitly rolls the obligation into a new target. Do not open an overlapping active rent cycle. Confirm renewal amount/start in Settings. Monthly rollover of an open annual schedule happens automatically through a period service.

### 6.3 Rolling debt

Opening liability D0 comes from setup, not income. `outstanding = D0 - qualifying net repayments` (reject payment classified as debt repayment exceeding outstanding; split excess into separate ordinary expense if actually paid). `reserve = max(B,0)`. `need = max(0,outstanding-reserve)`; if not yet paid and B negative, allocation capacity adds recovery of the negative amount. No further funds when liability fully repaid. Funding 100,000 of 500,000 debt leaves outstanding 500,000 and unfunded 400,000. Paying 100,000 reduces both reserve and debt, leaving outstanding 400,000 and reserve zero. Debt target is funded if reserve covers outstanding; complete only when outstanding zero. Distinguish actual debt repayment progress `(D0-outstanding)/D0` from reserve funding. If user pays from an unallocated balance, explicit funding transfer or direct selected-bucket debit with warning; never silently use other earmarked funds.

### 6.4 Rolling savings and one-time goals

Savings goal capacity = `max(0,T-max(B,0)) + max(0,-B)`; it reopens if actual money is withdrawn/spent and balance falls below T. Savings allocations are not expenses. For a one-time purchase, funded status when `paid + max(B,0) >= T`; completed when qualifying purchase is recorded for T or user explicitly closes a funded goal without inventing payment. Completion remains historical; if closed without purchase, reserve remains earmarked until an explicit reassignment, no automatic disappearance. A fully funded one-time goal receives no more money, unless a correction legitimately reduces its funding or purchase total and reopens it. On partial purchase, remaining need decreases with qualifying payment. Use consistent paid/spent counters and do not count them as cash held.

### 6.5 Period service, status and target revisions

Advance periods deterministically through every skipped month based on timezone before a new posting. Run on authenticated workspace bootstrap via an explicit idempotent POST if necessary, and as a scheduled maintenance job optionally; no GET financial write. Use unique period keys and atomic transition. Snapshot closing balances, target T, paid, contributions and carry; derive prior period totals from immutable attributed entries, never current configuration. For monthly start create next cycle with actual signed carry, not a ledger credit. Status display: Not Started, Active, Target Met, Overfunded, Carry Forward; plus explicit funded/paid substatus for obligations. Define overfunded as positive reserve plus applicable payments above target (not rent advance within annual cap). Carry Forward shown where signed carry exists, alongside primary status, rather than hiding funding state. Progress denominator T; clamp bar 0–100% but show exact percentage/value in text including overfunding; no zero division.

Target amount/priority changes are versioned. Monthly amount changes take effect next cycle by default. Annual amount changes require renewal/new cycle; rolling amount changes apply prospectively while preserving historical progress and initial liability, and debt initial liability cannot be edited after posting without a recorded correction. Archive only when no outstanding liability/reserved balance or explicit disposition. Rule revisions activate immediately for subsequent income. Existing funded targets should not be silently moved into different categories.

## 7. Expenses, capital and corrections

Expense form validates leaf belongs to selected category and user; date, payment method, positive amount, description, optional notes, currency/rate; selects matching open target cycle automatically. Preview balance before and after; warning if amount exceeds leaf available, or global recorded cash cannot cover it. Require acknowledgement and still record actual outflow. Debit only the chosen leaf, preserve negative balance; no automatic borrowing from protected envelopes. Allow optional explicit zero-sum reallocation from available unallocated money within the same confirmed operation (not required to post actual spending). For a debt payment classify as repayment and cap at outstanding; for bill classify as payment; for ordinary spending classify as living/lifestyle/giving or relevant target purchase. For capital, separate trading capital deployed from operating expense (gas, bots, exchange fees). Capital deployment reduces tracked cash/reserve and is shown as deployment, not consumption; include a clearly labelled cash outflow subtotal alongside expenses so totals reconcile. A later returned principal is not a fresh win; record as classified capital return credited to Web3 leaf rather than income subject to percentage allocations, with explicit amount and a link to deployment where available; realised profit separately entered as income. No mark-to-market valuation. This narrow classification is a proposed accounting safeguard, not an exchange/wallet feature.

Corrections: no destructive edits/deletes. For V1 allow corrections in the current open period only, with append-only reversal of original event and exact opposite ledger entries, followed by replacement if required; preserve link and original rate; use original local date for the reversal within the same open period. Reversal and replacement atomic, idempotent. Reversals of rent allocations affect F in current open rent month only; repayment reversal reduces paid counters and reopens target where appropriate. If reversal would make later dependent state invalid (e.g. debt paid exceeds liability, negative deployed capital return, or closed target), reject with explanation and require a controlled reconciliation rather than silently rewriting history. Validate all affected invariants after correction. Closed-period records read-only; a documented current-period adjustment policy for historical mistakes requires confirmation before broader support. Transaction date may be any nonfuture local date in currently open period; posting order governs allocation and rule selection, reporting groups by local transaction date. Backdated closed-cycle input is not supported in V1. Confirm this limitation with owner; no retrospective reallocation.

## 8. Reporting contract and UI implementation

| Metric | Source / formula |
|---|---|
| Total income (period) | Income events net of reversals by local date; no opening cash, internal moves or principal returns |
| Recorded expenses (period) | Expense events net of reversals, including repayment; break out ordinary spending, repayments and Web3 operating costs; capital deployment separate |
| Cash movement | Income + capital returns - expenses - deployment + opening cash, net reversals |
| Current recorded cash | Sum signed leaf ledger entries; independent of report date filter |
| Available to spend | Formula in 4.1; expose deficits and protected total |
| Savings / emergency fund | Positive balances of savings leaves; emergency is subset, not additive |
| Rent reserve / progress | Current positive rent reserve; annual paid and monthly carry shown separately |
| Outstanding debt | Sum outstanding rolling debt liabilities; reserve not subtracted from debt |
| Web3 available capital | Positive/negative signed Web3 leaf balances, with deployed principal separately disclosed |
| Actual income allocation doughnut | Final destination leaf credits from income events in selected period, aggregated once to major bucket; include unallocated; exclude openings/moves |
| Configured allocation doughnut | Active rule major bps, not actual amounts |
| Expense doughnut | Net ordinary/repayment/operating expenses by category, deployment excluded and shown separately |
| Income activity bar | Group recorded income by local dates/period; show zero periods honestly |
| Historical cycles | Closed cycle snapshots and attributed event totals |

Pandas reads user-scoped rows and groups integer minor units (ensure no int64 overflow, use Python integers for bounded-safe aggregation). Reconcile report totals with journal; never use Pandas float for posting. Plotly receives presentation-only series, formatting exact amount labels server-side. For zero denominators use empty state. Net negative chart category after corrections: do not display misleading pie slices; show signed table/adjustment notice or positive gross amounts plus separate reversals. Use approved colours, fonts, charts and layout. Status is textual, keyboard accessible, responsive at 320/390/768/1280/1440 widths. Provide chart data as accessible table/list. Profile mockup 2FA and active session management are not claimed as working unless implemented; defer those extras in V1 rather than simulate.

## 9. Code organisation and security

```text
noot/
  manage.py
  config/                    # settings, urls, WSGI/ASGI
  accounts/                  # custom user, auth, setup
  finance/                   # shared money models and transaction journal
    models.py
    services.py               # posting/reversal/reallocation boundary
    selectors.py
  budgets/                   # categories, rule versions and settings
  targets/                   # target definitions, periods, rent and debt
  income/                    # forms, views, URLs, receipt
  expenses/                  # forms, views, URLs
  engine/                    # pure Decimal/int functions
    money.py
    allocation.py
    redistribution.py
    capacity.py
    cycles.py
  analytics/                 # Pandas selectors and chart adapters
  dashboard/                 # presentation only
  templates/                 # base, auth, dashboard, component partials
  static/                    # CSS, JS, local fonts and approved logo SVGs
  tests/                     # unit, integration, browser, fixtures
  docs/                      # approved PRD and technical specs
  .env.example
  .gitignore
  requirements.txt
  README.md
```

Keep shared models in finance/budgets/targets rather than duplicate Income and Expense storage. No microservices, queue or Redis dependency for V1. Database writes inside short Django `transaction.atomic()` blocks. For SQLite, use `transaction_mode=IMMEDIATE` and bounded timeout so a writer obtains lock before reading capacity; no row locking assumption for SQLite. Catch lock errors outside atomic block, retry boundedly with same key or return retryable failure. For PostgreSQL acquire per-user profile row lock before all financial/config writes. Test simultaneous deposits into same nearly-full target and same idempotency key. Recheck duplicate request before stale-state token validation. Never do network calls while holding database lock. SQLite requires persistent local disk and one application deployment instance for controlled beta; load-test concurrency, restore and migrate to PostgreSQL before wider launch if needed.

Security checklist: Django hashed passwords, password validators, reset token expiry and real email configuration; CSRF on every modifying action; session rotation and secure HttpOnly/SameSite cookies; HTTPS, allowed hosts, production DEBUG=False, secret keys environment only; per-object tenant authorization, no user-supplied ownership, ORM parameterization, output escaping and content security policy, clickjacking protection, rate limit auth and mutation requests, bounded numeric/text inputs, no unsafe HTML, no secrets/private financial data in logs; dependency scanning and review, backup encryption/access restriction, tested restoration, migrations, non-public database, safe error pages. Verify account isolation for every route and HTMX endpoint, no sensitive browser cache, prevent accidental duplicates, race tests, accessible focus and error states. Run `manage.py check --deploy` plus actual security tests; check is not proof of security. Use real physical/mobile browser checks before release. No private keys or seed phrases ever requested.

## 10. Testing and release mapping

Use `NOOT_V1_TEST_MATRIX.md` for expected outcomes. Implement pure engine tests first and integration tests alongside each feature. Test exact conservation for randomly generated valid weights/amounts (including 1 minor unit and 10000 split), invalid rules, currency precision, all capacity types, month boundaries, annual carry beyond one month, expenses and overspend, corrections, concurrent writes, tenant isolation, backups, report reconciliation, browser accessibility and responsive forms. Preserve test fixtures separate from production seed data. Every FR-01–30 and NFR-01–08 has coverage in the test matrix or PRD acceptance tests. Days 4–6 application foundation; Days 7–12 financial services; Days 13–16 interface integration; Days 17–21 final QA/deployment. Day 3 consolidates existing approved Stitch assets into implementation-ready design system; no full redesign. Keep 20 December beta target and 23 December contingency; no release if accuracy/security gates fail.

## 11. Proposed policy decisions for approval

These resolve gaps in PRD section 9 rather than change the core product. Approve or adjust before implementing affected logic.

| ID | Recommended policy | Reason / consequence |
|---|---|---|
| D2-01 | Carry positive and negative monthly envelope balances, reset paid counters only | Cash cannot disappear; unpaid deficit remains visible |
| D2-02 | Rent advance allowed up to annual outstanding need; explicit renewal and overdue cycle handling | Matches carry-forward without duplicating cash or forgiving unpaid rent |
| D2-03 | Direct shares first; overflow follows explicit route then global priorities; no implicit sibling priority; unallocated fallback | Deterministic and preserves configured direct shares |
| D2-04 | Allocation is reserve, debt decreases only on repayment; paid obligations stop receiving routine funding even if actual payment caused deficit | Separates liability from reserved cash; deficit disclosed |
| D2-05 | Manual FX rates; exact immutable conversion; base currency locked after first event; user timezone set before first posting | Avoids historic valuation changes and ambiguous periods |
| D2-06 | Opening cash/reserves and existing debt during setup; all optional and separately classified | Makes product usable for existing finances without inflating income |
| D2-07 | Expense can be recorded despite warning; selected bucket goes negative; explicit reallocation only; approaching limit at >=80% of current target spent or reserved budget used, with over-limit at insufficient balance | Records reality without silently raiding protected funds; threshold provisional |
| D2-08 | Current open-period transaction dates only; append-only reversal/replacement; closed-period history protected | Limits complex retrospective recalculation for beta; historical correction workflow remains a limitation |
| D2-09 | Distinguish deployment, returned principal and realised income; no wallet holdings valuation | Prevents double counting capital as new income |
| D2-10 | One active target per leaf; monthly amount changes next cycle, annual on renewal; explicit target closure | Keeps capacity and history unambiguous |
| D2-11 | Monthly/annual recurring obligations initially; support other frequency only after confirming exact cycles | Source examples focus on monthly and annual; do not promise unsupported frequencies |
| D2-12 | SQLite controlled beta only if concurrency/recovery checks pass; PostgreSQL otherwise | Commercial data safety over fixed technology choice |

Outstanding items: actual rate/amount bounds and asset registry (including ISO minor units), email provider, hosting, supported browser/device matrix, closed-period correction policy, exact warning threshold definition. These are implementation/QA decisions, not completed work. PRD approval does not automatically settle these new defaults. No codebase, migration, live hosting or tested financial engine exists yet.

## Technical references

- Django 5.2 database backend notes: https://docs.djangoproject.com/en/5.2/ref/databases/
- Django 5.2 transaction management: https://docs.djangoproject.com/en/5.2/topics/db/transactions/
- Django deployment checklist: https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/
- Plotly pie/doughnut charts: https://plotly.com/python/pie-charts/
- Product requirements: Noot_V1_PRD.md, approved Day 1; original source specification supplied by project owner.
