"""Opt-in test settings. Never use these settings to serve a real account."""
import os
from pathlib import Path
from tempfile import mkdtemp
from copy import deepcopy
from .settings import *  # noqa: F401,F403

if os.environ.get('NOOT_QA_FILE_DB') != '1':
    raise RuntimeError('QA settings require NOOT_QA_FILE_DB=1; never use for deployment.')
# Both normal and test paths are isolated from the developer's database.
_QA_DIR = Path(mkdtemp(prefix='noot-day17-'))
DATABASES = deepcopy(DATABASES)
DATABASES['default']['NAME'] = str(_QA_DIR / 'unused.sqlite3')
DATABASES['default']['TEST'] = {'NAME': str(_QA_DIR / 'test.sqlite3')}
