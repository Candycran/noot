"""Paste this entire file into your existing WSGI file on PythonAnywhere's Web tab.

Use the WSGI editor linked under the site's Code section, NOT config/wsgi.py.
"""
from pathlib import Path
import os
import sys

home = Path.home()
project = home / 'noot'
private_env = home / '.noot.env'
if not (project / 'manage.py').is_file() or not private_env.is_file():
    raise RuntimeError('Noot project or private host configuration is missing.')

sys.path.insert(0, str(project))
from dotenv import load_dotenv
load_dotenv(private_env, override=True)
os.environ['DJANGO_SETTINGS_MODULE'] = 'config.production'
from django.core.wsgi import get_wsgi_application
application = get_wsgi_application()
