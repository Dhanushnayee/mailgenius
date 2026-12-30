"""Scoped DRF throttle classes for Phase 17 endpoints."""

from rest_framework.settings import api_settings
from rest_framework.throttling import UserRateThrottle


class _DynamicRateUserThrottle(UserRateThrottle):
    def get_rate(self):
        return api_settings.DEFAULT_THROTTLE_RATES.get(self.scope)


class ResumeUploadThrottle(_DynamicRateUserThrottle):
    scope = "resume_upload"


class ResumeAIThrottle(_DynamicRateUserThrottle):
    scope = "resume_ai"


class DocumentUploadThrottle(_DynamicRateUserThrottle):
    scope = "document_upload"


class DocumentAIThrottle(_DynamicRateUserThrottle):
    scope = "document_ai"


class VoiceAIThrottle(_DynamicRateUserThrottle):
    scope = "voice_ai"
