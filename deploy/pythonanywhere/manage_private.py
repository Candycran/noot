"""Run Django management commands with the private PythonAnywhere config loaded.

Examples: python deploy/pythonanywhere/manage_private.py migrate --noinput
          python deploy/pythonanywhere/manage_private.py check --deploy
"""
from pathlib import Path
import os
import subprocess
import sys


def main():
    repository = Path(__file__).resolve().parents[2]
    config_file = Path.home() / '.noot.env'
    if not config_file.is_file():
        raise SystemExit('Private config missing. Run deploy/pythonanywhere/prepare.py first.')
    from dotenv import load_dotenv
    load_dotenv(config_file, override=True)
    if os.getenv('DJANGO_SETTINGS_MODULE') != 'config.production':
        raise SystemExit('Expected config.production, refusing to run in another environment.')
    if not sys.argv[1:]:
        raise SystemExit('Specify Django management command, e.g. check --deploy.')
    result = subprocess.run([sys.executable, 'manage.py', *sys.argv[1:]], cwd=repository,
                            env=os.environ.copy(), check=False)
    raise SystemExit(result.returncode)


if __name__ == '__main__':
    main()
