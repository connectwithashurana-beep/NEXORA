"""Base settings shared by every environment. All secrets come from the environment."""
from datetime import timedelta
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

from decouple import Csv, config

BASE_DIR = Path(__file__).resolve().parent.parent.parent

SECRET_KEY = config("DJANGO_SECRET_KEY")  # required: no default on purpose
DEBUG = config("DJANGO_DEBUG", default=False, cast=bool)
ALLOWED_HOSTS = config("DJANGO_ALLOWED_HOSTS", default="localhost,127.0.0.1", cast=Csv())

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # third party
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",
    "django_filters",
    "corsheaders",
    "drf_spectacular",
    # project apps
    "apps.common",
    "apps.companies",
    "apps.accounts",
    "apps.audit",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ]
        },
    }
]

# ---------------------------------------------------------------- Database
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": config("POSTGRES_DB", default="nexora"),
        "USER": config("POSTGRES_USER", default="nexora"),
        "PASSWORD": config("POSTGRES_PASSWORD"),  # required
        "HOST": config("POSTGRES_HOST", default="localhost"),
        "PORT": config("POSTGRES_PORT", default="5432"),
        "CONN_MAX_AGE": config("DB_CONN_MAX_AGE", default=60, cast=int),
        "ATOMIC_REQUESTS": False,  # transactions are explicit in the service layer
        # The bundled embedded Postgres only recognises the GMT zone, so the
        # connection timezone Django sets on connect must be GMT.
        "TIME_ZONE": "GMT",
    }
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---------------------------------------------------------------- Auth
AUTH_USER_MODEL = "accounts.User"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 10},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
PASSWORD_RESET_TIMEOUT = config("PASSWORD_RESET_TIMEOUT_SECONDS", default=86400, cast=int)

EMAIL_VERIFICATION_REQUIRED = config("EMAIL_VERIFICATION_REQUIRED", default=True, cast=bool)
EMAIL_VERIFICATION_MAX_AGE = config("EMAIL_VERIFICATION_MAX_AGE_SECONDS", default=3 * 86400, cast=int)
LOGIN_MAX_FAILED_ATTEMPTS = config("LOGIN_MAX_FAILED_ATTEMPTS", default=5, cast=int)
LOGIN_LOCKOUT_MINUTES = config("LOGIN_LOCKOUT_MINUTES", default=15, cast=int)

# Reverse proxies *you control* in front of Django. 0 = ignore X-Forwarded-For entirely.
TRUSTED_PROXY_COUNT = config("TRUSTED_PROXY_COUNT", default=0, cast=int)

# ---------------------------------------------------------------- Company defaults
SUPPORTED_CURRENCIES = config(
    "SUPPORTED_CURRENCIES", default="INR,USD,EUR,GBP,AED,SGD,AUD,CAD", cast=Csv()
)
DEFAULT_CURRENCY = "INR"
DEFAULT_TIMEZONE = "Asia/Kolkata"

# ---------------------------------------------------------------- REST framework / JWT
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["apps.accounts.authentication.NexoraJWTAuthentication"],
    # Fail closed: every endpoint requires auth unless it explicitly opts out.
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PAGINATION_CLASS": "apps.common.pagination.StandardPagination",
    "PAGE_SIZE": 25,
    "DEFAULT_FILTER_BACKENDS": [
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": "100/hour",
        "user": "2000/hour",
        "login": "10/min",
        "register": "5/hour",
        "password_reset": "5/hour",
        "resend_verification": "5/hour",
        "token_confirm": "20/hour",
    },
    "EXCEPTION_HANDLER": "apps.common.exceptions.exception_handler",
    "NUM_PROXIES": TRUSTED_PROXY_COUNT,  # explicit int => DRF never trusts raw X-Forwarded-For
    "TEST_REQUEST_DEFAULT_FORMAT": "json",
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=config("ACCESS_TOKEN_MINUTES", default=15, cast=int)),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=config("REFRESH_TOKEN_DAYS", default=7, cast=int)),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": False,  # we manage last_login ourselves
    "ALGORITHM": "HS256",
    "SIGNING_KEY": config("JWT_SIGNING_KEY", default=SECRET_KEY),
    "AUTH_HEADER_TYPES": ("Bearer",),
    "USER_ID_FIELD": "id",
    "USER_ID_CLAIM": "user_id",
}

SPECTACULAR_SETTINGS = {
    "TITLE": "NEXORA API",
    "DESCRIPTION": (
        "Enterprise multi-tenant business management platform.\n\n"
        "**Authentication:** obtain tokens from `POST /api/v1/auth/login/` and send "
        "`Authorization: Bearer <access>`.\n\n"
        "**Tenancy:** the company is *always* derived server-side from the authenticated "
        "user. No endpoint accepts a company id from the client."
    ),
    "VERSION": "1.0.0-phase1",
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
    "SECURITY": [{"bearerAuth": []}],
    "TAGS": [
        {"name": "Auth"}, {"name": "Users"}, {"name": "Company"},
        {"name": "Audit"}, {"name": "Platform"}, {"name": "System"},
    ],
}

# ---------------------------------------------------------------- CORS / frontend
FRONTEND_URL = config("FRONTEND_URL", default="http://localhost:5173").rstrip("/")
CORS_ALLOWED_ORIGINS = config("CORS_ALLOWED_ORIGINS", default=FRONTEND_URL, cast=Csv())
CORS_ALLOW_CREDENTIALS = False  # JWT travels in the Authorization header, not cookies

# ---------------------------------------------------------------- Email
# All SMTP credentials come from the environment (see .env.example). Never hardcode them.
EMAIL_BACKEND = config("EMAIL_BACKEND", default="django.core.mail.backends.console.EmailBackend")
DEFAULT_FROM_EMAIL = config("DEFAULT_FROM_EMAIL", default="NEXORA <no-reply@nexora.local>")
EMAIL_HOST = config("EMAIL_HOST", default="").strip()
EMAIL_PORT = config("EMAIL_PORT", default=587, cast=int)
EMAIL_HOST_USER = config("EMAIL_HOST_USER", default="").strip()
# Gmail app passwords are sometimes pasted in groups ("abcd efgh ijkl mnop").
# Normalise internal whitespace so a copy/paste works, without ever logging the value.
EMAIL_HOST_PASSWORD = "".join(config("EMAIL_HOST_PASSWORD", default="").split())
EMAIL_USE_TLS = config("EMAIL_USE_TLS", default=True, cast=bool)
EMAIL_USE_SSL = config("EMAIL_USE_SSL", default=False, cast=bool)

if EMAIL_BACKEND == "django.core.mail.backends.smtp.EmailBackend":
    missing = [
        name for name, value in (
            ("EMAIL_HOST", EMAIL_HOST),
            ("EMAIL_HOST_USER", EMAIL_HOST_USER),
            ("EMAIL_HOST_PASSWORD", EMAIL_HOST_PASSWORD),
        ) if not value
    ]
    if missing:
        # Do not crash the deploy: fall back to the console backend (links go to Deploy Logs).
        import logging as _logging
        _logging.getLogger("nexora.email").warning(
            "SMTP backend requested but %s not set; falling back to console email backend. "
            "Verification and reset links will be printed in the logs.", ", ".join(missing)
        )
        EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
    if EMAIL_USE_TLS and EMAIL_USE_SSL:
        raise ImproperlyConfigured("EMAIL_USE_TLS and EMAIL_USE_SSL cannot both be true.")

# ---------------------------------------------------------------- Cache (throttling)
REDIS_URL = config("REDIS_URL", default="")
if REDIS_URL:
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.redis.RedisCache", "LOCATION": REDIS_URL}}
else:
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}

# ---------------------------------------------------------------- i18n / static
LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

DJANGO_ADMIN_ENABLED = config("DJANGO_ADMIN_ENABLED", default=True, cast=bool)

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"std": {"format": "%(asctime)s %(levelname)s %(name)s: %(message)s"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "std"}},
    "root": {"handlers": ["console"], "level": "INFO"},
}
