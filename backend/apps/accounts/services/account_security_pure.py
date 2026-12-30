"""Pure-Python account eligibility checks and recursive audit metadata sanitizer.

Kept free of Django runtime imports so both Django services and stdlib unit tests
can import and verify security invariants directly.
"""

from __future__ import annotations

BLOCKED_METADATA_KEYS = frozenset(
    {
        "password",
        "current_password",
        "new_password",
        "confirm_password",
        "token",
        "refresh_token",
        "encrypted_refresh_token",
        "access_token",
        "id_token",
        "confirmation_token",
        "authorization_code",
        "code",
        "state",
        "oauth_state",
        "client_secret",
        "google_client_secret",
        "encryption_key",
        "google_token_encryption_key",
        "otp",
        "otp_code",
        "code_hash",
        "token_hash",
        "salt",
        "secret",
        "stripe_secret_key",
        "stripe_webhook_secret",
        "stripe_signature",
        "card_number",
        "cvv",
        "api_key",
        "private_key",
        "authorization",
    }
)

_SENSITIVE_KEY_SUBSTRINGS = (
    "password",
    "secret",
    "token",
    "api_key",
    "apikey",
    "private_key",
    "authorization",
    "cookie",
    "otp_code",
    "code_hash",
    "token_hash",
)

_MAX_METADATA_DEPTH = 5
_MAX_DICT_KEYS = 50
_MAX_LIST_ITEMS = 25


def is_sensitive_metadata_key(key: object) -> bool:
    """Return True when a metadata key may hold credentials, tokens, or secrets."""
    lowered = str(key).strip().lower()
    if lowered in BLOCKED_METADATA_KEYS:
        return True
    return any(needle in lowered for needle in _SENSITIVE_KEY_SUBSTRINGS)


def _sanitize_value(value: object, *, _depth: int) -> object:
    if _depth >= _MAX_METADATA_DEPTH:
        return "[TRUNCATED]"
    if isinstance(value, dict):
        cleaned: dict[str, object] = {}
        for idx, (k, v) in enumerate(value.items()):
            if idx >= _MAX_DICT_KEYS:
                break
            key_str = str(k)[:64]
            if is_sensitive_metadata_key(key_str):
                continue
            cleaned[key_str] = _sanitize_value(v, _depth=_depth + 1)
        return cleaned
    if isinstance(value, (list, tuple)):
        return [
            _sanitize_value(item, _depth=_depth + 1)
            for item in list(value)[:_MAX_LIST_ITEMS]
        ]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value[:256] if isinstance(value, str) else value
    return str(value)[:256]


def sanitize_audit_metadata(metadata: object) -> dict[str, object]:
    """Recursively strip credential keys across nested dicts/lists and coerce values safely."""
    if not isinstance(metadata, dict):
        return {}
    result = _sanitize_value(metadata, _depth=0)
    return result if isinstance(result, dict) else {}


def is_user_account_eligible(user: object, *, require_verified: bool = True) -> bool:
    """Return True only when user exists and is not deleted, suspended, inactive, or unverified."""
    if user is None:
        return False
    if getattr(user, "deleted_at", None) is not None:
        return False
    if getattr(user, "suspended_at", None) is not None:
        return False
    if not bool(getattr(user, "is_active", False)):
        return False
    if require_verified and not bool(getattr(user, "is_email_verified", False)):
        return False
    return True


def get_account_restriction_error(user: object) -> tuple[str, str] | None:
    """Return (error_code, user_facing_message) if account cannot authenticate/reset, else None."""
    if user is None:
        return ("ACCOUNT_NOT_FOUND", "Account could not be verified.")
    if getattr(user, "deleted_at", None) is not None:
        return ("ACCOUNT_DELETED", "This account has been deleted and is no longer accessible.")
    if getattr(user, "suspended_at", None) is not None:
        return ("ACCOUNT_SUSPENDED", "Your account is currently suspended. Please contact support.")
    if not bool(getattr(user, "is_email_verified", False)):
        return ("EMAIL_NOT_VERIFIED", "Please verify your email address before signing in.")
    if not bool(getattr(user, "is_active", False)):
        return ("ACCOUNT_INACTIVE", "Your account is currently disabled. Please contact support.")
    return None
