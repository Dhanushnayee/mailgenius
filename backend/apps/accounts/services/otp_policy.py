"""Environment-controlled policy for dedicated OTP repeat-registration test recipients.

Security invariants:
- Disabled by default (`OTP_TEST_MODE=False`).
- Unconditionally disabled whenever `IS_PRODUCTION_ENV=True`, regardless of env flags.
- Applies ONLY to an exact, case-insensitive, normalized match against `OTP_TEST_EMAIL`
  compared in constant time (`hmac.compare_digest`).
- Never grants arbitrary users duplicate-registration bypass or weakens OTP verification.
"""

from __future__ import annotations

import hmac
import re

try:
    from django.conf import settings as django_settings
except ImportError:  # pragma: no cover - supports standalone pure-Python unit tests
    django_settings = None  # type: ignore[assignment]

_BASIC_EMAIL_RE = re.compile(r"^[^@\s\r\n]+@[^@\s\r\n]+\.[^@\s\r\n]+$")


def normalize_policy_email(email: str | None) -> str:
    """Return lowercase trimmed email if syntactically valid, else empty string."""
    cleaned = str(email or "").strip().lower()
    if not cleaned or len(cleaned) > 255 or not _BASIC_EMAIL_RE.match(cleaned):
        return ""
    return cleaned


def is_otp_test_mode_active(
    *,
    otp_test_mode: bool,
    otp_test_email: str | None,
    is_production: bool = False,
) -> bool:
    """Return True only when OTP test mode is explicitly enabled in a non-production env."""
    if bool(is_production):
        return False
    if not bool(otp_test_mode):
        return False
    return bool(normalize_policy_email(otp_test_email))


def is_designated_otp_test_email(
    email: str | None,
    *,
    otp_test_mode: bool,
    otp_test_email: str | None,
    is_production: bool = False,
) -> bool:
    """Check whether `email` exactly matches the configured dedicated test recipient."""
    if not is_otp_test_mode_active(
        otp_test_mode=otp_test_mode,
        otp_test_email=otp_test_email,
        is_production=is_production,
    ):
        return False

    candidate = normalize_policy_email(email)
    configured = normalize_policy_email(otp_test_email)
    if not candidate or not configured:
        return False
    return hmac.compare_digest(candidate, configured)


def is_designated_otp_test_email_from_settings(email: str | None) -> bool:
    """Evaluate the dedicated OTP test-email policy against active Django settings."""
    if django_settings is None:
        return False
    return is_designated_otp_test_email(
        email,
        otp_test_mode=bool(getattr(django_settings, "OTP_TEST_MODE", False)),
        otp_test_email=getattr(django_settings, "OTP_TEST_EMAIL", ""),
        is_production=bool(getattr(django_settings, "IS_PRODUCTION_ENV", False)),
    )
