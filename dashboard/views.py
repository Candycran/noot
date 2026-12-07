from django.conf import settings
from django.http import Http404, HttpResponse
from django.views.decorators.http import require_safe

SECTIONS = frozenset(('dashboard', 'income', 'expenses', 'budgets', 'targets',
                      'bills', 'capital', 'reports', 'settings', 'profile', 'auth', 'setup'))

@require_safe
def preview(request, section='dashboard'):
    if not (settings.DEBUG and settings.NOOT_ENABLE_PREVIEW) or section not in SECTIONS:
        raise Http404
    variant = request.GET.get('layout')
    if variant not in ('desktop', 'mobile'):
        agent = request.headers.get('User-Agent', '').lower()
        variant = 'mobile' if any(token in agent for token in ('mobile', 'android', 'iphone', 'ipad')) else 'desktop'
    source = settings.BASE_DIR / 'templates' / 'stitch_preview' / f'{section}-{variant}.html'
    # Read an allowlisted static prototype, never interpolate user/account data into it.
    response = HttpResponse(source.read_text(encoding='utf-8').replace('href="/"', 'href="/preview/dashboard/"'), content_type='text/html; charset=utf-8')
    response['Content-Security-Policy'] = (
        "default-src 'none'; style-src 'self' https://fonts.googleapis.com; "
        "script-src 'self'; img-src 'self'; font-src 'self' https://fonts.gstatic.com; "
        "connect-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
    )
    response['Referrer-Policy'] = 'no-referrer'
    response['Cache-Control'] = 'no-store'
    return response

from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect
from django.views.decorators.cache import never_cache
from accounts.views import live_render
from finance.models import FinancialProfile, Category, RuleShare

TITLES={'dashboard':'Dashboard','income':'Income Log','expenses':'Expense Log','budgets':'Budgets & Allocations','targets':'Targets & Goals','bills':'Recurring Bills','capital':'Web3 Capital','reports':'Analytics & Reports','settings':'Settings','profile':'Profile'}

@never_cache
@login_required
@require_safe
def workspace(request, section='dashboard'):
    if section not in TITLES: raise Http404
    if section == 'reports':
        from analytics.services import render_reports
        return render_reports(request)
    if section == 'dashboard':
        from dashboard.services import render_dashboard
        return render_dashboard(request)
    profile=FinancialProfile.objects.for_user(request.user).filter(setup_complete=True).first()
    if not profile: return redirect('setup')
    shares=RuleShare.objects.filter(rule_set=profile.active_rule_set, rule_set__user=request.user, category__user=request.user).select_related('category').order_by('tie_order')
    return live_render(request,'workspace',{'section':section,'page_title':TITLES[section],'profile':profile,'shares':shares,'design_preview':settings.DEBUG and settings.NOOT_ENABLE_PREVIEW})
