"""Centralized audit log writer for sensitive account, profile, and privacy events."""

import logging

from apps.accounts.profile_models import AccountAuditLog

logger = logging.getLogger("mailgenius.accounts.audit")

_BLOCKED_METADATA_KEYS = frozenset(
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
    }
)


def _sanitize_metadata(metadata):
    """Strip any forbidden credential keys and coerce non-JSON primitives safely."""
    if not isinstance(metadata, dict):
        return {}
    cleaned = {}
    for key, value in metadata.items():
        key_str = str(key)[:64]
        if key_str.lower() in _BLOCKED_METADATA_KEYS:
            continue
        if isinstance(value, str | int | float | bool) or value is None:
            cleaned[key_str] = value[:256] if isinstance(value, str) else value
        elif isinstance(value, list | tuple):
            cleaned[key_str] = [str(item)[:100] for item in value[:25]]
        else:
            cleaned[key_str] = str(value)[:256]
    return cleaned


def record_audit_event(*, user, action, ip_address=None, user_agent="", metadata=None):
    """Persist an immutable AccountAuditLog entry and emit a structured log line."""
    safe_metadata = _sanitize_metadata(metadata)
    entry = AccountAuditLog.objects.create(
        user=user,
        user_id_snapshot=user.id,
        action=action,
        ip_address=ip_address,
        user_agent=(user_agent or "")[:512],
        metadata=safe_metadata,
    )
    logger.info("audit_event action=%s user_id=%s", action, user.id)
    return entry
