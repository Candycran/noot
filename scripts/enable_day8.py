"""Enable Day 8 with narrowly scoped changes to Day 7 files. Safe to repeat."""
from pathlib import Path
root=Path(__file__).resolve().parent.parent
changes={}

def read(rel):
    path=root/rel
    return path,path.read_text(encoding='utf-8')


def replace_once(text,old,new,rel):
    if text.count(old)!=1:
        raise SystemExit(f'Unexpected contents in {rel}. No changes written; merge manually.')
    return text.replace(old,new,1)

p,s=read('config/urls.py')
if "name='day8-income'" not in s:
    s=replace_once(s,'urlpatterns = [','from income.views import income_page, income_receipt\n\nurlpatterns = [',p)
    marker="    path('<slug:section>/',workspace,name='workspace'),"
    s=replace_once(s,marker,"    path('income/',income_page,name='day8-income'),\n    path('income/new/',income_page,name='income-new'),\n    path('income/<uuid:event_id>/',income_receipt,name='income-receipt'),\n"+marker,p)
changes[p]=s
p,s=read('templates/accounts/workspace_content.html')
if 'income/income_content.html' not in s:
    marker="{% elif section == 'budgets' or section == 'settings' %}"
    s=replace_once(s,marker,"{% elif section == 'income' %}\n{% include 'income/income_content.html' %}\n"+marker,p)
changes[p]=s
for layout in ('desktop','mobile'):
    p,s=read(f'templates/live/workspace-{layout}.html')
    if 'day8.css' not in s:
        s=replace_once(s,'</head>',"{% if section == 'income' %}<link rel=\"stylesheet\" href=\"/static/noot/stitch/day8.css\"/>{% endif %}</head>",p)
    old='<button class="noot-live-primary" disabled="">Record a Win</button>'
    if old in s:
        s=replace_once(s,old,"<a class=\"noot-live-primary\" href=\"{% url 'day8-income' %}?layout={{ layout }}\">Record a Win</a>",p)
    changes[p]=s
p,s=read('static/noot/stitch/live.js')
if '[data-income-preview]' not in s:
    s=replace_once(s,"if(dirty||document.querySelector('.errorlist')||", "if(dirty||document.querySelector('.errorlist,[data-income-preview]')||",p)
changes[p]=s
for p,s in changes.items():
    p.write_text(s,encoding='utf-8')
print('Day 8 income preview and history enabled. Review git diff.')
