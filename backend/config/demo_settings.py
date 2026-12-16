"""Local demo uses temporary storage and in-memory Channels with normal password hashing."""
import os

from .test_settings import *  # noqa: F403
from django.conf.global_settings import PASSWORD_HASHERS

JWT_REFRESH_COOKIE_NAME = "swasthya_demo_refresh_" + os.getenv("DEMO_PORT", "8001")
CORS_ALLOWED_ORIGINS = CSRF_TRUSTED_ORIGINS = [
    "http://127.0.0.1:5173", "http://localhost:5173", "http://127.0.0.1:5174",
    "http://127.0.0.1:5175",
]
