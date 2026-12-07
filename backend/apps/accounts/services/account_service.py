"""Account security, verified email change, safe data export, and account deletion services."""

import logging
import math
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework import status

from apps.accounts.constants import (
    ACCOUNT_DELETION_CONFIRMATION_PHRASE,
    AuditAction,
)
from apps.accounts.profile_models import (
    AccountAuditLog,
    AccountDeletionRequest,
    EmailChangeRequest,
)
from apps.accounts.services.audit_service import record_audit_event
from apps.accounts.services.auth_service import AuthServiceError
from apps.accounts.services.avatar_service import delete_storage_key_safely
from apps.accounts.services.email_service import (
    EmailDeliveryError,
    EmailProviderNotConfiguredError,
    send_email_change_otp_email,
    send_email_change_security_notice,
)
from apps.accounts.services.profile_service import get_or_create_preferences, get_or_create_profile
from apps.accounts.services.token_service import (
    generate_numeric_otp,
    generate_reset_token,
    generate_salt,
    hash_secret,
    issue_token_pair,
    revoke_all_user_refresh_tokens,
    verify_secret,
)
from core.validators import normalize_email_address

logger = logging.getLogger("mailgenius.accounts.security")
User = get_user_model()

EMAIL_CHANGE_OTP_PURPOSE = "account_email_change_otp"
ACCOUNT_DELETION_PURPOSE = "account_deletion_confirmation"


def change_user_password(
    *,
    user,
    current_password,
    new_password,
    keep_current_session=True,
    remember_me=False,
    ip_address=None,
    user_agent="",
):
    """Change password after verifying current password, revoking other active sessions."""
    if not user.check_password(current_password):
        raise AuthServiceError(
            "Your current password is incorrect.",
            code="INVALID_CURRENT_PASSWORD",
            status_code=status.HTTP_400_BAD_REQUEST,
            errors={"current_password": ["Your current password is incorrect."]},
        )

    if current_password == new_password:
        raise AuthServiceError(
            "New password must be different from your current password.",
            code="PASSWORD_UNCHANGED",
            status_code=status.HTTP_400_BAD_REQUEST,
            errors={"new_password": ["Choose a password you are not currently using."]},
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

    with transaction.atomic():
        user.set_password(new_password)
        user.failed_login_attempts = 0
        user.locked_until = None
        user.save(update_fields=["password", "failed_login_attempts", "locked_until", "updated_at"])
        revoked_count = revoke_all_user_refresh_tokens(user)

        record_audit_event(
            user=user,
            action=AuditAction.PASSWORD_CHANGED,
            ip_address=ip_address,
            user_agent=user_agent,
            metadata={"revoked_sessions": revoked_count},
        )

    tokens = None
    if keep_current_session:
        access_token, refresh_token, remember_flag = issue_token_pair(user, remember_me=remember_me)
        tokens = {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "remember_me": remember_flag,
        }

    return {
        "revoked_sessions": revoked_count,
        "tokens": tokens,
    }


def request_email_change(*, user, current_password, new_email, ip_address=None, user_agent=""):
    """Verify current password, create hashed OTP for new email, and dispatch verification mail.

    Fails closed (503) and rolls back cleanly when no real email provider is configured.
    """
    if not user.check_password(current_password):
        raise AuthServiceError(
            "Your current password is incorrect.",
            code="INVALID_CURRENT_PASSWORD",
            status_code=status.HTTP_400_BAD_REQUEST,
            errors={"current_password": ["Your current password is incorrect."]},
        )

    try:
        normalized_new = normalize_email_address(new_email)
    except ValueError as exc:
        raise AuthServiceError(
            "Enter a valid email address.",
            code="INVALID_EMAIL",
            status_code=status.HTTP_400_BAD_REQUEST,
            errors={"new_email": ["Enter a valid email address."]},
        ) from exc

    if normalized_new == user.email.lower():
        raise AuthServiceError(
            "The new email address must be different from your current email address.",
            code="SAME_EMAIL",
            status_code=status.HTTP_400_BAD_REQUEST,
            errors={"new_email": ["This is already your verified email address."]},
        )

    if User.objects.filter(email=normalized_new).exclude(pk=user.pk).exists():
        raise AuthServiceError(
            "This email address is already associated with another account.",
            code="EMAIL_ALREADY_IN_USE",
            status_code=status.HTTP_409_CONFLICT,
            errors={"new_email": ["This email address is not available."]},
        )

    now = timezone.now()
    cooldown_seconds = int(getattr(settings, "EMAIL_CHANGE_COOLDOWN_SECONDS", 60))
    latest = EmailChangeRequest.objects.filter(user=user).order_by("-created_at").first()
    if latest is not None and latest.consumed_at is None:
        elapsed = (now - latest.created_at).total_seconds()
        if elapsed < cooldown_seconds:
            retry_after = max(1, math.ceil(cooldown_seconds - elapsed))
            raise AuthServiceError(
                f"Please wait {retry_after} seconds before requesting another email change code.",
                code="EMAIL_CHANGE_COOLDOWN",
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                errors={"code": "EMAIL_CHANGE_COOLDOWN", "retry_after_seconds": retry_after},
                headers={"Retry-After": str(retry_after)},
            )

    expiry_minutes = int(getattr(settings, "EMAIL_CHANGE_OTP_EXPIRY_MINUTES", 10))
    max_attempts = int(getattr(settings, "EMAIL_CHANGE_OTP_MAX_ATTEMPTS", 5))

    with transaction.atomic():
        EmailChangeRequest.objects.filter(
            user=user,
            consumed_at__isnull=True,
            invalidated_at__isnull=True,
        ).update(invalidated_at=now, updated_at=now)

        raw_otp = generate_numeric_otp(length=6)
        salt = generate_salt()
        code_hash = hash_secret(raw_otp, salt, purpose=EMAIL_CHANGE_OTP_PURPOSE)

        change_req = EmailChangeRequest.objects.create(
            user=user,
            old_email=user.email,
            new_email=normalized_new,
            code_hash=code_hash,
            salt=salt,
            expires_at=now + timedelta(minutes=expiry_minutes),
            max_attempts=max_attempts,
            ip_address=ip_address,
            user_agent=user_agent,
        )

        try:
            dispatch_result = send_email_change_otp_email(
                new_email=normalized_new,
                full_name=user.get_full_name(),
                otp_code=raw_otp,
                expiry_minutes=expiry_minutes,
                idempotency_key=f"email-change-{change_req.id}",
            )
        except EmailProviderNotConfiguredError as exc:
            raise AuthServiceError(
                "Email delivery is not configured on this server. "
                "Your email address could not be changed until an email provider is configured.",
                code=getattr(exc, "code", "EMAIL_PROVIDER_NOT_CONFIGURED"),
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            ) from exc
        except EmailDeliveryError as exc:
            raise AuthServiceError(
                str(exc)
                or "Unable to send the verification code to the new email address. Try again shortly.",
                code=getattr(exc, "code", "EMAIL_DELIVERY_FAILED"),
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            ) from exc

        if dispatch_result is not None:
            change_req.delivery_provider = getattr(dispatch_result, "provider", "") or ""
            change_req.provider_message_id = getattr(dispatch_result, "message_id", "") or ""
            change_req.save(
                update_fields=["delivery_provider", "provider_message_id", "updated_at"]
            )

        record_audit_event(
            user=user,
            action=AuditAction.EMAIL_CHANGE_REQUESTED,
            ip_address=ip_address,
            user_agent=user_agent,
            metadata={"expires_at": change_req.expires_at.isoformat()},
        )

    # Best-effort security notice to previous email (do not roll back valid OTP dispatch)
    try:
        send_email_change_security_notice(
            old_email=user.email,
            new_email=normalized_new,
            full_name=user.get_full_name(),
            completed=False,
        )
    except EmailDeliveryError:
        logger.warning("Could not deliver email-change request notice to old address")

    return {
        "pending_email": normalized_new,
        "expires_at": change_req.expires_at,
        "cooldown_seconds": cooldown_seconds,
    }


def confirm_email_change(*, user, otp_code, ip_address=None, user_agent=""):
    """Verify the single-use OTP and atomically update the user's verified email address."""
    cleaned_code = str(otp_code or "").strip()
    now = timezone.now()

    with transaction.atomic():
        record = (
            EmailChangeRequest.objects.select_for_update()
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
                "No active email change request was found. Request a new verification code.",
                code="EMAIL_CHANGE_NOT_FOUND",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        if now >= record.expires_at:
            record.invalidated_at = now
            record.save(update_fields=["invalidated_at", "updated_at"])
            return {
                "error": AuthServiceError(
                    "This verification code has expired. Please request a new email change code.",
                    code="OTP_EXPIRED",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            }

        if record.attempt_count >= record.max_attempts:
            record.invalidated_at = now
            record.save(update_fields=["invalidated_at", "updated_at"])
            return {
                "error": AuthServiceError(
                    "Too many incorrect attempts. Please submit a new email change request.",
                    code="OTP_ATTEMPTS_EXCEEDED",
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                )
            }

        if not verify_secret(
            cleaned_code,
            record.salt,
            record.code_hash,
            purpose=EMAIL_CHANGE_OTP_PURPOSE,
        ):
            record.attempt_count += 1
            update_fields = ["attempt_count", "updated_at"]
            remaining = max(0, record.max_attempts - record.attempt_count)
            if record.attempt_count >= record.max_attempts:
                record.invalidated_at = now
                update_fields.append("invalidated_at")
            record.save(update_fields=update_fields)
            if remaining == 0:
                return {
                    "error": AuthServiceError(
                        "Too many incorrect attempts. Please submit a new email change request.",
                        code="OTP_ATTEMPTS_EXCEEDED",
                        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                        errors={"code": "OTP_ATTEMPTS_EXCEEDED", "remaining_attempts": 0},
                    )
                }
            return {
                "error": AuthServiceError(
                    "Invalid verification code. Please check the code sent to your new email.",
                    code="OTP_INVALID",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    errors={
                        "code": "OTP_INVALID",
                        "otp": ["Invalid verification code."],
                        "remaining_attempts": remaining,
                    },
                )
            }

        if User.objects.filter(email=record.new_email).exclude(pk=user.pk).exists():
            record.invalidated_at = now
            record.save(update_fields=["invalidated_at", "updated_at"])
            return {
                "error": AuthServiceError(
                    "This email address was claimed by another account.",
                    code="EMAIL_ALREADY_IN_USE",
                    status_code=status.HTTP_409_CONFLICT,
                )
            }

        previous_email = user.email
        try:
            user.email = record.new_email
            user.is_email_verified = True
            user.email_verified_at = now
            user.save(
                update_fields=["email", "is_email_verified", "email_verified_at", "updated_at"]
            )
        except IntegrityError as exc:
            raise AuthServiceError(
                "This email address is not available.",
                code="EMAIL_ALREADY_IN_USE",
                status_code=status.HTTP_409_CONFLICT,
            ) from exc

        record.consumed_at = now
        record.save(update_fields=["consumed_at", "updated_at"])

        record_audit_event(
            user=user,
            action=AuditAction.EMAIL_CHANGE_CONFIRMED,
            ip_address=ip_address,
            user_agent=user_agent,
        )

    # Notify previous email address (best effort)
    try:
        send_email_change_security_notice(
            old_email=previous_email,
            new_email=user.email,
            full_name=user.get_full_name(),
            completed=True,
        )
    except EmailDeliveryError:
        logger.warning("Could not deliver email-change completion notice to old address")

    return {"user": user, "previous_email": previous_email}


def build_personal_data_export(*, user, ip_address=None, user_agent=""):
    """Assemble a safe JSON-serializable personal data export for the authenticated owner only.

    Explicitly excludes password hashes, salts, OTPs, reset tokens, JWTs, and internal keys.
    """
    profile = get_or_create_profile(user)
    prefs = get_or_create_preferences(user)
    completion_pct, _ = profile.compute_completion()

    recent_audit = list(
        AccountAuditLog.objects.filter(user_id_snapshot=user.id)
        .order_by("-created_at")[:100]
        .values("id", "action", "created_at", "metadata")
    )
    serialized_audit = [
        {
            "id": str(row["id"]),
            "action": row["action"],
            "timestamp": row["created_at"].isoformat() if row["created_at"] else None,
            "metadata": row["metadata"] or {},
        }
        for row in recent_audit
    ]

    record_audit_event(
        user=user,
        action=AuditAction.DATA_EXPORTED,
        ip_address=ip_address,
        user_agent=user_agent,
    )

    return {
        "export_schema_version": "1.0",
        "exported_at": timezone.now().isoformat(),
        "service": "MailGenius AI",
        "notice": (
            "This export contains personal profile, preference, and account activity data "
            "stored for your account. Password hashes, authentication tokens, OTP codes, "
            "and internal security secrets are intentionally excluded."
        ),
        "account": {
            "id": str(user.id),
            "email": user.email,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "full_name": user.get_full_name(),
            "role": user.role,
            "account_status": user.account_status,
            "is_email_verified": user.is_email_verified,
            "email_verified_at": (
                user.email_verified_at.isoformat() if user.email_verified_at else None
            ),
            "terms_accepted_at": (
                user.terms_accepted_at.isoformat() if user.terms_accepted_at else None
            ),
            "date_joined": user.date_joined.isoformat() if user.date_joined else None,
            "last_login": user.last_login.isoformat() if user.last_login else None,
        },
        "profile": {
            "id": str(profile.id),
            "has_avatar": profile.has_avatar,
            "avatar_content_type": profile.avatar_content_type or None,
            "avatar_size_bytes": profile.avatar_size_bytes,
            "avatar_updated_at": (
                profile.avatar_updated_at.isoformat() if profile.avatar_updated_at else None
            ),
            "phone_number": profile.phone_number,
            "country": profile.country,
            "state": profile.state,
            "city": profile.city,
            "timezone": profile.timezone,
            "preferred_language": profile.preferred_language,
            "bio": profile.bio,
            "job_title": profile.job_title,
            "company": profile.company,
            "industry": profile.industry,
            "experience_level": profile.experience_level,
            "employment_status": profile.employment_status,
            "education_level": profile.education_level,
            "use_cases": list(profile.use_cases or []),
            "other_use_case": profile.other_use_case,
            "profile_completion_percentage": completion_pct,
            "onboarding_completed": profile.onboarding_completed,
            "onboarding_completed_at": (
                profile.onboarding_completed_at.isoformat()
                if profile.onboarding_completed_at
                else None
            ),
            "created_at": profile.created_at.isoformat() if profile.created_at else None,
            "updated_at": profile.updated_at.isoformat() if profile.updated_at else None,
        },
        "preferences": {
            "ai_writing": {
                "default_email_tone": prefs.default_email_tone,
                "custom_tone_description": prefs.custom_tone_description,
                "default_email_length": prefs.default_email_length,
                "preferred_writing_language": prefs.preferred_writing_language,
                "formality_preference": prefs.formality_preference,
                "writing_style": prefs.writing_style,
                "signature_behavior": prefs.signature_behavior,
                "default_signature_text": prefs.default_signature_text,
            },
            "application": {
                "theme": prefs.theme,
                "interface_language": prefs.interface_language,
                "timezone": prefs.timezone,
                "date_format": prefs.date_format,
                "time_format": prefs.time_format,
            },
            "notifications": {
                "email_notifications": prefs.email_notifications,
                "product_updates": prefs.product_updates,
                "security_notifications": prefs.security_notifications,
                "usage_alerts": prefs.usage_alerts,
                "scheduled_email_reminders": prefs.scheduled_email_reminders,
                "follow_up_reminders": prefs.follow_up_reminders,
            },
            "updated_at": prefs.updated_at.isoformat() if prefs.updated_at else None,
        },
        "account_audit_log": serialized_audit,
    }


def request_account_deletion(*, user, current_password, reason="", ip_address=None, user_agent=""):
    """Step 1 of account deletion: verify password and issue a short-lived hashed token."""
    if not user.check_password(current_password):
        raise AuthServiceError(
            "Your current password is incorrect.",
            code="INVALID_CURRENT_PASSWORD",
            status_code=status.HTTP_400_BAD_REQUEST,
            errors={"current_password": ["Your current password is incorrect."]},
        )

    now = timezone.now()
    expiry_minutes = int(getattr(settings, "ACCOUNT_DELETION_TOKEN_EXPIRY_MINUTES", 15))
    max_attempts = int(getattr(settings, "ACCOUNT_DELETION_MAX_ATTEMPTS", 5))
    grace_days = int(getattr(settings, "ACCOUNT_DELETION_GRACE_DAYS", 30))

    with transaction.atomic():
        AccountDeletionRequest.objects.filter(
            user=user,
            confirmed_at__isnull=True,
            invalidated_at__isnull=True,
        ).update(invalidated_at=now, updated_at=now)

        raw_token = generate_reset_token()
        salt = generate_salt()
        token_hash = hash_secret(raw_token, salt, purpose=ACCOUNT_DELETION_PURPOSE)

        deletion_req = AccountDeletionRequest.objects.create(
            user=user,
            token_hash=token_hash,
            salt=salt,
            reason=(reason or "").strip()[:500],
            expires_at=now + timedelta(minutes=expiry_minutes),
            max_attempts=max_attempts,
            ip_address=ip_address,
            user_agent=user_agent,
        )

        record_audit_event(
            user=user,
            action=AuditAction.ACCOUNT_DELETION_REQUESTED,
            ip_address=ip_address,
            user_agent=user_agent,
            metadata={"grace_days": grace_days},
        )

    return {
        "confirmation_token": raw_token,
        "required_phrase": ACCOUNT_DELETION_CONFIRMATION_PHRASE,
        "expires_at": deletion_req.expires_at,
        "grace_period_days": grace_days,
    }


def confirm_account_deletion(
    *,
    user,
    confirmation_token,
    confirmation_phrase,
    current_password,
    ip_address=None,
    user_agent="",
):
    """Step 2 of account deletion: verify password + phrase + hashed token, scrub PII & deactivate.

    Retention policy:
      - Immediately disables sign-in (is_active=False, unusable password) & revokes all JWT tokens.
      - Immediately removes uploaded avatar file and scrubs mutable profile contact/bio fields.
      - Marks deleted_at and deletion_scheduled_purge_at (default 30 days grace/retention window).
      - Preserves immutable AccountAuditLog records for security/legal accountability.
    """
    if (confirmation_phrase or "").strip() != ACCOUNT_DELETION_CONFIRMATION_PHRASE:
        raise AuthServiceError(
            f'Please type "{ACCOUNT_DELETION_CONFIRMATION_PHRASE}" exactly to confirm deletion.',
            code="INVALID_CONFIRMATION_PHRASE",
            status_code=status.HTTP_400_BAD_REQUEST,
            errors={
                "confirmation_phrase": [
                    f'You must type "{ACCOUNT_DELETION_CONFIRMATION_PHRASE}" exactly.'
                ]
            },
        )

    if not user.check_password(current_password):
        raise AuthServiceError(
            "Your current password is incorrect.",
            code="INVALID_CURRENT_PASSWORD",
            status_code=status.HTTP_400_BAD_REQUEST,
            errors={"current_password": ["Your current password is incorrect."]},
        )

    cleaned_token = str(confirmation_token or "").strip()
    now = timezone.now()
    grace_days = int(getattr(settings, "ACCOUNT_DELETION_GRACE_DAYS", 30))
    purge_at = now + timedelta(days=grace_days)

    avatar_key_to_delete = ""

    with transaction.atomic():
        record = (
            AccountDeletionRequest.objects.select_for_update()
            .filter(
                user=user,
                confirmed_at__isnull=True,
                invalidated_at__isnull=True,
            )
            .order_by("-created_at")
            .first()
        )
        if record is None:
            raise AuthServiceError(
                "No pending account deletion request was found. Please start the request again.",
                code="DELETION_REQUEST_NOT_FOUND",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        if now >= record.expires_at:
            record.invalidated_at = now
            record.save(update_fields=["invalidated_at", "updated_at"])
            return {
                "error": AuthServiceError(
                    "This account deletion confirmation has expired. Please start a new request.",
                    code="DELETION_TOKEN_EXPIRED",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            }

        if record.attempt_count >= record.max_attempts:
            record.invalidated_at = now
            record.save(update_fields=["invalidated_at", "updated_at"])
            return {
                "error": AuthServiceError(
                    "Too many invalid confirmation attempts. Please start a new deletion request.",
                    code="DELETION_ATTEMPTS_EXCEEDED",
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                )
            }

        if not verify_secret(
            cleaned_token,
            record.salt,
            record.token_hash,
            purpose=ACCOUNT_DELETION_PURPOSE,
        ):
            record.attempt_count += 1
            update_fields = ["attempt_count", "updated_at"]
            if record.attempt_count >= record.max_attempts:
                record.invalidated_at = now
                update_fields.append("invalidated_at")
            record.save(update_fields=update_fields)
            return {
                "error": AuthServiceError(
                    "Invalid deletion confirmation token.",
                    code="DELETION_TOKEN_INVALID",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            }

        # Scrub mutable profile PII and capture avatar key for post-commit storage removal
        profile = get_or_create_profile(user)
        avatar_key_to_delete = profile.avatar_storage_key
        profile.avatar_storage_key = ""
        profile.avatar_content_type = ""
        profile.avatar_size_bytes = 0
        profile.avatar_updated_at = None
        profile.phone_number = ""
        profile.bio = ""
        profile.state = ""
        profile.city = ""
        profile.job_title = ""
        profile.company = ""
        profile.other_use_case = ""
        profile.version += 1
        profile.save()

        # Invalidate any pending email-change requests
        EmailChangeRequest.objects.filter(
            user=user,
            consumed_at__isnull=True,
            invalidated_at__isnull=True,
        ).update(invalidated_at=now, updated_at=now)

        # Deactivate & mark user pending purge with retention window
        user.is_active = False
        user.deleted_at = now
        user.deletion_scheduled_purge_at = purge_at
        user.set_unusable_password()
        user.save(
            update_fields=[
                "is_active",
                "deleted_at",
                "deletion_scheduled_purge_at",
                "password",
                "updated_at",
            ]
        )

        record.confirmed_at = now
        record.scheduled_purge_at = purge_at
        record.save(update_fields=["confirmed_at", "scheduled_purge_at", "updated_at"])

        revoked_count = revoke_all_user_refresh_tokens(user)

        record_audit_event(
            user=user,
            action=AuditAction.ACCOUNT_DELETION_CONFIRMED,
            ip_address=ip_address,
            user_agent=user_agent,
            metadata={
                "scheduled_purge_at": purge_at.isoformat(),
                "revoked_sessions": revoked_count,
                "retention_strategy": "soft_deactivate_and_pii_scrub",
            },
        )

    if avatar_key_to_delete:
        delete_storage_key_safely(avatar_key_to_delete, expected_user_id=user.id)

    return {
        "deleted": True,
        "deleted_at": now,
        "scheduled_purge_at": purge_at,
        "grace_period_days": grace_days,
        "revoked_sessions": revoked_count,
    }
