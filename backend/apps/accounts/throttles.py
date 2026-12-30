"""Scoped DRF rate-limit throttle classes for authentication endpoints."""

import hashlib

from rest_framework.settings import api_settings
from rest_framework.throttling import SimpleRateThrottle

from apps.accounts.services.otp_policy import is_designated_otp_test_email_from_settings


def _extract_request_email(request):
    data = getattr(request, "data", None)
    if isinstance(data, dict):
        return str(data.get("email") or "").strip().lower()
    return ""


class _TestEmailAwareThrottleMixin:
    """Apply a dedicated bounded flood-protection rate ONLY for the configured OTP test email.

    All normal emails (and all production requests) strictly use `base_scope`.
    """

    base_scope = None
    test_scope = None

    def allow_request(self, request, view):
        target_scope = self.base_scope or self.scope
        if self.test_scope and is_designated_otp_test_email_from_settings(_extract_request_email(request)):
            test_rate = api_settings.DEFAULT_THROTTLE_RATES.get(self.test_scope)
            if test_rate:
                target_scope = self.test_scope

        self.scope = target_scope
        self.rate = self.get_rate()
        self.num_requests, self.duration = self.parse_rate(self.rate)
        return super().allow_request(request, view)


class _IPScopedAuthThrottle(SimpleRateThrottle):
    """Rate-limit anonymous and authenticated callers per client IP and auth scope."""

    def get_rate(self):
        return api_settings.DEFAULT_THROTTLE_RATES.get(self.scope)

    def get_cache_key(self, request, view):
        ident = self.get_ident(request)
        if not ident:
            return None
        return self.cache_format % {"scope": self.scope, "ident": ident}


class _EmailScopedAuthThrottle(SimpleRateThrottle):
    """Rate-limit OTP verification and resend attempts per target email (SHA-256 hashed key)."""

    def get_rate(self):
        return api_settings.DEFAULT_THROTTLE_RATES.get(self.scope)

    def get_cache_key(self, request, view):
        raw_email = _extract_request_email(request)
        if not raw_email:
            return None
        digest = hashlib.sha256(raw_email.encode("utf-8")).hexdigest()[:32]
        return self.cache_format % {"scope": self.scope, "ident": digest}


class AuthRegisterThrottle(_TestEmailAwareThrottleMixin, _IPScopedAuthThrottle):
    scope = "auth_register"
    base_scope = "auth_register"
    test_scope = "auth_register_test"


class AuthLoginThrottle(_IPScopedAuthThrottle):
    scope = "auth_login"


class AuthOTPVerifyThrottle(_IPScopedAuthThrottle):
    scope = "auth_otp_verify"


class AuthOTPVerifyEmailThrottle(_EmailScopedAuthThrottle):
    scope = "auth_otp_verify_email"


class AuthOTPResendThrottle(_TestEmailAwareThrottleMixin, _IPScopedAuthThrottle):
    scope = "auth_otp_resend"
    base_scope = "auth_otp_resend"
    test_scope = "auth_otp_resend_test"


class AuthOTPResendEmailThrottle(_TestEmailAwareThrottleMixin, _EmailScopedAuthThrottle):
    scope = "auth_otp_resend_email"
    base_scope = "auth_otp_resend_email"
    test_scope = "auth_otp_resend_test"


class AuthPasswordResetThrottle(_IPScopedAuthThrottle):
    scope = "auth_password_reset"


class AuthRefreshThrottle(_IPScopedAuthThrottle):
    scope = "auth_refresh"


class _UserScopedAccountThrottle(SimpleRateThrottle):
    """Rate-limit authenticated account operations per user ID (fallback to IP)."""

    def get_rate(self):
        return api_settings.DEFAULT_THROTTLE_RATES.get(self.scope)

    def get_cache_key(self, request, view):
        user = getattr(request, "user", None)
        if user and user.is_authenticated:
            ident = str(user.pk)
        else:
            ident = self.get_ident(request)
        if not ident:
            return None
        return self.cache_format % {"scope": self.scope, "ident": ident}


class ChangePasswordThrottle(_UserScopedAccountThrottle):
    scope = "auth_change_password"


class ProfileAvatarThrottle(_UserScopedAccountThrottle):
    scope = "profile_avatar"


class EmailChangeThrottle(_UserScopedAccountThrottle):
    scope = "account_email_change"


class AccountExportThrottle(_UserScopedAccountThrottle):
    scope = "account_export"


class AccountDeleteThrottle(_UserScopedAccountThrottle):
    scope = "account_delete"

