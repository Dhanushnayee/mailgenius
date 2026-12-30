"""Business logic services for user profiles, onboarding wizard, and preferences."""

from django.db import transaction
from django.utils import timezone
from rest_framework import status

from apps.accounts.constants import (
    ONBOARDING_MAX_STEP,
    ONBOARDING_MIN_STEP,
    AuditAction,
)
from apps.accounts.profile_models import UserPreferences, UserProfile
from apps.accounts.services.audit_service import record_audit_event
from apps.accounts.services.auth_service import AuthServiceError, split_full_name

_PROFILE_MUTABLE_FIELDS = (
    "phone_number",
    "country",
    "state",
    "city",
    "timezone",
    "preferred_language",
    "bio",
    "job_title",
    "company",
    "industry",
    "experience_level",
    "employment_status",
    "education_level",
    "use_cases",
    "other_use_case",
)

_PREFERENCES_MUTABLE_FIELDS = (
    "default_email_tone",
    "custom_tone_description",
    "default_email_length",
    "preferred_writing_language",
    "formality_preference",
    "writing_style",
    "signature_behavior",
    "default_signature_text",
    "theme",
    "interface_language",
    "timezone",
    "date_format",
    "time_format",
    "in_app_notifications",
    "email_notifications",
    "product_updates",
    "security_notifications",
    "usage_alerts",
    "scheduled_email_reminders",
    "follow_up_reminders",
    "automation_notifications",
    "gmail_notifications",
)


def get_or_create_profile(user):
    """Fetch or lazily initialize a user's 1:1 UserProfile record."""
    profile, _ = UserProfile.objects.select_related("user").get_or_create(user=user)
    return profile


def get_or_create_preferences(user):
    """Fetch or lazily initialize a user's 1:1 UserPreferences record."""
    prefs, _ = UserPreferences.objects.select_related("user").get_or_create(user=user)
    return prefs


def update_user_profile(
    *,
    user,
    validated_data,
    ip_address=None,
    user_agent="",
    audit_action=AuditAction.PROFILE_UPDATED,
):
    """Persist validated profile & canonical User name updates with optimistic concurrency check."""
    data = dict(validated_data)
    expected_version = data.pop("expected_version", None)
    full_name = data.pop("full_name", None)
    first_name = data.pop("first_name", None)
    last_name = data.pop("last_name", None)

    changed_fields = []

    with transaction.atomic():
        profile = UserProfile.objects.select_for_update().filter(user=user).first()
        if profile is None:
            profile = UserProfile.objects.create(user=user)

        if expected_version is not None and profile.version != expected_version:
            raise AuthServiceError(
                "Your profile was updated elsewhere. Please refresh and try saving again.",
                code="VERSION_CONFLICT",
                status_code=status.HTTP_409_CONFLICT,
                errors={
                    "code": "VERSION_CONFLICT",
                    "current_version": profile.version,
                },
            )

        user_update_fields = []
        if full_name is not None:
            next_first, next_last = split_full_name(full_name)
            if next_first != user.first_name or next_last != user.last_name:
                user.first_name = next_first
                user.last_name = next_last
                user_update_fields.extend(["first_name", "last_name"])
                changed_fields.append("full_name")
        else:
            if first_name is not None and first_name != user.first_name:
                user.first_name = first_name
                user_update_fields.append("first_name")
                changed_fields.append("first_name")
            if last_name is not None and last_name != user.last_name:
                user.last_name = last_name
                user_update_fields.append("last_name")
                changed_fields.append("last_name")

        if user_update_fields:
            user_update_fields.append("updated_at")
            user.save(update_fields=user_update_fields)

        profile_update_fields = []
        for field_name in _PROFILE_MUTABLE_FIELDS:
            if field_name in data:
                new_value = data[field_name]
                if getattr(profile, field_name) != new_value:
                    setattr(profile, field_name, new_value)
                    profile_update_fields.append(field_name)
                    changed_fields.append(field_name)

        # Clear other_use_case automatically when 'other' is no longer selected
        if "use_cases" in data and "other" not in (profile.use_cases or []):
            if profile.other_use_case:
                profile.other_use_case = ""
                if "other_use_case" not in profile_update_fields:
                    profile_update_fields.append("other_use_case")

        if profile_update_fields or user_update_fields:
            profile.version += 1
            profile_update_fields.extend(["version", "updated_at"])
            profile.save(update_fields=profile_update_fields)

            # Keep UserPreferences.timezone aligned when profile timezone changes
            if "timezone" in data:
                prefs = get_or_create_preferences(user)
                if prefs.timezone != data["timezone"]:
                    prefs.timezone = data["timezone"]
                    prefs.version += 1
                    prefs.save(update_fields=["timezone", "version", "updated_at"])

            record_audit_event(
                user=user,
                action=audit_action,
                ip_address=ip_address,
                user_agent=user_agent,
                metadata={"fields": sorted(set(changed_fields))},
            )

    profile.user = user
    return profile


def update_user_preferences(*, user, validated_data, ip_address=None, user_agent=""):
    """Persist validated AI writing, app display, and notification preferences."""
    data = dict(validated_data)
    expected_version = data.pop("expected_version", None)
    changed_fields = []

    with transaction.atomic():
        prefs = UserPreferences.objects.select_for_update().filter(user=user).first()
        if prefs is None:
            prefs = UserPreferences.objects.create(user=user)

        if expected_version is not None and prefs.version != expected_version:
            raise AuthServiceError(
                "Your preferences were updated elsewhere. Please refresh and try again.",
                code="VERSION_CONFLICT",
                status_code=status.HTTP_409_CONFLICT,
                errors={
                    "code": "VERSION_CONFLICT",
                    "current_version": prefs.version,
                },
            )

        update_fields = []
        for field_name in _PREFERENCES_MUTABLE_FIELDS:
            if field_name in data:
                new_value = data[field_name]
                if getattr(prefs, field_name) != new_value:
                    setattr(prefs, field_name, new_value)
                    update_fields.append(field_name)
                    changed_fields.append(field_name)

        if prefs.default_email_tone != "custom" and "default_email_tone" in data:
            if "custom_tone_description" not in data and prefs.custom_tone_description:
                prefs.custom_tone_description = ""
                update_fields.append("custom_tone_description")

        if update_fields:
            prefs.version += 1
            update_fields.extend(["version", "updated_at"])
            prefs.save(update_fields=update_fields)

            # Keep profile timezone aligned when application timezone is changed
            if "timezone" in data:
                profile = get_or_create_profile(user)
                if profile.timezone != data["timezone"]:
                    profile.timezone = data["timezone"]
                    profile.version += 1
                    profile.save(update_fields=["timezone", "version", "updated_at"])

            record_audit_event(
                user=user,
                action=AuditAction.PREFERENCES_UPDATED,
                ip_address=ip_address,
                user_agent=user_agent,
                metadata={"fields": sorted(set(changed_fields))},
            )

    return prefs


def save_onboarding_progress(*, user, validated_data, ip_address=None, user_agent=""):
    """Save step-by-step onboarding progress atomically across User, Profile, and Preferences."""
    data = dict(validated_data)
    restart = bool(data.pop("restart", False))
    current_step = data.pop("current_step", None)
    skipped_steps = data.pop("skipped_steps", None)
    profile_payload = data.pop("profile", None) or {}
    preferences_payload = data.pop("preferences", None) or {}

    with transaction.atomic():
        profile = UserProfile.objects.select_for_update().filter(user=user).first()
        if profile is None:
            profile = UserProfile.objects.create(user=user)
        prefs = UserPreferences.objects.select_for_update().filter(user=user).first()
        if prefs is None:
            prefs = UserPreferences.objects.create(user=user)

        step_update_fields = []
        if restart:
            profile.onboarding_completed = False
            profile.onboarding_completed_at = None
            profile.onboarding_current_step = ONBOARDING_MIN_STEP
            profile.onboarding_skipped_steps = []
            step_update_fields.extend(
                [
                    "onboarding_completed",
                    "onboarding_completed_at",
                    "onboarding_current_step",
                    "onboarding_skipped_steps",
                ]
            )
            record_audit_event(
                user=user,
                action=AuditAction.ONBOARDING_RESTARTED,
                ip_address=ip_address,
                user_agent=user_agent,
            )
        else:
            if current_step is not None:
                bounded_step = max(ONBOARDING_MIN_STEP, min(ONBOARDING_MAX_STEP, int(current_step)))
                if profile.onboarding_current_step != bounded_step:
                    profile.onboarding_current_step = bounded_step
                    step_update_fields.append("onboarding_current_step")
            if skipped_steps is not None:
                clean_skipped = sorted(
                    {
                        int(s)
                        for s in skipped_steps
                        if ONBOARDING_MIN_STEP <= int(s) <= ONBOARDING_MAX_STEP
                    }
                )
                if profile.onboarding_skipped_steps != clean_skipped:
                    profile.onboarding_skipped_steps = clean_skipped
                    step_update_fields.append("onboarding_skipped_steps")

        if step_update_fields:
            profile.version += 1
            step_update_fields.extend(["version", "updated_at"])
            profile.save(update_fields=step_update_fields)

        if profile_payload:
            profile = update_user_profile(
                user=user,
                validated_data=profile_payload,
                ip_address=ip_address,
                user_agent=user_agent,
                audit_action=AuditAction.ONBOARDING_UPDATED,
            )

        if preferences_payload:
            prefs = update_user_preferences(
                user=user,
                validated_data=preferences_payload,
                ip_address=ip_address,
                user_agent=user_agent,
            )

    profile.refresh_from_db()
    prefs.refresh_from_db()
    profile.user = user
    return profile, prefs


def complete_onboarding(*, user, validated_data, ip_address=None, user_agent=""):
    """Persist final onboarding summary payload and mark onboarding_completed atomically."""
    data = dict(validated_data or {})
    profile_payload = data.get("profile") or {}
    preferences_payload = data.get("preferences") or {}
    skipped_steps = data.get("skipped_steps")

    with transaction.atomic():
        if profile_payload:
            update_user_profile(
                user=user,
                validated_data=profile_payload,
                ip_address=ip_address,
                user_agent=user_agent,
                audit_action=AuditAction.ONBOARDING_UPDATED,
            )

        if preferences_payload:
            update_user_preferences(
                user=user,
                validated_data=preferences_payload,
                ip_address=ip_address,
                user_agent=user_agent,
            )

        user.refresh_from_db()
        if not user.get_full_name().strip():
            raise AuthServiceError(
                "Please provide your full name before completing onboarding.",
                code="FULL_NAME_REQUIRED",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors={"full_name": ["Full name is required to finish setup."]},
            )

        profile = UserProfile.objects.select_for_update().get(user=user)
        now = timezone.now()
        profile.onboarding_completed = True
        profile.onboarding_completed_at = now
        profile.onboarding_current_step = ONBOARDING_MAX_STEP
        if skipped_steps is not None:
            profile.onboarding_skipped_steps = sorted(
                {
                    int(s)
                    for s in skipped_steps
                    if ONBOARDING_MIN_STEP <= int(s) <= ONBOARDING_MAX_STEP
                }
            )
        profile.version += 1
        profile.save(
            update_fields=[
                "onboarding_completed",
                "onboarding_completed_at",
                "onboarding_current_step",
                "onboarding_skipped_steps",
                "version",
                "updated_at",
            ]
        )

        record_audit_event(
            user=user,
            action=AuditAction.ONBOARDING_COMPLETED,
            ip_address=ip_address,
            user_agent=user_agent,
            metadata={"completion_percentage": profile.profile_completion_percentage},
        )

        prefs = get_or_create_preferences(user)

    profile.user = user
    return profile, prefs
