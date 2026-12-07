"""Local development Django settings."""

import secrets

from .base import *  # noqa: F403
from .base import (
    ALLOWED_HOSTS,
    CORS_ALLOWED_ORIGINS,
    CSRF_TRUSTED_ORIGINS,
    JWT_SIGNING_KEY,
    REST_FRAMEWORK,
    SECRET_KEY,
    SIMPLE_JWT,
)

DEBUG = True
ENABLE_API_DOCS = True

if not SECRET_KEY:
    # Ephemeral per-process fallback strictly for local dev when .env is not yet created.
    SECRET_KEY = f"dev-ephemeral-{secrets.token_urlsafe(32)}"

SIMPLE_JWT = {
    **SIMPLE_JWT,
    "SIGNING_KEY": JWT_SIGNING_KEY or SECRET_KEY,
}

# Local HTTP development allows non-HTTPS localhost cookies while keeping HttpOnly & SameSite=Lax.
AUTH_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False
SESSION_COOKIE_SECURE = False

if not ALLOWED_HOSTS:
    ALLOWED_HOSTS = [
    "localhost",
    "127.0.0.1",
    "mailgenius-backend-yt8a.onrender.com",
]

if not CORS_ALLOWED_ORIGINS:
    CORS_ALLOWED_ORIGINS = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:3001",
        "http://127.0.0.1:3001",
    ]

if not CSRF_TRUSTED_ORIGINS:
    CSRF_TRUSTED_ORIGINS = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:3001",
        "http://127.0.0.1:3001",
    ]

# Enable browsable API renderer strictly in local development
REST_FRAMEWORK = {
    **REST_FRAMEWORK,
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
        "rest_framework.renderers.BrowsableAPIRenderer",
    ],
}

# Demo account support (enabled in local development when env vars are configured; disabled in production)
DEMO_ACCOUNT_ENABLED = get_env_bool(  # noqa: F405
    "DEMO_ACCOUNT_ENABLED",
    default=get_env_bool("DEMO_LOGIN_ENABLED", default=True),  # noqa: F405
)
DEMO_LOGIN_ENABLED = DEMO_ACCOUNT_ENABLED
DEMO_USER_EMAIL = get_env_str(  # noqa: F405
    "DEMO_USER_EMAIL",
    default=get_env_str("DEMO_ACCOUNT_EMAIL", default=""),  # noqa: F405
)
DEMO_ACCOUNT_EMAIL = DEMO_USER_EMAIL
DEMO_USER_PASSWORD = get_env_str(  # noqa: F405
    "DEMO_USER_PASSWORD",
    default=get_env_str("DEMO_ACCOUNT_PASSWORD", default=""),  # noqa: F405
)
DEMO_ACCOUNT_PASSWORD = DEMO_USER_PASSWORD
DEMO_ADMIN_EMAIL = get_env_str("DEMO_ADMIN_EMAIL", default="")  # noqa: F405
DEMO_ADMIN_PASSWORD = get_env_str("DEMO_ADMIN_PASSWORD", default="")  # noqa: F405
DEMO_ADMIN_FULL_NAME = get_env_str("DEMO_ADMIN_FULL_NAME", default="Alex Rivera")  # noqa: F405



