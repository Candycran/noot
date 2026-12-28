"""Day 21 pure tests. No real HTTP requests, credentials, migrations or DB writes."""
from pathlib import Path
import json
import pytest
from deployment.day21_release import (
    _validate_origin, file_fingerprints, public_checks, summarize_manual,
    ORIGIN,
)


def fake_fetch(url):
    path = url[len(ORIGIN):]
    data = {
        '/health/': (200, url, 'application/json', b'{"status":"ok"}'),
        '/login/': (200, url, 'text/html; charset=utf-8', b'<form>Login</form>'),
        '/': (200, ORIGIN + '/login/?next=/', 'text/html', b'<form>Login</form>'),
        '/static/noot/stitch/live.css': (200, url, 'text/css', b'body {}'),
        '/static/noot/stitch/live.js': (200, url, 'text/javascript', b'console.log(1)'),
    }
    code, target, ctype, body = data[path]
    return {'status': code, 'final_url': target, 'type': ctype,
            'cache': 'no-store', 'hsts': True, 'nosniff': True,
            'frame_denied': True, 'body': body}


def test_public_probe_success_is_still_not_public_approval():
    value = public_checks(fetch=fake_fetch)
    assert all(v == 'passed' for v in value['checks'].values())
    assert value['public_release_approved'] is False


def test_public_probe_rejects_non_https():
    with pytest.raises(ValueError): public_checks('http://nootfinance.pythonanywhere.com', fake_fetch)


def test_public_probe_rejects_unrelated_host():
    with pytest.raises(ValueError): public_checks('https://example.com', fake_fetch)


def test_public_probe_requires_healthy_database():
    def broken(url):
        r = fake_fetch(url)
        if url.endswith('/health/'):
            r['body'] = b'{"status":"unavailable"}'
        return r
    assert public_checks(fetch=broken)['checks']['health'] == 'failed'


def test_public_probe_requires_anonymous_home_redirect():
    def broken(url):
        r = fake_fetch(url)
        if url == ORIGIN + '/':
            r['final_url'] = url
        return r
    assert public_checks(fetch=broken)['checks']['anonymous_home'] == 'failed'


def test_security_headers_unverified_not_made_passes():
    def missing(url):
        r = fake_fetch(url)
        r['hsts'] = r['nosniff'] = r['frame_denied'] = False
        return r
    checks = public_checks(fetch=missing)['checks']
    assert checks['login_hsts_header'] == 'needs_review'
    assert checks['login_frame_header'] == 'needs_review'


def test_http_exceptions_not_leaked():
    def missing(url):
        raise RuntimeError('Password from server')
    value = public_checks(fetch=missing)
    assert 'Password from server' not in str(value)
    assert value['checks']['health'] == 'failed'


def test_fingerprints_are_deterministic(tmp_path):
    from deployment.day21_release import CORE_PATHS
    path = tmp_path / CORE_PATHS[0]
    path.parent.mkdir(parents=True)
    path.write_bytes(b'abc')
    one = file_fingerprints(tmp_path)
    two = file_fingerprints(tmp_path)
    assert one == two and len(one[CORE_PATHS[0]]) == 16
    assert one[CORE_PATHS[1]] is None


def test_empty_manual_matrix_rejected():
    with pytest.raises(ValueError): summarize_manual([])


def test_manual_matrix_no_public_approval_even_if_all_passed():
    val = summarize_manual([{'gate':'some_case','status':'Passed'}])
    assert val['hosted_private_preview_review_complete'] is True
    assert val['public_release_approved'] is False


def test_manual_matrix_reports_incomplete():
    val = summarize_manual([{'gate':'one','status':'passed'},{'gate':'two','status':'blocked'}])
    assert val['incomplete'] == ['two']
    assert val['counts']['blocked'] == 1


def test_invalid_status_rejected():
    with pytest.raises(ValueError): summarize_manual([{'gate':'one','status':'yes'}])
