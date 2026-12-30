"""Rate-limit throttle classes for Phase 19 Analytics and Admin endpoints."""

from rest_framework.settings import api_settings
from rest_framework.throttling import UserRateThrottle


class _DynamicRateUserThrottle(UserRateThrottle):
    def get_rate(self):
        return api_settings.DEFAULT_THROTTLE_RATES.get(self.scope)


class AnalyticsReadThrottle(_DynamicRateUserThrottle):
    scope = "analytics_read"


class AnalyticsExportThrottle(_DynamicRateUserThrottle):
    scope = "analytics_export"


class AdminReadThrottle(_DynamicRateUserThrottle):
    scope = "admin_read"


class AdminWriteThrottle(_DynamicRateUserThrottle):
    scope = "admin_write"
