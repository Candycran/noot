"""Narrow, repeatable integration into existing Day 9 project."""
from pathlib import Path
root=Path(__file__).resolve().parent.parent
changes={}
def read(path):
    p=root/path; return p,p.read_text(encoding='utf-8')
def once(s,a,b):
    if s.count(a)!=1: raise SystemExit('Unexpected project layout; no changes written. Review manually.')
    return s.replace(a,b,1)
p,s=read('config/urls.py')
if 'day10-targets' not in s:
    s=once(s,'urlpatterns = [','from targets.views import target_page\n\nurlpatterns = [')
    marker="    path('<slug:section>/',workspace,name='workspace'),"
    s=once(s,marker,"    path('targets/',target_page,name='day10-targets'),\n    path('bills/',target_page,{'section':'bills'},name='day10-bills'),\n"+marker)
changes[p]=s
p,s=read('templates/accounts/workspace_content.html')
if 'targets/target_content.html' not in s:
    marker="{% elif section == 'income' %}"
    s=once(s,marker,"{% elif section == 'targets' or section == 'bills' %}\n{% include 'targets/target_content.html' %}\n"+marker)
changes[p]=s
for layout in ('desktop','mobile'):
    p,s=read(f'templates/live/workspace-{layout}.html')
    if 'day10.css' not in s: s=once(s,'</head>',"{% if section == 'targets' or section == 'bills' %}<link rel=\"stylesheet\" href=\"/static/noot/stitch/day10.css\"/>{% endif %}</head>")
    changes[p]=s
for p,s in changes.items(): p.write_text(s,encoding='utf-8')
print('Day 10 target and recurring bill routes enabled. Review git diff.')
