"""Scoped DRF throttle classes for Phase 17 endpoints."""

from rest_framework.throttling import UserRateThrottle


class ResumeUploadThrottle(UserRateThrottle):
    scope = "resume_upload"


class ResumeAIThrottle(UserRateThrottle):
    scope = "resume_ai"


class DocumentUploadThrottle(UserRateThrottle):
    scope = "document_upload"


class DocumentAIThrottle(UserRateThrottle):
    scope = "document_ai"


class VoiceAIThrottle(UserRateThrottle):
    scope = "voice_ai"
