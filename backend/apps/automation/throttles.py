"""Scoped DRF throttle classes for Phase 18 scheduling, follow-up, and automation endpoints."""

from rest_framework.throttling import UserRateThrottle


class ScheduledEmailWriteThrottle(UserRateThrottle):
    scope = "scheduled_write"


class FollowUpWriteThrottle(UserRateThrottle):
    scope = "followup_write"


class FollowUpAIThrottle(UserRateThrottle):
    scope = "followup_ai"


class AutomationWriteThrottle(UserRateThrottle):
    scope = "automation_write"


class AutomationRunThrottle(UserRateThrottle):
    scope = "automation_run"
