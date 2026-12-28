"""Offline verification only; no host account, SMTP or private secrets needed."""
import importlib.util
import os
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1]
script = ROOT / 'deploy/pythonanywhere/prepare.py'
spec = importlib.util.spec_from_file_location('noot_host_prepare', script)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def test_us_domain():
    assert module.account_domain('nootapp', 'us') == 'nootapp.pythonanywhere.com'


def test_eu_domain():
    assert module.account_domain('nootapp', 'eu') == 'nootapp.eu.pythonanywhere.com'


@pytest.mark.parametrize('username', ['..', 'NoOt', 'a', '-bad', 'bad.example.com', 'x/y'])
def test_bad_username_rejected(username):
    with pytest.raises(ValueError):
        module.account_domain(username, 'us')


def test_bad_region_rejected():
    with pytest.raises(ValueError):
        module.account_domain('nootapp', 'uk')


def test_gmail_app_password_validation():
    module._check_gmail('testuser@gmail.com', 'abcdefghijklmnop')
    with pytest.raises(ValueError):
        module._check_gmail('testuser@gmail.com', 'ordinary-pass')
    with pytest.raises(ValueError):
        module._check_gmail('testuser@example.com', 'abcdefghijklmnop')


def test_secret_file_permissions_and_no_overwrite(tmp_path):
    path = tmp_path / '.noot.env'
    module._write_new_secret_file(path, 'SECRET=fake-for-test\n')
    if os.name != "nt":
        assert (path.stat().st_mode & 0o077) == 0
    with pytest.raises(FileExistsError):
        module._write_new_secret_file(path, 'SECRET=second\n')


def test_private_wgsi_loader_uses_production_settings():
    source = (ROOT / 'deploy/pythonanywhere/WSGI_PASTE_THIS.py').read_text()
    assert 'config.production' in source
    assert '.noot.env' in source
    assert 'get_wsgi_application' in source
    assert 'SECRET_KEY=' not in source
