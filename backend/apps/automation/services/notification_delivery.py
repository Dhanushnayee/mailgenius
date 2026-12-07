"""Pure-Python Phase 19 notification policy, category registry, and delivery retry classification.

Zero Django ORM imports so pure-Python stdlib tests can verify mandatory security/billing
rules, preference resolution, and retryable vs permanent error handling directly.
"""

from __future__ import annotations

NOTIFICATION_CATEGORIES_PHASE19 = (
    "account",
    "security",
    "billing",
    "subscription",
    "payment",
    "email",
    "scheduled_emails",
    "follow_ups",
    "automation",
    "ai_usage",
    "gmail",
    "system",
)

MANDATORY_NOTIFICATION_CATEGORIES = frozenset({"security", "payment", "billing"})

CATEGORY_TO_PREFERENCE_FIELD = {
    "security": "security_notifications",
    "billing": "billing_notifications",
    "subscription": "billing_notifications",
    "payment": "billing_notifications",
    "ai_usage": "usage_alerts",
    "scheduled_emails": "scheduled_email_reminders",
    "follow_ups": "follow_up_reminders",
    "automation": "automation_notifications",
    "gmail": "gmail_notifications",
    "email": "scheduled_email_reminders",
}


def should_deliver_notification(
    *,
    category: str,
    is_mandatory: bool,
    in_app_enabled: bool,
    email_enabled: bool,
    category_enabled: bool,
) -> tuple[bool, bool]:
    """Return `(deliver_in_app, attempt_email)` honoring mandatory security/billing overrides."""
    normalized = (category or "").strip().lower()
    mandatory = bool(is_mandatory or normalized in MANDATORY_NOTIFICATION_CATEGORIES)
    if mandatory:
        return True, True
    deliver_in_app = bool(in_app_enabled and category_enabled)
    attempt_email = bool(email_enabled and category_enabled)
    return deliver_in_app, attempt_email


def classify_email_delivery_error(error_type: str, message: str = "") -> str:
    """Classify an email notification delivery error into honest status categories.

    Returns one of: 'pending_config', 'retryable', or 'permanent'.
    """
    err = (error_type or "").lower()
    msg = (message or "").lower()
    if "notconfigured" in err or "not configured" in msg or "unconfigured" in msg:
        return "pending_config"
    if any(token in err or token in msg for token in ("timeout", "urlerror", "connection", "temporar", "429", "503", "502")):
        return "retryable"
    return "permanent"
