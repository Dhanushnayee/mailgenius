"""Dedicated DRF throttle classes protecting AI endpoints and external Gemini calls."""

from rest_framework.settings import api_settings
from rest_framework.throttling import UserRateThrottle


class _DynamicRateUserThrottle(UserRateThrottle):
    """Read rate dynamically from api_settings so @override_settings(REST_FRAMEWORK=...) takes effect."""

    def get_rate(self):
        return api_settings.DEFAULT_THROTTLE_RATES.get(self.scope)


class AIStatusThrottle(_DynamicRateUserThrottle):
    """Rate limit for lightweight AI readiness/status checks."""

    scope = "ai_status"


class AITestConnectionThrottle(_DynamicRateUserThrottle):
    """Strict rate limit protecting real external Gemini connectivity test requests."""

    scope = "ai_test_connection"


class AIUsageThrottle(_DynamicRateUserThrottle):
    """Rate limit for AI usage summary and request history queries."""

    scope = "ai_usage"


class AIGenerateThrottle(_DynamicRateUserThrottle):
    """Reusable generation throttle for future Phase 10+ AI writing endpoints."""

    scope = "ai_generate"
