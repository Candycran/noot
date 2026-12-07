"""Verify Day 10 routing and protect submitted preview from responsive redirects."""
from pathlib import Path
root=Path(__file__).resolve().parents[1]
for rel, marker in [('config/urls.py',"name='day8-income'"),('config/urls.py',"name='day10-targets'"),('templates/accounts/workspace_content.html','targets/target_content.html'),('templates/accounts/workspace_content.html','income/income_content.html')]:
    if marker not in (root/rel).read_text(encoding='utf-8'):
        raise SystemExit('Missing prior integration: '+rel)
p=root/'static/noot/stitch/live.js';s=p.read_text(encoding='utf-8')
if '[data-income-preview]' not in s:
    old="document.querySelector('.errorlist')||document.body.dataset.liveVariant"
    if s.count(old)!=1: raise SystemExit('Unexpected live.js; review manually.')
    s=s.replace(old,"document.querySelector('.errorlist,[data-income-preview]')||document.body.dataset.liveVariant")
    p.write_text(s,encoding='utf-8')
print('Day 11 route and preview checks passed.')
