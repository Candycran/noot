"""Pure release-config checks. No real credentials, requests or financial writes."""
from pathlib import Path
from types import SimpleNamespace
import sys
import tempfile

import pytest
from deployment.gates import inspection, inspect_assets, REQUIRED_ASSETS


def sample(tmp_path, **changes):
    import secrets
    base = dict(
        DEBUG=False, SECRET_KEY=secrets.token_urlsafe(64),
        ALLOWED_HOSTS=['beta.example.test'], NOOT_PUBLIC_ORIGIN='https://beta.example.test',
        SECURE_SSL_REDIRECT=True, SESSION_COOKIE_SECURE=True, CSRF_COOKIE_SECURE=True,
        SESSION_COOKIE_HTTPONLY=True, SECURE_HSTS_SECONDS=31536000,
        NOOT_ALLOW_REGISTRATION=False, NOOT_ENABLE_PREVIEW=False,
        EMAIL_BACKEND='django.core.mail.backends.smtp.EmailBackend', EMAIL_HOST='smtp.example.test',
        EMAIL_HOST_USER='test-user', EMAIL_HOST_PASSWORD='test-password',
        DEFAULT_FROM_EMAIL='no-reply@example.test',
        DATABASES={'default': {'ENGINE':'django.db.backends.sqlite3', 'NAME':tmp_path/'financial.sqlite3'}},
        NOOT_PRODUCTION_DB_REVIEWED=True,
        BASE_DIR=tmp_path / 'project',
    )
    base.update(changes)
    return SimpleNamespace(**base)


def runcheck(settings, *, reviewed=True, assets=None, module='config.production'):
    return inspection(settings, module_name=module,
                      asset_inventory=assets or {x:True for x in REQUIRED_ASSETS},
                      approvals={'reviewed': reviewed})


def test_positive_configuration_is_never_live_approval(tmp_path):
    p=tmp_path/'project'; p.mkdir()
    result=runcheck(sample(tmp_path))
    assert result['configuration_ready']
    assert not result['operational_verified']
    assert not result['production_release_approved']
    assert all(v is False for v in result['operational_gates'].values())


@pytest.mark.parametrize('change', [
    {'DEBUG': True}, {'ALLOWED_HOSTS':['*']},
    {'ALLOWED_HOSTS':['.example.test']},
    {'NOOT_PUBLIC_ORIGIN':'http://beta.example.test'},
    {'NOOT_PUBLIC_ORIGIN':'https://other.example.test'},
    {'SECURE_SSL_REDIRECT':False}, {'SESSION_COOKIE_SECURE':False},
    {'CSRF_COOKIE_SECURE':False}, {'NOOT_ALLOW_REGISTRATION':True},
    {'NOOT_ENABLE_PREVIEW':True},
    {'EMAIL_BACKEND':'django.core.mail.backends.console.EmailBackend'},
    {'EMAIL_HOST_PASSWORD':''},
    {'SECURE_HSTS_SECONDS':0},
    {'SECRET_KEY':'django-insecure-weak-'},
    {'NOOT_PRODUCTION_DB_REVIEWED':False},
])
def test_missing_required_configuration_rejects(tmp_path, change):
    (tmp_path/'project').mkdir()
    result=runcheck(sample(tmp_path, **change))
    assert not result['configuration_ready']


def test_dev_settings_not_ready(tmp_path):
    (tmp_path/'project').mkdir()
    assert not runcheck(sample(tmp_path),module='config.settings')['configuration_ready']


def test_missing_asset_blocks_config(tmp_path):
    (tmp_path/'project').mkdir()
    assets={x: True for x in REQUIRED_ASSETS}
    assets['noot/vendor/plotly.min.js']=False
    assert not runcheck(sample(tmp_path),assets=assets)['configuration_ready']


def test_sqlite_inside_checkout_rejected(tmp_path):
    app=tmp_path/'project'; app.mkdir()
    db=app/'db.sqlite3'
    settings=sample(tmp_path,DATABASES={'default':{'ENGINE':'django.db.backends.sqlite3','NAME':db}})
    assert not runcheck(settings)['configuration_ready']


def test_nonexistent_persistent_directory_rejected(tmp_path):
    (tmp_path/'project').mkdir()
    settings=sample(tmp_path,DATABASES={'default': {'ENGINE':'django.db.backends.sqlite3','NAME':tmp_path/'missing'/'db.sqlite3'}})
    assert not runcheck(settings)['configuration_ready']


def test_unsafe_secret_never_printed(tmp_path):
    (tmp_path/'project').mkdir()
    marker='a' * 55 + 'BCDEFGHI'
    r=runcheck(sample(tmp_path,SECRET_KEY=marker))
    assert marker not in str(r)
    assert 'EMAIL_HOST_PASSWORD' not in str(r)


def test_asset_inventory(tmp_path):
    root=tmp_path/'assets'
    for filename in REQUIRED_ASSETS:
        file=root/filename
        file.parent.mkdir(parents=True,exist_ok=True)
        file.write_bytes(b'OK')
    assert all(inspect_assets(root).values())
    (root/REQUIRED_ASSETS[0]).unlink()
    assert not all(inspect_assets(root).values())


def test_secret_needs_entropy(tmp_path):
    (tmp_path/'project').mkdir()
    assert not runcheck(sample(tmp_path,SECRET_KEY='a'*80))['configuration_ready']
