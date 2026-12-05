"""Add two specific routes and include Day 7 content without replacing local files."""
from pathlib import Path
root=Path(__file__).resolve().parent.parent
urls=root/'config/urls.py'
content=root/'templates/accounts/workspace_content.html'
paths=urls.read_text(encoding='utf-8'); body=content.read_text(encoding='utf-8')
if 'day7-settings' not in paths:
    marker="    path('<slug:section>/',workspace,name='workspace'),"
    if paths.count(marker)!=1: raise SystemExit('Cannot locate Day 6 catch-all route; merge Day 7 routes manually.')
    paths=paths.replace('urlpatterns = [','from budgets.views import settings_page\n\nurlpatterns = [',1)
    paths=paths.replace(marker,"    path('settings/',settings_page,{'section':'settings'},name='day7-settings'),\n    path('budgets/',settings_page,{'section':'budgets'},name='day7-budgets'),\n"+marker)
if "budgets/settings_content.html" not in body:
    start=body.index("{% elif section == 'budgets' or section == 'settings' %}")
    end=body.index('{% else %}',start)
    body=body[:start]+"{% elif section == 'budgets' or section == 'settings' %}\n{% include 'budgets/settings_content.html' %}\n"+body[end:]
layouts={}
for variant in ('desktop','mobile'):
    path=root/f'templates/live/workspace-{variant}.html'
    html=path.read_text(encoding='utf-8')
    if 'day7.css' not in html:
        html=html.replace('</head>',"{% if section == 'settings' or section == 'budgets' %}<link rel=\"stylesheet\" href=\"/static/noot/stitch/day7.css\"/><script defer src=\"/static/noot/stitch/day7.js\"></script>{% endif %}</head>",1)
    layouts[path]=html
urls.write_text(paths,encoding='utf-8'); content.write_text(body,encoding='utf-8')
for path,html in layouts.items(): path.write_text(html,encoding='utf-8')
print('Day 7 routes and settings content enabled. Review git diff.')
