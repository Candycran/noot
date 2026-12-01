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
    response = HttpResponse(source.read_text(encoding='utf-8'), content_type='text/html; charset=utf-8')
    response['Content-Security-Policy'] = (
        "default-src 'none'; style-src 'self' https://fonts.googleapis.com; "
        "script-src 'self'; img-src 'self'; font-src 'self' https://fonts.gstatic.com; "
        "connect-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
    )
    response['Referrer-Policy'] = 'no-referrer'
    response['Cache-Control'] = 'no-store'
    return response
