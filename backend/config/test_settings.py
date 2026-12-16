"""Isolated regression tests. Never read from or migrate the configured patient database."""
from tempfile import TemporaryDirectory

import os
import secrets

os.environ.setdefault("DJANGO_SECRET_KEY", secrets.token_urlsafe(48))
from .settings import *  # noqa: F403

_storage = TemporaryDirectory()
PRIVATE_STORAGE_ROOT = Path(_storage.name)
DEBUG = True

DATABASES = {"default": {
    "ENGINE": "django.db.backends.sqlite3",
    "NAME": PRIVATE_STORAGE_ROOT / "local.sqlite3",
    "TEST": {"NAME": PRIVATE_STORAGE_ROOT / "tests.sqlite3"},
    # Queue concurrent writers at BEGIN instead of deadlocking on a lock upgrade.
    "OPTIONS": {"transaction_mode": "IMMEDIATE", "timeout": 15},
}}
CHANNEL_LAYERS = {"default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}}
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
CACHES["presence"] = CACHES["default"]
