"""Django request tests, require a configured Django test environment."""
from unittest.mock import patch
import pytest
from django.db import OperationalError

pytestmark = pytest.mark.django_db


def test_health_reports_database_available(client, settings):
    settings.SECURE_SSL_REDIRECT = False
    response = client.get('/health/')
    assert response.status_code == 200
    assert response.json() == {'status': 'ok'}
    assert 'no-store' in response['Cache-Control']
    assert 'financial' not in response.content.decode().lower()


def test_health_does_not_leak_error(client, settings):
    settings.SECURE_SSL_REDIRECT = False
    class BrokenConnection:
        def cursor(self):
            raise OperationalError('private database location and credentials')
    with patch('config.health.connections', {'default': BrokenConnection()}):
        response = client.get('/health/')
    assert response.status_code == 503
    assert response.json() == {'status': 'unavailable'}
    assert b'private database' not in response.content


def test_health_rejects_post(client, settings):
    settings.SECURE_SSL_REDIRECT = False
    assert client.post('/health/').status_code == 405
    assert client.head('/health/').status_code == 200


def test_health_remains_anonymous(client, settings):
    settings.SECURE_SSL_REDIRECT = False
    response = client.get('/health/')
    assert response.status_code == 200
    assert b'user' not in response.content
