"""Domain constants and enums for Phase 14 Google OAuth 2.0 integration."""

from django.db import models

from apps.integrations.helpers import (
    ALLOWED_RETURN_TARGETS,
    FORBIDDEN_PHASE_14_SCOPES,
    FORBIDDEN_PHASE_15_SCOPES,
    FORBIDDEN_PHASE_16_SCOPES,
    GMAIL_READONLY_SCOPE,
    GMAIL_SEND_SCOPE,
    GOOGLE_AUTH_ENDPOINT,
    GOOGLE_REVOKE_ENDPOINT,
    GOOGLE_TOKEN_ENDPOINT,
    GOOGLE_USERINFO_ENDPOINT,
    PHASE_14_IDENTITY_SCOPES,
    PHASE_15_GMAIL_READONLY_SCOPES,
    PHASE_16_GMAIL_COMBINED_SCOPES,
    PHASE_16_GMAIL_SEND_SCOPES,
    SCOPE_DESCRIPTIONS,
)


class OAuthProvider(models.TextChoices):
    GOOGLE = "google", "Google"


class ConnectionStatus(models.TextChoices):
    CONNECTED = "connected", "Connected"
    EXPIRED = "expired", "Expired"
    REVOKED = "revoked", "Revoked"
    DISCONNECTED = "disconnected", "Disconnected"
    ERROR = "error", "Error"
    REAUTHORIZATION_REQUIRED = "reauthorization_required", "Reauthorization Required"


class OAuthActionMode(models.TextChoices):
    CONNECT = "connect", "Connect"
    REAUTHORIZE = "reauthorize", "Reauthorize"
    SWITCH = "switch", "Switch Account"
    AUTHORIZE_GMAIL = "authorize_gmail", "Authorize Gmail Read-Only"
    AUTHORIZE_GMAIL_SEND = "authorize_gmail_send", "Authorize Gmail Send"


__all__ = [
    "ALLOWED_RETURN_TARGETS",
    "ConnectionStatus",
    "FORBIDDEN_PHASE_14_SCOPES",
    "FORBIDDEN_PHASE_15_SCOPES",
    "FORBIDDEN_PHASE_16_SCOPES",
    "GMAIL_READONLY_SCOPE",
    "GMAIL_SEND_SCOPE",
    "GOOGLE_AUTH_ENDPOINT",
    "GOOGLE_REVOKE_ENDPOINT",
    "GOOGLE_TOKEN_ENDPOINT",
    "GOOGLE_USERINFO_ENDPOINT",
    "OAuthActionMode",
    "OAuthProvider",
    "PHASE_14_IDENTITY_SCOPES",
    "PHASE_15_GMAIL_READONLY_SCOPES",
    "PHASE_16_GMAIL_COMBINED_SCOPES",
    "PHASE_16_GMAIL_SEND_SCOPES",
    "SCOPE_DESCRIPTIONS",
]
