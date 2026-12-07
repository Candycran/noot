"""Connect reports and generate the local Plotly asset from the installed dependency."""
from pathlib import Path
import shutil
import plotly
root=Path(__file__).resolve().parents[1];changes={}
def edit(rel,a,b,marker):
    p=root/rel;s=p.read_text(encoding='utf-8')
    if marker not in s:
        if s.count(a)!=1:raise SystemExit('Unexpected local source; no edits applied: '+rel)
        s=s.replace(a,b,1)
    changes[p]=s
edit('dashboard/views.py',"    if section == 'dashboard':", "    if section == 'reports':\n        from analytics.services import render_reports\n        return render_reports(request)\n    if section == 'dashboard':", 'return render_reports(request)')
edit('templates/accounts/workspace_content.html',"{% elif section == 'targets' or section == 'bills' %}","{% elif section == 'reports' %}\n{% include 'analytics/report_content.html' %}\n{% elif section == 'targets' or section == 'bills' %}",'analytics/report_content.html')
for layout in ('desktop','mobile'):
    edit(f'templates/live/workspace-{layout}.html','</head>',"{% if section == 'reports' %}<link rel=\"stylesheet\" href=\"/static/noot/stitch/day14.css\"/><script defer src=\"/static/noot/vendor/plotly.min.js\"></script><script defer src=\"/static/noot/stitch/day14.js\"></script>{% endif %}</head>",'day14.css')
# Local package asset is reproducible; keep it out of source control. Run this script on deployments before collectstatic.
p=root/'.gitignore';s=p.read_text(encoding='utf-8');line='/static/noot/vendor/plotly.min.js'
if line not in s.splitlines():s=s.rstrip()+'\n'+line+'\n'
changes[p]=s
source=Path(plotly.__file__).parent/'package_data'/'plotly.min.js'
if not source.is_file():raise SystemExit('Installed Plotly JS bundle unavailable; no source edits applied.')
for p,s in changes.items():p.write_text(s,encoding='utf-8')
dest=root/'static/noot/vendor/plotly.min.js';dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,dest)
print('Day 14 reports enabled; local Plotly asset installed. Review git diff.')
