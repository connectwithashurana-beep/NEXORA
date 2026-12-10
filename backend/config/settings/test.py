"""Test settings: real PostgreSQL, fast hasher, in-memory mail/cache, high default throttles."""
from decouple import config

from .development import *  # noqa: F401,F403

SECRET_KEY = config("DJANGO_SECRET_KEY", default="test-only-secret-key-not-used-anywhere-else-0123456789abcdef")
DEBUG = False
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]  # speed only; never used outside tests
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
EMAIL_VERIFICATION_REQUIRED = True
REST_FRAMEWORK = {  # noqa: F405
    **REST_FRAMEWORK,  # noqa: F405
    "DEFAULT_THROTTLE_RATES": {
        "anon": "100000/hour", "user": "100000/hour", "login": "100000/min",
        "register": "100000/hour", "password_reset": "100000/hour", "token_confirm": "100000/hour",
        "resend_verification": "100000/hour",
    },
}
