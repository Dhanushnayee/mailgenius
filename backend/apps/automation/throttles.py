"""Scoped DRF throttle classes for Phase 18 scheduling, follow-up, and automation endpoints."""

from rest_framework.settings import api_settings
from rest_framework.throttling import UserRateThrottle


class _DynamicRateUserThrottle(UserRateThrottle):
    def get_rate(self):
        return api_settings.DEFAULT_THROTTLE_RATES.get(self.scope)


class ScheduledEmailWriteThrottle(_DynamicRateUserThrottle):
    scope = "scheduled_write"


class FollowUpWriteThrottle(_DynamicRateUserThrottle):
    scope = "followup_write"


class FollowUpAIThrottle(_DynamicRateUserThrottle):
    scope = "followup_ai"


class AutomationWriteThrottle(_DynamicRateUserThrottle):
    scope = "automation_write"


class AutomationRunThrottle(_DynamicRateUserThrottle):
    scope = "automation_run"
