"""Connect expense routes and Stitch workspace content. Repeatable."""
from pathlib import Path
root=Path(__file__).resolve().parent.parent
changes={}
def read(rel):
    p=root/rel;return p,p.read_text(encoding='utf-8')
def once(s,a,b):
    if s.count(a)!=1:raise SystemExit('Unexpected existing layout; no files changed. Review manually.')
    return s.replace(a,b,1)
p,s=read('config/urls.py')
if 'day11' not in s and 'day10-targets' not in s:raise SystemExit('Apply previous milestones first.')
if "name='day12-expenses'" not in s:
    s=once(s,'urlpatterns = [','from expenses.views import expense_page, expense_receipt\n\nurlpatterns = [')
    a="    path('<slug:section>/',workspace,name='workspace'),"
    s=once(s,a,"    path('expenses/',expense_page,name='day12-expenses'),\n    path('expenses/<uuid:event_id>/',expense_receipt,name='expense-receipt'),\n"+a)
changes[p]=s
p,s=read('templates/accounts/workspace_content.html')
if 'expenses/expense_content.html' not in s:
    a="{% elif section == 'income' %}";s=once(s,a,"{% elif section == 'expenses' %}\n{% include 'expenses/expense_content.html' %}\n"+a)
changes[p]=s
for layout in ('desktop','mobile'):
    p,s=read(f'templates/live/workspace-{layout}.html')
    if 'day12.js' not in s:
        s=once(s,'</head>',"{% if section == 'expenses' %}<link rel=\"stylesheet\" href=\"/static/noot/stitch/day8.css\"/><script defer src=\"/static/noot/stitch/day12.js\"></script>{% endif %}</head>")
    a='<button class="noot-live-tab" disabled="">Add Expense</button>'
    if a in s:s=once(s,a,"<a class=\"noot-live-tab\" href=\"{% url 'day12-expenses' %}?layout={{ layout }}\">Add Expense</a>")
    changes[p]=s
p,s=read('static/noot/stitch/live.js')
if '[data-expense-preview]' not in s:s=once(s,'[data-income-preview]','[data-income-preview],[data-expense-preview]')
changes[p]=s
for p,s in changes.items():p.write_text(s,encoding='utf-8')
print('Day 12 expense routes and workspace enabled. Review git diff.')
