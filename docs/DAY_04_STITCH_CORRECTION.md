# Day 4 correction: original Stitch design

The prior simplified shell did not reproduce the approved layouts. This correction uses the source markup from each of the 24 HTML exports, preserves the embedded original logo (extracted to a local PNG), typography tokens, spacing, SVG charts, cards and navigation. Desktop/mobile variants are selected using viewport width at 1024px. Original generated JavaScript is replaced with limited preview interactions. Existing financial and account operations are not active. Sample amounts are shown for visual fidelity only and every page is labelled as fictional. No real account data is read, and forms are disabled and blocked by CSP. The original setup sample values and other demo figures are not the authoritative financial rules; the approved PRD is authoritative for implementation.

The compiled CSS is Tailwind 4.1.10 using the export's legacy theme configuration. The source originally uses the Tailwind browser CDN with forms/container-queries plugins. Local compilation removes the remote JavaScript dependency, but utility/preflight differences and the missing plugin styling may require visual adjustments. Google Fonts and Material Symbols are retained as external styles/fonts on local-only preview responses. Exact font rendering requires network access. The production CSP defaults are unchanged; the allowlisted DEBUG preview receives a dedicated CSP permitting only the font hosts and local assets, with forms and network connections blocked. The preview is not a production interface. Do not deploy or expose the development server.

## Apply to an existing Day 4 project

Stop runserver and extract this patch ZIP separately. Copy the contents of `noot_patch` into your existing project folder (the folder that contains manage.py). Accept replacement of the included files only. Do not delete or replace the rest of the project. This patch contains no environment, database, Git directory or migrations. No additional pip or npm install is required. If you have edited any of the replaced files yourself, inspect the diff before accepting the replacements.

In PowerShell at the project root, run:

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

Open the dashboard and hard refresh (Ctrl+F5). Use DevTools responsive mode at 390px and desktop at 1440px. Use navigation and the More drawer. Compare to original Stitch designs, including charts, balance hierarchy, navigation icons and logo. Inspect 320, 768, 1024 and 1280 widths before acceptance. Authentication and setup visual references can be accessed from the preview banner. Do not enter real credentials. If the fonts do not load, inspect browser network/console; do not disable CSP globally.

## Validation status

24 source variants transformed; CSS compiled; Python and JavaScript syntax checked; archive integrity checked. Django is not installed in packaging environment, and browser navigation was blocked by the environment. Runtime tests and screenshot comparison are therefore pending on the owner's PC. No visual parity or responsive pass is claimed yet. Do not close Day 4 until those checks pass.
