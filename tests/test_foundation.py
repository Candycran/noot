import pytest
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.urls import reverse

@pytest.mark.django_db
def test_custom_user_normalizes_and_hashes_password():
    User = get_user_model()
    user = User.objects.create_user('  Example@EXAMPLE.COM ', 'test-password-long-452!')
    assert user.email == 'example@example.com'
    assert user.check_password('test-password-long-452!')
    assert user.password != 'test-password-long-452!'
    assert User.objects.get_by_natural_key('Example@example.com') == user
    with pytest.raises(IntegrityError), transaction.atomic():
        User.objects.create_user('EXAMPLE@example.com', 'other-password-12!')

@pytest.mark.django_db
def test_preview_navigation_and_no_fake_data(client, settings):
    settings.DEBUG = True
    settings.NOOT_ENABLE_PREVIEW = True
    response = client.get(reverse('dashboard'))
    assert response.status_code == 200
    assert b'Development preview' in response.content
    assert b'Not calculated' in response.content
    assert b'645,000' not in response.content
    assert b'tailwindcss.com' not in response.content
    assert 'frame-ancestors' in response.headers['Content-Security-Policy']
    assert response.headers['X-Frame-Options'] == 'DENY'
    assert 'no-store' in response.headers['Cache-Control']
    for name in ['income','expenses','budgets','targets','bills','capital','reports','settings','profile']:
        assert client.get(reverse('preview-section', args=[name])).status_code == 200
    assert client.get(reverse('preview-section', args=['unknown'])).status_code == 404
    assert client.post(reverse('dashboard')).status_code == 405

@pytest.mark.django_db
def test_preview_unavailable_in_production(client, settings):
    settings.DEBUG = False
    settings.NOOT_ENABLE_PREVIEW = True
    assert client.get(reverse('dashboard')).status_code == 404
