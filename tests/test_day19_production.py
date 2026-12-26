"""Isolated subprocess verifies production configuration fail-closed semantics.

No emails, network calls or production secrets. Temporary credentials used only
inside child process environment; never written to Git or logs.
"""
from pathlib import Path
import os
import secrets
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parent.parent


def staging_env(tmp_path):
    env=os.environ.copy()
    env.update({
        'DJANGO_SETTINGS_MODULE':'config.production', 'DJANGO_DEBUG':'False',
        'DJANGO_SECRET_KEY': secrets.token_urlsafe(64),
        'DJANGO_ALLOWED_HOSTS':'beta.example.test',
        'NOOT_PUBLIC_ORIGIN':'https://beta.example.test',
        'NOOT_EMAIL_HOST':'smtp.example.test', 'NOOT_EMAIL_USER':'synthetic',
        'NOOT_EMAIL_PASSWORD':'synthetic-not-real',
        'NOOT_FROM_EMAIL':'no-reply@example.test',
        'NOOT_ALLOW_REGISTRATION':'False',
        'NOOT_ENABLE_PREVIEW':'False',
        'NOOT_PRODUCTION_DB_REVIEWED':'True',
        'NOOT_SQLITE_PATH':str(tmp_path/'beta.sqlite3'),
        'NOOT_TRUSTED_HTTPS_PROXY':'False',
        'NOOT_PROXY_HEADER_VERIFIED':'False',
    })
    return env


def child(env, code):
    return subprocess.run([sys.executable,'-c',code],cwd=ROOT,env=env,
                          stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=20,text=True)


def test_production_import_synthetic_environment(tmp_path):
    env=staging_env(tmp_path)
    result=child(env,'import django; django.setup(); from django.conf import settings; assert not settings.DEBUG; assert settings.SECURE_SSL_REDIRECT; assert settings.DATABASES["default"]["NAME"].is_absolute()')
    assert result.returncode==0, result.stderr[-1200:]


@pytest.mark.parametrize('change',[
    {'DJANGO_DEBUG':'True'},
    {'NOOT_ALLOW_REGISTRATION':'True'},
    {'NOOT_PRODUCTION_DB_REVIEWED':'False'},
    {'NOOT_TRUSTED_HTTPS_PROXY':'True','NOOT_PROXY_HEADER_VERIFIED':'False'},
    {'DJANGO_SECRET_KEY':'a'*80},
])
def test_production_import_rejects_unsafe_options(tmp_path, change):
    env=staging_env(tmp_path);env.update(change)
    result=child(env,'import django; django.setup()')
    assert result.returncode !=0
    assert 'ImproperlyConfigured' in result.stderr


def test_day18_script_can_be_called_directly_from_windows_style_path(tmp_path):
    env=staging_env(tmp_path)
    env['DJANGO_SETTINGS_MODULE']='config.settings'
    env['DJANGO_DEBUG']='True'
    result=subprocess.run([sys.executable, 'scripts/day18_security_audit.py'],
                          cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          timeout=20, text=True)
    assert result.returncode == 0, result.stderr[-1200:]
    assert 'production_settings_ready' in result.stdout
    assert 'live_deployment_verified' in result.stdout
