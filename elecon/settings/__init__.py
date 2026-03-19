"""
Django settings package for Elecon HDB.
Defaults to development settings. Override via DJANGO_SETTINGS_MODULE env var.
"""
import os

env = os.environ.get('DJANGO_ENV', 'development')

if env == 'production':
    from .production import *  # noqa: F401, F403
elif env == 'testing':
    from .testing import *  # noqa: F401, F403
else:
    from .development import *  # noqa: F401, F403
