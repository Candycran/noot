# Stitch export and design approval checklist

- [ ] Apply only the three doughnut updates: dashboard actual allocations; budgets configured percentages; analytics expense distribution.
- [ ] Check mobile variants, chart legend and empty state; retain bar charts and all unrelated screen designs.
- [ ] Standardise logo colours: violet quarter circle, mint beak. Review the vector candidates against original supplied logo/wordmark. Export approved assets as SVG if possible and PNG references.
- [ ] In the Noot Stitch project use the available Export/Download controls to export the complete approved project. Labels depend on mode and current UI. Google documents frontend code download and Figma export (availability may vary by mode). If project download lacks markup, use individual screen code view/export where offered.
- [ ] Keep original exported ZIP unchanged; also save individual desktop/mobile PNGs at full resolution and any DESIGN.md, HTML, CSS or other assets provided. Figma export is optional.
- [ ] Ensure Dashboard, Income, Expenses, Budgets, Targets, Recurring Bills, Web3 Capital, Analytics, Settings, Profile, Authentication and Setup are represented. Include chart updates and any additional auth/reset/validation states available; missing states will be implemented using the approved design system, not invented financial features.
- [ ] Review export for private data, credentials, unsupported interactions, third-party asset licences; upload ZIP to the project conversation or place it in local `design/stitch-export/` before visual implementation.

Official Google guide: https://support.google.com/nonprofits/answer/18866058
Google AI Developers Forum export guidance: https://discuss.ai.google.dev/t/export-project-with-stitch/108447
If export contains no HTML: https://www.netlify.com/knowledge-base/deploy-your-google-stitch-app-to-netlify/
