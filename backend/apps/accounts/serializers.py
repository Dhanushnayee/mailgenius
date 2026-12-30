"""DRF serializers for authentication requests and safe user responses."""

import re

from django.contrib.auth import get_user_model
from rest_framework import serializers

from core.validators import validate_no_crlf

User = get_user_model()

_OTP_PATTERN = re.compile(r"^\d{6}$")


class UserPublicSerializer(serializers.ModelSerializer):
    """Safe user profile projection — never exposes password hashes, OTPs, or tokens."""

    full_name = serializers.SerializerMethodField()
    account_status = serializers.SerializerMethodField()
    onboarding_completed = serializers.SerializerMethodField()
    has_avatar = serializers.SerializerMethodField()
    avatar_url = serializers.SerializerMethodField()
    role_label = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            "id",
            "full_name",
            "first_name",
            "last_name",
            "email",
            "role",
            "role_label",
            "is_staff",
            "is_email_verified",
            "email_verified_at",
            "is_active",
            "account_status",
            "onboarding_completed",
            "has_avatar",
            "avatar_url",
            "date_joined",
        )
        read_only_fields = fields

    def _get_profile(self, obj):
        try:
            return obj.profile
        except Exception:
            return None

    def get_full_name(self, obj):
        return obj.get_full_name()

    def get_account_status(self, obj):
        return obj.account_status

    def get_role_label(self, obj):
        return obj.get_role_display()

    def get_onboarding_completed(self, obj):
        profile = self._get_profile(obj)
        return bool(profile.onboarding_completed) if profile else False

    def get_has_avatar(self, obj):
        profile = self._get_profile(obj)
        return bool(profile and profile.avatar_storage_key)

    def get_avatar_url(self, obj):
        profile = self._get_profile(obj)
        if not profile or not profile.avatar_storage_key:
            return None
        version_ts = (
            int(profile.avatar_updated_at.timestamp()) if profile.avatar_updated_at else 1
        )
        return f"/api/v1/profile/avatar/?v={version_ts}"



class RegisterSerializer(serializers.Serializer):
    """Validates new account registration payloads."""

    full_name = serializers.CharField(
        min_length=2,
        max_length=150,
        trim_whitespace=True,
        validators=[validate_no_crlf],
    )
    email = serializers.EmailField(
        max_length=255,
        validators=[validate_no_crlf],
    )
    password = serializers.CharField(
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
    terms_accepted = serializers.BooleanField()

    def validate_full_name(self, value):
        cleaned = " ".join(value.strip().split())
        if len(cleaned) < 2:
            raise serializers.ValidationError(
                "Please enter your full name (at least 2 characters)."
            )
        return cleaned

    def validate_email(self, value):
        return value.strip().lower()

    def validate_terms_accepted(self, value):
        if value is not True:
            raise serializers.ValidationError(
                "You must accept the terms and conditions to create an account."
            )
        return value

    def validate(self, attrs):
        if attrs.get("password") != attrs.get("confirm_password"):
            raise serializers.ValidationError(
                {"confirm_password": ["Password and confirmation password do not match."]}
            )
        return attrs


class VerifyEmailOTPSerializer(serializers.Serializer):
    """Validates six-digit email verification OTP payloads."""

    email = serializers.EmailField(max_length=255, validators=[validate_no_crlf])
    otp = serializers.CharField(
        min_length=6,
        max_length=6,
        trim_whitespace=True,
        write_only=True,
    )

    def validate_email(self, value):
        return value.strip().lower()

    def validate_otp(self, value):
        cleaned = value.strip()
        if not _OTP_PATTERN.match(cleaned):
            raise serializers.ValidationError("Enter a valid 6-digit numeric verification code.")
        return cleaned


class ResendOTPSerializer(serializers.Serializer):
    """Validates email OTP resend requests."""

    email = serializers.EmailField(max_length=255, validators=[validate_no_crlf])

    def validate_email(self, value):
        return value.strip().lower()


class LoginSerializer(serializers.Serializer):
    """Validates email/password login requests."""

    email = serializers.EmailField(max_length=255, validators=[validate_no_crlf])
    password = serializers.CharField(
        write_only=True,
        min_length=1,
        max_length=128,
        trim_whitespace=False,
        style={"input_type": "password"},
    )
    remember_me = serializers.BooleanField(required=False, default=False)

    def validate_email(self, value):
        return value.strip().lower()


class PasswordResetRequestSerializer(serializers.Serializer):
    """Validates forgot-password requests."""

    email = serializers.EmailField(max_length=255, validators=[validate_no_crlf])

    def validate_email(self, value):
        return value.strip().lower()


class PasswordResetConfirmSerializer(serializers.Serializer):
    """Validates password reset confirmation payloads."""

    email = serializers.EmailField(max_length=255, validators=[validate_no_crlf])
    token = serializers.CharField(
        min_length=16,
        max_length=256,
        trim_whitespace=True,
        write_only=True,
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

    def validate_email(self, value):
        return value.strip().lower()

    def validate(self, attrs):
        if attrs.get("new_password") != attrs.get("confirm_password"):
            raise serializers.ValidationError(
                {"confirm_password": ["New password and confirmation password do not match."]}
            )
        return attrs


class StandardEnvelopeSerializer(serializers.Serializer):
    """Generic OpenAPI schema helper documenting the standard response envelope."""

    success = serializers.BooleanField()
    message = serializers.CharField()
    data = serializers.DictField(allow_null=True, required=False)
    errors = serializers.DictField(allow_null=True, required=False)
