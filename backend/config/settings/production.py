"""Production Django settings for MailGenius AI (Phase 20 production-hardened)."""

from django.core.exceptions import ImproperlyConfigured

from core.env import (
    build_postgres_database_config,
    get_env_bool,
    get_env_int,
    get_env_str,
    has_cross_site_origins,
    merge_host_into_list,
    merge_origin_into_list,
    normalize_cookie_samesite,
    normalize_origin,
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
    FRONTEND_DIST_DIR,
    FRONTEND_URL,
    JWT_SIGNING_KEY,
    MIDDLEWARE,
    OTP_TEST_MODE,
    RESEND_API_KEY,
    RESEND_FROM_EMAIL,
    SECRET_KEY,
    SIMPLE_JWT,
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

_render_external_hostname = get_env_str("RENDER_EXTERNAL_HOSTNAME", default="")
if _render_external_hostname:
    ALLOWED_HOSTS = merge_host_into_list(ALLOWED_HOSTS, _render_external_hostname)

if not ALLOWED_HOSTS:
    raise ImproperlyConfigured("DJANGO_ALLOWED_HOSTS must be explicitly set in production.")

_render_external_origin = normalize_origin(get_env_str("RENDER_EXTERNAL_URL", default=""))
if _render_external_origin.startswith("https://") and "*" not in _render_external_origin:
    CORS_ALLOWED_ORIGINS = merge_origin_into_list(
        CORS_ALLOWED_ORIGINS, _render_external_origin
    )
    CSRF_TRUSTED_ORIGINS = merge_origin_into_list(
        CSRF_TRUSTED_ORIGINS, _render_external_origin
    )

if not CORS_ALLOWED_ORIGINS:
    raise ImproperlyConfigured("CORS_ALLOWED_ORIGINS must be explicitly set in production.")
if any("*" in origin for origin in CORS_ALLOWED_ORIGINS):
    raise ImproperlyConfigured("Wildcard origins are forbidden in CORS_ALLOWED_ORIGINS.")

if not CSRF_TRUSTED_ORIGINS:
    raise ImproperlyConfigured("CSRF_TRUSTED_ORIGINS must be explicitly set in production.")
if any("*" in origin for origin in CSRF_TRUSTED_ORIGINS):
    raise ImproperlyConfigured("Wildcard origins are forbidden in CSRF_TRUSTED_ORIGINS.")

if not get_env_str("FRONTEND_URL", default="") and _render_external_origin.startswith("https://"):
    FRONTEND_URL = _render_external_origin

_normalized_frontend_origin = normalize_origin(FRONTEND_URL)
if _normalized_frontend_origin.startswith("https://") and "*" not in _normalized_frontend_origin:
    CORS_ALLOWED_ORIGINS = merge_origin_into_list(
        CORS_ALLOWED_ORIGINS, _normalized_frontend_origin
    )
    CSRF_TRUSTED_ORIGINS = merge_origin_into_list(
        CSRF_TRUSTED_ORIGINS, _normalized_frontend_origin
    )
CORS_ALLOW_CREDENTIALS = True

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
if FRONTEND_DIST_DIR.is_dir():
    WHITENOISE_ROOT = FRONTEND_DIST_DIR
    from core.spa_utils import whitenoise_spa_headers
    WHITENOISE_ADD_HEADERS_FUNCTION = whitenoise_spa_headers
# HTTPS & security header hardening
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = get_env_bool("DJANGO_SECURE_SSL_REDIRECT", default=True)
# Exempt internal container health probes (e.g., Render HTTP checks) from HTTPS redirect loops.
SECURE_REDIRECT_EXEMPT = [r"^health/?$", r"^health/ready/?$"]

# Cross-origin HTTPS deployments (e.g., GitHub Pages / Vercel -> Render) require SameSite=None + Secure.
AUTH_COOKIE_SECURE = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
CSRF_COOKIE_HTTPONLY = False
AUTH_ACCESS_COOKIE_PATH = "/"
AUTH_REFRESH_COOKIE_PATH = "/api/v1/auth/"
CSRF_COOKIE_PATH = "/"
SESSION_COOKIE_PATH = "/"
AUTH_COOKIE_SAMESITE = get_env_str("AUTH_COOKIE_SAMESITE", default="None")
AUTH_COOKIE_SAMESITE = normalize_cookie_samesite(AUTH_COOKIE_SAMESITE, default="None")
if AUTH_COOKIE_SAMESITE == "Lax" and has_cross_site_origins(ALLOWED_HOSTS, CORS_ALLOWED_ORIGINS):
    # Cross-site credentialed XHR (e.g., github.io -> onrender.com) fails under SameSite=Lax.
    AUTH_COOKIE_SAMESITE = "None"
SESSION_COOKIE_SAMESITE = AUTH_COOKIE_SAMESITE
CSRF_COOKIE_SAMESITE = AUTH_COOKIE_SAMESITE
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
X_FRAME_OPTIONS = "DENY"

# Demo login is enabled by default in production using the isolated server-side demo account.
# Operators may still opt out explicitly by setting DEMO_ACCOUNT_ENABLED=False.
DEMO_ACCOUNT_ENABLED = get_env_bool(
    "DEMO_ACCOUNT_ENABLED",
    default=get_env_bool("DEMO_LOGIN_ENABLED", default=True),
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
