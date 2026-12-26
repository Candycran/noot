"""Add history routes and receipt links without replacing original Stitch files."""
from pathlib import Path
root=Path(__file__).resolve().parents[1];changes={}
def edit(rel,a,b,marker):
    p=root/rel;s=changes.get(p,p.read_text(encoding='utf-8'))
    if marker not in s:
        if s.count(a)!=1:raise SystemExit('Unexpected local source; no edits applied: '+rel)
        s=s.replace(a,b,1)
    changes[p]=s
edit('config/urls.py','urlpatterns = [','from journal.views import history\n\nurlpatterns = [','from journal.views import history')
edit('config/urls.py',"    path('<slug:section>/',workspace,name='workspace'),","    path('history/',history,name='journal-history'),\n    path('history/<uuid:event_id>/',history,name='journal-receipt'),\n    path('<slug:section>/',workspace,name='workspace'),","name='journal-history'")
edit('templates/accounts/workspace_content.html',"{% elif section == 'capital' %}","{% elif section == 'journal' %}\n{% include 'journal/history.html' %}\n{% elif section == 'capital' %}",'journal/history.html')
for layout in ('desktop','mobile'):
    edit(f'templates/live/workspace-{layout}.html','</head>',"{% if section == 'journal' %}<link rel=\"stylesheet\" href=\"/static/noot/stitch/day8.css\"/>{% endif %}</head>","if section == 'journal'")
edit('static/noot/stitch/live.js','[data-capital-preview]','[data-capital-preview],[data-journal-preview]','[data-journal-preview]')
edit('templates/dashboard/dashboard_content.html','<h2>Financial position</h2>','<h2>Financial position</h2><a href="{% url \'journal-history\' %}?layout={{ layout }}">Financial History / Opening cash</a>','Financial History / Opening cash')
for rel,obj in [('income/income_content.html','receipt'),('expenses/expense_content.html','receipt'),('capital/capital_content.html','capital_receipt')]:
    # Insert immediately after opening receipt branch, before any existing receipt markup.
    marker='{% if '+obj+' %}'
    edit('templates/'+rel,marker,marker+'<p class="noot-live-card"><a href="{% url \'journal-receipt\' '+obj+'.id %}?layout={{ layout }}">View financial history / correct transaction</a></p>','View financial history / correct transaction')
for rel in ('dashboard/services.py','analytics/services.py'):
    edit(rel,'    from capital.services import capital_journal\n    capital_journal(p.user)','    from journal.services import validate_journal_links\n    validate_journal_links(p.user)','validate_journal_links(p.user)')
edit('dashboard/services.py',"else 'capital-receipt' if e.kind=='capital_return' else ''","else 'capital-receipt' if e.kind=='capital_return' else 'journal-receipt' if e.kind in ('opening_cash','correction_reversal') else ''","'journal-receipt' if e.kind")
# Allow only genuine opening cash (including exact opening reversals) before target creation.
edit('targets/services.py',"    if LedgerEntry.objects.filter(category=c,event__user=user,event__local_date__gte=start).exists():", "    prior=LedgerEntry.objects.filter(category=c,event__user=user,event__local_date__gte=start)\n    if prior.exclude(Q(event__kind='opening_cash')|Q(event__kind='correction_reversal',event__reverses__kind='opening_cash')).exists():",'prior.exclude(Q(event__kind=')
edit('targets/services.py',"    cycle=make_cycle(target,rev,start,balance(target,before=start))", "    # Existing opening cash predates target creation and belongs to initial reserve.\n    opening=balance(target,before=start)+sum(prior.values_list('signed_delta_minor',flat=True))\n    cycle=make_cycle(target,rev,start,opening)",'Existing opening cash predates target creation')
for p,s in changes.items():p.write_text(s,encoding='utf-8')
print('Day 16 financial history and opening cash enabled. Review git diff.')
