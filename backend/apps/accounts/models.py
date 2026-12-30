"""Foundational custom email-oriented User model (established prior to initial migrations)."""

from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.db import models
from django.db.models.functions import Lower
from django.utils import timezone

from apps.accounts.constants import UserRole
from apps.accounts.managers import UserManager
from core.models import BaseModel
from core.validators import validate_no_crlf


class User(BaseModel, AbstractBaseUser, PermissionsMixin):
    """Primary MailGenius AI identity model using UUID PK and unique lowercase email.

    Passwords are always managed through Django's password hashing framework
    (AbstractBaseUser.set_password / check_password). Extended profile, onboarding,
    OTP, JWT session, and organization tables are deferred to later roadmap phases.
    """

    email = models.EmailField(
        "email address",
        max_length=255,
        unique=True,
        validators=[validate_no_crlf],
        help_text="Normalized lowercase unique email address used to sign in.",
    )
    first_name = models.CharField(
        "first name",
        max_length=150,
        blank=True,
        default="",
        validators=[validate_no_crlf],
    )
    last_name = models.CharField(
        "last name",
        max_length=150,
        blank=True,
        default="",
        validators=[validate_no_crlf],
    )
    is_active = models.BooleanField(
        "active",
        default=True,
        help_text="Designates whether this user account is active.",
    )
    is_email_verified = models.BooleanField(
        "email verified",
        default=False,
        db_index=True,
        help_text="Designates whether the user has verified ownership of their email address.",
    )
    email_verified_at = models.DateTimeField(
        "email verified at",
        null=True,
        blank=True,
    )
    terms_accepted_at = models.DateTimeField(
        "terms accepted at",
        null=True,
        blank=True,
    )
    failed_login_attempts = models.PositiveSmallIntegerField(
        "failed login attempts",
        default=0,
    )
    locked_until = models.DateTimeField(
        "locked until",
        null=True,
        blank=True,
    )
    role = models.CharField(
        "account role",
        max_length=32,
        choices=UserRole.choices,
        default=UserRole.INDIVIDUAL,
        db_index=True,
        help_text="Backend-controlled role foundation for future role-based access control.",
    )
    deleted_at = models.DateTimeField(
        "deleted at",
        null=True,
        blank=True,
        db_index=True,
        help_text="Set when the user confirms account deletion and deactivation begins.",
    )
    deletion_scheduled_purge_at = models.DateTimeField(
        "scheduled purge at",
        null=True,
        blank=True,
        help_text="Target timestamp after the retention grace window for final record purge.",
    )
    suspended_at = models.DateTimeField(
        "suspended at",
        null=True,
        blank=True,
        db_index=True,
        help_text="Set when an administrator suspends the account without deleting user data.",
    )
    suspension_reason = models.CharField(
        "suspension reason",
        max_length=300,
        blank=True,
        default="",
        validators=[validate_no_crlf],
    )
    is_staff = models.BooleanField(
        "staff status",
        default=False,
        help_text="Designates whether the user can log into the Django admin site.",
    )
    date_joined = models.DateTimeField("date joined", default=timezone.now)

    objects = UserManager()

    USERNAME_FIELD = "email"
    EMAIL_FIELD = "email"
    REQUIRED_FIELDS = []

    class Meta:
        db_table = "accounts_user"
        verbose_name = "user"
        verbose_name_plural = "users"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                Lower("email"),
                name="uq_accounts_user_email_lower",
            ),
            models.CheckConstraint(
                condition=~models.Q(email=""),
                name="ck_accounts_user_email_non_empty",
            ),
        ]
        indexes = [
            models.Index(fields=["is_active", "is_staff"], name="idx_user_active_staff"),
            models.Index(fields=["-created_at"], name="idx_user_created_desc"),
        ]

    def clean_fields(self, exclude=None):
        if (
            (exclude is None or "email" not in exclude)
            and isinstance(self.email, str)
            and self.email
            and "\r" not in self.email
            and "\n" not in self.email
        ):
            self.email = self.__class__.objects.normalize_email(self.email)
        super().clean_fields(exclude=exclude)

    def clean(self):
        super().clean()
        if self.email and "\r" not in self.email and "\n" not in self.email:
            self.email = self.__class__.objects.normalize_email(self.email)
        self.first_name = (self.first_name or "").strip()
        self.last_name = (self.last_name or "").strip()

    def save(self, *args, **kwargs):
        if self.email:
            self.email = self.__class__.objects.normalize_email(self.email)
        super().save(*args, **kwargs)

    @property
    def full_name(self):
        """Convenience property returning the user's combined display name."""
        return self.get_full_name()

    @property
    def is_locked(self):
        """Return True when the account is currently within a temporary lockout window."""
        return bool(self.locked_until and self.locked_until > timezone.now())

    @property
    def account_status(self):
        """Derived human-readable account status for safe API responses."""
        if self.deleted_at is not None:
            return "pending_deletion"
        if self.suspended_at is not None and not self.is_active:
            return "suspended"
        if self.is_locked:
            return "locked"
        if not self.is_email_verified:
            return "pending_verification"
        if not self.is_active:
            return "inactive"
        return "active"

    def get_full_name(self):
        """Return first_name plus last_name with a single space between."""
        return f"{self.first_name} {self.last_name}".strip()

    def get_short_name(self):
        """Return first_name or the normalized email if first_name is unset."""
        return self.first_name or self.email

    def __str__(self):
        return self.email


class EmailVerificationOTP(BaseModel):
    """Hashed, single-use, expiring six-digit email verification OTP record.

    Plaintext OTP codes are never stored in this table.
    """

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="email_verification_otps",
    )
    email = models.EmailField(
        "target email",
        max_length=255,
        validators=[validate_no_crlf],
    )
    purpose = models.CharField(
        "OTP purpose",
        max_length=64,
        default="email_verification_otp",
        db_index=True,
        help_text="Explicit verification purpose isolating registration OTPs from other workflows.",
    )
    code_hash = models.CharField(
        "OTP HMAC hash",
        max_length=128,
        help_text="Salted HMAC-SHA256 digest of the six-digit OTP.",
    )
    salt = models.CharField("per-OTP random salt", max_length=64)
    expires_at = models.DateTimeField("expires at", db_index=True)
    consumed_at = models.DateTimeField("consumed at", null=True, blank=True)
    invalidated_at = models.DateTimeField("invalidated at", null=True, blank=True)
    attempt_count = models.PositiveSmallIntegerField("failed attempts", default=0)
    max_attempts = models.PositiveSmallIntegerField("max attempts", default=5)
    delivery_provider = models.CharField(
        "delivery provider",
        max_length=32,
        blank=True,
        default="",
        help_text="Transactional email provider that accepted the OTP message (e.g., resend).",
    )
    provider_message_id = models.CharField(
        "provider message ID",
        max_length=128,
        blank=True,
        default="",
        db_index=True,
        help_text="Provider tracking ID (e.g., Resend email ID) stored without the OTP value.",
    )
    ip_address = models.GenericIPAddressField("requester IP", null=True, blank=True)
    user_agent = models.CharField("requester user agent", max_length=512, blank=True, default="")

    class Meta:
        db_table = "accounts_email_verification_otp"
        verbose_name = "email verification OTP"
        verbose_name_plural = "email verification OTPs"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "purpose"],
                condition=models.Q(consumed_at__isnull=True, invalidated_at__isnull=True),
                name="uq_accounts_single_active_email_otp",
            ),
        ]
        indexes = [
            models.Index(fields=["email", "-created_at"], name="idx_email_otp_email_created"),
            models.Index(fields=["user", "-created_at"], name="idx_email_otp_user_created"),
            models.Index(
                fields=["user", "purpose", "-created_at"],
                name="idx_email_otp_user_purpose",
            ),
        ]

    @property
    def is_expired(self):
        return timezone.now() >= self.expires_at

    @property
    def is_active_record(self):
        return (
            self.consumed_at is None
            and self.invalidated_at is None
            and not self.is_expired
            and self.attempt_count < self.max_attempts
        )

    def __str__(self):
        return f"EmailOTP(user={self.user_id}, expires_at={self.expires_at.isoformat()})"


class PasswordResetToken(BaseModel):
    """Hashed, single-use, expiring password reset token record.

    Plaintext reset tokens are never stored in this table.
    """

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="password_reset_tokens",
    )
    token_hash = models.CharField(
        "reset token HMAC hash",
        max_length=128,
        help_text="Salted HMAC-SHA256 digest of the password reset secret.",
    )
    salt = models.CharField("per-token random salt", max_length=64)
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
        db_table = "accounts_password_reset_token"
        verbose_name = "password reset token"
        verbose_name_plural = "password reset tokens"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user"],
                condition=models.Q(consumed_at__isnull=True, invalidated_at__isnull=True),
                name="uq_accounts_single_active_pw_reset",
            ),
        ]
        indexes = [
            models.Index(fields=["user", "-created_at"], name="idx_pw_reset_user_created"),
        ]

    @property
    def is_expired(self):
        return timezone.now() >= self.expires_at

    @property
    def is_active_record(self):
        return (
            self.consumed_at is None
            and self.invalidated_at is None
            and not self.is_expired
            and self.attempt_count < self.max_attempts
        )

    def __str__(self):
        return f"PasswordResetToken(user={self.user_id}, expires_at={self.expires_at.isoformat()})"


# Re-export Phase 06 profile, preferences, email change, deletion & audit models
# so Django migrations and `apps.accounts.models` consumers discover them seamlessly.
from apps.accounts.profile_models import (  # noqa: E402, F401
    AccountAuditLog,
    AccountDeletionRequest,
    EmailChangeRequest,
    UserPreferences,
    UserProfile,
)
