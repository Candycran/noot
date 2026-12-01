# Noot | Product Requirements Document

Version 1.0 · Draft for approval · 30 November 2026

## 1. Product definition and scope

**Product:** Noot, a responsive personal financial operating system for irregular income earners. **Tagline:** Every win has a purpose. **Release target:** 20 December 2026; contingency through 23 December 2026.

### 1.1 Problem and objective

A conventional monthly budget often assumes a predictable salary. Web3 traders, investors, creators and freelancers may receive multiple income events, or wins, in different currencies, with no reliable monthly schedule. They need to allocate actual income, fund obligations as money arrives and understand what remains available without manual calculations. Noot will record income and expenses, distribute received income according to user-defined rules, monitor targets and redirect eligible surplus funding automatically.

The guiding principle is to give every amount actually earned a job. A user should be able to manage the system through three primary actions: record income, record expenses and manage settings. Calculations belong to the financial engine; the Dashboard presents the results.

### 1.2 Users and outcomes

The primary user earns irregular income from Web3 bounties, trading profits, freelance work, grants or similar sources. Secondary users may earn salaries, gifts or investment income. Each needs to know how income has been allocated, whether essential obligations are funded, and what is available for spending or reinvestment. The product should remain useful without cryptocurrency income.

### 1.3 Version 1 boundary

In scope: Dashboard; Income Log; Expense Log; Settings; financial buckets and subcategories; Allocation Engine; Targets & Goals; monthly, yearly, rolling and one-time targets; redistribution; rent carry-forward; recurring bills; debt, savings, lifestyle, giving and Web3 capital; historical reporting. Authentication, data isolation, persistence and responsive delivery are supporting commercial release requirements.

Out of scope: wallet connections, blockchain imports, bank integrations, automated payments, trading execution, smart contracts, AI assistants, paid plans, gamification, offline synchronisation and native mobile apps. All allocations are internal records, not transfers of real money.

**Specification basis:** Detailed Procedure of How the Financial Operating System Works, supplied by the project owner (hereafter “source specification”). Workbook-specific instructions about Excel Tables, protected cells and VBA are translated into database-backed records, validated forms and protected service-layer calculations, rather than implemented literally.

**Requirement convention:** FR denotes functional requirements; NFR denotes non-functional requirements; AC denotes acceptance scenarios. All FRs and NFRs are required for the controlled Version 1 release. Proposed implementation decisions and unresolved financial policies are explicitly distinguished in section 9.

## 2. Application journey and financial settings

### 2.1 Primary journey

First-time user creates an account, establishes financial settings and enters the Dashboard. On receipt of income: record win → validate currency and rules → convert → allocate → check target capacity → redirect eligible excess → save transaction and allocations → update Dashboard. On spending: record expense → identify category and target → update spent and remaining amounts → update Dashboard. Historical transactions are retained when a funding cycle closes.

### 2.2 Settings and setup

**FR-01 | Financial configuration.** Settings shall let the user configure base currency, income sources, major categories, dependent subcategories, allocation percentages, subcategory weights, target amounts and reset types, recurring bills, financial priorities and redistribution destinations. The user shall not need to edit calculation formulas. Acceptance: a user can change a valid allocation or target value through the interface and the engine uses the saved configuration.

**FR-02 | Allocation template.** Provide editable starting percentages from the source specification: Living Expenses 25%; Crypto Reinvestment 30%; Debt Repayment 20%; Emergency Savings 10%; Rent 10%; Lifestyle 3%; Giving 2%. Giving is optional; no category is compulsory if its percentage is zero. Acceptance: the starting template totals 100% and a user can adjust the values without altering code.

**FR-03 | Rule validation.** Percentages must be non-negative and sum to exactly 100%. Subcategory weights within a split must form a complete valid distribution. Show a visible error for invalid settings and prevent incorrect allocations. Acceptance: 99% and 101% configurations cannot be activated; the existing valid configuration remains intact.

**FR-04 | Priority management.** Users shall be able to establish an ordered list of eligible redistribution destinations. The configuration shall support the source example of debt → emergency savings → rent → reinvestment. Acceptance: a completed destination is skipped, and the next eligible destination receives funds according to the saved rules. A cycle or self-reference cannot create an endless redistribution loop.

**FR-05 | Configuration history.** Proposed implementation: save versioned allocation rules and effective dates. Changes apply to subsequent income events; prior allocations retain their original rule and exchange-rate references. Acceptance: changing an allocation from 25% to 30% does not silently change previously recorded income distributions.

### 2.3 Navigation and interaction

The web app shall provide Dashboard, Income Log, Expense Log, Budgets & Allocations, Targets & Goals, Recurring Bills, Web3 Capital, Analytics & Reports and Settings. Debt, rent and savings are views within Targets & Goals. Desktop navigation may use a sidebar; mobile may use bottom navigation with a More menu. Quick actions for recording income and expenses shall be easy to reach. These are proposed interface structures, not additional financial products.

Source basis: opening product workflow, Settings, categories and priority redistribution (source lines 5–97, 173–189, 205–213).

## 3. Income and automatic allocation

### 3.1 Income Log

**FR-06 | Record a win.** Required data: transaction date, income source, description, original currency and positive amount; exchange rate when currency differs from base currency; converted amount; optional notes. Sources include Web3 bounties, trading profits, airdrops, freelance work, grants, salaries, investments, gifts and other configurable sources. Assign a unique transaction ID. Acceptance: saving valid income produces one persistent record and one linked allocation set.

**FR-07 | Currency conversion.** Calculate base-currency value from original amount × applicable exchange rate, with the rate expressed in base-currency units per original currency unit. For same-currency transactions the rate is 1. Store original currency, original amount, rate and converted amount. Missing or invalid rates prevent posting. Proposed V1 rate input: user-entered rate rather than a required live feed; preserve the rate used. Acceptance: 500 USDC at an illustrative 1,600 NGN/USDC records a converted value of NGN 800,000; later rate changes do not rewrite that value.

### 3.2 Allocation engine

**FR-08 | Major buckets.** For each posted income event, calculate each bucket's proposed share using converted amount × configured percentage / 100. The engine shall run automatically; users shall not need to allocate manually. Acceptance: with the default template and an NGN 800,000 income, initial amounts before target checks are living NGN 200,000; crypto NGN 240,000; debt NGN 160,000; emergency savings NGN 80,000; rent NGN 80,000; lifestyle NGN 24,000; giving NGN 16,000.

**FR-09 | Two-level allocation.** Where a major bucket has a configured subcategory split, distribute its amount according to subcategory weights, then evaluate each applicable target. Maintain linked parent and child allocation records without counting both as separate funds. Acceptance: an NGN 100,000 living allocation with 60% food and 40% electricity creates NGN 60,000 and NGN 40,000 suballocations, totalling NGN 100,000 before target checks.

**FR-10 | Target-aware allocation.** Check the remaining funding need before posting an allocation. An already fulfilled capped target receives no unnecessary further funding within its applicable cycle. A partly funded target receives no more than the remaining requirement, except where rent carry-forward policy expressly permits advance funding. Acceptance: a monthly data target of NGN 30,000 already funded at NGN 25,000 accepts NGN 5,000 from a proposed NGN 10,000 allocation; the remaining NGN 5,000 enters redistribution.

**FR-11 | Priority redistribution.** Redirect the unused share of completed or capped targets to the next eligible destination in priority order. Re-evaluate destination capacity at each step and preserve a trace of original bucket, destination, redirected amount and reason. Acceptance: an already fulfilled debt allocation of NGN 20,000 redirects to emergency savings; if only NGN 8,000 is needed there, NGN 12,000 moves to the next eligible target. If all destinations are exhausted, retain an explicitly labelled unallocated balance (proposed fallback).

**FR-12 | Allocation integrity.** The sum of final leaf allocations plus explicitly unallocated funds must equal the posted base-currency income exactly. No negative allocation, duplicate posting or double-counting is permitted. Proposed implementation: deterministic minor-unit rounding with residual distributed by a stable rule; transaction and allocations saved atomically.

Source basis: Income Log, Allocation Engine, target awareness, priority redistribution and two-level allocation (source lines 29–97).

## 4. Targets, goals and funding cycles

### 4.1 Target model

**FR-13 | Target details.** Each target shall have a category/subcategory, amount, allocated amount, amount spent or paid, remaining balance, funding requirement, progress, reset type, priority, status, overflow and redirection destination where applicable. Maintain separate funding and spending figures. Acceptance: NGN 50,000 allocated to food with NGN 30,000 spent displays NGN 20,000 available, rather than NGN 50,000.

**FR-14 | Monthly targets.** Support recurring monthly funding for data, WiFi, electricity, fuel, groceries, food, subscriptions and other living expenses. At the beginning of a new month create a new cycle while retaining prior transactions and summaries. A target funded or paid for its cycle should not receive unnecessary additional allocations. Acceptance: a fully funded November data target becomes eligible for December funding without deleting the November record. Unspent cash handling at rollover must follow the approved policy in section 9.

**FR-15 | Yearly targets and rent.** Support annual obligations funded gradually. Annual rent of NGN 900,000 implies an ordinary monthly requirement of NGN 75,000 for a 12-month cycle. Track actual accumulated reserves, monthly requirement and signed carry-forward. A funding surplus reduces the following month's requirement; a deficit increases it. Acceptance: NGN 90,000 funded against NGN 75,000 leaves NGN 15,000 surplus, making the next requirement NGN 60,000. NGN 60,000 funded leaves NGN 15,000 deficit, making the next requirement NGN 90,000. Repeated carry-forward shall not duplicate previously funded reserves. Rent shall never silently reset accumulated funds each month.

**FR-16 | Rolling targets.** Support targets such as emergency savings and debt that continue across months. Stop additional allocations when the funding requirement is fulfilled, subject to target type. Maintain debt outstanding separately from the funds reserved for repayment; only recorded repayments reduce the actual liability. Acceptance: reserving NGN 100,000 against NGN 500,000 of debt leaves actual debt at NGN 500,000; recording a NGN 100,000 repayment reduces outstanding debt to NGN 400,000 and consumes the corresponding reserve. This distinction refines the source's description of debt reduction.

**FR-17 | One-time targets.** Support goals such as a laptop, phone or business project. Accumulate contributions until the defined amount is achieved and stop routine funding thereafter. Acceptance: a fully funded laptop goal rejects additional automatic allocations and redirects them. Keep completed goal history even after purchase.

**FR-18 | Target status and progress.** Show Not Started, Active, Target Met, Overfunded and Carry Forward as applicable. Progress uses an explicitly labelled numerator and denominator; zero or invalid targets must not cause division errors. For debt and bills show funding versus actual payment status separately. Acceptance: NGN 450,000 of a NGN 900,000 rent reserve displays 50% funding progress. Use text labels alongside colour.

Source basis: target types, rent carry-forward, rolling targets, one-time targets and status (source lines 41–89).

## 5. Expenses, recurring obligations and financial buckets

### 5.1 Expense Log

**FR-19 | Record expenses.** Capture date, category, dependent subcategory where applicable, payment method, amount, description and optional notes. Proposed extension for consistent multi-currency tracking: currency and conversion rate if different from base currency. Use positive expense amounts and dropdowns for controlled category names. Acceptance: selecting Living Expenses limits subcategory choices to valid entries for that category.

**FR-20 | Expense accounting.** Link posted expenses to the corresponding category and applicable target cycle. Update amount spent, available balance and relevant target status. A recorded debt repayment reduces outstanding debt; a savings allocation alone does not count as an expense. Acceptance: posting an NGN 20,000 grocery expense updates the grocery and living-expense aggregates once, without double-counting the same payment.

**FR-21 | Spending health and warnings.** Show healthy, approaching-limit and exceeded-budget states. The user must see a warning when attempting to spend funds that are not available within the relevant budget. Proposed policy: permit accurate recording of an actual expense after acknowledgement instead of hiding it or silently reallocating money. Acceptance: a user with NGN 5,000 remaining in a category who records NGN 7,000 sees a shortfall of NGN 2,000; the expense remains in the ledger. A configurable or documented warning threshold is required before release.

### 5.2 Recurring bills

**FR-22 | Recurring obligations.** Represent each recurring bill as a target with its name, amount, payment frequency and reset type. Support mobile data, WiFi, VPN, X Premium, ChatGPT, Canva, TradingView, Netflix, Spotify, Telegram Premium, cloud storage and other user-configured bills. Proposed presentation: optional due date, funding status and payment status. Acceptance: a recorded NGN 30,000 monthly data payment fulfils the NGN 30,000 obligation; later income in that cycle does not continue funding the already fulfilled obligation. No actual payment is initiated by Noot.

### 5.3 Financial categories

**FR-23 | Living and internet expenses.** Support user-defined subcategories including groceries, water, electricity, generator fuel, transport, laundry, toiletries, medicine, household items, haircuts and internet subscriptions. Internet may be a configurable major bucket or a subcategory group. Acceptance: users can add a subscription or subcategory without code changes.

**FR-24 | Giving and lifestyle.** Support optional tithes, offerings, family support, charity, entertainment, outings, trips and other discretionary expenses with configured allocations and limits. Acceptance: zero giving allocation remains valid if all other allocations total 100%; discretionary spending is visible against its budget.

**FR-25 | Crypto reinvestment.** Track earmarked capital and actual use for trading capital, gas fees, airdrop farming, exchange fees, bots and other Web3 operating costs. Keep reinvestment capital separate from disposable spending. Acceptance: allocating money to Web3 capital reduces the uncommitted budget, not actual cash; recording a gas fee reduces available Web3 capital and is recorded as an expense.

Source basis: expense recording, subscriptions, lifestyle, giving and Web3 reinvestment (source lines 93–137).

## 6. Dashboard and historical reporting

### 6.1 Dashboard

**FR-26 | Financial summary.** Present total income, total expenses, available spending balance, outstanding debt, savings, emergency fund, rent progress, reinvestment capital and important target statuses. Values shall update after successful income or expense posting. Clearly label recorded balances and committed funds; do not imply that Noot independently verifies bank or wallet holdings. Acceptance: a fresh account shows zero values or meaningful empty states; a posted transaction updates the applicable summaries without manual recalculation.

**FR-27 | Target progress.** Display progress for rent, debt, emergency savings and other important goals. Distinguish money reserved from money actually paid; show the relevant time period and funding status. Acceptance: a user can determine remaining rent funding and debt outstanding without opening Settings.

**FR-28 | Visual financial reporting.** Display income trends, expense breakdown and income allocation breakdown. Use chart legends, amounts, periods and categories that correspond to actual stored records. Acceptance: the allocation breakdown equals the final allocation ledger, the expense breakdown equals recorded expense totals and chart data is not fabricated for empty periods.

### 6.2 History and financial position

**FR-29 | Historical records.** Retain transactions, allocation results, recorded conversion rates, rule versions and historical funding cycles. Users shall be able to view income, expenses, savings, debt reduction and investment allocation across periods. Monthly target resets shall not delete or overwrite historical transactions. Acceptance: after crossing a month boundary, the previous month remains accessible with its original transactions and allocations.

**FR-30 | Financial position.** Present a simple financial position based on recorded income, expenses, savings, outstanding liabilities, rent reserves and reinvestment capital. Distinguish total recorded cash movement from earmarked funds and obligations. Do not sum overlapping categories (for example, emergency savings included within total savings). Proposed V1 assumes an opening recorded cash balance of zero unless an approved opening-balance mechanism is provided; the display must disclose this limitation. Acceptance: an allocation is not treated as an additional cash inflow or expense; actual posted expenses reduce recorded cash. Savings transfers between user-owned accounts are not counted as consumption.

### 6.3 Reporting presentation

Provide period filters, meaningful empty states and accessible summaries. Use Pandas for aggregations and chart preparation, with the ledger and its exact monetary values as the source of truth. Proposed UI: Plotly charts, responsive summary cards, transaction lists and progress bars. Historical date selection should not change present-day budget balances. Total income and total expenses should identify their selected period; current available funds should identify their as-of date.

### 6.4 Separation of responsibilities

The Dashboard and Analytics screens present calculated data. Users initiate financial input through the Income Log, Expense Log and Settings, even when a shortcut is provided on a summary screen. The Allocation Engine and target calculations cannot be edited directly through the interface.

Source basis: Dashboard, historical records and input/calculation/presentation separation (source lines 141–193, 221–233).

## 7. Technical and non-functional requirements

The following are proposed implementation and commercial beta safeguards. They support the source specification but are not claims that the source requires specific web frameworks.

**NFR-01 | Responsive interface.** Support desktop and mobile browsers with adaptive navigation, readable tables or transaction lists, accessible forms and no unintended horizontal page scrolling at 320px, 390px, 768px, 1280px and 1440px. Verify actual device/browser behaviour before release.

**NFR-02 | Data accuracy.** Use Python Decimal for authoritative calculations and integer minor units or another exact storage representation for fiat amounts. Store crypto quantities and exchange rates with appropriate exact precision. Use a documented rounding rule; Pandas reports must reconcile to stored ledger totals. Test currency conversion, split allocation, partial targets, monthly resets and rent carry-forward.

**NFR-03 | Persistence and atomicity.** Persist transactions, configuration and cycle data across sessions and restarts. Use database transactions so a failure never leaves income saved without its required allocation records. Implement duplicate-submit protection and stable transaction IDs. Proposed correction mechanism: a recorded reversal or controlled reconciliation operation, preserving history; never silently delete financial facts.

**NFR-04 | Security and privacy.** Implement account authentication, password hashing, secure session cookies, CSRF protection, server-side validation and authorisation on every user-owned record. Prevent cross-account data access. Use HTTPS in production, keep secrets out of source control and avoid logging sensitive amounts or credentials unnecessarily. Never request wallet private keys or seed phrases.

**NFR-05 | Recovery.** Use persistent production database storage, controlled migrations and tested backup and restore procedures. Maintain error logs without exposing private data. SQLite is suitable for development and a controlled early beta if concurrency and persistence checks pass; PostgreSQL is the migration option if production usage demands it.

**NFR-06 | Usability and accessibility.** Use consistent typography, labelled controls, clear keyboard focus, sufficient contrast, error explanations and text-based target statuses. Primary actions must be available without navigating through complex menus. Default financial records start empty rather than containing fictional user data.

**NFR-07 | Maintainability.** Keep financial rules in testable Python services independent of presentation. Use Git, documented environment setup, database migrations, automated tests and dependency pinning. Avoid unnecessary architectural complexity for V1.

**NFR-08 | Performance.** Proposed beta target: ordinary transaction submissions and dashboard loads should complete within two seconds under a documented representative dataset and test environment, excluding external network delays. Measure rather than assume performance; investigate failed targets before launch.

### Proposed technology stack

Python and Django (server and authentication); Django templates, HTML, CSS, HTMX and minimal JavaScript (responsive UI); SQLite (initial persistence); Pandas (reporting); Plotly (charts); pytest (automated testing); Git and GitHub (version control). Streamlit is not required for the main web application. Final implementation choices can be confirmed during architecture planning.

## 8. Acceptance scenarios and release gates

The following scenarios supplement the acceptance conditions attached to each requirement. All monetary figures are illustrative NGN unless otherwise noted. These are required tests, not completed test results.

**AC-01 | Invalid rule configuration.** Given an active valid rule set, attempt to activate rules totalling 99% or 101%. The change is rejected with a clear error and cannot produce invalid allocations. (FR-03)

**AC-02 | Currency and allocation.** Given 500 USDC at 1,600 NGN/USDC and the default template, with all targets eligible and sufficient capacity, the converted income is 800,000 and the sum of the final allocations is 800,000. Change the rate later; the original conversion remains unchanged. (FR-06–12)

**AC-03 | Partial and completed targets.** Given 25,000 funded toward a 30,000 monthly target, a proposed 10,000 allocation funds 5,000 and redirects 5,000. When all eligible destinations are capped, the remainder is visibly unallocated. (FR-10–12)

**AC-04 | Rent carry-forward.** Given 900,000 annual rent, test monthly funding of 90,000 and 60,000 independently. Next requirements are 60,000 and 90,000 respectively. Verify repeated cycles and that actual rent reserves are not duplicated. (FR-15)

**AC-05 | Expense and debt.** Given food funding of 50,000 and spending of 30,000, available food funds equal 20,000. A 100,000 debt reserve does not reduce a 500,000 liability until repayment is posted; then outstanding debt equals 400,000. (FR-13, FR-16, FR-19–21)

**AC-06 | Recurring obligation.** A fully paid 30,000 monthly bill receives no more funding for that cycle. The following month's new cycle is eligible; the earlier payment remains in history. (FR-14, FR-22, FR-29)

**AC-07 | History and no-income periods.** Close a month with no income; do not fabricate transactions or erase obligations. Verify prior records, rule versions and carry-forward. (FR-05, FR-14–15, FR-29)

**AC-08 | Integrity and access.** Submit the same income twice; only one posting survives. Simulate a failed allocation write; no partial record survives. Attempt cross-user access and confirm denial. Restart and restore from backup; records remain accurate. (NFR-02–05)

**AC-09 | Responsive use.** Complete setup, record income and expenses, review targets and historical reports on representative desktop and mobile browsers. Verify labels, keyboard operation and error states. (NFR-01, NFR-06)

### Release gates

All FRs implemented and accepted; all mandatory automated financial tests passing; no unresolved critical or high-severity defects; cross-user access denied; database persistence and recovery tested; core journeys verified on desktop and mobile; production HTTPS and configuration reviewed; beta documentation and a deployed web address available. If financial correctness or security gates fail, postpone release rather than weaken the requirements.

## 9. Decisions, dependencies and delivery plan

### 9.1 Financial policies requiring confirmation

The source describes desired behaviour but leaves some accounting details unspecified. The following proposed defaults are for review on Day 2 and must be settled before implementation of the affected engine rules.

**Monthly rollover:** retain unspent cash as carry-in to the next cycle and count it toward funding need, without retaining the old month's funding status or counting funds twice. The source explicitly defines the new cycle, but not the destination of leftover monthly cash.

**Rent policy:** permit advance rent funding from its designated allocation up to remaining annual need. Use a signed carry-forward balance to reduce or increase subsequent monthly requirements; do not double-count prior funds. Confirm annual cycle start, due date and treatment of surplus beyond annual need.

**Debt and paid targets:** treat allocated debt funds as reserves rather than actual repayments. For recurring bills, funding and payment are separate; an already paid obligation does not require extra funding. Confirm treatment of a payment from unallocated cash or a different bucket.

**Redistribution:** use ordered eligible destinations and stop when capacity is exhausted; store residual as unallocated funds. Confirm whether overflow from a subcategory first funds siblings or follows the global priority order. Prevent circular rules and duplicate funding.

**Rate, balance and history:** propose manually supplied FX rates, immutable posting rates, zero opening cash unless an opening-balance mechanism is approved, and rule changes effective prospectively. Confirm base-currency changes, backdated transactions, corrections and opening liabilities or reserves. Propose restricting base-currency changes after first posting until safe migration is specified.

**Expense classification:** distinguish ordinary spending, recorded repayments and capital use; confirm how capital transfers, externally held funds and realised trading profits are recorded. Do not treat unrealised gains or internal transfers as fresh income. Record overspending honestly and warn users; do not silently draw from other earmarked funds.

### 9.2 Delivery schedule

Days 1–3 (30 Nov–2 Dec): PRD, architecture and database plan, brand/design system and essential UI. Days 4–6 (3–5 Dec): project environment, database, authentication and navigation. Days 7–12 (6–11 Dec): settings, income, allocation, targets, redistribution and expenses. Days 13–16 (12–15 Dec): core interfaces, reporting and responsive design. Days 17–21 (16–20 Dec): integration, final financial verification, security, deployment and controlled beta. Days 22–24 (21–23 Dec): contingency for unresolved defects only. Write tests alongside implementation, not only during final QA.

### 9.3 Success and dependencies

The planned controlled beta assumes sustained daily work, settled financial policies, a usable hosting environment and timely UI decisions. Success means the original source workflow is operational, accepted and secure for initial users. It is not a promise of unrestricted commercial readiness on a fixed date. Day 1 output is the PRD; Day 2 will translate approved requirements into architecture, data models, calculation rules and test fixtures.
