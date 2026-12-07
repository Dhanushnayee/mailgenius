"""Production Django settings for MailGenius AI (Phase 20 production-hardened)."""

from django.core.exceptions import ImproperlyConfigured

from core.env import (
    build_postgres_database_config,
    get_env_bool,
    get_env_int,
    get_env_str,
    validate_production_secret_key,
)

from .base import *  # noqa: F403
from .base import (
    ALLOWED_HOSTS,
    CORS_ALLOWED_ORIGINS,
    CSRF_TRUSTED_ORIGINS,
    DEFAULT_FROM_EMAIL,
    EMAIL_BACKEND,
    EMAIL_HOST,
    EMAIL_HOST_PASSWORD,
    EMAIL_HOST_USER,
    EMAIL_PROVIDER,
    EMAIL_USE_SSL,
    EMAIL_USE_TLS,
    JWT_SIGNING_KEY,
    MIDDLEWARE,
    OTP_TEST_MODE,
    PAYMENT_PROVIDER,
    RESEND_API_KEY,
    RESEND_FROM_EMAIL,
    SECRET_KEY,
    SIMPLE_JWT,
    STRIPE_SECRET_KEY,
    STRIPE_WEBHOOK_SECRET,
)

DEBUG = False
IS_PRODUCTION_ENV = True

SECRET_KEY = validate_production_secret_key(SECRET_KEY)

if JWT_SIGNING_KEY:
    validate_production_secret_key(JWT_SIGNING_KEY)

SIMPLE_JWT = {
    **SIMPLE_JWT,
    "SIGNING_KEY": JWT_SIGNING_KEY or SECRET_KEY,
}

# Dedicated repeat-registration OTP test mode is strictly forbidden in production
if OTP_TEST_MODE:
    raise ImproperlyConfigured(
        "OTP_TEST_MODE must be False in production. "
        "Repeat-registration OTP test exceptions are restricted to non-production environments."
    )
OTP_TEST_MODE = False
OTP_TEST_EMAIL = ""

if EMAIL_PROVIDER in {"console", "locmem", "django_test", "dummy"}:
    raise ImproperlyConfigured(
        "Test/console email providers are forbidden in production. "
        "Configure EMAIL_PROVIDER='smtp' or 'resend'."
    )

if "console" in str(EMAIL_BACKEND or "").lower() or "dummy" in str(EMAIL_BACKEND or "").lower():
    raise ImproperlyConfigured(
        "Console or dummy EMAIL_BACKEND is forbidden in production. "
        "Use 'django.core.mail.backends.smtp.EmailBackend'."
    )

if EMAIL_PROVIDER == "smtp":
    if EMAIL_USE_TLS and EMAIL_USE_SSL:
        raise ImproperlyConfigured(
            "EMAIL_USE_TLS and EMAIL_USE_SSL cannot both be True in production."
        )
    missing_smtp = [
        name
        for name, val in (
            ("EMAIL_HOST", EMAIL_HOST),
            ("EMAIL_HOST_USER", EMAIL_HOST_USER),
            ("EMAIL_HOST_PASSWORD", EMAIL_HOST_PASSWORD),
            ("DEFAULT_FROM_EMAIL", DEFAULT_FROM_EMAIL),
        )
        if not str(val or "").strip()
    ]
    if missing_smtp:
        raise ImproperlyConfigured(
            "Missing required SMTP settings in production when EMAIL_PROVIDER='smtp': "
            + ", ".join(missing_smtp)
            + "."
        )

if EMAIL_PROVIDER == "resend":
    if not str(RESEND_API_KEY or "").strip():
        raise ImproperlyConfigured(
            "RESEND_API_KEY must be set in production when EMAIL_PROVIDER='resend'."
        )
    if not str(RESEND_FROM_EMAIL or "").strip():
        raise ImproperlyConfigured(
            "RESEND_FROM_EMAIL must be set in production when EMAIL_PROVIDER='resend'."
        )

if not ALLOWED_HOSTS:
    raise ImproperlyConfigured("DJANGO_ALLOWED_HOSTS must be explicitly set in production.")

if not CORS_ALLOWED_ORIGINS:
    raise ImproperlyConfigured("CORS_ALLOWED_ORIGINS must be explicitly set in production.")

if not CSRF_TRUSTED_ORIGINS:
    raise ImproperlyConfigured("CSRF_TRUSTED_ORIGINS must be explicitly set in production.")

DATABASES = {
    "default": build_postgres_database_config(
        conn_max_age=get_env_int("DB_CONN_MAX_AGE", default=600),
        ssl_require=get_env_bool("DB_SSL_REQUIRE", default=True),
        require_explicit=True,
        connect_timeout=get_env_int("DB_CONNECT_TIMEOUT", default=5),
    )
}

# WhiteNoise static files middleware placed immediately after SecurityMiddleware
_sec_idx = MIDDLEWARE.index("django.middleware.security.SecurityMiddleware") + 1
MIDDLEWARE = [
    *MIDDLEWARE[:_sec_idx],
    "whitenoise.middleware.WhiteNoiseMiddleware",
    *MIDDLEWARE[_sec_idx:],
]

STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
}

# HTTPS & security header hardening
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = get_env_bool("DJANGO_SECURE_SSL_REDIRECT", default=True)
AUTH_COOKIE_SECURE = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
X_FRAME_OPTIONS = "DENY"

# Demo login must remain disabled in production unless explicitly enabled via env
DEMO_ACCOUNT_ENABLED = get_env_bool(
    "DEMO_ACCOUNT_ENABLED",
    default=get_env_bool("DEMO_LOGIN_ENABLED", default=False),
)
DEMO_LOGIN_ENABLED = DEMO_ACCOUNT_ENABLED

# Phase 14: Enforce HTTPS redirect URI and encryption key when Google OAuth is enabled in production
if get_env_bool("GOOGLE_OAUTH_ENABLED", default=False):
    _google_redirect_uri = get_env_str("GOOGLE_REDIRECT_URI", default="")  # noqa: F405
    if not _google_redirect_uri.startswith("https://") or "*" in _google_redirect_uri:
        raise ImproperlyConfigured(
            "GOOGLE_REDIRECT_URI must use an explicit HTTPS URL without wildcards in production."
        )
    if not get_env_str("GOOGLE_TOKEN_ENCRYPTION_KEY", default=""):  # noqa: F405
        raise ImproperlyConfigured(
            "GOOGLE_TOKEN_ENCRYPTION_KEY must be set in production when GOOGLE_OAUTH_ENABLED=True."
        )

# Phase 19/20: Enforce fail-fast Stripe credentials & webhook secret when Stripe is enabled
if str(PAYMENT_PROVIDER or "").strip().lower() == "stripe":
    if not str(STRIPE_SECRET_KEY or "").strip():
        raise ImproperlyConfigured(
            "STRIPE_SECRET_KEY must be set in production when PAYMENT_PROVIDER='stripe'."
        )
    if not str(STRIPE_WEBHOOK_SECRET or "").strip():
        raise ImproperlyConfigured(
            "STRIPE_WEBHOOK_SECRET must be set in production when PAYMENT_PROVIDER='stripe'."
        )

