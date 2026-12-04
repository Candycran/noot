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
def test_preview_navigation_and_labelled_fictional_data(client, settings):
    settings.DEBUG = True
    settings.NOOT_ENABLE_PREVIEW = True
    response = client.get(reverse('preview-section',args=['dashboard']))
    assert response.status_code == 200
    assert b'Development preview' in response.content
    assert b'Fictional sample data' in response.content
    assert b'data-preview-variant="desktop"' in response.content
    assert b'645,000' in response.content  # Explicitly labelled fictional design reference only.
    assert "form-action 'none'" in response.headers['Content-Security-Policy']
    assert b'tailwindcss.com' not in response.content
    assert 'frame-ancestors' in response.headers['Content-Security-Policy']
    assert response.headers['X-Frame-Options'] == 'DENY'
    assert 'no-store' in response.headers['Cache-Control']
    for name in ['income','expenses','budgets','targets','bills','capital','reports','settings','profile','auth','setup']:
        for layout in ('desktop', 'mobile'):
            page = client.get(reverse('preview-section', args=[name]), {'layout': layout})
            assert page.status_code == 200
            assert f'data-preview-variant="{layout}"'.encode() in page.content
            assert b'Fictional sample data' in page.content
    mobile_dashboard = client.get(reverse('preview-section',args=['dashboard']), {'layout': 'mobile'})
    assert b'data-preview-variant="mobile"' in mobile_dashboard.content
    assert client.get(reverse('preview-section', args=['unknown'])).status_code == 404
    assert client.post(reverse('preview-section',args=['dashboard'])).status_code == 405

@pytest.mark.django_db
def test_preview_unavailable_in_production(client, settings):
    settings.DEBUG = False
    settings.NOOT_ENABLE_PREVIEW = True
    assert client.get(reverse('preview-section',args=['dashboard'])).status_code == 404
