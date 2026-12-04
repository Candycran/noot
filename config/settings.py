import os
from pathlib import Path
from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / '.env', override=False)

def flag(name, default='False'):
    value = os.getenv(name, default).strip().lower()
    if value not in {'true', 'false', '1', '0'}:
        raise ImproperlyConfigured(f'Invalid boolean for {name}')
    return value in {'true', '1'}

SECRET_KEY = os.getenv('DJANGO_SECRET_KEY', '').strip()
if len(SECRET_KEY) < 50:
    raise ImproperlyConfigured('Provide a private DJANGO_SECRET_KEY of at least 50 characters.')
DEBUG = flag('DJANGO_DEBUG')
ALLOWED_HOSTS = [s.strip() for s in os.getenv('DJANGO_ALLOWED_HOSTS', '').split(',') if s.strip()]
if not ALLOWED_HOSTS or '*' in ALLOWED_HOSTS or any(s.startswith('.') for s in ALLOWED_HOSTS):
    raise ImproperlyConfigured('Configure explicit DJANGO_ALLOWED_HOSTS.')
NOOT_ENABLE_PREVIEW = DEBUG and flag('NOOT_ENABLE_PREVIEW')
INSTALLED_APPS = [
    'django.contrib.auth', 'django.contrib.contenttypes', 'django.contrib.sessions',
    'django.contrib.messages', 'django.contrib.staticfiles', 'accounts', 'dashboard', 'finance',
]
MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'config.middleware.FoundationHeadersMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]
ROOT_URLCONF = 'config.urls'
TEMPLATES = [{
    'BACKEND': 'django.template.backends.django.DjangoTemplates',
    'DIRS': [BASE_DIR / 'templates'], 'APP_DIRS': True,
    'OPTIONS': {'context_processors': [
        'django.template.context_processors.request',
        'django.contrib.auth.context_processors.auth',
        'django.contrib.messages.context_processors.messages',
    ]},
}]
WSGI_APPLICATION = 'config.wsgi.application'
ASGI_APPLICATION = 'config.asgi.application'
DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': BASE_DIR / 'db.sqlite3',
                         'OPTIONS': {'timeout': 5, 'transaction_mode': 'IMMEDIATE'}}}
AUTH_USER_MODEL = 'accounts.User'
AUTH_PASSWORD_VALIDATORS = [{'NAME': 'django.contrib.auth.password_validation.' + name} for name in (
    'UserAttributeSimilarityValidator', 'MinimumLengthValidator', 'CommonPasswordValidator', 'NumericPasswordValidator')]
LANGUAGE_CODE = 'en-gb'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True
STATIC_URL = '/static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = 'Lax'
CSRF_COOKIE_SAMESITE = 'Lax'
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
SECURE_SSL_REDIRECT = not DEBUG
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = 'same-origin'
SECURE_HSTS_SECONDS = 31536000 if not DEBUG else 0
SECURE_HSTS_INCLUDE_SUBDOMAINS = False
SECURE_HSTS_PRELOAD = False
X_FRAME_OPTIONS = 'DENY'

# Day 6 authentication. Public registration is closed by default outside DEBUG.
if 'finance' not in INSTALLED_APPS:
    INSTALLED_APPS.append('finance')
LOGIN_URL = 'login'
LOGIN_REDIRECT_URL = 'dashboard'
LOGOUT_REDIRECT_URL = 'login'
SESSION_COOKIE_AGE = 43200
PASSWORD_RESET_TIMEOUT = 3600
for validator in AUTH_PASSWORD_VALIDATORS:
    if validator['NAME'].endswith('MinimumLengthValidator'):
        validator['OPTIONS'] = {'min_length': 10}
NOOT_ALLOW_REGISTRATION = flag('NOOT_ALLOW_REGISTRATION', 'True' if DEBUG else 'False')
NOOT_PUBLIC_ORIGIN = os.getenv('NOOT_PUBLIC_ORIGIN','').rstrip('/')
EMAIL_BACKEND = ('django.core.mail.backends.console.EmailBackend' if DEBUG else 'django.core.mail.backends.smtp.EmailBackend')
EMAIL_HOST = os.getenv('NOOT_EMAIL_HOST','')
EMAIL_PORT = int(os.getenv('NOOT_EMAIL_PORT','587'))
EMAIL_HOST_USER = os.getenv('NOOT_EMAIL_USER','')
EMAIL_HOST_PASSWORD = os.getenv('NOOT_EMAIL_PASSWORD','')
EMAIL_USE_TLS = True
EMAIL_TIMEOUT = 10
DEFAULT_FROM_EMAIL = os.getenv('NOOT_FROM_EMAIL','no-reply@localhost')
if not DEBUG:
    from urllib.parse import urlsplit
    origin = urlsplit(NOOT_PUBLIC_ORIGIN)
    if origin.scheme != 'https' or not origin.hostname or origin.hostname not in ALLOWED_HOSTS or origin.path or origin.query or origin.fragment or origin.username or origin.password:
        raise ImproperlyConfigured('Set NOOT_PUBLIC_ORIGIN to the canonical HTTPS application origin.')
    if not EMAIL_HOST or not EMAIL_HOST_USER or not EMAIL_HOST_PASSWORD or not os.getenv('NOOT_FROM_EMAIL'):
        raise ImproperlyConfigured('Configure authenticated SMTP before production startup.')
