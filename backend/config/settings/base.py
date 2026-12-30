"""Base Django settings shared across all environments."""

from datetime import timedelta
from pathlib import Path

from core.env import (
    build_postgres_database_config,
    get_env_bool,
    get_env_float,
    get_env_int,
    get_env_list,
    get_env_origin_list,
    get_env_str,
)

# backend/ directory and repository root
BASE_DIR = Path(__file__).resolve().parent.parent.parent
REPO_ROOT = BASE_DIR.parent

import os as _os  # noqa: E402

SECRET_KEY = get_env_str("DJANGO_SECRET_KEY", default="")
DEBUG = get_env_bool("DJANGO_DEBUG", default=False)
IS_PRODUCTION_ENV = False
ALLOWED_HOSTS = get_env_list("DJANGO_ALLOWED_HOSTS", default="")

FRONTEND_DIST_DIR = Path(
    get_env_str("FRONTEND_DIST_DIR", default=str(REPO_ROOT / "dist"))
).resolve()
_raw_serve_spa = _os.environ.get("SERVE_FRONTEND_SPA")
SERVE_FRONTEND_SPA = (
    None
    if _raw_serve_spa is None or not _raw_serve_spa.strip()
    else get_env_bool("SERVE_FRONTEND_SPA", default=True)
)
DJANGO_ADMIN_PATH = (
    get_env_str("DJANGO_ADMIN_PATH", default="django-admin").strip("/") or "django-admin"
) + "/"

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Third-party apps
    "rest_framework",
    "rest_framework_simplejwt",
    "rest_framework_simplejwt.token_blacklist",
    "drf_spectacular",
    "corsheaders",
    # Local domain apps
    "apps.accounts.apps.AccountsConfig",
    "apps.workspace.apps.WorkspaceConfig",
    "apps.emails.apps.EmailsConfig",
    "apps.ai_engine.apps.AIEngineConfig",
    "apps.integrations.apps.IntegrationsConfig",
    "apps.gmail.apps.GmailConfig",
    "apps.document_ai.apps.DocumentAIConfig",
    "apps.automation.apps.AutomationConfig",
    "apps.analytics.apps.AnalyticsConfig",
]

AUTH_USER_MODEL = "accounts.User"

MIDDLEWARE = [
    "core.middleware.RequestIDMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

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
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

# PostgreSQL database configuration via DATABASE_URL or DB_* environment variables.
# Default local database name: mailgenius_db. Never falls back to SQLite.
DATABASES = {
    "default": build_postgres_database_config(
        conn_max_age=get_env_int("DB_CONN_MAX_AGE", default=60),
        ssl_require=get_env_bool("DB_SSL_REQUIRE", default=False),
        require_explicit=False,
        connect_timeout=get_env_int("DB_CONNECT_TIMEOUT", default=5),
    )
}

# Argon2id primary password hashing (legacy PBKDF2/Scrypt kept below for safe verification/upgrades)
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher",
    "django.contrib.auth.hashers.ScryptPasswordHasher",
]

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 10},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
    {"NAME": "apps.accounts.validators.PasswordComplexityValidator"},
]

LANGUAGE_CODE = "en-us"
# Phase 1 DATABASE_DESIGN.md specifies UTC storage for all TIMESTAMPTZ columns.
# Override via DJANGO_TIME_ZONE (e.g., Asia/Kolkata) if a local default display zone is needed.
TIME_ZONE = get_env_str("DJANGO_TIME_ZONE", default="UTC")
USE_I18N = True
USE_TZ = True

# Static and media storage foundations
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

# Baseline request payload size limits (10 MB)
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024
DATA_UPLOAD_MAX_NUMBER_FIELDS = 1000

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Django REST Framework foundation for versioned /api/v1/ APIs
REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
    ],
    "DEFAULT_PARSER_CLASSES": [
        "rest_framework.parsers.JSONParser",
    ],
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "apps.accounts.authentication.CookieJWTAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_PAGINATION_CLASS": "core.pagination.StandardResultsSetPagination",
    "PAGE_SIZE": 20,
    "EXCEPTION_HANDLER": "core.exceptions.custom_exception_handler",
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": get_env_str("DRF_THROTTLE_ANON", default="60/min"),
        "user": get_env_str("DRF_THROTTLE_USER", default="120/min"),
        "auth_register": get_env_str("THROTTLE_AUTH_REGISTER", default="5/min"),
        "auth_register_test": get_env_str("THROTTLE_AUTH_REGISTER_TEST", default="30/min"),
        "auth_login": get_env_str("THROTTLE_AUTH_LOGIN", default="10/min"),
        "auth_otp_verify": get_env_str("THROTTLE_AUTH_OTP_VERIFY", default="10/min"),
        "auth_otp_verify_email": get_env_str("THROTTLE_AUTH_OTP_VERIFY_EMAIL", default="10/min"),
        "auth_otp_resend": get_env_str("THROTTLE_AUTH_OTP_RESEND", default="3/min"),
        "auth_otp_resend_email": get_env_str("THROTTLE_AUTH_OTP_RESEND_EMAIL", default="3/min"),
        "auth_otp_resend_test": get_env_str("THROTTLE_AUTH_OTP_RESEND_TEST", default="30/min"),
        "auth_password_reset": get_env_str("THROTTLE_AUTH_PASSWORD_RESET", default="5/min"),
        "auth_refresh": get_env_str("THROTTLE_AUTH_REFRESH", default="30/min"),
        "auth_change_password": get_env_str("THROTTLE_AUTH_CHANGE_PASSWORD", default="5/min"),
        "profile_avatar": get_env_str("THROTTLE_PROFILE_AVATAR", default="10/min"),
        "account_email_change": get_env_str("THROTTLE_ACCOUNT_EMAIL_CHANGE", default="5/min"),
        "account_export": get_env_str("THROTTLE_ACCOUNT_EXPORT", default="5/hour"),
        "account_delete": get_env_str("THROTTLE_ACCOUNT_DELETE", default="5/hour"),
        "ai_status": get_env_str("THROTTLE_AI_STATUS", default="60/min"),
        "ai_test_connection": get_env_str("THROTTLE_AI_TEST_CONNECTION", default="5/min"),
        "ai_usage": get_env_str("THROTTLE_AI_USAGE", default="60/min"),
        "ai_generate": get_env_str("THROTTLE_AI_GENERATE", default="20/min"),
        "integrations_google_connect": get_env_str(
            "THROTTLE_INTEGRATIONS_GOOGLE_CONNECT", default="10/min"
        ),
        "integrations_google_callback": get_env_str(
            "THROTTLE_INTEGRATIONS_GOOGLE_CALLBACK", default="20/min"
        ),
        "integrations_google_verify": get_env_str(
            "THROTTLE_INTEGRATIONS_GOOGLE_VERIFY", default="10/min"
        ),
        "integrations_google_disconnect": get_env_str(
            "THROTTLE_INTEGRATIONS_GOOGLE_DISCONNECT", default="10/min"
        ),
        "gmail_read": get_env_str("THROTTLE_GMAIL_READ", default="60/min"),
        "gmail_sync": get_env_str("THROTTLE_GMAIL_SYNC", default="10/min"),
        "gmail_send": get_env_str("THROTTLE_GMAIL_SEND", default="15/min"),
        "gmail_send_preview": get_env_str("THROTTLE_GMAIL_SEND_PREVIEW", default="30/min"),
        "gmail_attachment": get_env_str("THROTTLE_GMAIL_ATTACHMENT", default="20/min"),
        "resume_upload": get_env_str("THROTTLE_RESUME_UPLOAD", default="15/min"),
        "resume_ai": get_env_str("THROTTLE_RESUME_AI", default="20/min"),
        "document_upload": get_env_str("THROTTLE_DOCUMENT_UPLOAD", default="15/min"),
        "document_ai": get_env_str("THROTTLE_DOCUMENT_AI", default="25/min"),
        "voice_ai": get_env_str("THROTTLE_VOICE_AI", default="20/min"),
        "scheduled_write": get_env_str("THROTTLE_SCHEDULED_WRITE", default="30/min"),
        "followup_write": get_env_str("THROTTLE_FOLLOWUP_WRITE", default="40/min"),
        "followup_ai": get_env_str("THROTTLE_FOLLOWUP_AI", default="20/min"),
        "automation_write": get_env_str("THROTTLE_AUTOMATION_WRITE", default="25/min"),
        "automation_run": get_env_str("THROTTLE_AUTOMATION_RUN", default="10/min"),
        "analytics_read": get_env_str("THROTTLE_ANALYTICS_READ", default="60/min"),
        "analytics_export": get_env_str("THROTTLE_ANALYTICS_EXPORT", default="10/hour"),
        "admin_read": get_env_str("THROTTLE_ADMIN_READ", default="60/min"),
        "admin_write": get_env_str("THROTTLE_ADMIN_WRITE", default="30/min"),
    },
}

# SimpleJWT + HttpOnly cookie authentication settings
JWT_ACCESS_TOKEN_MINUTES = get_env_int("JWT_ACCESS_TOKEN_MINUTES", default=15)
JWT_REFRESH_TOKEN_DAYS = get_env_int("JWT_REFRESH_TOKEN_DAYS", default=1)
JWT_REFRESH_TOKEN_REMEMBER_DAYS = get_env_int("JWT_REFRESH_TOKEN_REMEMBER_DAYS", default=30)
JWT_SIGNING_KEY = get_env_str("JWT_SIGNING_KEY", default="")

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=JWT_ACCESS_TOKEN_MINUTES),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=JWT_REFRESH_TOKEN_DAYS),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,
    "ALGORITHM": "HS256",
    "SIGNING_KEY": JWT_SIGNING_KEY or SECRET_KEY,
    "ISSUER": "mailgenius-ai",
    "AUTH_HEADER_TYPES": ("Bearer",),
    "USER_ID_FIELD": "id",
    "USER_ID_CLAIM": "user_id",
    "JTI_CLAIM": "jti",
    "TOKEN_TYPE_CLAIM": "token_type",
}

AUTH_ACCESS_COOKIE_NAME = get_env_str("AUTH_ACCESS_COOKIE_NAME", default="mg_access_token")
AUTH_REFRESH_COOKIE_NAME = get_env_str("AUTH_REFRESH_COOKIE_NAME", default="mg_refresh_token")
AUTH_ACCESS_COOKIE_PATH = "/"
AUTH_REFRESH_COOKIE_PATH = "/api/v1/auth/"
AUTH_COOKIE_DOMAIN = get_env_str("AUTH_COOKIE_DOMAIN", default="") or None
AUTH_COOKIE_SECURE = get_env_bool("AUTH_COOKIE_SECURE", default=not DEBUG)
AUTH_COOKIE_SAMESITE = get_env_str("AUTH_COOKIE_SAMESITE", default="Lax")

# OTP, password reset & brute-force lockout controls
EMAIL_OTP_LENGTH = 6
OTP_EXPIRY_MINUTES = get_env_int(
    "OTP_EXPIRY_MINUTES",
    default=get_env_int("EMAIL_OTP_EXPIRY_MINUTES", default=5),
)
EMAIL_OTP_EXPIRY_MINUTES = OTP_EXPIRY_MINUTES
OTP_MAX_ATTEMPTS = get_env_int(
    "OTP_MAX_ATTEMPTS",
    default=get_env_int("EMAIL_OTP_MAX_ATTEMPTS", default=5),
)
EMAIL_OTP_MAX_ATTEMPTS = OTP_MAX_ATTEMPTS
OTP_RESEND_COOLDOWN_SECONDS = get_env_int(
    "OTP_RESEND_COOLDOWN_SECONDS",
    default=get_env_int("EMAIL_OTP_RESEND_COOLDOWN_SECONDS", default=60),
)
EMAIL_OTP_RESEND_COOLDOWN_SECONDS = OTP_RESEND_COOLDOWN_SECONDS

# Dedicated repeat-registration OTP testing exception (disabled by default; strictly forbidden in production)
OTP_TEST_MODE = get_env_bool("OTP_TEST_MODE", default=False)
OTP_TEST_EMAIL = get_env_str("OTP_TEST_EMAIL", default="").strip().lower()
OTP_TEST_RESEND_COOLDOWN_SECONDS = get_env_int("OTP_TEST_RESEND_COOLDOWN_SECONDS", default=5)

PASSWORD_RESET_EXPIRY_MINUTES = get_env_int("PASSWORD_RESET_EXPIRY_MINUTES", default=30)
PASSWORD_RESET_MAX_ATTEMPTS = get_env_int("PASSWORD_RESET_MAX_ATTEMPTS", default=5)
PASSWORD_RESET_RESEND_COOLDOWN_SECONDS = get_env_int(
    "PASSWORD_RESET_RESEND_COOLDOWN_SECONDS", default=60
)

LOGIN_MAX_FAILED_ATTEMPTS = get_env_int("LOGIN_MAX_FAILED_ATTEMPTS", default=5)
LOGIN_LOCKOUT_MINUTES = get_env_int("LOGIN_LOCKOUT_MINUTES", default=15)

# Phase 06: Avatar uploads, verified email change, and account deletion retention
AVATAR_MAX_SIZE_MB = get_env_int("AVATAR_MAX_SIZE_MB", default=2)
AVATAR_MAX_SIZE_BYTES = AVATAR_MAX_SIZE_MB * 1024 * 1024
AVATAR_MAX_DIMENSION = get_env_int("AVATAR_MAX_DIMENSION", default=512)
AVATAR_ALLOWED_CONTENT_TYPES = ("image/jpeg", "image/png", "image/webp")
AVATAR_ALLOWED_EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp")
AVATAR_STORAGE_PREFIX = "avatars"

EMAIL_CHANGE_OTP_EXPIRY_MINUTES = get_env_int(
    "EMAIL_CHANGE_OTP_EXPIRY_MINUTES", default=OTP_EXPIRY_MINUTES
)
EMAIL_CHANGE_OTP_MAX_ATTEMPTS = get_env_int(
    "EMAIL_CHANGE_OTP_MAX_ATTEMPTS", default=OTP_MAX_ATTEMPTS
)
EMAIL_CHANGE_COOLDOWN_SECONDS = get_env_int(
    "EMAIL_CHANGE_COOLDOWN_SECONDS", default=OTP_RESEND_COOLDOWN_SECONDS
)

ACCOUNT_DELETION_TOKEN_EXPIRY_MINUTES = get_env_int(
    "ACCOUNT_DELETION_TOKEN_EXPIRY_MINUTES", default=15
)
ACCOUNT_DELETION_MAX_ATTEMPTS = get_env_int("ACCOUNT_DELETION_MAX_ATTEMPTS", default=5)
ACCOUNT_DELETION_GRACE_DAYS = get_env_int("ACCOUNT_DELETION_GRACE_DAYS", default=30)

# Real email delivery provider configuration (primary: Gmail SMTP; optional: Resend API).
# Never silently falls back to Django ConsoleEmailBackend or prints OTPs to stdout.
EMAIL_HOST = get_env_str("EMAIL_HOST", default="smtp.gmail.com")
EMAIL_PORT = get_env_int("EMAIL_PORT", default=587)
EMAIL_HOST_USER = get_env_str("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = get_env_str("EMAIL_HOST_PASSWORD", default="")
EMAIL_USE_TLS = get_env_bool("EMAIL_USE_TLS", default=True)
EMAIL_USE_SSL = get_env_bool("EMAIL_USE_SSL", default=False)
EMAIL_TIMEOUT = get_env_int("EMAIL_TIMEOUT", default=20)
DEFAULT_FROM_EMAIL = get_env_str("DEFAULT_FROM_EMAIL", default="") or EMAIL_HOST_USER

RESEND_API_KEY = get_env_str("RESEND_API_KEY", default="")
RESEND_FROM_EMAIL = get_env_str("RESEND_FROM_EMAIL", default="")
RESEND_TIMEOUT_SECONDS = get_env_int("RESEND_TIMEOUT_SECONDS", default=EMAIL_TIMEOUT)

_RAW_EMAIL_PROVIDER = get_env_str("EMAIL_PROVIDER", default="").strip().lower()
if _RAW_EMAIL_PROVIDER:
    EMAIL_PROVIDER = _RAW_EMAIL_PROVIDER
elif EMAIL_HOST and EMAIL_HOST_USER and EMAIL_HOST_PASSWORD:
    EMAIL_PROVIDER = "smtp"
elif RESEND_API_KEY:
    EMAIL_PROVIDER = "resend"
else:
    EMAIL_PROVIDER = "unconfigured"

# Always bind Django's SMTP backend for real delivery (never override with ConsoleEmailBackend).
EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
APP_DISPLAY_NAME = get_env_str("APP_DISPLAY_NAME", default="MailGenius AI")

# Demo account configuration (enabled by default across production, preview, and development)
DEMO_ACCOUNT_ENABLED = get_env_bool(
    "DEMO_ACCOUNT_ENABLED",
    default=get_env_bool("DEMO_LOGIN_ENABLED", default=True),
)
DEMO_LOGIN_ENABLED = DEMO_ACCOUNT_ENABLED
DEMO_USER_EMAIL = get_env_str(
    "DEMO_USER_EMAIL",
    default=get_env_str("DEMO_ACCOUNT_EMAIL", default="demo@mailgenius.ai"),
)
DEMO_ACCOUNT_EMAIL = get_env_str("DEMO_ACCOUNT_EMAIL", default=DEMO_USER_EMAIL)
DEMO_USER_PASSWORD = get_env_str(
    "DEMO_USER_PASSWORD",
    default=get_env_str("DEMO_ACCOUNT_PASSWORD", default=""),
)
DEMO_ACCOUNT_PASSWORD = get_env_str("DEMO_ACCOUNT_PASSWORD", default=DEMO_USER_PASSWORD)
DEMO_ACCOUNT_FULL_NAME = get_env_str("DEMO_ACCOUNT_FULL_NAME", default="Maya Lin")
DEMO_ADMIN_EMAIL = get_env_str("DEMO_ADMIN_EMAIL", default="")
DEMO_ADMIN_PASSWORD = get_env_str("DEMO_ADMIN_PASSWORD", default="")
DEMO_ADMIN_FULL_NAME = get_env_str("DEMO_ADMIN_FULL_NAME", default="Alex Rivera")

# Phase 08: Local Email Attachment Storage & Limits (environment-configurable)
EMAIL_ATTACHMENT_MAX_FILE_SIZE_MB = get_env_int("EMAIL_ATTACHMENT_MAX_FILE_SIZE_MB", default=10)
EMAIL_ATTACHMENT_MAX_TOTAL_SIZE_MB = get_env_int("EMAIL_ATTACHMENT_MAX_TOTAL_SIZE_MB", default=20)
EMAIL_ATTACHMENT_MAX_COUNT_PER_DRAFT = get_env_int(
    "EMAIL_ATTACHMENT_MAX_COUNT_PER_DRAFT", default=10
)
EMAIL_ATTACHMENT_STORAGE_PREFIX = "email_attachments"

# Phase 09: Server-Side Gemini AI Engine Configuration (never exposed to browser)
AI_ENGINE_ENABLED = get_env_bool("AI_ENGINE_ENABLED", default=True)
GEMINI_API_KEY = get_env_str("GEMINI_API_KEY", default="")
GEMINI_MODEL = get_env_str("GEMINI_MODEL", default="gemini-4-hydrogen")
GEMINI_TIMEOUT_SECONDS = get_env_int("GEMINI_TIMEOUT_SECONDS", default=30)
GEMINI_MAX_RETRIES = get_env_int("GEMINI_MAX_RETRIES", default=2)
GEMINI_RETRY_BACKOFF_SECONDS = get_env_float("GEMINI_RETRY_BACKOFF_SECONDS", default=1.0)
GEMINI_MAX_OUTPUT_TOKENS = get_env_int("GEMINI_MAX_OUTPUT_TOKENS", default=1024)
GEMINI_TEMPERATURE = get_env_float("GEMINI_TEMPERATURE", default=0.4)
GEMINI_MAX_INPUT_CHARS = get_env_int("GEMINI_MAX_INPUT_CHARS", default=20000)

# Phase 09: Extensible Per-User AI Usage Limits Foundation (non-billing)
AI_DAILY_REQUEST_LIMIT = get_env_int("AI_DAILY_REQUEST_LIMIT", default=100)
AI_MONTHLY_TOKEN_LIMIT = get_env_int("AI_MONTHLY_TOKEN_LIMIT", default=250000)

# Phase 14: Server-Side Google OAuth 2.0 & Connected Accounts (never exposed to browser)
GOOGLE_OAUTH_ENABLED = get_env_bool("GOOGLE_OAUTH_ENABLED", default=False)
GOOGLE_CLIENT_ID = get_env_str("GOOGLE_CLIENT_ID", default="")
GOOGLE_CLIENT_SECRET = get_env_str("GOOGLE_CLIENT_SECRET", default="")
GOOGLE_REDIRECT_URI = get_env_str("GOOGLE_REDIRECT_URI", default="")
GOOGLE_TOKEN_ENCRYPTION_KEY = get_env_str("GOOGLE_TOKEN_ENCRYPTION_KEY", default="")
GOOGLE_OAUTH_STATE_TTL = get_env_int("GOOGLE_OAUTH_STATE_TTL", default=600)
GOOGLE_OAUTH_TIMEOUT_SECONDS = get_env_int("GOOGLE_OAUTH_TIMEOUT_SECONDS", default=15)

# Phase 15: Read-Only Gmail Inbox, Threads, Drafts & Synchronization
GMAIL_SYNC_ENABLED = get_env_bool("GMAIL_SYNC_ENABLED", default=True)
GMAIL_SYNC_EXECUTION_MODE = get_env_str("GMAIL_SYNC_EXECUTION_MODE", default="thread").lower()
GMAIL_SYNC_MAX_WORKERS = get_env_int("GMAIL_SYNC_MAX_WORKERS", default=2)
GMAIL_SYNC_DEFAULT_WINDOW_DAYS = get_env_int("GMAIL_SYNC_DEFAULT_WINDOW_DAYS", default=30)
GMAIL_SYNC_DEFAULT_MAX_MESSAGES = get_env_int("GMAIL_SYNC_DEFAULT_MAX_MESSAGES", default=100)
GMAIL_SYNC_MAX_MESSAGES_LIMIT = get_env_int("GMAIL_SYNC_MAX_MESSAGES_LIMIT", default=500)
GMAIL_SYNC_BATCH_SIZE = get_env_int("GMAIL_SYNC_BATCH_SIZE", default=25)
GMAIL_SYNC_LOCK_TIMEOUT_SECONDS = get_env_int("GMAIL_SYNC_LOCK_TIMEOUT_SECONDS", default=900)
GMAIL_API_TIMEOUT_SECONDS = get_env_int("GMAIL_API_TIMEOUT_SECONDS", default=20)
GMAIL_API_MAX_RETRIES = get_env_int("GMAIL_API_MAX_RETRIES", default=3)

# Phase 16: Real Gmail Sending, Outgoing Attachments & Delivery Management
GMAIL_SEND_ENABLED = get_env_bool("GMAIL_SEND_ENABLED", default=True)
GMAIL_SEND_TIMEOUT_SECONDS = get_env_int("GMAIL_SEND_TIMEOUT_SECONDS", default=25)
GMAIL_SEND_MAX_RECIPIENTS = get_env_int("GMAIL_SEND_MAX_RECIPIENTS", default=100)
GMAIL_SEND_MAX_RECIPIENTS_PER_FIELD = get_env_int("GMAIL_SEND_MAX_RECIPIENTS_PER_FIELD", default=50)
GMAIL_SEND_MAX_FILE_SIZE_MB = get_env_int("GMAIL_SEND_MAX_FILE_SIZE_MB", default=10)
GMAIL_SEND_MAX_ATTACHMENTS = get_env_int("GMAIL_SEND_MAX_ATTACHMENTS", default=10)
GMAIL_SEND_MAX_RAW_MESSAGE_BYTES = get_env_int(
    "GMAIL_SEND_MAX_RAW_MESSAGE_BYTES", default=25 * 1024 * 1024
)
GMAIL_ATTACHMENT_STORAGE_PREFIX = get_env_str(
    "GMAIL_ATTACHMENT_STORAGE_PREFIX", default="gmail_attachments"
)
GMAIL_ATTACHMENT_TEMP_RETENTION_HOURS = get_env_int(
    "GMAIL_ATTACHMENT_TEMP_RETENTION_HOURS", default=24
)
GMAIL_SEND_DELETE_TEMP_ATTACHMENTS_AFTER_SEND = get_env_bool(
    "GMAIL_SEND_DELETE_TEMP_ATTACHMENTS_AFTER_SEND", default=False
)

# Phase 17: Resume AI, Document Intelligence & Voice-to-Email
RESUME_AI_MAX_FILE_SIZE_MB = get_env_int("RESUME_AI_MAX_FILE_SIZE_MB", default=10)
RESUME_AI_MAX_PAGES = get_env_int("RESUME_AI_MAX_PAGES", default=20)
RESUME_AI_MAX_EXTRACTED_CHARS = get_env_int("RESUME_AI_MAX_EXTRACTED_CHARS", default=80000)
RESUME_AI_STORAGE_PREFIX = get_env_str("RESUME_AI_STORAGE_PREFIX", default="private_resumes")
RESUME_AI_DEFAULT_RETENTION_DAYS = get_env_int("RESUME_AI_DEFAULT_RETENTION_DAYS", default=90)

DOCUMENT_AI_MAX_FILE_SIZE_MB = get_env_int("DOCUMENT_AI_MAX_FILE_SIZE_MB", default=15)
DOCUMENT_AI_MAX_PAGES = get_env_int("DOCUMENT_AI_MAX_PAGES", default=100)
DOCUMENT_AI_MAX_EXTRACTED_CHARS = get_env_int("DOCUMENT_AI_MAX_EXTRACTED_CHARS", default=250000)
DOCUMENT_AI_CHUNK_SIZE = get_env_int("DOCUMENT_AI_CHUNK_SIZE", default=1500)
DOCUMENT_AI_CHUNK_OVERLAP = get_env_int("DOCUMENT_AI_CHUNK_OVERLAP", default=200)
DOCUMENT_AI_QA_TOP_K = get_env_int("DOCUMENT_AI_QA_TOP_K", default=6)
DOCUMENT_AI_PROMPT_CHAR_BUDGET = get_env_int("DOCUMENT_AI_PROMPT_CHAR_BUDGET", default=14000)
DOCUMENT_AI_STORAGE_PREFIX = get_env_str("DOCUMENT_AI_STORAGE_PREFIX", default="private_documents")
DOCUMENT_AI_DEFAULT_RETENTION_DAYS = get_env_int("DOCUMENT_AI_DEFAULT_RETENTION_DAYS", default=90)
DOCUMENT_AI_OCR_MIN_CHARS_PER_PAGE = get_env_int("DOCUMENT_AI_OCR_MIN_CHARS_PER_PAGE", default=25)

VOICE_SERVER_TRANSCRIPTION_ENABLED = get_env_bool(
    "VOICE_SERVER_TRANSCRIPTION_ENABLED", default=False
)
VOICE_MAX_AUDIO_MB = get_env_int("VOICE_MAX_AUDIO_MB", default=10)
VOICE_MAX_DURATION_SECONDS = get_env_int("VOICE_MAX_DURATION_SECONDS", default=300)
VOICE_MAX_TRANSCRIPT_CHARS = get_env_int("VOICE_MAX_TRANSCRIPT_CHARS", default=10000)
GEMINI_TRANSCRIBE_MODEL = get_env_str("GEMINI_TRANSCRIBE_MODEL", default="gemini-3.5-transcribe")

# Phase 18: Email Scheduling, Follow-up Management & Controlled Automation
SCHEDULER_ENABLED = get_env_bool("SCHEDULER_ENABLED", default=True)
SCHEDULER_CLAIM_TTL_SECONDS = get_env_int("SCHEDULER_CLAIM_TTL_SECONDS", default=300)
SCHEDULER_BATCH_SIZE = get_env_int("SCHEDULER_BATCH_SIZE", default=25)
SCHEDULER_MIN_LEAD_SECONDS = get_env_int("SCHEDULER_MIN_LEAD_SECONDS", default=60)
SCHEDULER_MAX_HORIZON_DAYS = get_env_int("SCHEDULER_MAX_HORIZON_DAYS", default=365)
SCHEDULER_MAX_PENDING_PER_USER = get_env_int("SCHEDULER_MAX_PENDING_PER_USER", default=100)
SCHEDULER_MAX_RETRY_ATTEMPTS = get_env_int("SCHEDULER_MAX_RETRY_ATTEMPTS", default=3)
SCHEDULER_POLL_SECONDS = get_env_int("SCHEDULER_POLL_SECONDS", default=15)

AUTOMATION_MAX_ACTIVE_PER_USER = get_env_int("AUTOMATION_MAX_ACTIVE_PER_USER", default=25)
AUTOMATION_MAX_EXECUTIONS_PER_DAY = get_env_int("AUTOMATION_MAX_EXECUTIONS_PER_DAY", default=100)
AUTOMATION_MAX_AI_FOLLOWUPS_PER_DAY = get_env_int(
    "AUTOMATION_MAX_AI_FOLLOWUPS_PER_DAY", default=30
)
AUTOMATION_MAX_RECURSION_DEPTH = get_env_int("AUTOMATION_MAX_RECURSION_DEPTH", default=1)

# Optional Celery/Redis adapter settings (not required when using `manage.py run_automation_worker`)
CELERY_BROKER_URL = get_env_str("CELERY_BROKER_URL", default="")
CELERY_RESULT_BACKEND = get_env_str("CELERY_RESULT_BACKEND", default="")

# OpenAPI / Swagger schema configuration
ENABLE_API_DOCS = get_env_bool("ENABLE_API_DOCS", default=DEBUG)
SPECTACULAR_SETTINGS = {
    "TITLE": "MailGenius AI API",
    "DESCRIPTION": (
        "Versioned REST API for MailGenius AI "
        "(Phase 05 Auth + Phase 06 User Management + Phase 07 Workspace + "
        "Phase 08 Local Email Workspace + Phases 09-12 Gemini AI Engine + "
        "Phase 13 Email Management + Phase 14 Google OAuth 2.0 Integration + "
        "Phase 15 Read-Only Gmail Inbox, Threads, Drafts & Sync + "
        "Phase 16 Real Gmail Sending, Outgoing Attachments & Delivery Management + "
        "Phase 17 Resume AI, Document Intelligence & Voice-to-Email + "
        "Phase 18 Email Scheduling, Follow-ups & Controlled Automation + "
        "Phase 19 Analytics, Admin Dashboard & Notifications + "
        "Phase 20 Production Integration & Security Hardening)."
    ),
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
    "ENUM_NAME_OVERRIDES": {
        "SupportedLanguageEnum": "apps.accounts.constants.SupportedLanguage.choices",
    },
    "SECURITY": [{"cookieJwtAuth": []}],
    "APPEND_COMPONENTS": {
        "securitySchemes": {
            "cookieJwtAuth": {
                "type": "apiKey",
                "in": "cookie",
                "name": AUTH_ACCESS_COOKIE_NAME,
                "description": "HttpOnly JWT access cookie set on login/verification.",
            },
            "csrfHeader": {
                "type": "apiKey",
                "in": "header",
                "name": "X-CSRFToken",
                "description": "CSRF token echoed from csrftoken cookie on unsafe requests.",
            },
        }
    },
}

# Phase 19: Email Notification Delivery
NOTIFICATION_EMAIL_DELIVERY_ENABLED = get_env_bool(
    "NOTIFICATION_EMAIL_DELIVERY_ENABLED", default=False
)
NOTIFICATION_EMAIL_MAX_RETRIES = get_env_int("NOTIFICATION_EMAIL_MAX_RETRIES", default=3)

# CORS & CSRF foundations (strict allowlist; never unrestricted wildcard)
FRONTEND_URL = get_env_str("FRONTEND_URL", default="http://localhost:3000").rstrip("/")
CORS_ALLOWED_ORIGINS = get_env_origin_list("CORS_ALLOWED_ORIGINS", default="")
CORS_ALLOW_ALL_ORIGINS = False
CORS_ALLOW_CREDENTIALS = True
CORS_ALLOW_METHODS = [
    "DELETE",
    "GET",
    "OPTIONS",
    "PATCH",
    "POST",
    "PUT",
]
CORS_ALLOW_HEADERS = [
    "accept",
    "accept-encoding",
    "authorization",
    "content-type",
    "dnt",
    "idempotency-key",
    "origin",
    "user-agent",
    "x-csrftoken",
    "x-request-id",
    "x-requested-with",
]
CORS_EXPOSE_HEADERS = [
    "X-Request-ID",
    "Retry-After",
    "Content-Disposition",
]
CORS_PREFLIGHT_MAX_AGE = 86400
CSRF_TRUSTED_ORIGINS = get_env_origin_list("CSRF_TRUSTED_ORIGINS", default="")
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_PATH = "/"
SESSION_COOKIE_SAMESITE = AUTH_COOKIE_SAMESITE
CSRF_COOKIE_HTTPONLY = False  # Readable by same-origin Axios xsrfCookieName; cross-origin uses csrf_token body
CSRF_COOKIE_PATH = "/"
CSRF_COOKIE_SAMESITE = AUTH_COOKIE_SAMESITE
CSRF_COOKIE_NAME = "csrftoken"
CSRF_HEADER_NAME = "HTTP_X_CSRFTOKEN"

# Centralized logging with automatic secret/PII redaction and X-Request-ID correlation
LOG_LEVEL = get_env_str("DJANGO_LOG_LEVEL", default="INFO").upper()
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "filters": {
        "redact_sensitive": {
            "()": "core.logging.SensitiveDataFilter",
        },
        "request_context": {
            "()": "core.logging.RequestContextFilter",
        },
    },
    "formatters": {
        "structured": {
            "format": (
                "%(asctime)s level=%(levelname)s logger=%(name)s "
                "request_id=%(request_id)s message=%(message)s"
            ),
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "structured",
            "filters": ["request_context", "redact_sensitive"],
        },
    },
    "root": {
        "handlers": ["console"],
        "level": LOG_LEVEL,
    },
    "loggers": {
        "django.request": {
            "handlers": ["console"],
            "level": "WARNING",
            "propagate": False,
        },
        "django.db.backends": {
            "handlers": ["console"],
            "level": "ERROR",
            "propagate": False,
        },
        "mailgenius": {
            "handlers": ["console"],
            "level": LOG_LEVEL,
            "propagate": False,
        },
    },
}
