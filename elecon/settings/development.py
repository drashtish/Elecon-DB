"""
Elecon HDB — Development settings.
"""
from .base import *  # noqa: F401, F403

# ── Security ────────────────────────────────────────────────────────────
SECRET_KEY = 'django-insecure-dev-key-DO-NOT-USE-IN-PRODUCTION-!@#$%^&*()'
DEBUG = True
ALLOWED_HOSTS = ['localhost', '127.0.0.1', '0.0.0.0']

# ── Database ────────────────────────────────────────────────────────────
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}

# ── Email (console output for dev) ──────────────────────────────────────
EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'

# ── Static files (simple for dev) ──────────────────────────────────────
STORAGES = {
    'default': {
        'BACKEND': 'django.core.files.storage.FileSystemStorage',
    },
    'staticfiles': {
        'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage',
    },
}

# ── Logging (more verbose in dev) ──────────────────────────────────────
LOGGING['root']['level'] = 'DEBUG'  # noqa: F405
LOGGING['loggers']['apps']['level'] = 'DEBUG'  # noqa: F405
