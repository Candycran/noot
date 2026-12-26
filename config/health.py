"""Minimal deployment health check. No amounts, identities or exception details."""
from django.db import connections, DatabaseError
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe


@require_safe
@never_cache
def health(request):
    try:
        with connections['default'].cursor() as cursor:
            cursor.execute('SELECT 1')
            row = cursor.fetchone()
        healthy = row == (1,)
    except DatabaseError:
        healthy = False
    response = JsonResponse({'status': 'ok' if healthy else 'unavailable'},
                            status=200 if healthy else 503)
    response['Cache-Control'] = 'no-store'
    return response
