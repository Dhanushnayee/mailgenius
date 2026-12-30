"""Scoped DRF rate limiters for Phase 14 Google OAuth & account management endpoints."""

from rest_framework.settings import api_settings
from rest_framework.throttling import SimpleRateThrottle, UserRateThrottle


class _DynamicRateUserThrottle(UserRateThrottle):
    def get_rate(self):
        return api_settings.DEFAULT_THROTTLE_RATES.get(self.scope)


class GoogleOAuthConnectThrottle(_DynamicRateUserThrottle):
    scope = "integrations_google_connect"


class GoogleOAuthCallbackThrottle(SimpleRateThrottle):
    scope = "integrations_google_callback"

    def get_rate(self):
        return api_settings.DEFAULT_THROTTLE_RATES.get(self.scope)

    def get_cache_key(self, request, view):
        user = getattr(request, "user", None)
        if user and getattr(user, "is_authenticated", False):
            ident = f"user:{user.pk}"
        else:
            ident = f"ip:{self.get_ident(request)}"
        return self.cache_format % {"scope": self.scope, "ident": ident}


class GoogleOAuthVerifyThrottle(_DynamicRateUserThrottle):
    scope = "integrations_google_verify"


class GoogleOAuthDisconnectThrottle(_DynamicRateUserThrottle):
    scope = "integrations_google_disconnect"
