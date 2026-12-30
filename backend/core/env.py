"""Safe environment variable parsing and PostgreSQL configuration helpers.

Never prints or embeds raw secret values in exception messages or logs.
"""

import os
from urllib.parse import parse_qs, unquote, urlparse

try:
    from django.core.exceptions import ImproperlyConfigured
except ImportError:  # pragma: no cover - pure-Python stdlib test environment

    class ImproperlyConfigured(Exception):
        """Fallback exception when running pure-Python tests outside Django."""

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
    if raw is None or not raw.strip():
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


def normalize_origin(raw_origin):
    """Normalize an HTTP(S) origin to scheme://host[:port] without trailing slashes or paths.

    Preserves wildcard/invalid strings verbatim so downstream validators can reject them.
    """
    cleaned = str(raw_origin or "").strip().rstrip("/")
    if not cleaned or "*" in cleaned:
        return cleaned
    parsed = urlparse(cleaned)
    if parsed.scheme in {"http", "https"} and parsed.netloc:
        return f"{parsed.scheme.lower()}://{parsed.netloc}"
    return cleaned


def get_env_origin_list(name, default=""):
    """Parse and deduplicate comma-separated CORS/CSRF origins safely."""
    raw = os.environ.get(name, default)
    seen = set()
    origins = []
    for item in raw.split(","):
        normalized = normalize_origin(item)
        if normalized and normalized not in seen:
            seen.add(normalized)
            origins.append(normalized)
    return origins


_COOKIE_SAMESITE_MAP = {
    "none": "None",
    "lax": "Lax",
    "strict": "Strict",
}

_MULTI_LABEL_PUBLIC_SUFFIXES = frozenset(
    {
        "github.io",
        "onrender.com",
        "vercel.app",
        "pages.dev",
        "netlify.app",
        "herokuapp.com",
        "cloudfront.net",
        "azurewebsites.net",
        "appspot.com",
        "run.app",
        "co.uk",
        "org.uk",
        "com.au",
        "co.in",
    }
)


def normalize_cookie_samesite(raw_value, *, default="None"):
    """Normalize cookie SameSite attribute while rejecting invalid values."""
    cleaned = str(raw_value or "").strip()
    if not cleaned:
        cleaned = str(default or "None").strip()
    normalized = _COOKIE_SAMESITE_MAP.get(cleaned.lower())
    if normalized is None:
        raise ImproperlyConfigured(
            "AUTH_COOKIE_SAMESITE must be one of 'None', 'Lax', or 'Strict'."
        )
    return normalized


def merge_origin_into_list(origins, candidate_origin):
    """Return a deduplicated list of origins including normalized candidate_origin when valid."""
    result = []
    seen = set()
    for item in list(origins or []) + ([candidate_origin] if candidate_origin else []):
        normalized = normalize_origin(item)
        if normalized and "*" not in normalized and normalized not in seen:
            parsed = urlparse(normalized)
            if parsed.scheme in {"http", "https"} and parsed.netloc:
                seen.add(normalized)
                result.append(normalized)
    return result


def merge_host_into_list(hosts, candidate_host):
    """Return a deduplicated ALLOWED_HOSTS list including candidate_host when safe."""
    result = []
    seen = set()
    for item in list(hosts or []):
        cleaned = str(item or "").strip()
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            result.append(cleaned)

    candidate = str(candidate_host or "").strip()
    if (
        candidate
        and "*" not in candidate
        and "://" not in candidate
        and "/" not in candidate
        and not any(ch.isspace() for ch in candidate)
        and candidate not in seen
    ):
        result.append(candidate)
    return result


def _extract_site_key(hostname):
    host = str(hostname or "").strip().lower().lstrip(".")
    if not host or host == "*":
        return ""
    parts = host.split(".")
    if len(parts) <= 2:
        return host
    last_two = ".".join(parts[-2:])
    if last_two in _MULTI_LABEL_PUBLIC_SUFFIXES and len(parts) >= 3:
        return ".".join(parts[-3:])
    return last_two


def has_cross_site_origins(allowed_hosts, cors_origins):
    """Return True when any CORS origin lives on a different registrable site than ALLOWED_HOSTS."""
    backend_sites = set()
    for host in allowed_hosts or []:
        raw_host = str(host or "").strip().split(":", 1)[0]
        site = _extract_site_key(raw_host)
        if site:
            backend_sites.add(site)

    if not backend_sites:
        return False

    for origin in cors_origins or []:
        parsed = urlparse(str(origin or "").strip())
        origin_site = _extract_site_key(parsed.hostname)
        if origin_site and origin_site not in backend_sites:
            return True
    return False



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
