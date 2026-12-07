"""Django Admin registration for the foundational custom User model."""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.forms import UserChangeForm, UserCreationForm

from apps.accounts.models import (
    AccountAuditLog,
    AccountDeletionRequest,
    EmailChangeRequest,
    EmailVerificationOTP,
    PasswordResetToken,
    User,
    UserPreferences,
    UserProfile,
)


class CustomUserCreationForm(UserCreationForm):
    """Admin creation form using email instead of username."""

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("email", "first_name", "last_name")


class CustomUserChangeForm(UserChangeForm):
    """Admin edit form displaying ReadOnlyPasswordHashField (never plaintext)."""

    class Meta(UserChangeForm.Meta):
        model = User
        fields = (
            "email",
            "first_name",
            "last_name",
            "role",
            "is_active",
            "is_email_verified",
            "is_staff",
            "is_superuser",
        )


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    """Safe Django Admin configuration for accounts.User."""

    form = CustomUserChangeForm
    add_form = CustomUserCreationForm
    model = User

    list_display = (
        "email",
        "first_name",
        "last_name",
        "role",
        "is_email_verified",
        "is_active",
        "is_staff",
        "date_joined",
        "last_login",
    )
    list_filter = (
        "role",
        "is_email_verified",
        "is_active",
        "is_staff",
        "is_superuser",
        "date_joined",
    )
    search_fields = ("email", "first_name", "last_name")
    date_hierarchy = "date_joined"
    ordering = ("-created_at",)
    filter_horizontal = ("groups", "user_permissions")

    readonly_fields = (
        "id",
        "email_verified_at",
        "terms_accepted_at",
        "failed_login_attempts",
        "locked_until",
        "deleted_at",
        "deletion_scheduled_purge_at",
        "last_login",
        "date_joined",
        "created_at",
        "updated_at",
    )

    fieldsets = (
        (None, {"fields": ("id", "email", "password")}),
        ("Personal Info", {"fields": ("first_name", "last_name", "role")}),
        (
            "Verification & Security",
            {
                "fields": (
                    "is_email_verified",
                    "email_verified_at",
                    "terms_accepted_at",
                    "failed_login_attempts",
                    "locked_until",
                    "deleted_at",
                    "deletion_scheduled_purge_at",
                )
            },
        ),
        (
            "Permissions",
            {
                "fields": (
                    "is_active",
                    "is_staff",
                    "is_superuser",
                    "groups",
                    "user_permissions",
                )
            },
        ),
        (
            "Important Dates",
            {"fields": ("last_login", "date_joined", "created_at", "updated_at")},
        ),
    )

    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": (
                    "email",
                    "first_name",
                    "last_name",
                    "password1",
                    "password2",
                    "is_email_verified",
                    "is_active",
                    "is_staff",
                ),
            },
        ),
    )


@admin.register(EmailVerificationOTP)
class EmailVerificationOTPAdmin(admin.ModelAdmin):
    """Read-only admin inspection for email OTP lifecycle (excludes hashes/salts)."""

    list_display = (
        "email",
        "purpose",
        "delivery_provider",
        "provider_message_id",
        "attempt_count",
        "max_attempts",
        "expires_at",
        "consumed_at",
        "invalidated_at",
        "created_at",
    )
    list_filter = ("purpose", "delivery_provider", "created_at", "expires_at")
    search_fields = ("email", "provider_message_id")
    exclude = ("code_hash", "salt")
    readonly_fields = (
        "id",
        "user",
        "email",
        "purpose",
        "delivery_provider",
        "provider_message_id",
        "attempt_count",
        "max_attempts",
        "expires_at",
        "consumed_at",
        "invalidated_at",
        "ip_address",
        "user_agent",
        "created_at",
        "updated_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(PasswordResetToken)
class PasswordResetTokenAdmin(admin.ModelAdmin):
    """Read-only admin inspection for password reset lifecycle (excludes hashes/salts)."""

    list_display = (
        "user",
        "delivery_provider",
        "provider_message_id",
        "attempt_count",
        "max_attempts",
        "expires_at",
        "consumed_at",
        "invalidated_at",
        "created_at",
    )
    list_filter = ("delivery_provider", "created_at", "expires_at")
    search_fields = ("user__email", "provider_message_id")
    exclude = ("token_hash", "salt")
    readonly_fields = (
        "id",
        "user",
        "delivery_provider",
        "provider_message_id",
        "attempt_count",
        "max_attempts",
        "expires_at",
        "consumed_at",
        "invalidated_at",
        "ip_address",
        "user_agent",
        "created_at",
        "updated_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "country",
        "industry",
        "onboarding_completed",
        "onboarding_current_step",
        "version",
        "updated_at",
    )
    list_filter = ("onboarding_completed", "industry", "experience_level", "preferred_language")
    search_fields = ("user__email", "user__first_name", "user__last_name", "company", "job_title")
    readonly_fields = (
        "id",
        "user",
        "avatar_storage_key",
        "avatar_content_type",
        "avatar_size_bytes",
        "avatar_updated_at",
        "version",
        "created_at",
        "updated_at",
    )


@admin.register(UserPreferences)
class UserPreferencesAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "default_email_tone",
        "default_email_length",
        "theme",
        "timezone",
        "email_notifications",
        "updated_at",
    )
    list_filter = ("theme", "default_email_tone", "default_email_length", "email_notifications")
    search_fields = ("user__email",)
    readonly_fields = ("id", "user", "version", "created_at", "updated_at")


@admin.register(EmailChangeRequest)
class EmailChangeRequestAdmin(admin.ModelAdmin):
    """Read-only inspection of email change OTP requests (excludes hash & salt)."""

    list_display = (
        "user",
        "old_email",
        "new_email",
        "delivery_provider",
        "provider_message_id",
        "attempt_count",
        "expires_at",
        "consumed_at",
        "invalidated_at",
        "created_at",
    )
    search_fields = ("user__email", "old_email", "new_email", "provider_message_id")
    exclude = ("code_hash", "salt")
    readonly_fields = (
        "id",
        "user",
        "old_email",
        "new_email",
        "delivery_provider",
        "provider_message_id",
        "attempt_count",
        "max_attempts",
        "expires_at",
        "consumed_at",
        "invalidated_at",
        "ip_address",
        "user_agent",
        "created_at",
        "updated_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(AccountDeletionRequest)
class AccountDeletionRequestAdmin(admin.ModelAdmin):
    """Read-only inspection of account deletion confirmation requests (excludes hash & salt)."""

    list_display = (
        "user",
        "confirmed_at",
        "scheduled_purge_at",
        "expires_at",
        "invalidated_at",
        "created_at",
    )
    search_fields = ("user__email",)
    exclude = ("token_hash", "salt")
    readonly_fields = (
        "id",
        "user",
        "reason",
        "attempt_count",
        "max_attempts",
        "expires_at",
        "confirmed_at",
        "invalidated_at",
        "scheduled_purge_at",
        "ip_address",
        "user_agent",
        "created_at",
        "updated_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(AccountAuditLog)
class AccountAuditLogAdmin(admin.ModelAdmin):
    """Immutable read-only audit trail inspection."""

    list_display = ("action", "user_id_snapshot", "ip_address", "created_at")
    list_filter = ("action", "created_at")
    search_fields = ("user_id_snapshot", "action")
    readonly_fields = (
        "id",
        "user",
        "user_id_snapshot",
        "action",
        "ip_address",
        "user_agent",
        "metadata",
        "created_at",
        "updated_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

