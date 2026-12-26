"""Idempotently add an anonymous read-only health URL before the catch-all."""
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
urls = PROJECT / 'config/urls.py'
content = urls.read_text(encoding='utf-8')
if 'from config.health import health' not in content:
    marker = 'from django.urls import path\n'
    if marker not in content:
        raise SystemExit('Cannot find expected path import; review config/urls.py manually.')
    content = content.replace(marker, marker + 'from config.health import health\n', 1)
if "path('health/', health, name='health')," not in content:
    marker = 'urlpatterns = [\n'
    if marker not in content:
        raise SystemExit('Cannot find urlpatterns block; review config/urls.py manually.')
    content = content.replace(marker, marker + "    path('health/', health, name='health'),\n", 1)
urls.write_text(content, encoding='utf-8')
print('Day 19 health route configured. Review git diff config/urls.py.')
