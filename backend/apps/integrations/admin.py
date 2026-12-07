"""Safe read-only Django Admin registration for Phase 14 Google integrations.

Explicitly excludes `encrypted_refresh_token` and `state_hash` from admin views and forms.
"""

from django.contrib import admin

from apps.integrations.models import GoogleAccountConnection, GoogleOAuthState


@admin.register(GoogleAccountConnection)
class GoogleAccountConnectionAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "user",
        "provider",
        "google_email",
        "connection_status",
        "is_active",
        "connected_at",
        "last_verified_at",
    )
    list_filter = ("provider", "connection_status", "is_active")
    search_fields = ("user__email", "google_email", "google_subject_id")
    exclude = ("encrypted_refresh_token",)
    readonly_fields = (
        "id",
        "user",
        "provider",
        "google_subject_id",
        "google_email",
        "google_email_verified",
        "google_display_name",
        "google_profile_picture_url",
        "granted_scopes",
        "token_expires_at",
        "connection_status",
        "is_active",
        "connected_at",
        "last_verified_at",
        "last_error_code",
        "disconnected_at",
        "created_at",
        "updated_at",
    )

    def has_add_permission(self, request):
        return False


@admin.register(GoogleOAuthState)
class GoogleOAuthStateAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "action_mode", "return_target", "expires_at", "consumed_at")
    list_filter = ("action_mode", "return_target")
    search_fields = ("user__email",)
    exclude = ("state_hash",)
    readonly_fields = (
        "id",
        "user",
        "action_mode",
        "return_target",
        "requested_scopes",
        "expires_at",
        "consumed_at",
        "ip_address",
        "created_at",
        "updated_at",
    )

    def has_add_permission(self, request):
        return False
