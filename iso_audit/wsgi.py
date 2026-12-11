import os
import tempfile
import threading
from pathlib import Path
from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'iso_audit.settings')
application = get_wsgi_application()

_init_lock = threading.Lock()
_initialized = False


def _ensure_vercel_demo_db():
    global _initialized
    if _initialized or not os.getenv('VERCEL'):
        return
    with _init_lock:
        if _initialized:
            return
        db_file = Path(tempfile.gettempdir()) / 'cyberdec365.sqlite3'
        if not db_file.exists() or db_file.stat().st_size == 0:
            from django.core.management import call_command
            call_command('migrate', interactive=False, verbosity=0)
            call_command('seed_demo', verbosity=0)
        _initialized = True


if os.getenv('VERCEL'):
    _ensure_vercel_demo_db()
