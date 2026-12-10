"""Production hardening. Anything missing from the environment fails loudly at startup."""
from decouple import config
from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F401,F403

DEBUG = False
assert SECRET_KEY and len(SECRET_KEY) >= 50 and not SECRET_KEY.startswith("change-me"), (  # noqa: F405
    "Set a strong DJANGO_SECRET_KEY (>= 50 chars) in production."
)

SECURE_SSL_REDIRECT = config("SECURE_SSL_REDIRECT", default=True, cast=bool)
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SESSION_COOKIE_HTTPONLY = True
X_FRAME_OPTIONS = "DENY"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}
DJANGO_ADMIN_ENABLED = config("DJANGO_ADMIN_ENABLED", default=False, cast=bool)

# No LocMemCache fallback in production: throttling state must be shared across workers.
if not REDIS_URL or "localhost" in REDIS_URL or "127.0.0.1" in REDIS_URL:  # noqa: F405
    raise ImproperlyConfigured("REDIS_URL must point to the Railway Redis service (${{Redis.REDIS_URL}}), not localhost.")
