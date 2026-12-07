"""Connect capital page, preserve existing workspace and prevent archiving deployed principal."""
from pathlib import Path
root=Path(__file__).resolve().parents[1];changes={}
def edit(rel,a,b,marker):
    p=root/rel;s=changes.get(p,p.read_text(encoding='utf-8'))
    if marker not in s:
        if s.count(a)!=1:raise SystemExit('Unexpected local source; no edits applied: '+rel)
        s=s.replace(a,b,1)
    changes[p]=s
edit('config/urls.py','urlpatterns = [','from capital.views import capital_page, capital_receipt\n\nurlpatterns = [','from capital.views import')
edit('config/urls.py',"    path('<slug:section>/',workspace,name='workspace'),","    path('capital/',capital_page,name='day15-capital'),\n    path('capital/<uuid:event_id>/',capital_receipt,name='capital-receipt'),\n    path('<slug:section>/',workspace,name='workspace'),","name='day15-capital'")
edit('templates/accounts/workspace_content.html',"{% elif section == 'reports' %}","{% elif section == 'capital' %}\n{% include 'capital/capital_content.html' %}\n{% elif section == 'reports' %}",'capital/capital_content.html')
for layout in ('desktop','mobile'):
    edit(f'templates/live/workspace-{layout}.html','</head>',"{% if section == 'capital' %}<link rel=\"stylesheet\" href=\"/static/noot/stitch/day8.css\"/><link rel=\"stylesheet\" href=\"/static/noot/stitch/day15.css\"/>{% endif %}</head>",'day15.css')
edit('static/noot/stitch/live.js','[data-expense-preview]','[data-expense-preview],[data-capital-preview]','[data-capital-preview]')
edit('budgets/services.py',"    elif action=='category_archive':", "    elif action=='category_archive':\n        if c.role=='crypto':\n            from capital.services import capital_journal\n            events, principal = capital_journal(p.user)\n            if any(e.category_id==c.pk and principal['remaining'].get(str(e.pk),0)>0 for e in events):\n                raise ValidationError('Return or reconcile outstanding deployed principal before archiving this category.')",'Return or reconcile outstanding deployed principal')
edit('dashboard/services.py',"else 'expense-receipt' if e.kind in ('expense','capital_deployment') else ''", "else 'expense-receipt' if e.kind in ('expense','capital_deployment') else 'capital-receipt' if e.kind=='capital_return' else ''", "'capital-receipt' if e.kind=='capital_return'")
edit('dashboard/services.py',"returned=fmt(totals.get('capital_return',0)),", "returned=fmt(totals.get('capital_return',0)),outstanding_principal=fmt(totals.get('capital_deployment',0)-totals.get('capital_return',0)),", 'outstanding_principal=fmt(')
edit('templates/dashboard/dashboard_content.html','<p class="nd-muted">Capital returns recorded: {{ dashboard.returned }}</p>','<p class="nd-muted">Capital returns recorded: {{ dashboard.returned }}</p><p class="nd-muted">Outstanding principal at recorded cost: {{ dashboard.outstanding_principal }}</p><a href="{% url \'day15-capital\' %}?layout={{ layout }}">Web3 Capital</a>','dashboard.outstanding_principal')
edit('templates/analytics/report_content.html','These cash movements are reported separately from income and expenses.</p>','These cash movements are reported separately from income and expenses. <a href="{% url \'day15-capital\' %}?layout={{ layout }}">View Web3 Capital</a>.</p>','View Web3 Capital')
edit('dashboard/services.py',"    today=local_today(p); start=selected_month(raw_month,today); end=add_months(start,1)","    from capital.services import capital_journal\n    capital_journal(p.user)\n    today=local_today(p); start=selected_month(raw_month,today); end=add_months(start,1)",'capital_journal(p.user)')
edit('analytics/services.py',"    today=local_today(p); start,end=date_range(start_raw,end_raw,today)","    from capital.services import capital_journal\n    capital_journal(p.user)\n    today=local_today(p); start,end=date_range(start_raw,end_raw,today)",'capital_journal(p.user)')
for p,s in changes.items():p.write_text(s,encoding='utf-8')
print('Day 15 capital routes and reporting links enabled. Review git diff.')
