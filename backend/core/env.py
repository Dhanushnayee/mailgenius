"""Safe environment variable parsing and PostgreSQL configuration helpers.

Never prints or embeds raw secret values in exception messages or logs.
"""

import os
from urllib.parse import parse_qs, unquote, urlparse

from django.core.exceptions import ImproperlyConfigured

_INSECURE_PLACEHOLDERS = {
    "",
    "replace-with-local-development-secret",
    "changeme",
    "secret",
}


def get_env_str(name, default="", required=False):
    value = os.environ.get(name, default).strip()
    if required and not value:
        raise ImproperlyConfigured(f"Required environment variable '{name}' is not set.")
    return value


def get_env_bool(name, default=False):
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def get_env_int(name, default=0):
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    try:
        return int(raw.strip())
    except ValueError as exc:
        raise ImproperlyConfigured(
            f"Environment variable '{name}' must be a valid integer."
        ) from exc


def get_env_float(name, default=0.0):
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    try:
        return float(raw.strip())
    except ValueError as exc:
        raise ImproperlyConfigured(
            f"Environment variable '{name}' must be a valid number."
        ) from exc


def get_env_list(name, default=""):
    raw = os.environ.get(name, default)
    return [item.strip() for item in raw.split(",") if item.strip()]


def validate_production_secret_key(secret_key):
    if secret_key in _INSECURE_PLACEHOLDERS or len(secret_key) < 32:
        raise ImproperlyConfigured(
            "DJANGO_SECRET_KEY must be a unique, high-entropy value (>= 32 chars) in production."
        )
    return secret_key


def parse_postgres_url(
    database_url,
    conn_max_age=60,
    ssl_require=False,
    conn_health_checks=True,
    connect_timeout=5,
):
    """Parse a PostgreSQL DATABASE_URL into a Django DATABASES['default'] dict."""
    parsed = urlparse(database_url)
    if parsed.scheme not in {"postgres", "postgresql"}:
        raise ImproperlyConfigured(
            "DATABASE_URL must use the 'postgresql://' (or 'postgres://') scheme."
        )

    db_name = parsed.path.lstrip("/")
    if not db_name:
        raise ImproperlyConfigured("DATABASE_URL must specify a database name.")

    options = {"connect_timeout": connect_timeout}
    query_params = parse_qs(parsed.query)
    if "sslmode" in query_params and query_params["sslmode"]:
        options["sslmode"] = query_params["sslmode"][0]
    elif ssl_require:
        options["sslmode"] = "require"

    return {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": unquote(db_name),
        "USER": unquote(parsed.username or ""),
        "PASSWORD": unquote(parsed.password or ""),
        "HOST": parsed.hostname or "localhost",
        "PORT": str(parsed.port or 5432),
        "CONN_MAX_AGE": conn_max_age,
        "CONN_HEALTH_CHECKS": conn_health_checks,
        "OPTIONS": options,
    }


def build_postgres_database_config(
    *,
    conn_max_age=60,
    ssl_require=False,
    require_explicit=False,
    connect_timeout=5,
):
    """Build PostgreSQL DATABASES['default'] from DATABASE_URL or DB_* variables.

    Precedence:
      1. DATABASE_URL (if non-empty)
      2. DB_NAME, DB_USER, DB_PASSWORD, DB_HOST, DB_PORT

    Never falls back to SQLite and never embeds credentials in error messages.
    """
    database_url = get_env_str("DATABASE_URL", default="")
    if database_url:
        return parse_postgres_url(
            database_url,
            conn_max_age=conn_max_age,
            ssl_require=ssl_require,
            conn_health_checks=True,
            connect_timeout=connect_timeout,
        )

    db_name = get_env_str("DB_NAME", default="" if require_explicit else "mailgenius_db")
    db_user = get_env_str("DB_USER", default="" if require_explicit else "postgres")
    db_password = get_env_str("DB_PASSWORD", default="")
    db_host = get_env_str("DB_HOST", default="" if require_explicit else "localhost")
    db_port = str(get_env_int("DB_PORT", default=5432))

    if require_explicit:
        missing = [
            key
            for key, val in [
                ("DB_NAME", db_name),
                ("DB_USER", db_user),
                ("DB_PASSWORD", db_password),
                ("DB_HOST", db_host),
            ]
            if not val
        ]
        if missing:
            raise ImproperlyConfigured(
                "Set DATABASE_URL or all required PostgreSQL variables: " + ", ".join(missing) + "."
            )

    options = {"connect_timeout": connect_timeout}
    if ssl_require:
        options["sslmode"] = "require"

    return {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": db_name,
        "USER": db_user,
        "PASSWORD": db_password,
        "HOST": db_host,
        "PORT": db_port,
        "CONN_MAX_AGE": conn_max_age,
        "CONN_HEALTH_CHECKS": True,
        "OPTIONS": options,
    }
