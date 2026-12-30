"""Centralized audit log writer for sensitive account, profile, and privacy events."""

import logging

from apps.accounts.profile_models import AccountAuditLog
from apps.accounts.services.account_security_pure import (
    BLOCKED_METADATA_KEYS as _BLOCKED_METADATA_KEYS,
    sanitize_audit_metadata as _sanitize_metadata,
)

logger = logging.getLogger("mailgenius.accounts.audit")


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
