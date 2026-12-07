"""Rate-limit throttle classes for Phase 19 Analytics and Admin endpoints."""

from rest_framework.throttling import UserRateThrottle


class AnalyticsReadThrottle(UserRateThrottle):
    scope = "analytics_read"


class AnalyticsExportThrottle(UserRateThrottle):
    scope = "analytics_export"


class AdminReadThrottle(UserRateThrottle):
    scope = "admin_read"


class AdminWriteThrottle(UserRateThrottle):
    scope = "admin_write"
