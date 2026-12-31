"""Comprehensive automated tests for Phase 05 real authentication workflows.

Uses Django's in-memory locmem backend (EMAIL_PROVIDER='django_test') or explicit mocks
for email delivery — never claims real external email delivery.
"""

import importlib
import logging
import re
from datetime import timedelta
from unittest.mock import patch

_REAL_IMPORT_MODULE = importlib.import_module


def _patch_resend_import(mock_resend):
    return patch(
        "apps.accounts.services.email_service.importlib.import_module",
        side_effect=lambda name, package=None: (
            mock_resend if name == "resend" else _REAL_IMPORT_MODULE(name, package)
        ),
    )

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

from apps.accounts.models import EmailVerificationOTP, PasswordResetToken
from apps.accounts.services.email_service import EmailDeliveryError

User = get_user_model()

TEST_EMAIL_SETTINGS = {
    "EMAIL_PROVIDER": "django_test",
    "EMAIL_BACKEND": "django.core.mail.backends.locmem.EmailBackend",
    "DEFAULT_FROM_EMAIL": "no-reply@mailgenius.test",
}

RELAXED_THROTTLES = {
    **settings.REST_FRAMEWORK,
    "DEFAULT_THROTTLE_RATES": {
        **settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"],
        "anon": "1000/min",
        "user": "1000/min",
        "auth_register": "100/min",
        "auth_register_test": "100/min",
        "auth_login": "100/min",
        "auth_otp_verify": "100/min",
        "auth_otp_verify_email": "100/min",
        "auth_otp_resend": "100/min",
        "auth_otp_resend_email": "100/min",
        "auth_otp_resend_test": "100/min",
        "auth_password_reset": "100/min",
        "auth_refresh": "100/min",
    },
}

STRONG_PASSWORD = "Valid!Password2026"
NEW_STRONG_PASSWORD = "Updated!Password2027"


def _extract_otp_from_mail(message):
    match = re.search(r"\b(\d{6})\b", message.body)
    assert match is not None, "Expected 6-digit OTP in verification email body"
    return match.group(1)


def _extract_reset_token_from_mail(message):
    match = re.search(r"token=([A-Za-z0-9_\-]+)", message.body)
    assert match is not None, "Expected reset token query param in reset email body"
    return match.group(1)


@override_settings(**TEST_EMAIL_SETTINGS, REST_FRAMEWORK=RELAXED_THROTTLES)
class RegistrationAndEmailOTPTests(TestCase):
    """Test registration, Argon2 hashing, OTP hashing/expiry/attempts/cooldown, and rollback."""

    def setUp(self):
        cache.clear()
        mail.outbox.clear()
        self.client = APIClient()

    def _register(self, **overrides):
        payload = {
            "full_name": "Alex Morgan",
            "email": "Alex.Morgan@Example.COM ",
            "password": STRONG_PASSWORD,
            "confirm_password": STRONG_PASSWORD,
            "terms_accepted": True,
        }
        payload.update(overrides)
        return self.client.post("/api/v1/auth/register/", payload, format="json")

    def test_successful_registration_creates_inactive_user_and_hashes_password_and_otp(self):
        with self.assertLogs("mailgenius.accounts", level="INFO") as captured_logs:
            response = self._register()

        self.assertEqual(response.status_code, 201)
        body = response.json()
        self.assertTrue(body["success"])
        self.assertTrue(body["data"]["requires_verification"])
        self.assertEqual(body["data"]["user"]["email"], "alex.morgan@example.com")
        self.assertEqual(body["data"]["user"]["full_name"], "Alex Morgan")
        self.assertFalse(body["data"]["user"]["is_email_verified"])
        self.assertFalse(body["data"]["user"]["is_active"])
        self.assertNotIn("password", body["data"]["user"])
        self.assertNotIn("access", body["data"])
        self.assertNotIn("refresh", body["data"])

        user = User.objects.get(email="alex.morgan@example.com")
        self.assertTrue(user.password.startswith("argon2$"))
        self.assertIsNotNone(user.terms_accepted_at)
        self.assertFalse(user.is_active)
        self.assertFalse(user.is_email_verified)

        # OTP delivered via mocked/test backend and stored only as HMAC hash
        self.assertEqual(len(mail.outbox), 1)
        raw_otp = _extract_otp_from_mail(mail.outbox[0])
        otp_record = EmailVerificationOTP.objects.get(user=user)
        self.assertNotEqual(otp_record.code_hash, raw_otp)
        self.assertNotIn(raw_otp, otp_record.code_hash)

        # Plaintext OTP and password must never appear in application logs
        joined_logs = "\n".join(captured_logs.output)
        self.assertNotIn(raw_otp, joined_logs)
        self.assertNotIn(STRONG_PASSWORD, joined_logs)

    def test_duplicate_email_registration_rejected_case_insensitively(self):
        first = self._register(email="dup@example.com")
        self.assertEqual(first.status_code, 201)

        second = self._register(email="DUP@Example.COM")
        self.assertEqual(second.status_code, 409)
        self.assertFalse(second.json()["success"])

    def test_invalid_email_rejected(self):
        response = self._register(email="not-an-email")
        self.assertEqual(response.status_code, 400)
        self.assertIn("email", response.json()["errors"])

    def test_weak_password_and_mismatch_rejected(self):
        weak = self._register(password="short", confirm_password="short")
        self.assertEqual(weak.status_code, 400)
        self.assertIn("password", weak.json()["errors"])

        no_symbol = self._register(password="LongPassword123", confirm_password="LongPassword123")
        self.assertEqual(no_symbol.status_code, 400)
        self.assertIn("password", no_symbol.json()["errors"])

        mismatch = self._register(confirm_password="Different!Password1")
        self.assertEqual(mismatch.status_code, 400)
        self.assertIn("confirm_password", mismatch.json()["errors"])

    def test_terms_required_for_registration(self):
        response = self._register(terms_accepted=False)
        self.assertEqual(response.status_code, 400)
        self.assertIn("terms_accepted", response.json()["errors"])

    def test_otp_delivery_failure_rolls_back_user_and_otp(self):
        with patch(
            "apps.accounts.services.auth_service.send_verification_otp_email",
            side_effect=EmailDeliveryError("SMTP refused"),
        ):
            response = self._register(email="rollback@example.com")

        self.assertEqual(response.status_code, 503)
        self.assertFalse(response.json()["success"])
        self.assertEqual(response.json()["errors"]["code"], "EMAIL_DELIVERY_FAILED")
        self.assertFalse(User.objects.filter(email="rollback@example.com").exists())
        self.assertEqual(EmailVerificationOTP.objects.count(), 0)

    @override_settings(EMAIL_PROVIDER="unconfigured")
    def test_unconfigured_email_provider_fails_closed(self):
        response = self._register(email="unconfigured@example.com")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["errors"]["code"], "EMAIL_PROVIDER_NOT_CONFIGURED")
        self.assertFalse(User.objects.filter(email="unconfigured@example.com").exists())

    def test_valid_otp_verification_activates_account_sets_httponly_cookies_and_is_single_use(self):
        self._register(email="verify@example.com")
        raw_otp = _extract_otp_from_mail(mail.outbox[0])

        verify_resp = self.client.post(
            "/api/v1/auth/verify-email/",
            {"email": "verify@example.com", "otp": raw_otp},
            format="json",
        )
        self.assertEqual(verify_resp.status_code, 200)
        self.assertTrue(verify_resp.json()["data"]["user"]["is_email_verified"])
        self.assertTrue(verify_resp.json()["data"]["user"]["is_active"])

        # HttpOnly cookies set (never exposed in JSON body)
        self.assertIn(settings.AUTH_ACCESS_COOKIE_NAME, verify_resp.cookies)
        self.assertIn(settings.AUTH_REFRESH_COOKIE_NAME, verify_resp.cookies)
        self.assertTrue(verify_resp.cookies[settings.AUTH_ACCESS_COOKIE_NAME]["httponly"])
        self.assertTrue(verify_resp.cookies[settings.AUTH_REFRESH_COOKIE_NAME]["httponly"])

        # Reusing the same OTP must be rejected
        reuse_resp = self.client.post(
            "/api/v1/auth/verify-email/",
            {"email": "verify@example.com", "otp": raw_otp},
            format="json",
        )
        self.assertEqual(reuse_resp.status_code, 400)

    def test_invalid_otp_and_attempt_limit_enforced(self):
        self._register(email="attempts@example.com")
        raw_otp = _extract_otp_from_mail(mail.outbox[0])
        wrong_otp = "000000" if raw_otp != "000000" else "999999"

        for i in range(4):
            resp = self.client.post(
                "/api/v1/auth/verify-email/",
                {"email": "attempts@example.com", "otp": wrong_otp},
                format="json",
            )
            self.assertEqual(resp.status_code, 400)
            self.assertEqual(resp.json()["errors"]["remaining_attempts"], 4 - i)

        fifth = self.client.post(
            "/api/v1/auth/verify-email/",
            {"email": "attempts@example.com", "otp": wrong_otp},
            format="json",
        )
        self.assertEqual(fifth.status_code, 429)
        self.assertEqual(fifth.json()["errors"]["code"], "OTP_ATTEMPTS_EXCEEDED")

        # Even the previously valid OTP must now be invalidated
        after_lock = self.client.post(
            "/api/v1/auth/verify-email/",
            {"email": "attempts@example.com", "otp": raw_otp},
            format="json",
        )
        self.assertEqual(after_lock.status_code, 400)

    def test_expired_otp_rejected(self):
        self._register(email="expired@example.com")
        raw_otp = _extract_otp_from_mail(mail.outbox[0])
        EmailVerificationOTP.objects.filter(email="expired@example.com").update(
            expires_at=timezone.now() - timedelta(minutes=1)
        )

        resp = self.client.post(
            "/api/v1/auth/verify-email/",
            {"email": "expired@example.com", "otp": raw_otp},
            format="json",
        )
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()["errors"]["code"], "OTP_EXPIRED")

    def test_otp_resend_cooldown_and_previous_otp_invalidation(self):
        self._register(email="resend@example.com")
        first_otp = _extract_otp_from_mail(mail.outbox[0])

        # Immediate resend hits cooldown
        blocked = self.client.post(
            "/api/v1/auth/resend-otp/",
            {"email": "resend@example.com"},
            format="json",
        )
        self.assertEqual(blocked.status_code, 429)
        self.assertEqual(blocked.json()["errors"]["code"], "OTP_COOLDOWN")

        # Move created_at past cooldown window
        EmailVerificationOTP.objects.filter(email="resend@example.com").update(
            created_at=timezone.now() - timedelta(seconds=120)
        )

        allowed = self.client.post(
            "/api/v1/auth/resend-otp/",
            {"email": "resend@example.com"},
            format="json",
        )
        self.assertEqual(allowed.status_code, 200)
        self.assertEqual(len(mail.outbox), 2)
        second_otp = _extract_otp_from_mail(mail.outbox[1])

        # Old OTP invalidated if distinct; new OTP succeeds
        if first_otp != second_otp:
            old_attempt = self.client.post(
                "/api/v1/auth/verify-email/",
                {"email": "resend@example.com", "otp": first_otp},
                format="json",
            )
            self.assertEqual(old_attempt.status_code, 400)

        new_attempt = self.client.post(
            "/api/v1/auth/verify-email/",
            {"email": "resend@example.com", "otp": second_otp},
            format="json",
        )
        self.assertEqual(new_attempt.status_code, 200)

    def test_resend_otp_unknown_email_returns_generic_200(self):
        resp = self.client.post(
            "/api/v1/auth/resend-otp/",
            {"email": "doesnotexist@example.com"},
            format="json",
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(mail.outbox), 0)


@override_settings(**TEST_EMAIL_SETTINGS, REST_FRAMEWORK=RELAXED_THROTTLES)
class LoginJWTRefreshLogoutTests(TestCase):
    """Test login, legacy PBKDF2 upgrade, lockout, /me/, rotation, blacklist, CSRF, and logout."""

    def setUp(self):
        cache.clear()
        mail.outbox.clear()
        self.client = APIClient()
        self.verified_user = User.objects.create_user(
            email="verified@example.com",
            password=STRONG_PASSWORD,
            first_name="Jordan",
            last_name="Lee",
            is_active=True,
            is_email_verified=True,
            email_verified_at=timezone.now(),
        )
        self.unverified_user = User.objects.create_user(
            email="unverified@example.com",
            password=STRONG_PASSWORD,
            first_name="Taylor",
            last_name="Kim",
            is_active=False,
            is_email_verified=False,
        )

    def test_login_me_refresh_rotation_and_logout_revocation(self):
        login_resp = self.client.post(
            "/api/v1/auth/login/",
            {"email": "VERIFIED@example.com", "password": STRONG_PASSWORD, "remember_me": True},
            format="json",
        )
        self.assertEqual(login_resp.status_code, 200)
        self.assertEqual(login_resp.json()["data"]["user"]["email"], "verified@example.com")
        self.assertTrue(login_resp.cookies[settings.AUTH_ACCESS_COOKIE_NAME]["httponly"])
        self.assertTrue(login_resp.cookies[settings.AUTH_REFRESH_COOKIE_NAME]["httponly"])
        self.assertTrue(login_resp.cookies[settings.AUTH_REFRESH_COOKIE_NAME]["max-age"])

        initial_refresh = login_resp.cookies[settings.AUTH_REFRESH_COOKIE_NAME].value

        # Current user endpoint works with HttpOnly cookie
        me_resp = self.client.get("/api/v1/auth/me/")
        self.assertEqual(me_resp.status_code, 200)
        me_user = me_resp.json()["data"]["user"]
        self.assertEqual(me_user["email"], "verified@example.com")
        self.assertEqual(me_user["account_status"], "active")
        self.assertNotIn("password", me_user)

        # Refresh rotates token and blacklists old refresh token
        refresh_resp = self.client.post("/api/v1/auth/refresh/")
        self.assertEqual(refresh_resp.status_code, 200)
        rotated_refresh = refresh_resp.cookies[settings.AUTH_REFRESH_COOKIE_NAME].value
        self.assertNotEqual(initial_refresh, rotated_refresh)

        # Attempting to reuse rotated refresh token MUST fail
        replay_client = APIClient()
        replay_client.cookies[settings.AUTH_REFRESH_COOKIE_NAME] = initial_refresh
        replay_resp = replay_client.post("/api/v1/auth/refresh/")
        self.assertEqual(replay_resp.status_code, 401)

        # Logout revokes active refresh token and clears cookies
        logout_resp = self.client.post("/api/v1/auth/logout/")
        self.assertEqual(logout_resp.status_code, 200)
        self.assertEqual(logout_resp.cookies[settings.AUTH_ACCESS_COOKIE_NAME].value, "")
        self.assertEqual(logout_resp.cookies[settings.AUTH_REFRESH_COOKIE_NAME].value, "")

        # Subsequent /me/ and refresh with logged-out token must fail
        self.assertEqual(self.client.get("/api/v1/auth/me/").status_code, 401)
        stale_client = APIClient()
        stale_client.cookies[settings.AUTH_REFRESH_COOKIE_NAME] = rotated_refresh
        self.assertEqual(stale_client.post("/api/v1/auth/refresh/").status_code, 401)

    def test_session_cookie_without_remember_me(self):
        resp = self.client.post(
            "/api/v1/auth/login/",
            {"email": "verified@example.com", "password": STRONG_PASSWORD, "remember_me": False},
            format="json",
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.cookies[settings.AUTH_REFRESH_COOKIE_NAME]["max-age"], "")

    def test_incorrect_credentials_and_brute_force_lockout(self):
        for _ in range(5):
            resp = self.client.post(
                "/api/v1/auth/login/",
                {"email": "verified@example.com", "password": "Wrong!Password99"},
                format="json",
            )
            self.assertEqual(resp.status_code, 401)
            self.assertEqual(resp.json()["message"], "Invalid email address or password.")

        locked = self.client.post(
            "/api/v1/auth/login/",
            {"email": "verified@example.com", "password": STRONG_PASSWORD},
            format="json",
        )
        self.assertEqual(locked.status_code, 429)
        self.assertEqual(locked.json()["errors"]["code"], "ACCOUNT_LOCKED")

    def test_unverified_account_login_rejected(self):
        resp = self.client.post(
            "/api/v1/auth/login/",
            {"email": "unverified@example.com", "password": STRONG_PASSWORD},
            format="json",
        )
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(resp.json()["errors"]["code"], "EMAIL_NOT_VERIFIED")

    def test_unverified_account_wrong_password_does_not_leak_verification_state(self):
        resp = self.client.post(
            "/api/v1/auth/login/",
            {"email": "unverified@example.com", "password": "Wrong!Password99"},
            format="json",
        )
        self.assertEqual(resp.status_code, 401)
        self.assertEqual(resp.json()["errors"]["code"], "INVALID_CREDENTIALS")

    def test_protected_me_endpoint_requires_authentication(self):
        resp = self.client.get("/api/v1/auth/me/")
        self.assertEqual(resp.status_code, 401)

    def test_legacy_pbkdf2_password_verifies_and_upgrades_to_argon2(self):
        legacy_hash = make_password(STRONG_PASSWORD, hasher="pbkdf2_sha256")
        User.objects.filter(pk=self.verified_user.pk).update(password=legacy_hash)

        resp = self.client.post(
            "/api/v1/auth/login/",
            {"email": "verified@example.com", "password": STRONG_PASSWORD},
            format="json",
        )
        self.assertEqual(resp.status_code, 200)
        self.verified_user.refresh_from_db()
        self.assertTrue(self.verified_user.password.startswith("argon2$"))

    def test_csrf_enforced_on_cookie_backed_refresh_and_logout(self):
        csrf_client = APIClient(enforce_csrf_checks=True)
        csrf_init = csrf_client.get("/api/v1/auth/csrf/")
        self.assertEqual(csrf_init.status_code, 200)
        csrf_token = csrf_init.json()["data"]["csrf_token"]

        login_resp = csrf_client.post(
            "/api/v1/auth/login/",
            {"email": "verified@example.com", "password": STRONG_PASSWORD},
            format="json",
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        self.assertEqual(login_resp.status_code, 200)

        # Missing CSRF header on cookie-backed refresh MUST be rejected with 403
        blocked_refresh = csrf_client.post("/api/v1/auth/refresh/")
        self.assertEqual(blocked_refresh.status_code, 403)

        # Valid CSRF header succeeds
        current_csrf = csrf_client.cookies["csrftoken"].value
        ok_refresh = csrf_client.post(
            "/api/v1/auth/refresh/",
            HTTP_X_CSRFTOKEN=current_csrf,
        )
        self.assertEqual(ok_refresh.status_code, 200)

        # Missing CSRF header on logout MUST be rejected with 403
        self.assertEqual(csrf_client.post("/api/v1/auth/logout/").status_code, 403)
        ok_logout = csrf_client.post(
            "/api/v1/auth/logout/",
            HTTP_X_CSRFTOKEN=csrf_client.cookies["csrftoken"].value,
        )
        self.assertEqual(ok_logout.status_code, 200)

    def test_logout_handles_already_expired_or_empty_session_safely(self):
        resp = self.client.post("/api/v1/auth/logout/")
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.json()["data"]["logged_out"])


@override_settings(**TEST_EMAIL_SETTINGS, REST_FRAMEWORK=RELAXED_THROTTLES)
class PasswordResetAndSecurityTests(TestCase):
    """Test password reset lifecycle, token hashing, session revocation, and OpenAPI schema."""

    def setUp(self):
        cache.clear()
        mail.outbox.clear()
        self.client = APIClient()
        self.user = User.objects.create_user(
            email="resetme@example.com",
            password=STRONG_PASSWORD,
            first_name="Casey",
            last_name="Patel",
            is_active=True,
            is_email_verified=True,
            email_verified_at=timezone.now(),
        )

    def test_password_reset_request_is_generic_for_unknown_email(self):
        resp = self.client.post(
            "/api/v1/auth/password-reset/request/",
            {"email": "nobody@example.com"},
            format="json",
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(mail.outbox), 0)

    def test_password_reset_flow_updates_hash_and_revokes_outstanding_sessions(self):
        # Issue an active session first
        login_resp = self.client.post(
            "/api/v1/auth/login/",
            {"email": "resetme@example.com", "password": STRONG_PASSWORD},
            format="json",
        )
        self.assertEqual(login_resp.status_code, 200)
        prior_refresh = login_resp.cookies[settings.AUTH_REFRESH_COOKIE_NAME].value

        with self.assertLogs("mailgenius.accounts", level=logging.INFO) as logs:
            req_resp = self.client.post(
                "/api/v1/auth/password-reset/request/",
                {"email": "resetme@example.com"},
                format="json",
            )
        self.assertEqual(req_resp.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        raw_token = _extract_reset_token_from_mail(mail.outbox[0])

        # Stored token must be hashed and never logged
        record = PasswordResetToken.objects.get(user=self.user)
        self.assertNotEqual(record.token_hash, raw_token)
        self.assertNotIn(raw_token, "\n".join(logs.output))

        confirm_resp = self.client.post(
            "/api/v1/auth/password-reset/confirm/",
            {
                "email": "resetme@example.com",
                "token": raw_token,
                "new_password": NEW_STRONG_PASSWORD,
                "confirm_password": NEW_STRONG_PASSWORD,
            },
            format="json",
        )
        self.assertEqual(confirm_resp.status_code, 200)

        # Password updated with Argon2
        self.user.refresh_from_db()
        self.assertTrue(self.user.password.startswith("argon2$"))
        self.assertTrue(self.user.check_password(NEW_STRONG_PASSWORD))

        # All outstanding refresh tokens revoked
        outstanding_ids = set(
            OutstandingToken.objects.filter(user=self.user).values_list("id", flat=True)
        )
        blacklisted_ids = set(
            BlacklistedToken.objects.filter(token__user=self.user).values_list(
                "token_id", flat=True
            )
        )
        self.assertTrue(outstanding_ids.issubset(blacklisted_ids))

        old_session = APIClient()
        old_session.cookies[settings.AUTH_REFRESH_COOKIE_NAME] = prior_refresh
        self.assertEqual(old_session.post("/api/v1/auth/refresh/").status_code, 401)

        # Reset token cannot be reused
        reuse = self.client.post(
            "/api/v1/auth/password-reset/confirm/",
            {
                "email": "resetme@example.com",
                "token": raw_token,
                "new_password": "Another!Password2028",
                "confirm_password": "Another!Password2028",
            },
            format="json",
        )
        self.assertEqual(reuse.status_code, 400)

    def test_invalid_and_expired_reset_token_rejected(self):
        self.client.post(
            "/api/v1/auth/password-reset/request/",
            {"email": "resetme@example.com"},
            format="json",
        )
        raw_token = _extract_reset_token_from_mail(mail.outbox[0])

        bad = self.client.post(
            "/api/v1/auth/password-reset/confirm/",
            {
                "email": "resetme@example.com",
                "token": "invalid-reset-token-1234567890",
                "new_password": NEW_STRONG_PASSWORD,
                "confirm_password": NEW_STRONG_PASSWORD,
            },
            format="json",
        )
        self.assertEqual(bad.status_code, 400)

        PasswordResetToken.objects.filter(user=self.user).update(
            expires_at=timezone.now() - timedelta(minutes=1)
        )
        expired = self.client.post(
            "/api/v1/auth/password-reset/confirm/",
            {
                "email": "resetme@example.com",
                "token": raw_token,
                "new_password": NEW_STRONG_PASSWORD,
                "confirm_password": NEW_STRONG_PASSWORD,
            },
            format="json",
        )
        self.assertEqual(expired.status_code, 400)
        self.assertEqual(expired.json()["errors"]["code"], "RESET_TOKEN_EXPIRED")

    def test_openapi_schema_includes_all_auth_endpoints(self):
        resp = self.client.get("/api/v1/schema/", HTTP_ACCEPT="application/vnd.oai.openapi+json")
        self.assertEqual(resp.status_code, 200)
        paths = resp.json().get("paths", {})
        expected_paths = [
            "/api/v1/auth/csrf/",
            "/api/v1/auth/register/",
            "/api/v1/auth/verify-email/",
            "/api/v1/auth/resend-otp/",
            "/api/v1/auth/login/",
            "/api/v1/auth/logout/",
            "/api/v1/auth/refresh/",
            "/api/v1/auth/me/",
            "/api/v1/auth/password-reset/request/",
            "/api/v1/auth/password-reset/confirm/",
        ]
        for path in expected_paths:
            self.assertIn(path, paths)


@override_settings(
    **TEST_EMAIL_SETTINGS,
    REST_FRAMEWORK={
        **settings.REST_FRAMEWORK,
        "DEFAULT_THROTTLE_RATES": {
            **settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"],
            "auth_login": "2/min",
        },
    },
)
class AuthRateLimitTests(TestCase):
    """Verify DRF scoped rate limiting triggers HTTP 429 cleanly."""

    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def test_login_endpoint_rate_limiting(self):
        for _ in range(2):
            resp = self.client.post(
                "/api/v1/auth/login/",
                {"email": "missing@example.com", "password": STRONG_PASSWORD},
                format="json",
            )
            self.assertEqual(resp.status_code, 401)

        throttled = self.client.post(
            "/api/v1/auth/login/",
            {"email": "missing@example.com", "password": STRONG_PASSWORD},
            format="json",
        )
        self.assertEqual(throttled.status_code, 429)
        self.assertEqual(throttled.json()["errors"]["code"], "RATE_LIMITED")


@override_settings(
    EMAIL_PROVIDER="resend",
    RESEND_API_KEY="re_test_mock_api_key_never_logged",
    RESEND_FROM_EMAIL="MailGenius AI <verify@mailgenius.test>",
    OTP_EXPIRY_MINUTES=5,
    OTP_MAX_ATTEMPTS=5,
    OTP_RESEND_COOLDOWN_SECONDS=60,
    REST_FRAMEWORK=RELAXED_THROTTLES,
)
class ResendEmailOTPIntegrationTests(TestCase):
    """End-to-end Django API tests for Resend SDK OTP registration, verification, and security."""

    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def _build_mock_resend(self, captured_calls, *, return_value=None, side_effect=None):
        import types

        mod = types.ModuleType("resend")
        mod.api_key = ""

        class _RequestsClient:
            def __init__(self, timeout=10):
                self.timeout = timeout

        class _Emails:
            @staticmethod
            def send(params, options=None):
                captured_calls.append(
                    {
                        "api_key": mod.api_key,
                        "params": params,
                        "options": options,
                    }
                )
                if side_effect is not None:
                    raise side_effect
                return return_value if return_value is not None else {"id": "re_test_email_001"}

        mod.RequestsClient = _RequestsClient
        mod.default_http_client = _RequestsClient(timeout=30)
        mod.Emails = _Emails
        return mod

    def test_gmail_registration_dispatches_via_resend_stores_receipt_and_verifies_account(self):
        captured_calls = []
        mock_resend = self._build_mock_resend(captured_calls)

        with _patch_resend_import(mock_resend), self.assertLogs("mailgenius.accounts", level="INFO") as captured_logs:
            reg_resp = self.client.post(
                "/api/v1/auth/register/",
                {
                    "full_name": "Priya Sharma",
                    "email": "priya.sharma@gmail.com",
                    "password": STRONG_PASSWORD,
                    "confirm_password": STRONG_PASSWORD,
                    "terms_accepted": True,
                },
                format="json",
            )

        self.assertEqual(reg_resp.status_code, 201)
        reg_body = reg_resp.json()
        self.assertEqual(reg_body["data"]["otp_expiry_minutes"], 5)
        self.assertEqual(len(captured_calls), 1)

        sent_params = captured_calls[0]["params"]
        self.assertEqual(sent_params["to"], ["priya.sharma@gmail.com"])
        self.assertEqual(sent_params["from"], "MailGenius AI <verify@mailgenius.test>")
        self.assertEqual(sent_params["subject"], "Verify Your Email – MailGenius AI")
        self.assertIn("5 minutes", sent_params["html"])
        self.assertIn("Security warning", sent_params["html"])

        otp_match = re.search(r"\b(\d{6})\b", sent_params["text"])
        self.assertIsNotNone(otp_match)
        raw_otp = otp_match.group(1)

        # DB persists provider receipt + purpose + HMAC hash, never plaintext OTP
        otp_record = EmailVerificationOTP.objects.get(email="priya.sharma@gmail.com")
        self.assertEqual(otp_record.purpose, "email_verification_otp")
        self.assertEqual(otp_record.delivery_provider, "resend")
        self.assertEqual(otp_record.provider_message_id, "re_test_email_001")
        self.assertNotIn(raw_otp, otp_record.code_hash)

        # Neither OTP nor Resend API key appears in logs
        joined_logs = "\n".join(captured_logs.output)
        self.assertNotIn(raw_otp, joined_logs)
        self.assertNotIn("re_test_mock_api_key_never_logged", joined_logs)

        # Verify OTP activates account and allows subsequent login
        verify_resp = self.client.post(
            "/api/v1/auth/verify-email/",
            {"email": "priya.sharma@gmail.com", "otp": raw_otp},
            format="json",
        )
        self.assertEqual(verify_resp.status_code, 200)
        self.assertTrue(verify_resp.json()["data"]["user"]["is_email_verified"])
        self.assertTrue(verify_resp.json()["data"]["user"]["is_active"])

        # Already verified resend returns generic 200 without dispatching email
        resend_verified = self.client.post(
            "/api/v1/auth/resend-otp/",
            {"email": "priya.sharma@gmail.com"},
            format="json",
        )
        self.assertEqual(resend_verified.status_code, 200)
        self.assertEqual(len(captured_calls), 1)

    def test_resend_domain_error_rolls_back_registration_cleanly(self):
        class _ForbiddenError(Exception):
            code = 403

        captured_calls = []
        mock_resend = self._build_mock_resend(
            captured_calls,
            side_effect=_ForbiddenError("Sender domain is not verified in Resend"),
        )
        with _patch_resend_import(mock_resend):
            resp = self.client.post(
                "/api/v1/auth/register/",
                {
                    "full_name": "Domain Failure",
                    "email": "domain.fail@gmail.com",
                    "password": STRONG_PASSWORD,
                    "confirm_password": STRONG_PASSWORD,
                    "terms_accepted": True,
                },
                format="json",
            )

        self.assertEqual(resp.status_code, 503)
        self.assertEqual(resp.json()["errors"]["code"], "EMAIL_SENDER_DOMAIN_INVALID")
        self.assertFalse(User.objects.filter(email="domain.fail@gmail.com").exists())
        self.assertEqual(EmailVerificationOTP.objects.count(), 0)

    def test_otp_purpose_isolation_blocks_cross_purpose_verification(self):
        captured_calls = []
        mock_resend = self._build_mock_resend(captured_calls)

        with _patch_resend_import(mock_resend):
            reg_resp = self.client.post(
                "/api/v1/auth/register/",
                {
                    "full_name": "Scope Check",
                    "email": "scope.check@gmail.com",
                    "password": STRONG_PASSWORD,
                    "confirm_password": STRONG_PASSWORD,
                    "terms_accepted": True,
                },
                format="json",
            )
        self.assertEqual(reg_resp.status_code, 201)
        raw_otp = re.search(r"\b(\d{6})\b", captured_calls[0]["params"]["text"]).group(1)

        # Mutate stored purpose to another flow; registration verifier must reject it
        EmailVerificationOTP.objects.filter(email="scope.check@gmail.com").update(
            purpose="password_reset_otp"
        )
        verify_resp = self.client.post(
            "/api/v1/auth/verify-email/",
            {"email": "scope.check@gmail.com", "otp": raw_otp},
            format="json",
        )
        self.assertEqual(verify_resp.status_code, 400)
        self.assertEqual(verify_resp.json()["errors"]["code"], "OTP_INVALID")

    @override_settings(
        REST_FRAMEWORK={
            **settings.REST_FRAMEWORK,
            "DEFAULT_THROTTLE_RATES": {
                **settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"],
                "auth_otp_verify": "100/min",
                "auth_otp_verify_email": "2/min",
            },
        }
    )
    def test_per_email_otp_verify_rate_limit_triggers_429(self):
        for _ in range(2):
            resp = self.client.post(
                "/api/v1/auth/verify-email/",
                {"email": "throttled@gmail.com", "otp": "123456"},
                format="json",
            )
            self.assertEqual(resp.status_code, 400)

        throttled = self.client.post(
            "/api/v1/auth/verify-email/",
            {"email": "throttled@gmail.com", "otp": "123456"},
            format="json",
        )
        self.assertEqual(throttled.status_code, 429)
        self.assertEqual(throttled.json()["errors"]["code"], "RATE_LIMITED")


@override_settings(
    EMAIL_PROVIDER="resend",
    RESEND_API_KEY="re_test_mock_api_key_never_logged",
    RESEND_FROM_EMAIL="MailGenius AI <verify@mailgenius.test>",
    OTP_EXPIRY_MINUTES=5,
    OTP_MAX_ATTEMPTS=5,
    OTP_RESEND_COOLDOWN_SECONDS=60,
    OTP_TEST_MODE=True,
    OTP_TEST_EMAIL="dummy280805@gmail.com",
    OTP_TEST_RESEND_COOLDOWN_SECONDS=5,
    IS_PRODUCTION_ENV=False,
    REST_FRAMEWORK=RELAXED_THROTTLES,
)
class DedicatedTestGmailRepeatRegistrationTests(TestCase):
    """Verify repeat registration, fresh Resend OTPs, no duplicates, and production safety."""

    TEST_GMAIL = "dummy280805@gmail.com"

    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def _build_mock_resend(self, captured_calls, *, side_effect=None):
        import types

        mod = types.ModuleType("resend")
        mod.api_key = ""

        class _RequestsClient:
            def __init__(self, timeout=10):
                self.timeout = timeout

        class _Emails:
            @staticmethod
            def send(params, options=None):
                call_index = len(captured_calls) + 1
                captured_calls.append(
                    {
                        "api_key": mod.api_key,
                        "params": params,
                        "options": options,
                    }
                )
                if side_effect is not None:
                    raise side_effect
                return {"id": f"re_repeat_msg_{call_index:03d}"}

        mod.RequestsClient = _RequestsClient
        mod.default_http_client = _RequestsClient(timeout=30)
        mod.Emails = _Emails
        return mod

    def _extract_otp(self, call_record):
        match = re.search(r"\b(\d{6})\b", call_record["params"]["text"])
        self.assertIsNotNone(match)
        return match.group(1)

    def test_repeat_registration_for_dedicated_test_gmail_reuses_account_and_invalidates_old_otps(self):
        captured_calls = []
        mock_resend = self._build_mock_resend(captured_calls)

        with _patch_resend_import(mock_resend):
            # 1 & 2. First registration with dummy280805@gmail.com -> 201 + Resend email accepted
            first_reg = self.client.post(
                "/api/v1/auth/register/",
                {
                    "full_name": "Dedicated Tester",
                    "email": self.TEST_GMAIL,
                    "password": STRONG_PASSWORD,
                    "confirm_password": STRONG_PASSWORD,
                    "terms_accepted": True,
                },
                format="json",
            )
            self.assertEqual(first_reg.status_code, 201)
            self.assertEqual(len(captured_calls), 1)
            self.assertEqual(captured_calls[0]["params"]["to"], [self.TEST_GMAIL])
            otp_1 = self._extract_otp(captured_calls[0])

            # 3. Verify first OTP -> account becomes verified & active
            verify_1 = self.client.post(
                "/api/v1/auth/verify-email/",
                {"email": self.TEST_GMAIL, "otp": otp_1},
                format="json",
            )
            self.assertEqual(verify_1.status_code, 200)
            self.assertTrue(verify_1.json()["data"]["user"]["is_email_verified"])
            user = User.objects.get(email=self.TEST_GMAIL)
            original_password_hash = user.password
            original_verified_at = user.email_verified_at
            original_first_name = user.first_name

            # 4 & 5. Register again with same Gmail (even with different input password/name)
            second_reg = self.client.post(
                "/api/v1/auth/register/",
                {
                    "full_name": "Different Name Attempt",
                    "email": "DUMMY280805@gmail.com",
                    "password": NEW_STRONG_PASSWORD,
                    "confirm_password": NEW_STRONG_PASSWORD,
                    "terms_accepted": True,
                },
                format="json",
            )
            self.assertEqual(second_reg.status_code, 200)
            self.assertEqual(len(captured_calls), 2)
            otp_2 = self._extract_otp(captured_calls[1])

            # Confirm NO duplicate user records and existing verified account data preserved
            self.assertEqual(User.objects.filter(email=self.TEST_GMAIL).count(), 1)
            user.refresh_from_db()
            self.assertTrue(user.is_email_verified)
            self.assertTrue(user.is_active)
            self.assertEqual(user.password, original_password_hash)
            self.assertEqual(user.email_verified_at, original_verified_at)
            self.assertEqual(user.first_name, original_first_name)

            # Confirm Resend message ID tracked on latest OTP
            latest_record = EmailVerificationOTP.objects.filter(user=user).order_by("-created_at").first()
            self.assertEqual(latest_record.delivery_provider, "resend")
            self.assertEqual(latest_record.provider_message_id, "re_repeat_msg_002")

            # 7. Older OTP #1 cannot be reused
            if otp_1 != otp_2:
                stale_verify = self.client.post(
                    "/api/v1/auth/verify-email/",
                    {"email": self.TEST_GMAIL, "otp": otp_1},
                    format="json",
                )
                self.assertEqual(stale_verify.status_code, 400)

            # 6. Latest OTP #2 verifies cleanly and mints JWT cookies
            verify_2 = self.client.post(
                "/api/v1/auth/verify-email/",
                {"email": self.TEST_GMAIL, "otp": otp_2},
                format="json",
            )
            self.assertEqual(verify_2.status_code, 200)
            self.assertIn(settings.AUTH_ACCESS_COOKIE_NAME, verify_2.cookies)

            # 8. Repeat registration 3 more times in a row without creating duplicate users
            for _ in range(3):
                repeat_resp = self.client.post(
                    "/api/v1/auth/register/",
                    {
                        "full_name": "Dedicated Tester",
                        "email": self.TEST_GMAIL,
                        "password": STRONG_PASSWORD,
                        "confirm_password": STRONG_PASSWORD,
                        "terms_accepted": True,
                    },
                    format="json",
                )
                self.assertEqual(repeat_resp.status_code, 200)

            self.assertEqual(User.objects.filter(email=self.TEST_GMAIL).count(), 1)
            self.assertEqual(len(captured_calls), 5)

            # Only the newest OTP (#5) is active; #3 and #4 were invalidated
            otp_4 = self._extract_otp(captured_calls[3])
            otp_5 = self._extract_otp(captured_calls[4])
            if otp_4 != otp_5:
                old_unused = self.client.post(
                    "/api/v1/auth/verify-email/",
                    {"email": self.TEST_GMAIL, "otp": otp_4},
                    format="json",
                )
                self.assertEqual(old_unused.status_code, 400)

            final_verify = self.client.post(
                "/api/v1/auth/verify-email/",
                {"email": self.TEST_GMAIL, "otp": otp_5},
                format="json",
            )
            self.assertEqual(final_verify.status_code, 200)

    def test_normal_users_cannot_bypass_duplicate_registration_even_when_test_mode_enabled(self):
        captured_calls = []
        mock_resend = self._build_mock_resend(captured_calls)

        with _patch_resend_import(mock_resend):
            first = self.client.post(
                "/api/v1/auth/register/",
                {
                    "full_name": "Regular User",
                    "email": "regular.user@gmail.com",
                    "password": STRONG_PASSWORD,
                    "confirm_password": STRONG_PASSWORD,
                    "terms_accepted": True,
                },
                format="json",
            )
            self.assertEqual(first.status_code, 201)

            duplicate = self.client.post(
                "/api/v1/auth/register/",
                {
                    "full_name": "Regular User",
                    "email": "regular.user@gmail.com",
                    "password": STRONG_PASSWORD,
                    "confirm_password": STRONG_PASSWORD,
                    "terms_accepted": True,
                },
                format="json",
            )
            self.assertEqual(duplicate.status_code, 409)
            self.assertEqual(duplicate.json()["errors"]["email"][0], "An account with this email address already exists.")
            self.assertEqual(len(captured_calls), 1)

    @override_settings(IS_PRODUCTION_ENV=True)
    def test_production_environment_unconditionally_disables_repeat_registration_exception(self):
        captured_calls = []
        mock_resend = self._build_mock_resend(captured_calls)

        with _patch_resend_import(mock_resend):
            first = self.client.post(
                "/api/v1/auth/register/",
                {
                    "full_name": "Prod Guard",
                    "email": self.TEST_GMAIL,
                    "password": STRONG_PASSWORD,
                    "confirm_password": STRONG_PASSWORD,
                    "terms_accepted": True,
                },
                format="json",
            )
            self.assertEqual(first.status_code, 201)

            second = self.client.post(
                "/api/v1/auth/register/",
                {
                    "full_name": "Prod Guard",
                    "email": self.TEST_GMAIL,
                    "password": STRONG_PASSWORD,
                    "confirm_password": STRONG_PASSWORD,
                    "terms_accepted": True,
                },
                format="json",
            )
            self.assertEqual(second.status_code, 409)
            self.assertEqual(len(captured_calls), 1)

    def test_resend_failure_on_repeat_registration_preserves_verified_account_and_returns_error(self):
        captured_calls = []
        ok_resend = self._build_mock_resend(captured_calls)
        failing_resend = self._build_mock_resend(
            captured_calls,
            side_effect=TimeoutError("Resend API timed out"),
        )

        with _patch_resend_import(ok_resend):
            reg = self.client.post(
                "/api/v1/auth/register/",
                {
                    "full_name": "Failure Test",
                    "email": self.TEST_GMAIL,
                    "password": STRONG_PASSWORD,
                    "confirm_password": STRONG_PASSWORD,
                    "terms_accepted": True,
                },
                format="json",
            )
            self.assertEqual(reg.status_code, 201)
            otp_1 = self._extract_otp(captured_calls[0])
            verify = self.client.post(
                "/api/v1/auth/verify-email/",
                {"email": self.TEST_GMAIL, "otp": otp_1},
                format="json",
            )
            self.assertEqual(verify.status_code, 200)

        with _patch_resend_import(failing_resend):
            failed_repeat = self.client.post(
                "/api/v1/auth/register/",
                {
                    "full_name": "Failure Test",
                    "email": self.TEST_GMAIL,
                    "password": STRONG_PASSWORD,
                    "confirm_password": STRONG_PASSWORD,
                    "terms_accepted": True,
                },
                format="json",
            )

        self.assertEqual(failed_repeat.status_code, 503)
        self.assertFalse(failed_repeat.json()["success"])
        self.assertEqual(failed_repeat.json()["errors"]["code"], "EMAIL_DELIVERY_TIMEOUT")
        # Verified account remains intact and uncorrupted
        user = User.objects.get(email=self.TEST_GMAIL)
        self.assertTrue(user.is_email_verified)
        self.assertTrue(user.is_active)
        self.assertEqual(EmailVerificationOTP.objects.filter(user=user).count(), 1)


@override_settings(
    EMAIL_PROVIDER="smtp",
    EMAIL_BACKEND="django.core.mail.backends.smtp.EmailBackend",
    EMAIL_HOST="smtp.gmail.com",
    EMAIL_PORT=587,
    EMAIL_USE_TLS=True,
    EMAIL_USE_SSL=False,
    EMAIL_HOST_USER="noreply.mailgenius@gmail.com",
    EMAIL_HOST_PASSWORD="mock-gmail-app-password-secret",
    DEFAULT_FROM_EMAIL="MailGenius AI <noreply.mailgenius@gmail.com>",
    EMAIL_TIMEOUT=20,
    RESEND_API_KEY="re_ignored_when_smtp_active",
    OTP_EXPIRY_MINUTES=5,
    OTP_MAX_ATTEMPTS=5,
    OTP_RESEND_COOLDOWN_SECONDS=60,
    OTP_TEST_MODE=True,
    OTP_TEST_EMAIL="dummy280805@gmail.com",
    IS_PRODUCTION_ENV=False,
    REST_FRAMEWORK=RELAXED_THROTTLES,
)
class GmailSMTPOTPIntegrationTests(TestCase):
    """End-to-end Django API tests verifying Gmail SMTP OTP delivery, error rollback, and repeat testing."""

    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def test_smtp_registration_calls_send_mail_without_resend_or_console_and_verifies_otp(self):
        captured_calls = []

        def _fake_send_mail(**kwargs):
            captured_calls.append(kwargs)
            return 1

        with patch(
            "apps.accounts.services.email_service.get_connection",
            return_value=object(),
        ) as mock_get_conn, patch(
            "apps.accounts.services.email_service.send_mail",
            side_effect=_fake_send_mail,
        ), patch(
            "apps.accounts.services.email_service._send_via_resend",
        ) as mock_resend, self.assertLogs("mailgenius.accounts", level="INFO") as captured_logs:
            reg_resp = self.client.post(
                "/api/v1/auth/register/",
                {
                    "full_name": "SMTP Tester",
                    "email": "dummy280805@gmail.com",
                    "password": STRONG_PASSWORD,
                    "confirm_password": STRONG_PASSWORD,
                    "terms_accepted": True,
                },
                format="json",
            )

        self.assertEqual(reg_resp.status_code, 201)
        mock_resend.assert_not_called()
        mock_get_conn.assert_called_once()
        conn_kwargs = mock_get_conn.call_args.kwargs
        self.assertEqual(conn_kwargs["backend"], "django.core.mail.backends.smtp.EmailBackend")
        self.assertEqual(conn_kwargs["host"], "smtp.gmail.com")
        self.assertEqual(conn_kwargs["port"], 587)
        self.assertTrue(conn_kwargs["use_tls"])
        self.assertFalse(conn_kwargs["use_ssl"])
        self.assertEqual(conn_kwargs["timeout"], 20)

        self.assertEqual(len(captured_calls), 1)
        self.assertEqual(captured_calls[0]["recipient_list"], ["dummy280805@gmail.com"])
        self.assertFalse(captured_calls[0]["fail_silently"])

        otp_code = re.search(r"\b(\d{6})\b", captured_calls[0]["message"]).group(1)
        otp_record = EmailVerificationOTP.objects.get(email="dummy280805@gmail.com")
        self.assertEqual(otp_record.delivery_provider, "smtp")
        self.assertNotIn(otp_code, otp_record.code_hash)

        # Neither OTP nor Gmail App Password may appear in logs
        joined_logs = "\n".join(captured_logs.output)
        self.assertNotIn(otp_code, joined_logs)
        self.assertNotIn("mock-gmail-app-password-secret", joined_logs)

        # Verify OTP activates account cleanly
        verify_resp = self.client.post(
            "/api/v1/auth/verify-email/",
            {"email": "dummy280805@gmail.com", "otp": otp_code},
            format="json",
        )
        self.assertEqual(verify_resp.status_code, 200)
        self.assertTrue(verify_resp.json()["data"]["user"]["is_email_verified"])

        # Repeat registration with designated test Gmail sends fresh SMTP OTP without duplicate users
        with patch(
            "apps.accounts.services.email_service.get_connection",
            return_value=object(),
        ), patch(
            "apps.accounts.services.email_service.send_mail",
            side_effect=_fake_send_mail,
        ):
            repeat_resp = self.client.post(
                "/api/v1/auth/register/",
                {
                    "full_name": "SMTP Tester",
                    "email": "dummy280805@gmail.com",
                    "password": STRONG_PASSWORD,
                    "confirm_password": STRONG_PASSWORD,
                    "terms_accepted": True,
                },
                format="json",
            )
        self.assertEqual(repeat_resp.status_code, 200)
        self.assertEqual(User.objects.filter(email="dummy280805@gmail.com").count(), 1)
        self.assertEqual(len(captured_calls), 2)

    def test_smtp_auth_error_and_timeout_roll_back_registration_without_false_success(self):
        import smtplib

        for exc, expected_code in (
            (
                smtplib.SMTPAuthenticationError(
                    535, b"Bad credentials mock-gmail-app-password-secret"
                ),
                "EMAIL_PROVIDER_AUTH_ERROR",
            ),
            (TimeoutError("timed out"), "EMAIL_DELIVERY_TIMEOUT"),
        ):
            email = f"fail.{expected_code.lower()}@gmail.com"
            with self.subTest(expected_code=expected_code):
                with patch(
                    "apps.accounts.services.email_service.get_connection",
                    return_value=object(),
                ), patch(
                    "apps.accounts.services.email_service.send_mail",
                    side_effect=exc,
                ):
                    resp = self.client.post(
                        "/api/v1/auth/register/",
                        {
                            "full_name": "Rollback User",
                            "email": email,
                            "password": STRONG_PASSWORD,
                            "confirm_password": STRONG_PASSWORD,
                            "terms_accepted": True,
                        },
                        format="json",
                    )
                self.assertEqual(resp.status_code, 503)
                body = resp.json()
                self.assertFalse(body["success"])
                self.assertEqual(body["errors"]["code"], expected_code)
                self.assertNotIn("mock-gmail-app-password-secret", str(body))
                self.assertFalse(User.objects.filter(email=email).exists())
                self.assertFalse(EmailVerificationOTP.objects.filter(email=email).exists())


@override_settings(
    DEMO_ACCOUNT_ENABLED=True,
    DEMO_LOGIN_ENABLED=True,
    DEMO_USER_EMAIL="demo@mailgenius.ai",
    DEMO_USER_PASSWORD="",
    DEMO_ACCOUNT_FULL_NAME="Maya Lin",
    CORS_ALLOWED_ORIGINS=["https://example.github.io"],
    CSRF_TRUSTED_ORIGINS=["https://example.github.io"],
    REST_FRAMEWORK=RELAXED_THROTTLES,
)
class ProductionDemoLoginAndCORSIntegrationTests(TestCase):
    """Verify real zero-config backend demo login, JWT cookie persistence, refresh, isolation, and CORS."""

    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def test_zero_config_demo_login_provisions_isolated_user_and_persists_across_me_and_refresh(self):
        # 1. Config endpoint reports enabled & ready without exposing credentials
        cfg = self.client.get("/api/v1/auth/demo-config/")
        self.assertEqual(cfg.status_code, 200)
        cfg_data = cfg.json()["data"]
        self.assertTrue(cfg_data["enabled"])
        self.assertTrue(cfg_data["account_ready"])
        self.assertNotIn("email", cfg_data)
        self.assertNotIn("password", cfg_data)

        # 2. First demo login auto-provisions the isolated demo user & sets HttpOnly JWT cookies
        res1 = self.client.post("/api/v1/auth/demo-login/", {}, format="json")
        self.assertEqual(res1.status_code, 200)
        body1 = res1.json()["data"]
        self.assertEqual(body1["user"]["email"], "demo@mailgenius.ai")
        self.assertTrue(body1["is_demo_session"])
        self.assertTrue(body1["user"]["is_email_verified"])
        self.assertFalse(body1["user"]["is_staff"])
        self.assertTrue(body1.get("csrf_token"))
        self.assertIn("mg_access_token", res1.cookies)
        self.assertIn("mg_refresh_token", res1.cookies)
        self.assertTrue(res1.cookies["mg_access_token"]["httponly"])
        self.assertTrue(res1.cookies["mg_refresh_token"]["httponly"])

        # 3. Demo account cannot be entered via password login when DEMO_USER_PASSWORD is empty
        demo_user = User.objects.get(email="demo@mailgenius.ai")
        self.assertFalse(demo_user.has_usable_password())
        pw_login = APIClient().post(
            "/api/v1/auth/login/",
            {"email": "demo@mailgenius.ai", "password": STRONG_PASSWORD},
            format="json",
        )
        self.assertEqual(pw_login.status_code, 401)

        # 4. Authenticated /auth/me/ succeeds (simulates page refresh with HttpOnly cookie)
        me_res = self.client.get("/api/v1/auth/me/")
        self.assertEqual(me_res.status_code, 200)
        self.assertEqual(me_res.json()["data"]["user"]["email"], "demo@mailgenius.ai")
        csrf_token = me_res.json()["data"]["csrf_token"]
        self.assertTrue(csrf_token)

        # 5. Token refresh rotates JWT cookies cleanly when X-CSRFToken is provided
        refresh_res = self.client.post(
            "/api/v1/auth/refresh/",
            {},
            format="json",
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        self.assertEqual(refresh_res.status_code, 200)
        self.assertIn("mg_access_token", refresh_res.cookies)
        self.assertIn("mg_refresh_token", refresh_res.cookies)

        # 6. Repeated demo login is idempotent and never creates duplicate user records
        res2 = APIClient().post("/api/v1/auth/demo-login/", {}, format="json")
        self.assertEqual(res2.status_code, 200)
        self.assertEqual(User.objects.filter(email="demo@mailgenius.ai").count(), 1)

    def test_demo_login_does_not_affect_normal_user_authentication_or_verification(self):
        normal_user = User.objects.create_user(
            email="real.customer@example.com",
            password=STRONG_PASSWORD,
            first_name="Real",
            last_name="Customer",
            is_active=True,
            is_email_verified=False,
        )

        # Demo login succeeds without touching normal_user
        demo_res = self.client.post("/api/v1/auth/demo-login/", {}, format="json")
        self.assertEqual(demo_res.status_code, 200)
        normal_user.refresh_from_db()
        self.assertFalse(normal_user.is_email_verified)

        # Normal unverified user still cannot bypass OTP verification via standard login
        normal_login = APIClient().post(
            "/api/v1/auth/login/",
            {"email": "real.customer@example.com", "password": STRONG_PASSWORD},
            format="json",
        )
        self.assertEqual(normal_login.status_code, 403)
        self.assertEqual(normal_login.json()["errors"]["code"], "EMAIL_NOT_VERIFIED")

    def test_cors_headers_allow_configured_origin_with_credentials_and_reject_unknown_origin(self):
        allowed_preflight = self.client.options(
            "/api/v1/auth/demo-login/",
            HTTP_ORIGIN="https://example.github.io",
            HTTP_ACCESS_CONTROL_REQUEST_METHOD="POST",
            HTTP_ACCESS_CONTROL_REQUEST_HEADERS="content-type,x-csrftoken",
        )
        self.assertEqual(allowed_preflight.status_code, 200)
        self.assertEqual(
            allowed_preflight.headers.get("Access-Control-Allow-Origin"),
            "https://example.github.io",
        )
        self.assertEqual(
            allowed_preflight.headers.get("Access-Control-Allow-Credentials"),
            "true",
        )

        blocked_preflight = self.client.options(
            "/api/v1/auth/demo-login/",
            HTTP_ORIGIN="https://evil.attacker.test",
            HTTP_ACCESS_CONTROL_REQUEST_METHOD="POST",
        )
        self.assertIsNone(blocked_preflight.headers.get("Access-Control-Allow-Origin"))


@override_settings(**TEST_EMAIL_SETTINGS, REST_FRAMEWORK=RELAXED_THROTTLES)
class SecurityAuditHardeningIntegrationTests(TestCase):
    """Verify suspended/deleted accounts are rejected on login, refresh, and reset, and nested audit secrets are stripped."""

    def setUp(self):
        cache.clear()
        mail.outbox.clear()
        self.client = APIClient()

    def test_suspended_or_deleted_user_with_stale_is_active_cannot_login_refresh_or_reset(self):
        from apps.accounts.services.token_service import issue_token_pair

        user = User.objects.create_user(
            email="stale-suspended@example.com",
            password=STRONG_PASSWORD,
            is_active=True,
            is_email_verified=True,
            email_verified_at=timezone.now(),
        )
        _, refresh_token, _ = issue_token_pair(user, remember_me=False)

        # Simulate stale is_active=True with suspended_at populated
        User.objects.filter(pk=user.pk).update(suspended_at=timezone.now())

        login_resp = self.client.post(
            "/api/v1/auth/login/",
            {"email": "stale-suspended@example.com", "password": STRONG_PASSWORD},
            format="json",
        )
        self.assertEqual(login_resp.status_code, 403)
        self.assertEqual(login_resp.json()["errors"]["code"], "ACCOUNT_SUSPENDED")

        refresh_client = APIClient()
        refresh_client.cookies[settings.AUTH_REFRESH_COOKIE_NAME] = refresh_token
        self.assertEqual(refresh_client.post("/api/v1/auth/refresh/").status_code, 401)

        # Soft-deleted account with stale is_active=True is also blocked on login & password reset
        User.objects.filter(pk=user.pk).update(suspended_at=None, deleted_at=timezone.now())
        deleted_login = self.client.post(
            "/api/v1/auth/login/",
            {"email": "stale-suspended@example.com", "password": STRONG_PASSWORD},
            format="json",
        )
        self.assertEqual(deleted_login.status_code, 403)
        self.assertEqual(deleted_login.json()["errors"]["code"], "ACCOUNT_DELETED")

        reset_req = self.client.post(
            "/api/v1/auth/password-reset/request/",
            {"email": "stale-suspended@example.com"},
            format="json",
        )
        self.assertEqual(reset_req.status_code, 200)
        self.assertEqual(len(mail.outbox), 0)

    def test_audit_service_strips_nested_secrets_before_persisting(self):
        from apps.accounts.constants import AuditAction
        from apps.accounts.services.audit_service import record_audit_event

        user = User.objects.create_user(
            email="audit-nested@example.com",
            password=STRONG_PASSWORD,
            is_active=True,
            is_email_verified=True,
        )
        entry = record_audit_event(
            user=user,
            action=AuditAction.PROFILE_UPDATED,
            metadata={
                "source": "settings",
                "nested": {"refresh_token": "leak_123", "field": "timezone"},
                "items": [{"api_key": "leak_456", "name": "ok"}],
            },
        )
        self.assertEqual(entry.metadata["source"], "settings")
        self.assertEqual(entry.metadata["nested"], {"field": "timezone"})
        self.assertEqual(entry.metadata["items"], [{"name": "ok"}])


@override_settings(
    AUTH_COOKIE_SAMESITE="None",
    AUTH_COOKIE_SECURE=True,
    SESSION_COOKIE_SAMESITE="None",
    SESSION_COOKIE_SECURE=True,
    CSRF_COOKIE_SAMESITE="None",
    CSRF_COOKIE_SECURE=True,
    CSRF_COOKIE_HTTPONLY=False,
    CSRF_COOKIE_PATH="/",
    CORS_ALLOW_CREDENTIALS=True,
    CORS_ALLOWED_ORIGINS=["https://dhanushnayee.github.io"],
    CSRF_TRUSTED_ORIGINS=["https://dhanushnayee.github.io"],
    DEMO_ACCOUNT_ENABLED=True,
    DEMO_LOGIN_ENABLED=True,
    DEMO_USER_EMAIL="demo@mailgenius.ai",
    DEMO_USER_PASSWORD="",
    REST_FRAMEWORK=RELAXED_THROTTLES,
    **TEST_EMAIL_SETTINGS,
)
class CrossSiteProductionCookieAuthRegressionTests(TestCase):
    """Regression suite for GitHub Pages -> Render cross-site HTTPS cookie persistence."""

    FRONTEND_ORIGIN = "https://dhanushnayee.github.io"
    FRONTEND_REFERER = "https://dhanushnayee.github.io/"

    def setUp(self):
        cache.clear()
        self.client = APIClient(enforce_csrf_checks=True)

    def _assert_cross_site_cookie_attrs(self, cookies):
        self.assertIn("mg_access_token", cookies)
        self.assertIn("mg_refresh_token", cookies)
        self.assertIn("csrftoken", cookies)

        access_cookie = cookies["mg_access_token"]
        self.assertEqual(access_cookie["samesite"], "None")
        self.assertTrue(access_cookie["secure"])
        self.assertTrue(access_cookie["httponly"])
        self.assertEqual(access_cookie["path"], "/")

        refresh_cookie = cookies["mg_refresh_token"]
        self.assertEqual(refresh_cookie["samesite"], "None")
        self.assertTrue(refresh_cookie["secure"])
        self.assertTrue(refresh_cookie["httponly"])
        self.assertEqual(refresh_cookie["path"], "/api/v1/auth/")

        csrf_cookie = cookies["csrftoken"]
        self.assertEqual(csrf_cookie["samesite"], "None")
        self.assertTrue(csrf_cookie["secure"])
        self.assertFalse(csrf_cookie["httponly"])
        self.assertEqual(csrf_cookie["path"], "/")

    def test_cross_site_demo_login_persists_me_profile_preferences_refresh_csrf_and_logout(self):
        # Unauthenticated clients cannot access protected endpoints
        for protected_url in (
            "/api/v1/auth/me/",
            "/api/v1/profile/",
            "/api/v1/preferences/",
        ):
            unauth_res = self.client.get(
                protected_url,
                secure=True,
                HTTP_ORIGIN=self.FRONTEND_ORIGIN,
            )
            self.assertEqual(unauth_res.status_code, 401)

        # Demo login returns 200 and sets SameSite=None; Secure cookies with exact paths
        login_res = self.client.post(
            "/api/v1/auth/demo-login/",
            {},
            format="json",
            secure=True,
            HTTP_ORIGIN=self.FRONTEND_ORIGIN,
            HTTP_REFERER=self.FRONTEND_REFERER,
        )
        self.assertEqual(login_res.status_code, 200)
        self.assertEqual(
            login_res.headers.get("Access-Control-Allow-Origin"),
            self.FRONTEND_ORIGIN,
        )
        self.assertEqual(
            login_res.headers.get("Access-Control-Allow-Credentials"),
            "true",
        )
        self._assert_cross_site_cookie_attrs(login_res.cookies)
        csrf_token = login_res.json()["data"]["csrf_token"]
        self.assertTrue(csrf_token)

        # Authenticated /me/, /profile/, and /preferences/ succeed over cross-site HTTPS
        me_res = self.client.get(
            "/api/v1/auth/me/",
            secure=True,
            HTTP_ORIGIN=self.FRONTEND_ORIGIN,
        )
        self.assertEqual(me_res.status_code, 200)
        self.assertEqual(me_res.json()["data"]["user"]["email"], "demo@mailgenius.ai")

        profile_res = self.client.get(
            "/api/v1/profile/",
            secure=True,
            HTTP_ORIGIN=self.FRONTEND_ORIGIN,
        )
        self.assertEqual(profile_res.status_code, 200)

        prefs_res = self.client.get(
            "/api/v1/preferences/",
            secure=True,
            HTTP_ORIGIN=self.FRONTEND_ORIGIN,
        )
        self.assertEqual(prefs_res.status_code, 200)

        # CSRF protection remains strictly enforced on unsafe cookie-backed requests
        csrf_rejected = self.client.patch(
            "/api/v1/preferences/",
            {"default_email_tone": "casual"},
            format="json",
            secure=True,
            HTTP_ORIGIN=self.FRONTEND_ORIGIN,
            HTTP_REFERER=self.FRONTEND_REFERER,
        )
        self.assertEqual(csrf_rejected.status_code, 403)

        refresh_without_csrf = self.client.post(
            "/api/v1/auth/refresh/",
            {},
            format="json",
            secure=True,
            HTTP_ORIGIN=self.FRONTEND_ORIGIN,
            HTTP_REFERER=self.FRONTEND_REFERER,
        )
        self.assertEqual(refresh_without_csrf.status_code, 403)

        # Simulate expired access token while refresh cookie remains valid -> refresh rotates cookies
        self.client.cookies["mg_access_token"] = "expired.jwt.token"
        expired_me = self.client.get(
            "/api/v1/auth/me/",
            secure=True,
            HTTP_ORIGIN=self.FRONTEND_ORIGIN,
        )
        self.assertEqual(expired_me.status_code, 401)

        refresh_res = self.client.post(
            "/api/v1/auth/refresh/",
            {},
            format="json",
            secure=True,
            HTTP_ORIGIN=self.FRONTEND_ORIGIN,
            HTTP_REFERER=self.FRONTEND_REFERER,
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        self.assertEqual(refresh_res.status_code, 200)
        self._assert_cross_site_cookie_attrs(refresh_res.cookies)
        rotated_csrf = refresh_res.json()["data"]["csrf_token"]

        me_after_refresh = self.client.get(
            "/api/v1/auth/me/",
            secure=True,
            HTTP_ORIGIN=self.FRONTEND_ORIGIN,
        )
        self.assertEqual(me_after_refresh.status_code, 200)

        # Logout clears auth cookies with matching cross-site SameSite=None and paths
        logout_res = self.client.post(
            "/api/v1/auth/logout/",
            {},
            format="json",
            secure=True,
            HTTP_ORIGIN=self.FRONTEND_ORIGIN,
            HTTP_REFERER=self.FRONTEND_REFERER,
            HTTP_X_CSRFTOKEN=rotated_csrf,
        )
        self.assertEqual(logout_res.status_code, 200)
        self.assertEqual(logout_res.cookies["mg_access_token"].value, "")
        self.assertEqual(logout_res.cookies["mg_access_token"]["path"], "/")
        self.assertEqual(logout_res.cookies["mg_access_token"]["samesite"], "None")
        self.assertEqual(logout_res.cookies["mg_refresh_token"].value, "")
        self.assertEqual(logout_res.cookies["mg_refresh_token"]["path"], "/api/v1/auth/")
        self.assertEqual(logout_res.cookies["mg_refresh_token"]["samesite"], "None")

        after_logout = self.client.get(
            "/api/v1/auth/me/",
            secure=True,
            HTTP_ORIGIN=self.FRONTEND_ORIGIN,
        )
        self.assertEqual(after_logout.status_code, 401)

    def test_cross_site_normal_email_password_login_preserves_session_and_cookies(self):
        User.objects.create_user(
            email="verified.prod@example.com",
            password=STRONG_PASSWORD,
            first_name="Verified",
            last_name="User",
            is_active=True,
            is_email_verified=True,
            email_verified_at=timezone.now(),
        )

        login_res = self.client.post(
            "/api/v1/auth/login/",
            {
                "email": "verified.prod@example.com",
                "password": STRONG_PASSWORD,
                "remember_me": True,
            },
            format="json",
            secure=True,
            HTTP_ORIGIN=self.FRONTEND_ORIGIN,
            HTTP_REFERER=self.FRONTEND_REFERER,
        )
        self.assertEqual(login_res.status_code, 200)
        self._assert_cross_site_cookie_attrs(login_res.cookies)

        self.assertEqual(
            self.client.get(
                "/api/v1/auth/me/",
                secure=True,
                HTTP_ORIGIN=self.FRONTEND_ORIGIN,
            ).status_code,
            200,
        )
        self.assertEqual(
            self.client.get(
                "/api/v1/profile/",
                secure=True,
                HTTP_ORIGIN=self.FRONTEND_ORIGIN,
            ).status_code,
            200,
        )
        self.assertEqual(
            self.client.get(
                "/api/v1/preferences/",
                secure=True,
                HTTP_ORIGIN=self.FRONTEND_ORIGIN,
            ).status_code,
            200,
        )


@override_settings(
    AUTH_COOKIE_SAMESITE="Lax",
    AUTH_COOKIE_SECURE=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=True,
    CSRF_COOKIE_SAMESITE="Lax",
    CSRF_COOKIE_SECURE=True,
    CSRF_COOKIE_HTTPONLY=False,
    CSRF_COOKIE_PATH="/",
    CORS_ALLOW_CREDENTIALS=True,
    CORS_ALLOWED_ORIGINS=["https://mailgenius-ai-ue8o.onrender.com"],
    CSRF_TRUSTED_ORIGINS=["https://mailgenius-ai-ue8o.onrender.com"],
    ALLOWED_HOSTS=["mailgenius-ai-ue8o.onrender.com", "testserver", "localhost"],
    DEMO_ACCOUNT_ENABLED=True,
    DEMO_LOGIN_ENABLED=True,
    DEMO_USER_EMAIL="demo@mailgenius.ai",
    DEMO_USER_PASSWORD="",
    REST_FRAMEWORK=RELAXED_THROTTLES,
    **TEST_EMAIL_SETTINGS,
)
class SingleDomainCookieSessionPersistenceTests(TestCase):
    """Verify same-origin Render deployment auth flow: demo-config, demo & normal login, reload, refresh, logout."""

    SAME_ORIGIN = "https://mailgenius-ai-ue8o.onrender.com"
    SAME_REFERER = "https://mailgenius-ai-ue8o.onrender.com/login"
    SAME_HOST = "mailgenius-ai-ue8o.onrender.com"

    def setUp(self):
        cache.clear()
        self.client = APIClient(enforce_csrf_checks=True)

    def _assert_same_origin_cookies(self, cookies):
        for name, expected_path, expected_httponly in (
            ("mg_access_token", "/", True),
            ("mg_refresh_token", "/api/v1/auth/", True),
            ("csrftoken", "/", False),
        ):
            self.assertIn(name, cookies)
            cookie = cookies[name]
            self.assertEqual(cookie["samesite"], "Lax")
            self.assertTrue(cookie["secure"])
            self.assertEqual(bool(cookie["httponly"]), expected_httponly)
            self.assertEqual(cookie["path"], expected_path)

    def test_single_domain_demo_config_login_reload_refresh_and_logout(self):
        # 1. demo-config returns valid JSON 200 (never 404)
        cfg = self.client.get(
            "/api/v1/auth/demo-config/",
            secure=True,
            HTTP_HOST=self.SAME_HOST,
        )
        self.assertEqual(cfg.status_code, 200)
        self.assertTrue(cfg.json()["data"]["enabled"])
        self.assertTrue(cfg.json()["data"]["account_ready"])

        # 2. demo-login returns 200 and issues SameSite=Lax; Secure first-party cookies
        login_res = self.client.post(
            "/api/v1/auth/demo-login/",
            {},
            format="json",
            secure=True,
            HTTP_HOST=self.SAME_HOST,
            HTTP_ORIGIN=self.SAME_ORIGIN,
            HTTP_REFERER=self.SAME_REFERER,
        )
        self.assertEqual(login_res.status_code, 200)
        self._assert_same_origin_cookies(login_res.cookies)
        csrf_token = login_res.json()["data"]["csrf_token"]
        self.assertTrue(csrf_token)

        # 3. Reload simulation: /me/, /profile/, /preferences/ persist with HttpOnly cookies
        for endpoint in ("/api/v1/auth/me/", "/api/v1/profile/", "/api/v1/preferences/"):
            res = self.client.get(
                endpoint,
                secure=True,
                HTTP_HOST=self.SAME_HOST,
                HTTP_ORIGIN=self.SAME_ORIGIN,
            )
            self.assertEqual(res.status_code, 200, f"Reload check failed for {endpoint}")

        # 4. CSRF enforced on refresh
        self.assertEqual(
            self.client.post(
                "/api/v1/auth/refresh/",
                {},
                format="json",
                secure=True,
                HTTP_HOST=self.SAME_HOST,
                HTTP_ORIGIN=self.SAME_ORIGIN,
                HTTP_REFERER=self.SAME_REFERER,
            ).status_code,
            403,
        )

        # 5. Refresh with X-CSRFToken rotates cookies and keeps session valid
        old_refresh = self.client.cookies["mg_refresh_token"].value
        refresh_res = self.client.post(
            "/api/v1/auth/refresh/",
            {},
            format="json",
            secure=True,
            HTTP_HOST=self.SAME_HOST,
            HTTP_ORIGIN=self.SAME_ORIGIN,
            HTTP_REFERER=self.SAME_REFERER,
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        self.assertEqual(refresh_res.status_code, 200)
        self._assert_same_origin_cookies(refresh_res.cookies)
        rotated_csrf = refresh_res.json()["data"]["csrf_token"]

        # Blacklisted previous refresh token cannot be replayed
        replay_client = APIClient()
        replay_client.cookies["mg_refresh_token"] = old_refresh
        replay_client.cookies["csrftoken"] = rotated_csrf
        self.assertEqual(
            replay_client.post(
                "/api/v1/auth/refresh/",
                {},
                format="json",
                secure=True,
                HTTP_HOST=self.SAME_HOST,
                HTTP_ORIGIN=self.SAME_ORIGIN,
                HTTP_REFERER=self.SAME_REFERER,
                HTTP_X_CSRFTOKEN=rotated_csrf,
            ).status_code,
            401,
        )

        # 6. Logout clears cookies (keeping Secure + HttpOnly + SameSite=Lax) and revokes session
        logout_res = self.client.post(
            "/api/v1/auth/logout/",
            {},
            format="json",
            secure=True,
            HTTP_HOST=self.SAME_HOST,
            HTTP_ORIGIN=self.SAME_ORIGIN,
            HTTP_REFERER=self.SAME_REFERER,
            HTTP_X_CSRFTOKEN=rotated_csrf,
        )
        self.assertEqual(logout_res.status_code, 200)
        self.assertEqual(logout_res.cookies["mg_access_token"].value, "")
        self.assertTrue(logout_res.cookies["mg_access_token"]["secure"])
        self.assertTrue(logout_res.cookies["mg_access_token"]["httponly"])
        self.assertEqual(logout_res.cookies["mg_access_token"]["samesite"], "Lax")
        self.assertEqual(logout_res.cookies["mg_refresh_token"].value, "")
        self.assertTrue(logout_res.cookies["mg_refresh_token"]["secure"])
        self.assertTrue(logout_res.cookies["mg_refresh_token"]["httponly"])
        self.assertEqual(logout_res.cookies["mg_refresh_token"]["samesite"], "Lax")

        self.assertEqual(
            self.client.get(
                "/api/v1/auth/me/",
                secure=True,
                HTTP_HOST=self.SAME_HOST,
            ).status_code,
            401,
        )

    def test_single_domain_normal_user_login_reload_refresh_and_logout(self):
        User.objects.create_user(
            email="normal.single@example.com",
            password=STRONG_PASSWORD,
            first_name="Single",
            last_name="Domain",
            is_active=True,
            is_email_verified=True,
            email_verified_at=timezone.now(),
        )

        login_res = self.client.post(
            "/api/v1/auth/login/",
            {
                "email": "normal.single@example.com",
                "password": STRONG_PASSWORD,
                "remember_me": True,
            },
            format="json",
            secure=True,
            HTTP_HOST=self.SAME_HOST,
            HTTP_ORIGIN=self.SAME_ORIGIN,
            HTTP_REFERER=self.SAME_REFERER,
        )
        self.assertEqual(login_res.status_code, 200)
        self._assert_same_origin_cookies(login_res.cookies)
        self.assertTrue(bool(login_res.cookies["mg_refresh_token"]["max-age"]))
        csrf_token = login_res.json()["data"]["csrf_token"]

        me_res = self.client.get(
            "/api/v1/auth/me/",
            secure=True,
            HTTP_HOST=self.SAME_HOST,
            HTTP_ORIGIN=self.SAME_ORIGIN,
        )
        self.assertEqual(me_res.status_code, 200)
        self.assertEqual(me_res.json()["data"]["user"]["email"], "normal.single@example.com")

        refresh_res = self.client.post(
            "/api/v1/auth/refresh/",
            {},
            format="json",
            secure=True,
            HTTP_HOST=self.SAME_HOST,
            HTTP_ORIGIN=self.SAME_ORIGIN,
            HTTP_REFERER=self.SAME_REFERER,
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        self.assertEqual(refresh_res.status_code, 200)
        rotated_csrf = refresh_res.json()["data"]["csrf_token"]

        logout_res = self.client.post(
            "/api/v1/auth/logout/",
            {},
            format="json",
            secure=True,
            HTTP_HOST=self.SAME_HOST,
            HTTP_ORIGIN=self.SAME_ORIGIN,
            HTTP_REFERER=self.SAME_REFERER,
            HTTP_X_CSRFTOKEN=rotated_csrf,
        )
        self.assertEqual(logout_res.status_code, 200)
        self.assertEqual(
            self.client.get("/api/v1/auth/me/", secure=True, HTTP_HOST=self.SAME_HOST).status_code,
            401,
        )



