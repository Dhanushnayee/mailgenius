"""Phase 06 models: UserProfile, UserPreferences, EmailChangeRequest, deletion & audit logs."""

from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.accounts.constants import (
    ONBOARDING_MAX_STEP,
    ONBOARDING_MIN_STEP,
    AuditAction,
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
from core.models import BaseModel
from core.validators import validate_no_crlf


class UserProfile(BaseModel):
    """Extended personal, professional, avatar, and onboarding profile linked 1:1 to User.

    Name and email live canonically on accounts.User to avoid duplicating identity columns.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile",
    )

    # Private avatar metadata (storage-backend agnostic for local dev or S3/object storage)
    avatar_storage_key = models.CharField(
        "avatar storage key",
        max_length=255,
        blank=True,
        default="",
        validators=[validate_no_crlf],
    )
    avatar_content_type = models.CharField(
        "avatar MIME type",
        max_length=64,
        blank=True,
        default="",
    )
    avatar_size_bytes = models.PositiveIntegerField("avatar size (bytes)", default=0)
    avatar_updated_at = models.DateTimeField("avatar updated at", null=True, blank=True)

    # Basic contact & locale information
    phone_number = models.CharField(
        "phone number",
        max_length=32,
        blank=True,
        default="",
        validators=[validate_no_crlf],
    )
    country = models.CharField(
        "country",
        max_length=100,
        blank=True,
        default="",
        validators=[validate_no_crlf],
    )
    state = models.CharField(
        "state / region",
        max_length=100,
        blank=True,
        default="",
        validators=[validate_no_crlf],
    )
    city = models.CharField(
        "city",
        max_length=100,
        blank=True,
        default="",
        validators=[validate_no_crlf],
    )
    timezone = models.CharField(
        "IANA time zone",
        max_length=64,
        default="UTC",
        validators=[validate_no_crlf],
    )
    preferred_language = models.CharField(
        "preferred language",
        max_length=16,
        choices=SupportedLanguage.choices,
        default=SupportedLanguage.EN,
    )
    bio = models.TextField("bio / about", max_length=1000, blank=True, default="")

    # Professional details
    job_title = models.CharField(
        "job title",
        max_length=120,
        blank=True,
        default="",
        validators=[validate_no_crlf],
    )
    company = models.CharField(
        "company / organization",
        max_length=150,
        blank=True,
        default="",
        validators=[validate_no_crlf],
    )
    industry = models.CharField(
        "industry",
        max_length=64,
        choices=Industry.choices,
        blank=True,
        default="",
    )
    experience_level = models.CharField(
        "experience level",
        max_length=32,
        choices=ExperienceLevel.choices,
        blank=True,
        default="",
    )
    employment_status = models.CharField(
        "employment status",
        max_length=32,
        choices=EmploymentStatus.choices,
        blank=True,
        default="",
    )
    education_level = models.CharField(
        "education level",
        max_length=32,
        choices=EducationLevel.choices,
        blank=True,
        default="",
    )

    # Interests, use cases & onboarding workflow state
    use_cases = models.JSONField("selected use cases", default=list, blank=True)
    other_use_case = models.CharField(
        "other use case description",
        max_length=160,
        blank=True,
        default="",
        validators=[validate_no_crlf],
    )
    onboarding_completed = models.BooleanField(
        "onboarding completed",
        default=False,
        db_index=True,
    )
    onboarding_completed_at = models.DateTimeField(
        "onboarding completed at",
        null=True,
        blank=True,
    )
    onboarding_current_step = models.PositiveSmallIntegerField(
        "onboarding current step",
        default=ONBOARDING_MIN_STEP,
    )
    onboarding_skipped_steps = models.JSONField(
        "skipped onboarding steps",
        default=list,
        blank=True,
    )

    # Optimistic concurrency version incremented on every committed profile mutation
    version = models.PositiveIntegerField("record version", default=1)

    class Meta:
        db_table = "accounts_user_profile"
        verbose_name = "user profile"
        verbose_name_plural = "user profiles"
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    onboarding_current_step__gte=ONBOARDING_MIN_STEP,
                    onboarding_current_step__lte=ONBOARDING_MAX_STEP,
                ),
                name="ck_profile_onboarding_step_range",
            ),
            models.CheckConstraint(
                condition=models.Q(version__gte=1),
                name="ck_profile_version_positive",
            ),
        ]
        indexes = [
            models.Index(
                fields=["onboarding_completed", "-updated_at"],
                name="idx_profile_onboarding_upd",
            ),
            models.Index(fields=["country"], name="idx_profile_country"),
            models.Index(fields=["industry"], name="idx_profile_industry"),
        ]

    @property
    def has_avatar(self):
        return bool(self.avatar_storage_key)

    def compute_completion(self):
        """Return (percentage: int, missing_fields: list[str]) computed from persisted data."""
        checks = [
            ("full_name", bool(self.user.get_full_name().strip())),
            ("avatar", bool(self.avatar_storage_key)),
            ("phone_number", bool((self.phone_number or "").strip())),
            ("country", bool((self.country or "").strip())),
            ("city", bool((self.city or "").strip())),
            ("timezone", bool((self.timezone or "").strip())),
            ("preferred_language", bool((self.preferred_language or "").strip())),
            ("bio", bool((self.bio or "").strip())),
            ("job_title", bool((self.job_title or "").strip())),
            ("company", bool((self.company or "").strip())),
            ("industry", bool((self.industry or "").strip())),
            ("experience_level", bool((self.experience_level or "").strip())),
            ("employment_status", bool((self.employment_status or "").strip())),
            ("education_level", bool((self.education_level or "").strip())),
            ("use_cases", isinstance(self.use_cases, list) and len(self.use_cases) > 0),
        ]
        completed = sum(1 for _, filled in checks if filled)
        missing = [field_name for field_name, filled in checks if not filled]
        percentage = round((completed / len(checks)) * 100)
        return percentage, missing

    @property
    def profile_completion_percentage(self):
        percentage, _ = self.compute_completion()
        return percentage

    def __str__(self):
        return f"UserProfile(user={self.user_id}, completed={self.onboarding_completed})"


class UserPreferences(BaseModel):
    """Persisted AI writing, application display, and notification preferences per user."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="preferences",
    )

    # AI writing defaults (consumed by future AI generator phases)
    default_email_tone = models.CharField(
        "default email tone",
        max_length=32,
        choices=EmailTone.choices,
        default=EmailTone.PROFESSIONAL,
    )
    custom_tone_description = models.CharField(
        "custom tone description",
        max_length=200,
        blank=True,
        default="",
        validators=[validate_no_crlf],
    )
    default_email_length = models.CharField(
        "default email length",
        max_length=16,
        choices=EmailLength.choices,
        default=EmailLength.MEDIUM,
    )
    preferred_writing_language = models.CharField(
        "preferred writing language",
        max_length=16,
        choices=SupportedLanguage.choices,
        default=SupportedLanguage.EN,
    )
    formality_preference = models.CharField(
        "formality preference",
        max_length=24,
        choices=FormalityPreference.choices,
        default=FormalityPreference.BALANCED,
    )
    writing_style = models.CharField(
        "writing style",
        max_length=24,
        choices=WritingStyle.choices,
        default=WritingStyle.CLEAR_DIRECT,
    )
    signature_behavior = models.CharField(
        "signature behavior",
        max_length=24,
        choices=SignatureBehavior.choices,
        default=SignatureBehavior.INCLUDE_DEFAULT,
    )
    default_signature_text = models.TextField(
        "default signature text",
        max_length=500,
        blank=True,
        default="",
    )

    # Application preferences
    theme = models.CharField(
        "theme",
        max_length=16,
        choices=ThemePreference.choices,
        default=ThemePreference.SYSTEM,
    )
    interface_language = models.CharField(
        "interface language",
        max_length=16,
        choices=SupportedLanguage.choices,
        default=SupportedLanguage.EN,
    )
    timezone = models.CharField(
        "application time zone",
        max_length=64,
        default="UTC",
        validators=[validate_no_crlf],
    )
    date_format = models.CharField(
        "date format",
        max_length=20,
        choices=DateFormatPreference.choices,
        default=DateFormatPreference.ISO,
    )
    time_format = models.CharField(
        "time format",
        max_length=8,
        choices=TimeFormatPreference.choices,
        default=TimeFormatPreference.H12,
    )

    # Notification preferences (real configuration values consumed by Phase 18–19 notifications)
    in_app_notifications = models.BooleanField("in-app notifications", default=True)
    email_notifications = models.BooleanField("email notifications", default=True)
    product_updates = models.BooleanField("product updates", default=False)
    security_notifications = models.BooleanField("security notifications", default=True)
    billing_notifications = models.BooleanField("billing notifications", default=True)
    usage_alerts = models.BooleanField("usage alerts", default=True)
    scheduled_email_reminders = models.BooleanField("scheduled email reminders", default=True)
    follow_up_reminders = models.BooleanField("follow-up reminders", default=True)
    automation_notifications = models.BooleanField("automation notifications", default=True)
    gmail_notifications = models.BooleanField("gmail integration notifications", default=True)

    version = models.PositiveIntegerField("record version", default=1)

    class Meta:
        db_table = "accounts_user_preferences"
        verbose_name = "user preferences"
        verbose_name_plural = "user preferences"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(version__gte=1),
                name="ck_preferences_version_positive",
            ),
        ]
        indexes = [
            models.Index(fields=["theme"], name="idx_preferences_theme"),
        ]

    def __str__(self):
        return f"UserPreferences(user={self.user_id}, theme={self.theme})"


class EmailChangeRequest(BaseModel):
    """Hashed, single-use OTP request for verified email address changes.

    Reuses Phase 05 HMAC-SHA256 OTP hashing & transactional email infrastructure.
    Plaintext OTP codes are never stored.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="email_change_requests",
    )
    old_email = models.EmailField("previous email", max_length=255, validators=[validate_no_crlf])
    new_email = models.EmailField(
        "requested new email",
        max_length=255,
        db_index=True,
        validators=[validate_no_crlf],
    )
    code_hash = models.CharField(
        "OTP HMAC hash",
        max_length=128,
        help_text="Salted HMAC-SHA256 digest of the six-digit email-change OTP.",
    )
    salt = models.CharField("per-request random salt", max_length=64)
    expires_at = models.DateTimeField("expires at", db_index=True)
    consumed_at = models.DateTimeField("consumed at", null=True, blank=True)
    invalidated_at = models.DateTimeField("invalidated at", null=True, blank=True)
    attempt_count = models.PositiveSmallIntegerField("failed attempts", default=0)
    max_attempts = models.PositiveSmallIntegerField("max attempts", default=5)
    delivery_provider = models.CharField("delivery provider", max_length=32, blank=True, default="")
    provider_message_id = models.CharField(
        "provider message ID",
        max_length=128,
        blank=True,
        default="",
        db_index=True,
    )
    ip_address = models.GenericIPAddressField("requester IP", null=True, blank=True)
    user_agent = models.CharField("requester user agent", max_length=512, blank=True, default="")

    class Meta:
        db_table = "accounts_email_change_request"
        verbose_name = "email change request"
        verbose_name_plural = "email change requests"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user"],
                condition=models.Q(consumed_at__isnull=True, invalidated_at__isnull=True),
                name="uq_accounts_single_active_email_change",
            ),
        ]
        indexes = [
            models.Index(
                fields=["user", "-created_at"],
                name="idx_email_change_user_created",
            ),
        ]

    @property
    def is_expired(self):
        return timezone.now() >= self.expires_at

    def __str__(self):
        return f"EmailChangeRequest(user={self.user_id}, expires_at={self.expires_at.isoformat()})"


class AccountDeletionRequest(BaseModel):
    """Two-step confirmed account deletion/deactivation request with hashed single-use token."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="deletion_requests",
    )
    token_hash = models.CharField(
        "confirmation token HMAC hash",
        max_length=128,
        help_text="Salted HMAC-SHA256 digest of the deletion confirmation token.",
    )
    salt = models.CharField("per-request random salt", max_length=64)
    reason = models.CharField("optional user reason", max_length=500, blank=True, default="")
    expires_at = models.DateTimeField("expires at", db_index=True)
    confirmed_at = models.DateTimeField("confirmed at", null=True, blank=True)
    invalidated_at = models.DateTimeField("invalidated at", null=True, blank=True)
    scheduled_purge_at = models.DateTimeField("scheduled purge at", null=True, blank=True)
    attempt_count = models.PositiveSmallIntegerField("failed attempts", default=0)
    max_attempts = models.PositiveSmallIntegerField("max attempts", default=5)
    ip_address = models.GenericIPAddressField("requester IP", null=True, blank=True)
    user_agent = models.CharField("requester user agent", max_length=512, blank=True, default="")

    class Meta:
        db_table = "accounts_deletion_request"
        verbose_name = "account deletion request"
        verbose_name_plural = "account deletion requests"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user"],
                condition=models.Q(confirmed_at__isnull=True, invalidated_at__isnull=True),
                name="uq_accounts_single_active_deletion_req",
            ),
        ]
        indexes = [
            models.Index(
                fields=["user", "-created_at"],
                name="idx_deletion_req_user_created",
            ),
        ]

    @property
    def is_expired(self):
        return timezone.now() >= self.expires_at

    def __str__(self):
        return f"AccountDeletionRequest(user={self.user_id}, confirmed={bool(self.confirmed_at)})"


class AccountAuditLog(BaseModel):
    """Immutable audit trail for account-security and privacy actions.

    Uses SET_NULL on user FK plus user_id_snapshot so security/compliance audit records
    are retained even if the user row is later permanently purged.
    Never stores passwords, password hashes, OTPs, or session tokens.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
    )
    user_id_snapshot = models.UUIDField("actor user UUID snapshot", db_index=True)
    action = models.CharField(
        "audit action",
        max_length=64,
        choices=AuditAction.choices,
        db_index=True,
    )
    ip_address = models.GenericIPAddressField("client IP", null=True, blank=True)
    user_agent = models.CharField("client user agent", max_length=512, blank=True, default="")
    metadata = models.JSONField("sanitized metadata", default=dict, blank=True)

    class Meta:
        db_table = "accounts_audit_log"
        verbose_name = "account audit log"
        verbose_name_plural = "account audit logs"
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["user_id_snapshot", "-created_at"],
                name="idx_audit_user_created",
            ),
            models.Index(
                fields=["action", "-created_at"],
                name="idx_audit_action_created",
            ),
        ]

    def __str__(self):
        return f"AccountAuditLog(action={self.action}, user={self.user_id_snapshot})"
