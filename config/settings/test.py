from .base import *  # noqa: F401,F403

DEBUG = False
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
SESSION_ENGINE = "django.contrib.sessions.backends.db"
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
CELERY_TASK_ALWAYS_EAGER = True
FIELD_ENCRYPTION_KEY = "bfo0P5f38pmB6RXT3SYxnfDpoEmxtHR75wVepI6V8_I="
SMS_PROVIDER = "console"
PAYMENT_GATEWAY = "dummy"
AXES_ENABLED = False
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}

# Isolated test database fixtures.
ALLOW_DEMO_PRICES = True
