"""Pure-Python unit tests for Resend OTP email delivery, templates, and security invariants.

Designed to run standalone with Python's standard library (`python3 -m unittest`)
in environments without Django/PostgreSQL installed, as well as inside full Django CI.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch

BACKEND_DIR = Path(__file__).resolve().parents[2]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from apps.accounts.services import email_service  # noqa: E402


class _FakeSettings:
    def __init__(self, **kwargs):
        for key, value in kwargs.items():
            setattr(self, key, value)


class _LogCaptureHandler(logging.Handler):
    def __init__(self):
        super().__init__()
        self.messages: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.messages.append(self.format(record))


class ResendOTPPureServiceTests(unittest.TestCase):
    """Test official Resend SDK wrapper, verified receipt checking, error classification, and templates."""

    def _make_fake_resend(self, send_fn):
        mod = types.ModuleType("resend")
        mod.api_key = ""

        class _RequestsClient:
            def __init__(self, timeout=10):
                self.timeout = timeout

        class _Emails:
            @staticmethod
            def send(params, options=None):
                return send_fn(mod, params, options)

        mod.RequestsClient = _RequestsClient
        mod.default_http_client = _RequestsClient(timeout=30)
        mod.Emails = _Emails
        return mod

    def test_build_verification_otp_email_contains_required_branding_and_security_copy(self):
        subject, text_body, html_body = email_service.build_verification_otp_email(
            full_name="Alex <script>alert(1)</script>",
            otp_code="482913",
            expiry_minutes=5,
            app_name="MailGenius AI",
        )
        self.assertEqual(subject, "Verify Your Email – MailGenius AI")
        self.assertIn("482913", text_body)
        self.assertIn("5 minutes", text_body)
        self.assertIn("Never share this code", text_body)
        self.assertIn("did not request", text_body.lower())

        self.assertIn("MailGenius AI", html_body)
        self.assertIn("482913", html_body)
        self.assertIn("5 minutes", html_body)
        self.assertIn("Security warning:", html_body)
        self.assertIn("safely ignore this email", html_body)
        # XSS escaping check
        self.assertNotIn("<script>", html_body)
        self.assertIn("&lt;script&gt;", html_body)

    def test_resend_sdk_success_returns_verified_message_id_and_logs_no_secrets(self):
        captured_call = {}

        def _fake_send(mod, params, options):
            captured_call["api_key"] = mod.api_key
            captured_call["timeout"] = mod.default_http_client.timeout
            captured_call["params"] = params
            captured_call["options"] = options
            return {"id": "re_msg_987654321"}

        fake_resend = self._make_fake_resend(_fake_send)
        fake_settings = _FakeSettings(
            EMAIL_PROVIDER="resend",
            RESEND_API_KEY="re_live_super_secret_key_do_not_log",
            RESEND_FROM_EMAIL="MailGenius AI <verify@mailgenius.example>",
            RESEND_TIMEOUT_SECONDS=8,
            APP_DISPLAY_NAME="MailGenius AI",
        )

        handler = _LogCaptureHandler()
        email_logger = logging.getLogger("mailgenius.accounts.email")
        email_logger.addHandler(handler)
        email_logger.setLevel(logging.INFO)
        try:
            with patch.object(email_service, "settings", fake_settings), patch.object(
                email_service.importlib, "import_module", return_value=fake_resend
            ):
                receipt = email_service.send_verification_otp_email(
                    recipient_email="example@gmail.com",
                    full_name="Example User",
                    otp_code="739104",
                    expiry_minutes=5,
                    idempotency_key="otp-register-abc123",
                )
        finally:
            email_logger.removeHandler(handler)

        self.assertEqual(receipt.provider, "resend")
        self.assertEqual(receipt.message_id, "re_msg_987654321")
        self.assertTrue(receipt.accepted)
        self.assertEqual(captured_call["api_key"], "re_live_super_secret_key_do_not_log")
        self.assertEqual(captured_call["timeout"], 8)
        self.assertEqual(captured_call["params"]["from"], "MailGenius AI <verify@mailgenius.example>")
        self.assertEqual(captured_call["params"]["to"], ["example@gmail.com"])
        self.assertEqual(captured_call["params"]["subject"], "Verify Your Email – MailGenius AI")
        self.assertEqual(captured_call["options"], {"idempotency_key": "otp-register-abc123"})

        joined_logs = "\n".join(handler.messages)
        self.assertIn("re_msg_987654321", joined_logs)
        self.assertNotIn("739104", joined_logs)
        self.assertNotIn("re_live_super_secret_key_do_not_log", joined_logs)

    def test_resend_fails_closed_when_api_key_or_sender_missing(self):
        no_key_settings = _FakeSettings(
            EMAIL_PROVIDER="resend",
            RESEND_API_KEY="",
            RESEND_FROM_EMAIL="MailGenius AI <verify@mailgenius.example>",
        )
        with patch.object(email_service, "settings", no_key_settings):
            with self.assertRaises(email_service.EmailProviderNotConfiguredError) as ctx:
                email_service.send_verification_otp_email(
                    recipient_email="example@gmail.com",
                    full_name="Test",
                    otp_code="123456",
                    expiry_minutes=5,
                )
        self.assertEqual(ctx.exception.code, "EMAIL_PROVIDER_NOT_CONFIGURED")

        no_sender_settings = _FakeSettings(
            EMAIL_PROVIDER="resend",
            RESEND_API_KEY="re_test_key",
            RESEND_FROM_EMAIL="",
            DEFAULT_FROM_EMAIL="",
        )
        with patch.object(email_service, "settings", no_sender_settings):
            with self.assertRaises(email_service.EmailProviderNotConfiguredError):
                email_service.send_verification_otp_email(
                    recipient_email="example@gmail.com",
                    full_name="Test",
                    otp_code="123456",
                    expiry_minutes=5,
                )

    def test_resend_rejects_unconfirmed_response_without_email_id(self):
        fake_resend = self._make_fake_resend(lambda mod, params, options: {"status": "queued"})
        fake_settings = _FakeSettings(
            EMAIL_PROVIDER="resend",
            RESEND_API_KEY="re_test_key",
            RESEND_FROM_EMAIL="MailGenius AI <verify@mailgenius.example>",
        )
        with patch.object(email_service, "settings", fake_settings), patch.object(
            email_service.importlib, "import_module", return_value=fake_resend
        ):
            with self.assertRaises(email_service.EmailDeliveryError) as ctx:
                email_service.send_verification_otp_email(
                    recipient_email="example@gmail.com",
                    full_name="Test",
                    otp_code="123456",
                    expiry_minutes=5,
                )
        self.assertEqual(ctx.exception.code, "EMAIL_DELIVERY_UNCONFIRMED")

    def test_resend_exception_classification_handles_all_failure_modes_safely(self):
        class RateLimitError(Exception):
            code = 429

        class ResendError(Exception):
            def __init__(self, msg, code):
                super().__init__(msg)
                self.code = code

        class ValidationError(Exception):
            def __init__(self, msg, code=422):
                super().__init__(msg)
                self.code = code

        cases = [
            (TimeoutError("Read timed out"), "EMAIL_DELIVERY_TIMEOUT"),
            (ConnectionError("DNS resolution failed"), "EMAIL_DELIVERY_FAILED"),
            (RateLimitError("Too many requests"), "EMAIL_PROVIDER_RATE_LIMITED"),
            (ResendError("API key is invalid: re_secret_abc", 401), "EMAIL_PROVIDER_AUTH_ERROR"),
            (
                ResendError(
                    "You can only send testing emails to your own email address; domain is not verified",
                    403,
                ),
                "EMAIL_SENDER_DOMAIN_INVALID",
            ),
            (
                ValidationError("The `from` domain is not verified in Resend", 422),
                "EMAIL_SENDER_DOMAIN_INVALID",
            ),
            (
                ValidationError("Invalid `to` recipient email address", 422),
                "EMAIL_RECIPIENT_INVALID",
            ),
        ]

        fake_settings = _FakeSettings(
            EMAIL_PROVIDER="resend",
            RESEND_API_KEY="re_secret_abc",
            RESEND_FROM_EMAIL="MailGenius AI <verify@mailgenius.example>",
        )

        for exc, expected_code in cases:
            with self.subTest(expected_code=expected_code):
                def _raise_exc(mod, params, options, _exc=exc):
                    raise _exc

                fake_resend = self._make_fake_resend(_raise_exc)
                with patch.object(email_service, "settings", fake_settings), patch.object(
                    email_service.importlib, "import_module", return_value=fake_resend
                ):
                    with self.assertRaises(email_service.EmailDeliveryError) as ctx:
                        email_service.send_verification_otp_email(
                            recipient_email="example@gmail.com",
                            full_name="Test",
                            otp_code="123456",
                            expiry_minutes=5,
                        )
                self.assertEqual(ctx.exception.code, expected_code)
                self.assertNotIn("re_secret_abc", str(ctx.exception))

    def test_recipient_and_sender_validation_blocks_header_injection(self):
        fake_settings = _FakeSettings(
            EMAIL_PROVIDER="resend",
            RESEND_API_KEY="re_test_key",
            RESEND_FROM_EMAIL="MailGenius AI <verify@mailgenius.example>",
        )
        with patch.object(email_service, "settings", fake_settings):
            with self.assertRaises(email_service.EmailDeliveryError) as ctx:
                email_service.send_verification_otp_email(
                    recipient_email="victim@gmail.com\r\nBcc: attacker@evil.com",
                    full_name="Test",
                    otp_code="123456",
                    expiry_minutes=5,
                )
        self.assertEqual(ctx.exception.code, "EMAIL_RECIPIENT_INVALID")

    def test_unconfigured_provider_fails_closed(self):
        fake_settings = _FakeSettings(EMAIL_PROVIDER="unconfigured")
        with patch.object(email_service, "settings", fake_settings):
            with self.assertRaises(email_service.EmailProviderNotConfiguredError) as ctx:
                email_service.send_verification_otp_email(
                    recipient_email="example@gmail.com",
                    full_name="Test",
                    otp_code="123456",
                    expiry_minutes=5,
                )
        self.assertEqual(ctx.exception.code, "EMAIL_PROVIDER_NOT_CONFIGURED")

    def test_configuration_requirements_and_migration_present(self):
        req_base = (BACKEND_DIR / "requirements" / "base.txt").read_text(encoding="utf-8")
        self.assertIn("resend==", req_base)

        env_example = (BACKEND_DIR / ".env.example").read_text(encoding="utf-8")
        for key in (
            "RESEND_API_KEY=",
            "RESEND_FROM_EMAIL=",
            "OTP_EXPIRY_MINUTES=5",
            "OTP_RESEND_COOLDOWN_SECONDS=60",
            "OTP_MAX_ATTEMPTS=5",
        ):
            self.assertIn(key, env_example)

        migration_path = (
            BACKEND_DIR
            / "apps"
            / "accounts"
            / "migrations"
            / "0011_resend_otp_tracking_and_purpose.py"
        )
        self.assertTrue(migration_path.exists())
        migration_src = migration_path.read_text(encoding="utf-8")
        for field in ("purpose", "delivery_provider", "provider_message_id"):
            self.assertIn(field, migration_src)

        token_src = (
            BACKEND_DIR / "apps" / "accounts" / "services" / "token_service.py"
        ).read_text(encoding="utf-8")
        self.assertIn("secrets.randbelow", token_src)
        self.assertIn("hmac.compare_digest", token_src)
        self.assertIn("hashlib.sha256", token_src)


class DedicatedOTPTestEmailPolicyTests(unittest.TestCase):
    """Verify environment-controlled repeat-registration test policy and production safety."""

    def test_exact_case_insensitive_match_for_designated_test_email(self):
        from apps.accounts.services import otp_policy

        self.assertTrue(
            otp_policy.is_designated_otp_test_email(
                "dummy280805@gmail.com",
                otp_test_mode=True,
                otp_test_email="dummy280805@gmail.com",
                is_production=False,
            )
        )
        self.assertTrue(
            otp_policy.is_designated_otp_test_email(
                "  DUMMY280805@GMAIL.COM ",
                otp_test_mode=True,
                otp_test_email="dummy280805@gmail.com",
                is_production=False,
            )
        )

    def test_normal_and_lookalike_emails_cannot_bypass_duplicate_protection(self):
        from apps.accounts.services import otp_policy

        for candidate in (
            "other@gmail.com",
            "dummy280805+1@gmail.com",
            "dummy280805@gmail.com.evil.test",
            "prefix.dummy280805@gmail.com",
            "",
            "not-an-email",
        ):
            with self.subTest(candidate=candidate):
                self.assertFalse(
                    otp_policy.is_designated_otp_test_email(
                        candidate,
                        otp_test_mode=True,
                        otp_test_email="dummy280805@gmail.com",
                        is_production=False,
                    )
                )

    def test_disabled_by_default_and_unconditionally_disabled_in_production(self):
        from apps.accounts.services import otp_policy

        # Disabled when OTP_TEST_MODE=False
        self.assertFalse(
            otp_policy.is_designated_otp_test_email(
                "dummy280805@gmail.com",
                otp_test_mode=False,
                otp_test_email="dummy280805@gmail.com",
                is_production=False,
            )
        )
        # Unconditionally disabled in production even if OTP_TEST_MODE=True
        self.assertFalse(
            otp_policy.is_designated_otp_test_email(
                "dummy280805@gmail.com",
                otp_test_mode=True,
                otp_test_email="dummy280805@gmail.com",
                is_production=True,
            )
        )

    def test_settings_production_guards_and_zero_frontend_test_email_leakage(self):
        base_src = (BACKEND_DIR / "config" / "settings" / "base.py").read_text(encoding="utf-8")
        self.assertIn('OTP_TEST_MODE = get_env_bool("OTP_TEST_MODE", default=False)', base_src)
        self.assertIn("IS_PRODUCTION_ENV = False", base_src)

        prod_src = (BACKEND_DIR / "config" / "settings" / "production.py").read_text(encoding="utf-8")
        self.assertIn("IS_PRODUCTION_ENV = True", prod_src)
        self.assertIn("if OTP_TEST_MODE:", prod_src)
        self.assertIn("OTP_TEST_MODE = False", prod_src)
        self.assertIn('OTP_TEST_EMAIL = ""', prod_src)

        env_example = (BACKEND_DIR / ".env.example").read_text(encoding="utf-8")
        self.assertIn("OTP_TEST_MODE=True", env_example)
        self.assertIn("OTP_TEST_EMAIL=dummy280805@gmail.com", env_example)

        # Ensure frontend source code (excluding unit tests) never hardcodes test email or test-mode flags
        src_dir = BACKEND_DIR.parent / "src"
        for js_file in list(src_dir.rglob("*.js")) + list(src_dir.rglob("*.jsx")):
            if "test" in js_file.parts:
                continue
            content = js_file.read_text(encoding="utf-8")
            self.assertNotIn("dummy280805@gmail.com", content, f"Test email leaked into {js_file}")
            self.assertNotIn("OTP_TEST_MODE", content, f"OTP_TEST_MODE leaked into {js_file}")


class GmailSMTPDeliveryPureTests(unittest.TestCase):
    """Verify Gmail SMTP provider priority, send_mail dispatch, and sanitized error handling."""

    def _gmail_smtp_settings(self, **overrides):
        defaults = {
            "EMAIL_PROVIDER": "smtp",
            "EMAIL_BACKEND": "django.core.mail.backends.smtp.EmailBackend",
            "EMAIL_HOST": "smtp.gmail.com",
            "EMAIL_PORT": 587,
            "EMAIL_USE_TLS": True,
            "EMAIL_USE_SSL": False,
            "EMAIL_HOST_USER": "sender@gmail.com",
            "EMAIL_HOST_PASSWORD": "abcd efgh ijkl mnop",
            "DEFAULT_FROM_EMAIL": "MailGenius AI <sender@gmail.com>",
            "EMAIL_TIMEOUT": 20,
            "RESEND_API_KEY": "re_should_not_be_used_when_smtp_selected",
            "APP_DISPLAY_NAME": "MailGenius AI",
        }
        defaults.update(overrides)
        return _FakeSettings(**defaults)

    def test_smtp_selected_and_calls_send_mail_without_console_or_resend(self):
        fake_conn = object()
        captured_conn = {}
        captured_send = {}

        def _fake_get_connection(**kwargs):
            captured_conn.update(kwargs)
            return fake_conn

        def _fake_send_mail(**kwargs):
            captured_send.update(kwargs)
            return 1

        handler = _LogCaptureHandler()
        email_logger = logging.getLogger("mailgenius.accounts.email")
        email_logger.addHandler(handler)
        email_logger.setLevel(logging.INFO)
        try:
            with patch.object(email_service, "settings", self._gmail_smtp_settings()), patch.object(
                email_service, "get_connection", side_effect=_fake_get_connection
            ), patch.object(email_service, "send_mail", side_effect=_fake_send_mail), patch.object(
                email_service, "_send_via_resend"
            ) as mock_resend:
                receipt = email_service.send_verification_otp_email(
                    recipient_email="dummy280805@gmail.com",
                    full_name="Gmail Tester",
                    otp_code="948271",
                    expiry_minutes=5,
                )
        finally:
            email_logger.removeHandler(handler)

        mock_resend.assert_not_called()
        self.assertEqual(receipt.provider, "smtp")
        self.assertTrue(receipt.accepted)

        # Verify explicit Django SMTP backend (never ConsoleEmailBackend)
        self.assertEqual(
            captured_conn["backend"], "django.core.mail.backends.smtp.EmailBackend"
        )
        self.assertNotIn("console", captured_conn["backend"].lower())
        self.assertEqual(captured_conn["host"], "smtp.gmail.com")
        self.assertEqual(captured_conn["port"], 587)
        self.assertTrue(captured_conn["use_tls"])
        self.assertFalse(captured_conn["use_ssl"])
        self.assertEqual(captured_conn["timeout"], 20)
        self.assertFalse(captured_conn["fail_silently"])

        # Verify send_mail called with exact recipient and fail_silently=False
        self.assertEqual(captured_send["recipient_list"], ["dummy280805@gmail.com"])
        self.assertEqual(captured_send["from_email"], "MailGenius AI <sender@gmail.com>")
        self.assertEqual(captured_send["subject"], "Verify Your Email – MailGenius AI")
        self.assertFalse(captured_send["fail_silently"])
        self.assertIs(captured_send["connection"], fake_conn)
        self.assertIn("948271", captured_send["message"])
        self.assertIn("948271", captured_send["html_message"])

        # Verify neither OTP nor App Password was written to logs
        joined_logs = "\n".join(handler.messages)
        self.assertNotIn("948271", joined_logs)
        self.assertNotIn("abcd efgh ijkl mnop", joined_logs)

    def test_console_email_backend_rejected_when_smtp_provider_active(self):
        bad_settings = self._gmail_smtp_settings(
            EMAIL_BACKEND="django.core.mail.backends.console.EmailBackend"
        )
        with patch.object(email_service, "settings", bad_settings):
            with self.assertRaises(email_service.EmailProviderNotConfiguredError) as ctx:
                email_service.send_verification_otp_email(
                    recipient_email="dummy280805@gmail.com",
                    full_name="Test",
                    otp_code="123456",
                    expiry_minutes=5,
                )
        self.assertEqual(ctx.exception.code, "EMAIL_PROVIDER_NOT_CONFIGURED")

    def test_missing_gmail_app_password_fails_closed_before_connecting(self):
        no_pw_settings = self._gmail_smtp_settings(EMAIL_HOST_PASSWORD="")
        with patch.object(email_service, "settings", no_pw_settings), patch.object(
            email_service, "get_connection"
        ) as mock_conn:
            with self.assertRaises(email_service.EmailProviderNotConfiguredError) as ctx:
                email_service.send_verification_otp_email(
                    recipient_email="dummy280805@gmail.com",
                    full_name="Test",
                    otp_code="123456",
                    expiry_minutes=5,
                )
        mock_conn.assert_not_called()
        self.assertEqual(ctx.exception.code, "EMAIL_PROVIDER_NOT_CONFIGURED")

    def test_smtp_authentication_error_and_timeout_handled_without_leaking_secrets(self):
        import smtplib

        cases = [
            (
                smtplib.SMTPAuthenticationError(
                    535, b"5.7.8 Username and Password not accepted (abcd efgh ijkl mnop)"
                ),
                "EMAIL_PROVIDER_AUTH_ERROR",
            ),
            (TimeoutError("SMTP read timed out"), "EMAIL_DELIVERY_TIMEOUT"),
            (smtplib.SMTPRecipientsRefused({"bad@gmail.com": (550, b"No such user")}), "EMAIL_RECIPIENT_INVALID"),
            (smtplib.SMTPConnectError(421, b"Service unavailable"), "EMAIL_DELIVERY_FAILED"),
        ]
        for exc, expected_code in cases:
            with self.subTest(expected_code=expected_code):
                handler = _LogCaptureHandler()
                email_logger = logging.getLogger("mailgenius.accounts.email")
                email_logger.addHandler(handler)
                email_logger.setLevel(logging.INFO)
                try:
                    with patch.object(
                        email_service, "settings", self._gmail_smtp_settings()
                    ), patch.object(
                        email_service, "get_connection", return_value=object()
                    ), patch.object(
                        email_service, "send_mail", side_effect=exc
                    ):
                        with self.assertRaises(email_service.EmailDeliveryError) as ctx:
                            email_service.send_verification_otp_email(
                                recipient_email="dummy280805@gmail.com",
                                full_name="Test",
                                otp_code="654321",
                                expiry_minutes=5,
                            )
                finally:
                    email_logger.removeHandler(handler)

                self.assertEqual(ctx.exception.code, expected_code)
                self.assertNotIn("abcd efgh ijkl mnop", str(ctx.exception))
                self.assertNotIn("654321", str(ctx.exception))
                joined_logs = "\n".join(handler.messages)
                self.assertNotIn("abcd efgh ijkl mnop", joined_logs)
                self.assertNotIn("654321", joined_logs)

    def test_base_settings_and_env_example_configure_gmail_smtp_primary(self):
        base_src = (BACKEND_DIR / "config" / "settings" / "base.py").read_text(encoding="utf-8")
        self.assertIn('EMAIL_HOST = get_env_str("EMAIL_HOST", default="smtp.gmail.com")', base_src)
        self.assertIn('EMAIL_TIMEOUT = get_env_int("EMAIL_TIMEOUT", default=20)', base_src)
        self.assertIn('EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"', base_src)
        for raw_line in base_src.splitlines():
            code_part = raw_line.split("#", 1)[0]
            self.assertNotIn("console.EmailBackend", code_part)
            self.assertNotIn("ConsoleEmailBackend", code_part)

        env_example = (BACKEND_DIR / ".env.example").read_text(encoding="utf-8")
        for line in (
            "EMAIL_PROVIDER=smtp",
            "EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend",
            "EMAIL_HOST=smtp.gmail.com",
            "EMAIL_PORT=587",
            "EMAIL_USE_TLS=True",
            "EMAIL_USE_SSL=False",
            "EMAIL_TIMEOUT=20",
        ):
            self.assertIn(line, env_example)
        # No active ConsoleEmailBackend assignment in .env.example
        for raw_line in env_example.splitlines():
            stripped = raw_line.strip()
            if not stripped.startswith("#"):
                self.assertNotIn("console.EmailBackend", stripped)


if __name__ == "__main__":
    unittest.main()
