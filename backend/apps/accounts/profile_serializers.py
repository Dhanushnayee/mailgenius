"""DRF serializers for Phase 06 profiles, onboarding, preferences, and account management."""

import re
from zoneinfo import available_timezones

from rest_framework import serializers

from apps.accounts.constants import (
    ALLOWED_USE_CASE_VALUES,
    ONBOARDING_MAX_STEP,
    ONBOARDING_MIN_STEP,
    DateFormatPreference,
    EducationLevel,
    EmailLength,
    EmailTone,
    EmploymentStatus,
    ExperienceLevel,
    FormalityPreference,
    Industry,
    SignatureBehavior,
    SupportedLanguage,
    ThemePreference,
    TimeFormatPreference,
    WritingStyle,
)
from apps.accounts.profile_models import EmailChangeRequest, UserPreferences, UserProfile
from core.validators import validate_no_crlf

_AVAILABLE_TIMEZONES = available_timezones()
_PHONE_PATTERN = re.compile(r"^\+?[0-9][0-9\s().\-]{5,24}$")
_OTP_PATTERN = re.compile(r"^\d{6}$")

_RESTRICTED_USER_MUTATION_FIELDS = frozenset(
    {
        "role",
        "is_staff",
        "is_superuser",
        "is_active",
        "is_email_verified",
        "email_verified_at",
        "user",
        "user_id",
        "id",
        "email",
        "groups",
        "user_permissions",
        "deleted_at",
    }
)


def _reject_restricted_fields(raw_data):
    """Explicitly reject attempts to tamper with backend-controlled identity/role fields."""
    if not isinstance(raw_data, dict):
        return
    forbidden = sorted(set(raw_data.keys()) & _RESTRICTED_USER_MUTATION_FIELDS)
    if forbidden:
        raise serializers.ValidationError(
            {
                field: ["This field is managed by the system and cannot be modified here."]
                for field in forbidden
            }
        )


def _validate_iana_timezone(value):
    cleaned = (value or "").strip()
    if not cleaned:
        raise serializers.ValidationError("Please choose a valid IANA time zone.")
    if cleaned not in _AVAILABLE_TIMEZONES:
        raise serializers.ValidationError(
            "Invalid IANA time zone. Example values: UTC, America/New_York, Asia/Kolkata."
        )
    return cleaned


def _validate_phone_number(value):
    cleaned = (value or "").strip()
    if not cleaned:
        return ""
    if not _PHONE_PATTERN.match(cleaned):
        raise serializers.ValidationError(
            "Enter a valid phone number using digits, spaces, parentheses, hyphens, or leading +."
        )
    digits = [ch for ch in cleaned if ch.isdigit()]
    if len(digits) < 7 or len(digits) > 15:
        raise serializers.ValidationError("Phone number must contain between 7 and 15 digits.")
    return cleaned


def _validate_use_cases_list(value):
    if value is None:
        return []
    if not isinstance(value, list):
        raise serializers.ValidationError("Use cases must be a list of valid selections.")
    deduped = []
    seen = set()
    invalid = []
    for item in value:
        if not isinstance(item, str):
            invalid.append(str(item))
            continue
        slug = item.strip().lower()
        if slug not in ALLOWED_USE_CASE_VALUES:
            invalid.append(slug)
            continue
        if slug not in seen:
            seen.add(slug)
            deduped.append(slug)
    if invalid:
        raise serializers.ValidationError(
            f"Unsupported use case selection(s): {', '.join(invalid)}."
        )
    return deduped


class UserProfileSerializer(serializers.ModelSerializer):
    """Read serializer projecting the authenticated user's profile without duplicating User cols."""

    user_id = serializers.UUIDField(source="user.id", read_only=True)
    full_name = serializers.SerializerMethodField()
    first_name = serializers.CharField(source="user.first_name", read_only=True)
    last_name = serializers.CharField(source="user.last_name", read_only=True)
    email = serializers.EmailField(source="user.email", read_only=True)
    is_email_verified = serializers.BooleanField(source="user.is_email_verified", read_only=True)
    account_status = serializers.SerializerMethodField()
    date_joined = serializers.DateTimeField(source="user.date_joined", read_only=True)
    role = serializers.CharField(source="user.role", read_only=True)
    role_label = serializers.SerializerMethodField()
    has_avatar = serializers.BooleanField(read_only=True)
    avatar_url = serializers.SerializerMethodField()
    profile_completion_percentage = serializers.SerializerMethodField()
    missing_fields = serializers.SerializerMethodField()
    pending_email_change = serializers.SerializerMethodField()

    class Meta:
        model = UserProfile
        fields = (
            "id",
            "user_id",
            "full_name",
            "first_name",
            "last_name",
            "email",
            "is_email_verified",
            "account_status",
            "date_joined",
            "role",
            "role_label",
            "has_avatar",
            "avatar_url",
            "avatar_content_type",
            "avatar_size_bytes",
            "avatar_updated_at",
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
            "profile_completion_percentage",
            "missing_fields",
            "onboarding_completed",
            "onboarding_completed_at",
            "onboarding_current_step",
            "onboarding_skipped_steps",
            "pending_email_change",
            "version",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields

    def get_full_name(self, obj):
        return obj.user.get_full_name()

    def get_account_status(self, obj):
        return obj.user.account_status

    def get_role_label(self, obj):
        return obj.user.get_role_display()

    def get_avatar_url(self, obj):
        if not obj.avatar_storage_key:
            return None
        version_ts = int(obj.avatar_updated_at.timestamp()) if obj.avatar_updated_at else 1
        return f"/api/v1/profile/avatar/?v={version_ts}"

    def get_profile_completion_percentage(self, obj):
        pct, _ = obj.compute_completion()
        return pct

    def get_missing_fields(self, obj):
        _, missing = obj.compute_completion()
        return missing

    def get_pending_email_change(self, obj):
        req = (
            EmailChangeRequest.objects.filter(
                user=obj.user,
                consumed_at__isnull=True,
                invalidated_at__isnull=True,
            )
            .order_by("-created_at")
            .first()
        )
        if req is None or req.is_expired:
            return None
        return {
            "new_email": req.new_email,
            "expires_at": req.expires_at.isoformat(),
        }


class ProfileUpdateSerializer(serializers.Serializer):
    """Validates partial updates to the authenticated user's profile."""

    expected_version = serializers.IntegerField(min_value=1, required=False)
    full_name = serializers.CharField(
        min_length=2,
        max_length=150,
        required=False,
        trim_whitespace=True,
        validators=[validate_no_crlf],
    )
    first_name = serializers.CharField(
        max_length=150,
        required=False,
        allow_blank=True,
        trim_whitespace=True,
        validators=[validate_no_crlf],
    )
    last_name = serializers.CharField(
        max_length=150,
        required=False,
        allow_blank=True,
        trim_whitespace=True,
        validators=[validate_no_crlf],
    )
    phone_number = serializers.CharField(
        max_length=32,
        required=False,
        allow_blank=True,
        trim_whitespace=True,
        validators=[validate_no_crlf],
    )
    country = serializers.CharField(
        max_length=100,
        required=False,
        allow_blank=True,
        trim_whitespace=True,
        validators=[validate_no_crlf],
    )
    state = serializers.CharField(
        max_length=100,
        required=False,
        allow_blank=True,
        trim_whitespace=True,
        validators=[validate_no_crlf],
    )
    city = serializers.CharField(
        max_length=100,
        required=False,
        allow_blank=True,
        trim_whitespace=True,
        validators=[validate_no_crlf],
    )
    timezone = serializers.CharField(
        max_length=64,
        required=False,
        trim_whitespace=True,
        validators=[validate_no_crlf],
    )
    preferred_language = serializers.ChoiceField(
        choices=SupportedLanguage.choices,
        required=False,
    )
    bio = serializers.CharField(
        max_length=1000,
        required=False,
        allow_blank=True,
        trim_whitespace=True,
    )
    job_title = serializers.CharField(
        max_length=120,
        required=False,
        allow_blank=True,
        trim_whitespace=True,
        validators=[validate_no_crlf],
    )
    company = serializers.CharField(
        max_length=150,
        required=False,
        allow_blank=True,
        trim_whitespace=True,
        validators=[validate_no_crlf],
    )
    industry = serializers.ChoiceField(
        choices=Industry.choices,
        required=False,
        allow_blank=True,
    )
    experience_level = serializers.ChoiceField(
        choices=ExperienceLevel.choices,
        required=False,
        allow_blank=True,
    )
    employment_status = serializers.ChoiceField(
        choices=EmploymentStatus.choices,
        required=False,
        allow_blank=True,
    )
    education_level = serializers.ChoiceField(
        choices=EducationLevel.choices,
        required=False,
        allow_blank=True,
    )
    use_cases = serializers.ListField(
        child=serializers.CharField(max_length=40),
        required=False,
        allow_empty=True,
    )
    other_use_case = serializers.CharField(
        max_length=160,
        required=False,
        allow_blank=True,
        trim_whitespace=True,
        validators=[validate_no_crlf],
    )

    def to_internal_value(self, data):
        _reject_restricted_fields(data)
        return super().to_internal_value(data)

    def validate_full_name(self, value):
        cleaned = " ".join(value.strip().split())
        if len(cleaned) < 2:
            raise serializers.ValidationError("Full name must be at least 2 characters.")
        return cleaned

    def validate_phone_number(self, value):
        return _validate_phone_number(value)

    def validate_timezone(self, value):
        return _validate_iana_timezone(value)

    def validate_use_cases(self, value):
        return _validate_use_cases_list(value)


class AvatarUploadSerializer(serializers.Serializer):
    """OpenAPI/validation wrapper for multipart avatar upload."""

    avatar = serializers.FileField(required=True)


class UserPreferencesSerializer(serializers.ModelSerializer):
    """Read serializer for persisted AI writing, application, and notification preferences."""

    class Meta:
        model = UserPreferences
        fields = (
            "id",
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
            "billing_notifications",
            "usage_alerts",
            "scheduled_email_reminders",
            "follow_up_reminders",
            "automation_notifications",
            "gmail_notifications",
            "version",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class UserPreferencesUpdateSerializer(serializers.Serializer):
    """Validates partial updates to user preferences."""

    expected_version = serializers.IntegerField(min_value=1, required=False)

    # AI writing preferences
    default_email_tone = serializers.ChoiceField(choices=EmailTone.choices, required=False)
    custom_tone_description = serializers.CharField(
        max_length=200,
        required=False,
        allow_blank=True,
        trim_whitespace=True,
        validators=[validate_no_crlf],
    )
    default_email_length = serializers.ChoiceField(choices=EmailLength.choices, required=False)
    preferred_writing_language = serializers.ChoiceField(
        choices=SupportedLanguage.choices,
        required=False,
    )
    formality_preference = serializers.ChoiceField(
        choices=FormalityPreference.choices,
        required=False,
    )
    writing_style = serializers.ChoiceField(choices=WritingStyle.choices, required=False)
    signature_behavior = serializers.ChoiceField(choices=SignatureBehavior.choices, required=False)
    default_signature_text = serializers.CharField(
        max_length=500,
        required=False,
        allow_blank=True,
    )

    # Application preferences
    theme = serializers.ChoiceField(choices=ThemePreference.choices, required=False)
    interface_language = serializers.ChoiceField(choices=SupportedLanguage.choices, required=False)
    timezone = serializers.CharField(
        max_length=64,
        required=False,
        trim_whitespace=True,
        validators=[validate_no_crlf],
    )
    date_format = serializers.ChoiceField(choices=DateFormatPreference.choices, required=False)
    time_format = serializers.ChoiceField(choices=TimeFormatPreference.choices, required=False)

    # Notification preferences
    in_app_notifications = serializers.BooleanField(required=False)
    email_notifications = serializers.BooleanField(required=False)
    product_updates = serializers.BooleanField(required=False)
    security_notifications = serializers.BooleanField(required=False)
    billing_notifications = serializers.BooleanField(required=False)
    usage_alerts = serializers.BooleanField(required=False)
    scheduled_email_reminders = serializers.BooleanField(required=False)
    follow_up_reminders = serializers.BooleanField(required=False)
    automation_notifications = serializers.BooleanField(required=False)
    gmail_notifications = serializers.BooleanField(required=False)

    def to_internal_value(self, data):
        _reject_restricted_fields(data)
        return super().to_internal_value(data)

    def validate_timezone(self, value):
        return _validate_iana_timezone(value)

    def validate(self, attrs):
        tone = attrs.get("default_email_tone")
        custom_desc = attrs.get("custom_tone_description")
        if tone == EmailTone.CUSTOM and custom_desc is not None and not custom_desc.strip():
            raise serializers.ValidationError(
                {
                    "custom_tone_description": [
                        "Describe your custom tone when selecting the Custom tone option."
                    ]
                }
            )
        return attrs


class OnboardingProgressSerializer(serializers.Serializer):
    """Validates onboarding step progress updates or explicit restart."""

    restart = serializers.BooleanField(required=False, default=False)
    current_step = serializers.IntegerField(
        min_value=ONBOARDING_MIN_STEP,
        max_value=ONBOARDING_MAX_STEP,
        required=False,
    )
    skipped_steps = serializers.ListField(
        child=serializers.IntegerField(
            min_value=ONBOARDING_MIN_STEP,
            max_value=ONBOARDING_MAX_STEP,
        ),
        required=False,
        allow_empty=True,
    )
    profile = ProfileUpdateSerializer(required=False)
    preferences = UserPreferencesUpdateSerializer(required=False)

    def to_internal_value(self, data):
        _reject_restricted_fields(data)
        return super().to_internal_value(data)


class OnboardingCompleteSerializer(serializers.Serializer):
    """Validates final onboarding completion payload."""

    skipped_steps = serializers.ListField(
        child=serializers.IntegerField(
            min_value=ONBOARDING_MIN_STEP,
            max_value=ONBOARDING_MAX_STEP,
        ),
        required=False,
        allow_empty=True,
    )
    profile = ProfileUpdateSerializer(required=False)
    preferences = UserPreferencesUpdateSerializer(required=False)

    def to_internal_value(self, data):
        _reject_restricted_fields(data)
        return super().to_internal_value(data)


class ChangePasswordSerializer(serializers.Serializer):
    """Validates authenticated password change payloads."""

    current_password = serializers.CharField(
        write_only=True,
        min_length=1,
        max_length=128,
        trim_whitespace=False,
        style={"input_type": "password"},
    )
    new_password = serializers.CharField(
        write_only=True,
        min_length=10,
        max_length=128,
        trim_whitespace=False,
        style={"input_type": "password"},
    )
    confirm_password = serializers.CharField(
        write_only=True,
        min_length=1,
        max_length=128,
        trim_whitespace=False,
        style={"input_type": "password"},
    )
    keep_current_session = serializers.BooleanField(required=False, default=True)

    def validate(self, attrs):
        if attrs.get("new_password") != attrs.get("confirm_password"):
            raise serializers.ValidationError(
                {"confirm_password": ["New password and confirmation password do not match."]}
            )
        return attrs


class EmailChangeRequestSerializer(serializers.Serializer):
    """Validates request to initiate a verified email address change."""

    current_password = serializers.CharField(
        write_only=True,
        min_length=1,
        max_length=128,
        trim_whitespace=False,
        style={"input_type": "password"},
    )
    new_email = serializers.EmailField(max_length=255, validators=[validate_no_crlf])

    def validate_new_email(self, value):
        return value.strip().lower()


class EmailChangeConfirmSerializer(serializers.Serializer):
    """Validates 6-digit OTP to complete an email address change."""

    otp = serializers.CharField(
        write_only=True,
        min_length=6,
        max_length=6,
        trim_whitespace=True,
    )

    def validate_otp(self, value):
        cleaned = value.strip()
        if not _OTP_PATTERN.match(cleaned):
            raise serializers.ValidationError("Enter a valid 6-digit numeric verification code.")
        return cleaned


class AccountDeletionRequestSerializer(serializers.Serializer):
    """Validates step 1 password reauthentication for account deletion."""

    current_password = serializers.CharField(
        write_only=True,
        min_length=1,
        max_length=128,
        trim_whitespace=False,
        style={"input_type": "password"},
    )
    reason = serializers.CharField(
        max_length=500,
        required=False,
        allow_blank=True,
        trim_whitespace=True,
    )


class AccountDeletionConfirmSerializer(serializers.Serializer):
    """Validates step 2 final confirmation for account deletion."""

    current_password = serializers.CharField(
        write_only=True,
        min_length=1,
        max_length=128,
        trim_whitespace=False,
        style={"input_type": "password"},
    )
    confirmation_token = serializers.CharField(
        write_only=True,
        min_length=16,
        max_length=256,
        trim_whitespace=True,
    )
    confirmation_phrase = serializers.CharField(
        max_length=64,
        trim_whitespace=True,
    )
