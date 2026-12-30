"""Scoped DRF rate limiters for Phase 15 Read-Only Gmail API endpoints."""

from rest_framework.settings import api_settings
from rest_framework.throttling import UserRateThrottle


class _DynamicRateUserThrottle(UserRateThrottle):
    def get_rate(self):
        return api_settings.DEFAULT_THROTTLE_RATES.get(self.scope)


class GmailReadThrottle(_DynamicRateUserThrottle):
    scope = "gmail_read"


class GmailSyncThrottle(_DynamicRateUserThrottle):
    scope = "gmail_sync"


class GmailSendThrottle(_DynamicRateUserThrottle):
    scope = "gmail_send"


class GmailSendPreviewThrottle(_DynamicRateUserThrottle):
    scope = "gmail_send_preview"


class GmailAttachmentThrottle(_DynamicRateUserThrottle):
    scope = "gmail_attachment"

