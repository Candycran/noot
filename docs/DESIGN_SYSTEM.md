# Noot | Version 1 design system

Day 3 • Development handoff • Review edition, 30 November 2026

## 1. Scope and precedence

The approved PRD, Day 2 architecture and test matrix govern behaviour; the approved Stitch desktop/mobile screenshots govern visual composition. This document translates those into reusable implementation defaults. It does not add financial features. Source references are preserved under `design/references/`; original Stitch HTML and full-resolution individual artboards have not yet been supplied. Sizes and component tokens below are implementation specifications, not measurements extracted from the contact sheets. If mockups disagree with financial rules, follow the approved architecture. The proposed doughnut refinements and colour-standardised vectors need visual owner confirmation; preserve the original artwork until approved.

Noot is a responsive web app, dark-first, for irregular income earners. Tagline: Every win has a purpose. Primary actions: record a win, add expense, configure rules. No wallet connection, bank integration, trading, AI, offline sync, billing, mascot or native app in V1. Profile mockup 2FA, verified account and device-session controls must not be presented as available unless implemented and tested; omit for initial release.

## 2. Brand assets

Original minimal eyes symbol and wordmark PNGs are in the references folder. `static/noot/brand/noot-symbol.svg` and `noot-wordmark.svg` are hand-reconstructed flat vector candidates, not exact traced originals or owner-approved final artwork. The chart wedge is violet and beak mint in both; N and t are mint, rings off-white. Wordmark is for dark surfaces. Preserve its proportions; do not stretch, add effects, recolour chart wedge or separate the eye elements. Use icon for collapsed sidebar, favicon (verify at 16/32 px), mobile header; wordmark for full sidebar and auth. Suggested clearspace: at least 1/4 ring diameter. Use 32–40 px icon in navigation, 120–150 px wordmark on desktop; increase if readability requires. No white padding around app icon. Brand ownership/trademark search is not completed.

## 3. Tokens and typography

CSS variables in `static/noot/css/tokens.css` are the source of implementation values. Original palette: #0B0E14 background, #151B26 surface, #00F5A0 mint, #7B61FF violet, #F3F4F6 text, #8A94A6 muted, #232B3B divider, #F59E80 expense, #FF5E7E error/debt, #60A5FA savings, #F5B942 warning. Proposed functional additions: #101620 input background, #69758A control border, #A99AFF violet text, #CBD5E1 unallocated. Use dark text on mint buttons. Violet brand colour is a chart accent; use lighter violet for normal text. Low-contrast divider is decorative only; controls require stronger borders. Use text and icons alongside colours to express statuses. Palette is dark-first; no full light theme in V1.

Plus Jakarta Sans 400/500/600/700 for UI; JetBrains Mono 400/500/600 for numbers and rates. Use rem sizes and tabular figures. Page 28/24 px desktop/mobile, section 20/18, body 14, labels 14, caption 12–13, primary balance 40/30; summary balances 24/20. Mobile form fields may be 16 px to avoid mobile browser zoom. Wrap long values without clipping; do not shorten amounts unless exact amounts remain available. Font binaries not included: obtain from official repositories, verify licence, self-host WOFF2 and include licence notices; CSS fallbacks remain usable meanwhile.

Spacing: 4, 8, 12, 16, 20, 24, 32, 40 px; base 8 with 4px refinements. Panels 12px radius; controls 8px; dialogs 16px. No heavy shadow; use surface and border. Target touch area at least 44x44px. Use restrained outline icons from one consistent licensed family, with text/accessible labels. Motion only short 120–180 ms transitions with reduced-motion support.

## 4. Responsive layout

320–767px: single-column content; 2-up summary cards if values fit (1 at 320); fixed safe-area-aware bottom nav Home, Income, Expenses, Targets, More. More links to Budgets, Bills, Web3, Analytics, Settings/Profile. Mobile header includes wordmark/icon, period where relevant and quick add actions. Use stacked transaction cards and full-width forms; no body horizontal scroll. Charts use legend below. Forms can be dedicated pages or full-screen sheets; ensure keyboard and submit visibility.

768–1023px: compact rail plus content, 2-up summary grid; collapse wide chart rows when necessary. 1024px+: desktop sidebar 224px, optional collapsed 72px; main content padding 24px, max width 1600px, 12-column grid. At 1280/1440px dashboard use large available balance panel, smaller summaries, side-by-side activity/allocation, lower targets/bills/expenses and history. Large values may force a grid change. Keep header and nav consistent. At all widths use semantic content order, sticky elements never obscure focused controls, preserve access to every desktop function. Test widths 320, 390, 768, 1280, 1440 and browser zoom 200%.

## 5. Navigation and screen contract

| Screen / proposed route | Layout and interactions | Required states |
|---|---|---|
| Sign in `/accounts/login/`, registration `/accounts/register/`, password reset | Minimal brand, labelled email/password, reset links, validation | Invalid credentials generic, submission loading, reset confirmation without account enumeration |
| Setup `/setup/` | Base currency and timezone, editable allocation rules, targets/openings/priority; save valid step; review | Incomplete, invalid percentages, unsaved, completion; no false balances |
| Dashboard `/` | Available to spend, recorded income/expenses, debt outstanding, savings/emergency subset, rent, Web3; activity bars, actual allocation doughnut, progress, bills, recent transactions; period filter | No data, zero income, deficits, funded/paid, chart empty, load error; distinguish current snapshot from date-filtered totals |
| Income `/income/` | Record a Win form + projected allocation and history; date/source/description/currency/amount/rate/notes; converted amount; server preview and final receipt | Missing rate, invalid rules, stale preview, duplicate submit, successful allocation, redirection/unallocated, current-period correction |
| Expenses `/expenses/` | Date, category/dependent subcategory, method, currency, amount/rate, description/notes; balance before/after and transaction history | Overspend acknowledgement, invalid category/date/rate, receipt, correction; actual outflow allowed after warning |
| Budgets `/budgets/` | Editable major allocation %, subcategory weights, configured doughnut, category balances and health | Invalid 99/101% blocks activation, 100% valid, unsaved changes, new rule effective for subsequent income |
| Targets `/targets/` | Filter monthly/yearly/rolling/one-time; progress, reserved, paid, remaining need, status and priority; rent adjusted month requirement and carry; debt actual outstanding separate | Not Started, Active, Target Met, Overfunded, Carry Forward; funded vs paid, overdue rent, deficit, no targets |
| Bills `/bills/` | Amount/frequency/date where set, funding and payment status; Record Payment routes to expense form | Unfunded, partially funded, funded, paid, overdue where due date exists |
| Web3 `/capital/` | Violet accent, earmarked reserve, deployed principal, operating costs, remaining capital, history | Empty, available/deployed/returned principal, expenses and profit separately labelled; no live portfolio valuation |
| Analytics `/analytics/` | Period filters, income/expense bars, expense doughnut, reserve and repayment progress, historical funding cycles | Empty, zero, signed corrections, failed query; no fake chart slices |
| Settings `/settings/` | Currency, categories, sources, targets, priorities, redistribution destinations; links to budget/target editing; save/discard | Invalid split, duplicate/cyclic destinations, currency locked after first posting, save success, unsaved changes |
| Profile `/accounts/profile/` | Account fields, password change and logout; basic preferences | Save validation, password error, session expiry; no unsupported 2FA/verified badges/device list |

Routes are proposals for Django named URLs, not an implemented router. Do not use route strings to enforce authorisation; server checks required. Editing target settings belongs to configured forms; read-only calculated views link to settings. No GET request changes financial data. Confirmation, correction and period handling follow the approved Day 2 policies. Use opening balances only as approved; never label them income.

## 6. Component contract

| Component | Required implementation behaviour |
|---|---|
| App shell | Skip link, nav landmark, main landmark, page title, aria-current, responsive navigation and More menu |
| Buttons | Primary mint/secondary outlined/quiet link/destructive explicit label; default, hover, focus, busy, disabled; real button for actions, link for navigation |
| Form field | Visible label, help text, errors connected via aria-describedby, aria-invalid, preserved input on server errors; no placeholder-only labels |
| Monetary input | Decimal string, currency unit, precision rules from engine; no JS float as posting authority; server parses and validates |
| Select/dependent select | Accessible native or tested custom selector; clear stale child selection on parent change; validate again server-side |
| Metric panel | Label, exact amount, period/scope and contextual text; positive/negative signs explicit; not clickable unless it navigates |
| Transaction table | Headers, stable sorting, accessible filters/pagination; date, source/category, original currency and converted amount, reference; mobile cards retain fields |
| Target progress | Semantic progress where applicable, textual amount and status; bar capped 0–100%, exact overfunding and deficit separately |
| Status label | Text such as Funded, Paid, Active, Overfunded, Carry Forward, Overspent; optional icon, not colour alone |
| Dialog/confirmation | Labelled, keyboard focus trap and restore, Escape for dismissible dialogs; no destructive default; explicit overspending acknowledgment |
| Toast/notice | aria-live polite for success, assertive for blocking errors; important information remains accessible inline |
| Loading and empty states | Short text, busy indicator, no simulated values; retry with preserved form; never display zero to hide a failed query |
| Chart | Descriptive title, period, units, accessible legend/table, responsive rendering, no decorative 3D effects |

HTMX forms progressively enhance normal Django forms; CSRF, server errors, duplicate prevention and stale preview handling remain server-side. Do not use unsanitised generated HTML, inline event handlers or CDN scripts without security review. Use shared template components under `templates/components/`. On submit disable repeat click as UX only; posting idempotency is server-side. Form confirmation must show the actual server-accepted result, not a stale preview.

## 7. Chart contract

Three doughnuts are approved in principle: Dashboard actual income allocation, Budgets configured allocation percentages, Analytics expense breakdown. Use Plotly with solid category colours and centre text; hole about 0.68, no 3D, no exploded slices. Use readable legend with label, exact amount and percentage, plus tabular alternative. The actual and configured charts must be separately labelled. Include explicit unallocated bucket in actual series when nonzero. Preserve fixed category colour mapping; custom categories use distinct accessible colours and labelled legend. On mobile place legend below chart. Hover/tap tooltips show exact server-formatted values; do not rely on hover for essential data. Provide keyboard-accessible table and text summary; chart is supplementary. Keep bar charts for trends and progress bars for targets.

- Actual allocation: period-filtered final destination leaf credits net of reversals, aggregate once to parent; exclude opening balances and internal moves, include unallocated. Centre = actual total allocated including explicit unallocated, label `Income distributed` if total includes unallocated.
- Configured: active major basis points; centre = configured total. If editing invalid sum, replace doughnut with inline validation or clearly labelled draft data; do not make 99% appear 100%. Saved configuration must equal 10,000 bps.
- Expenses: period-filtered net expense events by category, including debt repayments and Web3 operating expenses, excluding deployed capital. Show deployment/cash outflow separately where relevant.
- Zero data: replace chart with explanatory empty message and no fictional segments. Negative net category after reversals: show signed table and correction notice rather than invalid pie; no abs() conversion. Use Decimal/minor-unit authoritative totals, presentation-only chart values. Percentages may round visually and should be labelled accordingly.

`fixtures/chart_examples.json` contains synthetic reconciled chart data for design/testing, not production data. Actual allocation differs from configured ratios due to debt funding and redistribution. Display all amounts in base currency and distinguish filtered reporting totals from current balances. Plotly assets and JS are to be integrated/tested during implementation, not included as a working chart today.

## 8. Prohibited UI patterns and QA

No harsh gradients, glow, glassmorphism, heavy shadows, crypto coin illustrations, decorative charts, emoji nav, unnecessary nested cards, exaggerated pill shapes or oversized headings. No placeholder stats in live workspaces; no financial promises, transfer actions, fake security controls. Preserve approved screenshots rather than inventing a new theme. Accessibility target WCAG 2.2 AA: normal text contrast >=4.5:1, large text >=3:1, relevant nontext UI boundaries >=3:1, keyboard navigation, visible focus, errors not colour-only. Use 44px target as design preference. Test with actual loaded fonts, browser zoom, reduced motion, desktop/mobile browsers, long currency values, empty datasets, chart legends, focus and screen reader. Contrast checks on token pairs are not an accessibility certification.

## 9. Implementation handoff

1. Owner applies doughnut refinements and standardises wordmark colours in Stitch without regenerating unrelated screens. Review vectors against source.
2. Export approved desktop/mobile screens, HTML/CSS (if available), full-resolution images and design-system files; retain original export unchanged. If ZIP only has screenshots/DESIGN.md, use per-screen code view where available. Save under `design/stitch-export/` locally. Remove secrets/private user data before committing; use synthetic data only.
3. During foundation phase copy reviewed tokens/components/brand assets to `static/noot/`, docs to `docs/`, fixtures to `tests/fixtures/`, references to `design/references/` if owner wishes to commit them. Do not blindly ship exported code or run scripts before inspection.
4. Build shared Django base template and components, then implement pages against PRD and Day 2 contracts. Convert Stitch hardcoded example data to server-rendered views; use safe JSON serialisation for charts, no inline secrets or duplicate CSS. Verify licence for any exported assets.
5. Execute the approved 67-case Day 2 test matrix plus design QA. Review actual screens against full-resolution exports at each milestone.

Day 3 design system is prepared for owner approval; original Stitch export, approved final SVG geometry and live UI/browser verification are outstanding. These do not prevent preparing the development environment on Day 4. They are not evidence of completed implementation.
