"""Pure-Python constants for Phase 19 User Analytics and Admin Dashboard."""

from __future__ import annotations

from enum import Enum


class AnalyticsDatePreset(str, Enum):
    LAST_7_DAYS = "7d"
    LAST_30_DAYS = "30d"
    LAST_90_DAYS = "90d"
    THIS_MONTH = "this_month"
    PREVIOUS_MONTH = "previous_month"
    CUSTOM = "custom"


VALID_DATE_PRESETS = frozenset(item.value for item in AnalyticsDatePreset)
MAX_CUSTOM_RANGE_DAYS = 366
DEFAULT_ANALYTICS_PRESET = AnalyticsDatePreset.LAST_30_DAYS.value


class ComponentHealthStatus(str, Enum):
    HEALTHY = "healthy"
    CONFIGURED = "configured"
    NOT_CONFIGURED = "not_configured"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    UNKNOWN = "unknown"


HONEST_EMAIL_ANALYTICS_DISCLOSURE = (
    "Email send metrics count only server-verified Gmail API acceptances from Phase 16 "
    "EmailSendAttempt records. Drafts, scheduled emails, and inbox delivery/open/read events "
    "are never counted as sent."
)

HONEST_AI_ANALYTICS_DISCLOSURE = (
    "AI request counts come from persisted Phase 9–18 AIRequest and AIUsage records. "
    "Token counts reflect genuine provider telemetry only; when unavailable, null is reported."
)

SENSITIVE_AUDIT_KEYS = frozenset(
    {
        "password",
        "token",
        "refresh_token",
        "access_token",
        "client_secret",
        "secret",
        "api_key",
        "stripe_secret_key",
        "stripe_webhook_secret",
        "stripe_signature",
        "encryption_key",
        "card_number",
        "cvv",
        "otp",
    }
)
