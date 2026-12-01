from django.conf import settings
from django.http import Http404
from django.shortcuts import render
from django.views.decorators.http import require_safe

SECTIONS = (
    ('dashboard', 'Dashboard', 'Home'), ('income', 'Income Log', 'Income'),
    ('expenses', 'Expense Log', 'Expenses'), ('budgets', 'Budgets & Allocations', 'Budgets'),
    ('targets', 'Targets & Goals', 'Targets'), ('bills', 'Recurring Bills', 'Bills'),
    ('capital', 'Web3 Capital', 'Capital'), ('reports', 'Analytics & Reports', 'Reports'),
    ('settings', 'Settings', 'Settings'), ('profile', 'Profile', 'Profile'),
)

@require_safe
def preview(request, section='dashboard'):
    if not (settings.DEBUG and settings.NOOT_ENABLE_PREVIEW):
        raise Http404
    nav = [{'key': key, 'label': label, 'short': short} for key, label, short in SECTIONS]
    active = next((item for item in nav if item['key'] == section), None)
    if active is None:
        raise Http404
    return render(request, 'dashboard/preview.html', {'nav': nav, 'active': active,
        'mobile_primary': [item for item in nav if item['key'] in ('dashboard','income','expenses','targets')],
        'mobile_secondary': [item for item in nav if item['key'] not in ('dashboard','income','expenses','targets')],
        'metrics': ('Recorded income', 'Recorded expenses', 'Outstanding debt', 'Emergency savings', 'Rent reserve', 'Web3 capital')})
