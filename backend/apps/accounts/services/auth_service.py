"""Core business logic services for MailGenius AI authentication workflows."""

import logging
import math
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.db.models import F
from django.utils import timezone
from rest_framework import status
from rest_framework_simplejwt.exceptions import TokenError

from apps.accounts.models import EmailVerificationOTP, PasswordResetToken
from apps.accounts.services.email_service import (
    EmailDeliveryError,
    EmailProviderNotConfiguredError,
    send_password_reset_email,
    send_verification_otp_email,
)
from apps.accounts.services.account_security_pure import (
    get_account_restriction_error,
    is_user_account_eligible,
)
from apps.accounts.services.otp_policy import is_designated_otp_test_email_from_settings
from apps.accounts.services.token_service import (
    generate_numeric_otp,
    generate_reset_token,
    generate_salt,
    hash_secret,
    issue_token_pair,
    revoke_all_user_refresh_tokens,
    revoke_refresh_token,
    rotate_refresh_token,
    verify_secret,
)
from core.validators import normalize_email_address

logger = logging.getLogger("mailgenius.accounts.auth")
User = get_user_model()

OTP_PURPOSE = "email_verification_otp"
RESET_PURPOSE = "password_reset_token"


class AuthServiceError(Exception):
    """Structured domain exception converted into safe API error envelopes by views."""

    def __init__(
        self,
        message,
        *,
        code="AUTH_ERROR",
        status_code=status.HTTP_400_BAD_REQUEST,
        errors=None,
        headers=None,
    ):
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.errors = errors if errors is not None else {"code": code}
        self.headers = headers or {}


def extract_client_metadata(request):
    """Extract requester IP (handling X-Forwarded-For left-most value) and truncated user agent."""
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    ip_address = forwarded.split(",")[0].strip() if forwarded else request.META.get("REMOTE_ADDR")
    if ip_address and len(ip_address) > 45:
        ip_address = None
    user_agent = (request.META.get("HTTP_USER_AGENT") or "")[:512]
    return ip_address or None, user_agent


def split_full_name(full_name):
    """Split a full display name into trimmed (first_name, last_name) columns."""
    cleaned = " ".join(str(full_name or "").strip().split())
    if not cleaned:
        return "", ""
    parts = cleaned.split(" ", 1)
    first_name = parts[0][:150]
    last_name = parts[1][:150] if len(parts) > 1 else ""
    return first_name, last_name


def _get_otp_expiry_minutes():
    return int(
        getattr(
            settings,
            "OTP_EXPIRY_MINUTES",
            getattr(settings, "EMAIL_OTP_EXPIRY_MINUTES", 5),
        )
    )


def _get_otp_max_attempts():
    return int(
        getattr(
            settings,
            "OTP_MAX_ATTEMPTS",
            getattr(settings, "EMAIL_OTP_MAX_ATTEMPTS", 5),
        )
    )


def _get_otp_resend_cooldown_seconds():
    return int(
        getattr(
            settings,
            "OTP_RESEND_COOLDOWN_SECONDS",
            getattr(settings, "EMAIL_OTP_RESEND_COOLDOWN_SECONDS", 60),
        )
    )


def _get_otp_test_resend_cooldown_seconds():
    return max(0, int(getattr(settings, "OTP_TEST_RESEND_COOLDOWN_SECONDS", 5)))


def _create_email_otp_record(*, user, purpose=OTP_PURPOSE, ip_address=None, user_agent=""):
    """Invalidate any active OTP for (user, purpose) and create a freshly hashed single-use OTP."""
    now = timezone.now()
    EmailVerificationOTP.objects.filter(
        user=user,
        purpose=purpose,
        consumed_at__isnull=True,
        invalidated_at__isnull=True,
    ).update(invalidated_at=now, updated_at=now)

    otp_length = int(getattr(settings, "EMAIL_OTP_LENGTH", 6))
    expiry_minutes = _get_otp_expiry_minutes()
    max_attempts = _get_otp_max_attempts()

    raw_otp = generate_numeric_otp(length=otp_length)
    salt = generate_salt()
    code_hash = hash_secret(raw_otp, salt, purpose=purpose)

    otp_record = EmailVerificationOTP.objects.create(
        user=user,
        email=user.email,
        purpose=purpose,
        code_hash=code_hash,
        salt=salt,
        expires_at=now + timedelta(minutes=expiry_minutes),
        max_attempts=max_attempts,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return otp_record, raw_otp, expiry_minutes


def register_user(*, full_name, email, password, terms_accepted, ip_address=None, user_agent=""):
    """Create an inactive, unverified user with Argon2 password and send a real OTP email.

    Rolls back user & OTP creation atomically if transactional email delivery fails.
    """
    if not terms_accepted:
        raise AuthServiceError(
            "Validation failed",
            code="TERMS_REQUIRED",
            status_code=status.HTTP_400_BAD_REQUEST,
            errors={"terms_accepted": ["You must accept the terms and conditions to continue."]},
        )

    try:
        normalized_email = normalize_email_address(email)
    except ValueError as exc:
        raise AuthServiceError(
            "Validation failed",
            code="INVALID_EMAIL",
            status_code=status.HTTP_400_BAD_REQUEST,
            errors={"email": ["Enter a valid email address."]},
        ) from exc

    first_name, last_name = split_full_name(full_name)
    now = timezone.now()

    candidate_user = User(email=normalized_email, first_name=first_name, last_name=last_name)
    try:
        validate_password(password, user=candidate_user)
    except DjangoValidationError as exc:
        raise AuthServiceError(
            "Validation failed",
            code="WEAK_PASSWORD",
            status_code=status.HTTP_400_BAD_REQUEST,
            errors={"password": list(exc.messages)},
        ) from exc

    is_test_recipient = is_designated_otp_test_email_from_settings(normalized_email)
    reused_existing_account = False

    try:
        with transaction.atomic():
            existing_user = (
                User.objects.select_for_update().filter(email=normalized_email).first()
            )
            if existing_user is not None:
                if not is_test_recipient:
                    raise AuthServiceError(
                        "An account with this email address already exists.",
                        code="EMAIL_ALREADY_REGISTERED",
                        status_code=status.HTTP_409_CONFLICT,
                        errors={"email": ["An account with this email address already exists."]},
                    )
                # Dedicated test recipient repeat-registration exception (non-production only):
                # Reuse the existing user without creating duplicates, without downgrading
                # verification status, and without overwriting password or profile fields.
                user = existing_user
                reused_existing_account = True
            else:
                user = User.objects.create_user(
                    email=normalized_email,
                    password=password,
                    first_name=first_name,
                    last_name=last_name,
                    is_active=False,
                    is_email_verified=False,
                    terms_accepted_at=now,
                )

            otp_record, raw_otp, expiry_minutes = _create_email_otp_record(
                user=user,
                purpose=OTP_PURPOSE,
                ip_address=ip_address,
                user_agent=user_agent,
            )

            try:
                dispatch_result = send_verification_otp_email(
                    recipient_email=user.email,
                    full_name=user.get_full_name() or full_name,
                    otp_code=raw_otp,
                    expiry_minutes=expiry_minutes,
                    idempotency_key=f"otp-register-{otp_record.id}",
                )
            except EmailProviderNotConfiguredError as exc:
                raise AuthServiceError(
                    "Email delivery is not configured on this server. "
                    "Registration could not be completed.",
                    code=getattr(exc, "code", "EMAIL_PROVIDER_NOT_CONFIGURED"),
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                ) from exc
            except EmailDeliveryError as exc:
                error_code = getattr(exc, "code", "EMAIL_DELIVERY_FAILED")
                http_status = (
                    status.HTTP_400_BAD_REQUEST
                    if error_code == "EMAIL_RECIPIENT_INVALID"
                    else status.HTTP_503_SERVICE_UNAVAILABLE
                )
                raise AuthServiceError(
                    str(exc)
                    or "We could not send your verification code right now. Please try again shortly.",
                    code=error_code,
                    status_code=http_status,
                ) from exc

            if dispatch_result is not None:
                otp_record.delivery_provider = getattr(dispatch_result, "provider", "") or ""
                otp_record.provider_message_id = getattr(dispatch_result, "message_id", "") or ""
                otp_record.save(
                    update_fields=["delivery_provider", "provider_message_id", "updated_at"]
                )
    except IntegrityError as exc:
        raise AuthServiceError(
            "An account with this email address already exists.",
            code="EMAIL_ALREADY_REGISTERED",
            status_code=status.HTTP_409_CONFLICT,
            errors={"email": ["An account with this email address already exists."]},
        ) from exc

    if reused_existing_account:
        logger.info("Issued repeat-registration OTP for designated test account user_id=%s", user.id)
    else:
        logger.info("Registered pending account user_id=%s", user.id)

    cooldown_seconds = (
        _get_otp_test_resend_cooldown_seconds()
        if is_test_recipient
        else _get_otp_resend_cooldown_seconds()
    )
    return {
        "user": user,
        "otp_expires_at": otp_record.expires_at,
        "otp_expiry_minutes": expiry_minutes,
        "resend_cooldown_seconds": cooldown_seconds,
        "reused_existing_account": reused_existing_account,
    }


def verify_email_otp(*, email, otp_code, purpose=OTP_PURPOSE):
    """Verify a six-digit single-use OTP atomically, activate the user, and mint JWT cookies."""
    try:
        normalized_email = normalize_email_address(email)
    except ValueError as exc:
        raise AuthServiceError(
            "Invalid verification code or email address.",
            code="OTP_INVALID",
            status_code=status.HTTP_400_BAD_REQUEST,
        ) from exc

    is_test_recipient = is_designated_otp_test_email_from_settings(normalized_email)
    cleaned_code = str(otp_code or "").strip()
    now = timezone.now()

    with transaction.atomic():
        user = User.objects.select_for_update().filter(email=normalized_email).first()
        if user is None:
            raise AuthServiceError(
                "Invalid or expired verification code.",
                code="OTP_INVALID",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        if user.is_email_verified:
            if not is_test_recipient:
                raise AuthServiceError(
                    "This email address is already verified. Please sign in.",
                    code="ALREADY_VERIFIED",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            if not user.is_active:
                raise AuthServiceError(
                    "Your account is currently disabled. Please contact support.",
                    code="ACCOUNT_INACTIVE",
                    status_code=status.HTTP_403_FORBIDDEN,
                )

        otp_record = (
            EmailVerificationOTP.objects.select_for_update()
            .filter(
                user=user,
                purpose=purpose,
                consumed_at__isnull=True,
                invalidated_at__isnull=True,
            )
            .order_by("-created_at")
            .first()
        )

        if otp_record is None:
            raise AuthServiceError(
                "Invalid or expired verification code. Request a new code to continue.",
                code="OTP_INVALID",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        if now >= otp_record.expires_at:
            otp_record.invalidated_at = now
            otp_record.save(update_fields=["invalidated_at", "updated_at"])
            failure = AuthServiceError(
                "This verification code has expired. Please request a new code.",
                code="OTP_EXPIRED",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
            failure._commit_record = True
            return {"error": failure}

        if otp_record.attempt_count >= otp_record.max_attempts:
            otp_record.invalidated_at = now
            otp_record.save(update_fields=["invalidated_at", "updated_at"])
            return {
                "error": AuthServiceError(
                    "Too many incorrect verification attempts. Please request a new code.",
                    code="OTP_ATTEMPTS_EXCEEDED",
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                )
            }

        is_valid = verify_secret(
            cleaned_code,
            otp_record.salt,
            otp_record.code_hash,
            purpose=purpose,
        )
        if not is_valid:
            new_attempts = otp_record.attempt_count + 1
            otp_record.attempt_count = new_attempts
            update_fields = ["attempt_count", "updated_at"]
            remaining = max(0, otp_record.max_attempts - new_attempts)
            if new_attempts >= otp_record.max_attempts:
                otp_record.invalidated_at = now
                update_fields.append("invalidated_at")
            otp_record.save(update_fields=update_fields)

            if remaining == 0:
                return {
                    "error": AuthServiceError(
                        "Too many incorrect verification attempts. Please request a new code.",
                        code="OTP_ATTEMPTS_EXCEEDED",
                        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                        errors={
                            "code": "OTP_ATTEMPTS_EXCEEDED",
                            "remaining_attempts": 0,
                        },
                    )
                }
            return {
                "error": AuthServiceError(
                    "Invalid verification code. Please check the code and try again.",
                    code="OTP_INVALID",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    errors={
                        "code": "OTP_INVALID",
                        "otp": ["Invalid verification code."],
                        "remaining_attempts": remaining,
                    },
                )
            }

        # Valid OTP: consume atomically and activate user (preserving original verification timestamp if already verified)
        otp_record.consumed_at = now
        otp_record.save(update_fields=["consumed_at", "updated_at"])

        user.is_email_verified = True
        if user.email_verified_at is None:
            user.email_verified_at = now
        user.is_active = True
        user.failed_login_attempts = 0
        user.locked_until = None
        user.last_login = now
        user.save(
            update_fields=[
                "is_email_verified",
                "email_verified_at",
                "is_active",
                "failed_login_attempts",
                "locked_until",
                "last_login",
                "updated_at",
            ]
        )

    access_token, refresh_token, remember_flag = issue_token_pair(user, remember_me=False)
    logger.info("Email verified and account activated user_id=%s", user.id)
    return {
        "user": user,
        "access_token": access_token,
        "refresh_token": refresh_token,
        "remember_me": remember_flag,
    }


def resend_verification_otp(*, email, ip_address=None, user_agent="", purpose=OTP_PURPOSE):
    """Issue a fresh email OTP for unverified accounts atomically without enumerating emails."""
    cooldown_seconds = _get_otp_resend_cooldown_seconds()
    expiry_minutes = _get_otp_expiry_minutes()
    generic_result = {
        "sent": False,
        "resend_cooldown_seconds": cooldown_seconds,
        "otp_expiry_minutes": expiry_minutes,
    }

    try:
        normalized_email = normalize_email_address(email)
    except ValueError:
        return generic_result

    is_test_recipient = is_designated_otp_test_email_from_settings(normalized_email)
    effective_cooldown = (
        _get_otp_test_resend_cooldown_seconds() if is_test_recipient else cooldown_seconds
    )

    now = timezone.now()
    with transaction.atomic():
        user = User.objects.select_for_update().filter(email=normalized_email).first()
        if user is None or (user.is_email_verified and not is_test_recipient):
            return generic_result

        latest_otp = (
            EmailVerificationOTP.objects.filter(user=user, purpose=purpose)
            .order_by("-created_at")
            .first()
        )
        if latest_otp is not None and effective_cooldown > 0:
            elapsed = (now - latest_otp.created_at).total_seconds()
            if elapsed < effective_cooldown:
                retry_after = max(1, math.ceil(effective_cooldown - elapsed))
                raise AuthServiceError(
                    f"Please wait {retry_after} seconds before requesting another verification code.",
                    code="OTP_COOLDOWN",
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    errors={
                        "code": "OTP_COOLDOWN",
                        "retry_after_seconds": retry_after,
                    },
                    headers={"Retry-After": str(retry_after)},
                )

        otp_record, raw_otp, expiry_minutes = _create_email_otp_record(
            user=user,
            purpose=purpose,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        try:
            dispatch_result = send_verification_otp_email(
                recipient_email=user.email,
                full_name=user.get_full_name(),
                otp_code=raw_otp,
                expiry_minutes=expiry_minutes,
                idempotency_key=f"otp-resend-{otp_record.id}",
            )
        except EmailProviderNotConfiguredError as exc:
            raise AuthServiceError(
                "Email delivery is not configured on this server.",
                code=getattr(exc, "code", "EMAIL_PROVIDER_NOT_CONFIGURED"),
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            ) from exc
        except EmailDeliveryError as exc:
            error_code = getattr(exc, "code", "EMAIL_DELIVERY_FAILED")
            http_status = (
                status.HTTP_400_BAD_REQUEST
                if error_code == "EMAIL_RECIPIENT_INVALID"
                else status.HTTP_503_SERVICE_UNAVAILABLE
            )
            raise AuthServiceError(
                str(exc)
                or "We could not send a verification code right now. Please try again shortly.",
                code=error_code,
                status_code=http_status,
            ) from exc

        if dispatch_result is not None:
            otp_record.delivery_provider = getattr(dispatch_result, "provider", "") or ""
            otp_record.provider_message_id = getattr(dispatch_result, "message_id", "") or ""
            otp_record.save(
                update_fields=["delivery_provider", "provider_message_id", "updated_at"]
            )

    logger.info("Resent verification OTP for user_id=%s", user.id)
    return {
        "sent": True,
        "resend_cooldown_seconds": effective_cooldown,
        "otp_expiry_minutes": expiry_minutes,
        "otp_expires_at": otp_record.expires_at,
    }


def login_user(*, email, password, remember_me=False):
    """Authenticate an email/password account with brute-force lockout and constant-time check."""
    generic_invalid = AuthServiceError(
        "Invalid email address or password.",
        code="INVALID_CREDENTIALS",
        status_code=status.HTTP_401_UNAUTHORIZED,
    )

    try:
        normalized_email = normalize_email_address(email)
    except ValueError as exc:
        raise generic_invalid from exc

    user = User.objects.filter(email=normalized_email).first()
    if user is None:
        # Constant-time Argon2 work reduces timing discrepancies between existing/missing emails.
        User().set_password(password)
        raise generic_invalid

    now = timezone.now()
    if user.locked_until and user.locked_until > now:
        retry_after = max(1, math.ceil((user.locked_until - now).total_seconds()))
        minutes = max(1, math.ceil(retry_after / 60))
        raise AuthServiceError(
            f"Too many failed sign-in attempts. Please try again in {minutes} minute(s).",
            code="ACCOUNT_LOCKED",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            errors={
                "code": "ACCOUNT_LOCKED",
                "retry_after_seconds": retry_after,
            },
            headers={"Retry-After": str(retry_after)},
        )

    if not user.check_password(password):
        max_failures = int(getattr(settings, "LOGIN_MAX_FAILED_ATTEMPTS", 5))
        lockout_minutes = int(getattr(settings, "LOGIN_LOCKOUT_MINUTES", 15))
        User.objects.filter(pk=user.pk).update(
            failed_login_attempts=F("failed_login_attempts") + 1,
            updated_at=now,
        )
        user.refresh_from_db(fields=["failed_login_attempts"])
        if user.failed_login_attempts >= max_failures:
            user.locked_until = now + timedelta(minutes=lockout_minutes)
            user.save(update_fields=["locked_until", "updated_at"])
            logger.warning("Account temporarily locked user_id=%s", user.id)
        raise generic_invalid

    # Password is verified: clear any prior failed attempt counter
    if user.failed_login_attempts or user.locked_until:
        user.failed_login_attempts = 0
        user.locked_until = None
        user.save(update_fields=["failed_login_attempts", "locked_until", "updated_at"])

    restriction = get_account_restriction_error(user)
    if restriction is not None:
        code, message = restriction
        if code == "EMAIL_NOT_VERIFIED":
            raise AuthServiceError(
                message,
                code=code,
                status_code=status.HTTP_403_FORBIDDEN,
                errors={
                    "code": "EMAIL_NOT_VERIFIED",
                    "requires_verification": True,
                    "email": user.email,
                },
            )
        raise AuthServiceError(
            message,
            code=code,
            status_code=status.HTTP_403_FORBIDDEN,
        )

    user.last_login = now
    user.save(update_fields=["last_login", "updated_at"])

    access_token, refresh_token, remember_flag = issue_token_pair(
        user,
        remember_me=bool(remember_me),
    )
    logger.info("Authenticated session issued for user_id=%s", user.id)
    return {
        "user": user,
        "access_token": access_token,
        "refresh_token": refresh_token,
        "remember_me": remember_flag,
    }


def refresh_user_session(*, raw_refresh_token):
    """Rotate refresh token from HttpOnly cookie and issue a fresh token pair."""
    try:
        user, access_token, new_refresh_token, remember_flag = rotate_refresh_token(
            raw_refresh_token
        )
    except TokenError as exc:
        raise AuthServiceError(
            "Your session has expired. Please sign in again.",
            code="INVALID_REFRESH_TOKEN",
            status_code=status.HTTP_401_UNAUTHORIZED,
        ) from exc

    return {
        "user": user,
        "access_token": access_token,
        "refresh_token": new_refresh_token,
        "remember_me": remember_flag,
    }


def logout_user_session(*, raw_refresh_token):
    """Revoke the refresh token safely (never fails on already-expired sessions)."""
    revoked = revoke_refresh_token(raw_refresh_token)
    logger.info("Session logout completed revoked=%s", revoked)
    return {"revoked": revoked}


def request_password_reset(*, email, ip_address=None, user_agent=""):
    """Initiate a password reset without revealing whether the email is registered."""
    cooldown_seconds = int(getattr(settings, "PASSWORD_RESET_RESEND_COOLDOWN_SECONDS", 60))
    try:
        normalized_email = normalize_email_address(email)
    except ValueError:
        return {"cooldown_seconds": cooldown_seconds}

    user = User.objects.filter(email=normalized_email).first()
    if not is_user_account_eligible(user):
        return {"cooldown_seconds": cooldown_seconds}

    now = timezone.now()
    latest = PasswordResetToken.objects.filter(user=user).order_by("-created_at").first()
    if latest is not None:
        elapsed = (now - latest.created_at).total_seconds()
        if elapsed < cooldown_seconds:
            # Return generic success silently during cooldown to avoid confirming account existence
            return {"cooldown_seconds": cooldown_seconds}

    expiry_minutes = int(getattr(settings, "PASSWORD_RESET_EXPIRY_MINUTES", 30))
    max_attempts = int(getattr(settings, "PASSWORD_RESET_MAX_ATTEMPTS", 5))

    with transaction.atomic():
        PasswordResetToken.objects.filter(
            user=user,
            consumed_at__isnull=True,
            invalidated_at__isnull=True,
        ).update(invalidated_at=now, updated_at=now)

        raw_token = generate_reset_token()
        salt = generate_salt()
        token_hash = hash_secret(raw_token, salt, purpose=RESET_PURPOSE)

        reset_record = PasswordResetToken.objects.create(
            user=user,
            token_hash=token_hash,
            salt=salt,
            expires_at=now + timedelta(minutes=expiry_minutes),
            max_attempts=max_attempts,
            ip_address=ip_address,
            user_agent=user_agent,
        )

        try:
            dispatch_result = send_password_reset_email(
                recipient_email=user.email,
                full_name=user.get_full_name(),
                reset_token=raw_token,
                expiry_minutes=expiry_minutes,
                idempotency_key=f"pw-reset-{reset_record.id}",
            )
        except EmailProviderNotConfiguredError as exc:
            raise AuthServiceError(
                "Email delivery is not configured on this server.",
                code=getattr(exc, "code", "EMAIL_PROVIDER_NOT_CONFIGURED"),
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            ) from exc
        except EmailDeliveryError as exc:
            raise AuthServiceError(
                str(exc)
                or "We could not send the password reset email right now. Please try again shortly.",
                code=getattr(exc, "code", "EMAIL_DELIVERY_FAILED"),
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            ) from exc

        if dispatch_result is not None:
            reset_record.delivery_provider = getattr(dispatch_result, "provider", "") or ""
            reset_record.provider_message_id = getattr(dispatch_result, "message_id", "") or ""
            reset_record.save(
                update_fields=["delivery_provider", "provider_message_id", "updated_at"]
            )

    logger.info("Password reset token generated for user_id=%s", user.id)
    return {"cooldown_seconds": cooldown_seconds}


def confirm_password_reset(*, email, token, new_password):
    """Validate a single-use reset token, hash new password with Argon2, and revoke all sessions."""
    try:
        normalized_email = normalize_email_address(email)
    except ValueError as exc:
        raise AuthServiceError(
            "Invalid or expired password reset token.",
            code="RESET_TOKEN_INVALID",
            status_code=status.HTTP_400_BAD_REQUEST,
        ) from exc

    cleaned_token = str(token or "").strip()
    user = User.objects.filter(email=normalized_email).first()
    if not is_user_account_eligible(user):
        raise AuthServiceError(
            "Invalid or expired password reset token.",
            code="RESET_TOKEN_INVALID",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    try:
        validate_password(new_password, user=user)
    except DjangoValidationError as exc:
        raise AuthServiceError(
            "Validation failed",
            code="WEAK_PASSWORD",
            status_code=status.HTTP_400_BAD_REQUEST,
            errors={"new_password": list(exc.messages)},
        ) from exc

    now = timezone.now()
    with transaction.atomic():
        record = (
            PasswordResetToken.objects.select_for_update()
            .filter(
                user=user,
                consumed_at__isnull=True,
                invalidated_at__isnull=True,
            )
            .order_by("-created_at")
            .first()
        )

        if record is None:
            raise AuthServiceError(
                "Invalid or expired password reset token.",
                code="RESET_TOKEN_INVALID",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        if now >= record.expires_at:
            record.invalidated_at = now
            record.save(update_fields=["invalidated_at", "updated_at"])
            return {
                "error": AuthServiceError(
                    "This password reset token has expired. Please request a new link.",
                    code="RESET_TOKEN_EXPIRED",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            }

        if record.attempt_count >= record.max_attempts:
            record.invalidated_at = now
            record.save(update_fields=["invalidated_at", "updated_at"])
            return {
                "error": AuthServiceError(
                    "Too many invalid reset attempts. Please request a new reset link.",
                    code="RESET_ATTEMPTS_EXCEEDED",
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                )
            }

        if not verify_secret(cleaned_token, record.salt, record.token_hash, purpose=RESET_PURPOSE):
            record.attempt_count += 1
            update_fields = ["attempt_count", "updated_at"]
            if record.attempt_count >= record.max_attempts:
                record.invalidated_at = now
                update_fields.append("invalidated_at")
            record.save(update_fields=update_fields)
            return {
                "error": AuthServiceError(
                    "Invalid or expired password reset token.",
                    code="RESET_TOKEN_INVALID",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            }

        record.consumed_at = now
        record.save(update_fields=["consumed_at", "updated_at"])

        user.set_password(new_password)
        user.failed_login_attempts = 0
        user.locked_until = None
        user.save(update_fields=["password", "failed_login_attempts", "locked_until", "updated_at"])

        revoked_count = revoke_all_user_refresh_tokens(user)

    logger.info(
        "Password reset completed user_id=%s revoked_sessions=%s",
        user.id,
        revoked_count,
    )
    return {"revoked_sessions": revoked_count}
