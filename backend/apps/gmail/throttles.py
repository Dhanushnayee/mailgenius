"""Scoped DRF rate limiters for Phase 15 Read-Only Gmail API endpoints."""

from rest_framework.throttling import UserRateThrottle


class GmailReadThrottle(UserRateThrottle):
    scope = "gmail_read"


class GmailSyncThrottle(UserRateThrottle):
    scope = "gmail_sync"


class GmailSendThrottle(UserRateThrottle):
    scope = "gmail_send"


class GmailSendPreviewThrottle(UserRateThrottle):
    scope = "gmail_send_preview"


class GmailAttachmentThrottle(UserRateThrottle):
    scope = "gmail_attachment"

