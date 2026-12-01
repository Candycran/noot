from pathlib import Path
import secrets

root = Path(__file__).resolve().parents[1]
path = root / '.env'
if path.exists():
    print('.env already exists; it was not overwritten.')
else:
    with path.open('x', encoding='utf-8') as stream:
        stream.write(f'DJANGO_SECRET_KEY={secrets.token_hex(48)}\n'
                     'DJANGO_DEBUG=True\n'
                     'DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,[::1]\n'
                     'NOOT_ENABLE_PREVIEW=True\n')
    print('Created local .env (keep private).')
