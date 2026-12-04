from datetime import datetime, timezone
from django.db import transaction, OperationalError
from django.utils.crypto import salted_hmac
from django.utils import timezone as dj_timezone
from django.http import HttpResponse
from .models import AuthThrottle

WINDOW = 900

def consume(request, action, email='', ip_limit=30, email_limit=8):
    # REMOTE_ADDR only. A trusted reverse proxy must supply a verified address later.
    # Never trust arbitrary X-Forwarded-For supplied by a browser.
    now = dj_timezone.now(); window = int(now.timestamp()) // WINDOW
    end = datetime.fromtimestamp((window+1)*WINDOW, tz=timezone.utc)
    raw = [('ip',request.META.get('REMOTE_ADDR','unknown'),ip_limit)]
    if email: raw.append(('email',email.strip().lower()[:254],email_limit))
    try:
        with transaction.atomic():
            AuthThrottle.objects.filter(expires_at__lte=now).delete()
            for kind,value,limit in raw:
                key=salted_hmac('noot-auth-throttle',f'{action}:{kind}:{value}',algorithm='sha256').hexdigest()
                row,_=AuthThrottle.objects.select_for_update().get_or_create(key=key, defaults={'window':window,'expires_at':end})
                if row.window != window: row.window=window; row.count=0; row.expires_at=end
                if row.count>=limit:
                    response=HttpResponse('Too many attempts. Please try again later.',status=429)
                    response['Retry-After']=str(max(1,int((end-now).total_seconds())))
                    return response
                row.count+=1; row.save(update_fields=['window','count','expires_at'])
    except OperationalError:
        return HttpResponse('Account service temporarily unavailable. Please try again.',status=503)
    return None
