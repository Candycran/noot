"""Connect the existing dashboard route and replace only its placeholder content."""
from pathlib import Path
root=Path(__file__).resolve().parents[1]; changes={}
def read(rel):
    p=root/rel;return p,p.read_text(encoding='utf-8')
def once(s,a,b):
    if s.count(a)!=1:raise SystemExit('Unexpected local code. No files changed; review manually: '+a)
    return s.replace(a,b,1)
if "name='day12-expenses'" not in (root/'config/urls.py').read_text(encoding='utf-8'):raise SystemExit('Enable Day 12 first.')
p,s=read('dashboard/views.py')
if 'return render_dashboard(request)' not in s:
    a="    if section not in TITLES: raise Http404"
    s=once(s,a,a+"\n    if section == 'dashboard':\n        from dashboard.services import render_dashboard\n        return render_dashboard(request)")
changes[p]=s
for layout in ('desktop','mobile'):
    p,s=read(f'templates/live/workspace-{layout}.html')
    if 'dashboard/dashboard_content.html' not in s:
        a="{% if section == 'dashboard' %}"; b="{% else %}{% include 'accounts/workspace_content.html' %}{% endif %}"
        if s.count(a)!=1 or s.count(b)!=1:raise SystemExit('Unexpected dashboard template; no files changed.')
        start=s.index(a)+len(a); end=s.index(b,start)
        s=s[:start]+"\n{% include 'dashboard/dashboard_content.html' %}\n"+s[end:]
        s=once(s,'</head>',"{% if section == 'dashboard' %}<link rel=\"stylesheet\" href=\"/static/noot/stitch/day13.css\"/>{% endif %}</head>")
    changes[p]=s
# Change only the obsolete empty-dashboard assertion, not other account tests.
p,s=read('tests/test_day6_accounts.py')
if "assert b'Not calculated' in response.content" in s:
    s=once(s,"assert b'Not calculated' in response.content","assert b'No recorded transactions in this month.' in response.content\n    assert b'Not calculated' not in response.content")
changes[p]=s
for p,s in changes.items():p.write_text(s,encoding='utf-8')
print('Day 13 dashboard connected. Review git diff.')
