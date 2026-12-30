"""DRF serializers for Phase 14 Google OAuth 2.0 integration endpoints.

Strictly validates inputs and exposes ONLY safe account metadata (never tokens or secrets).
"""

from rest_framework import serializers

from apps.integrations.constants import ALLOWED_RETURN_TARGETS, OAuthActionMode


class GoogleConnectRequestSerializer(serializers.Serializer):
    """Input validator for POST /api/v1/integrations/google/connect/."""

    mode = serializers.ChoiceField(
        choices=OAuthActionMode.values,
        required=False,
        default=OAuthActionMode.CONNECT,
        help_text="Connection workflow mode: connect, reauthorize, or switch.",
    )
    return_target = serializers.ChoiceField(
        choices=sorted(ALLOWED_RETURN_TARGETS.keys()),
        required=False,
        default="settings",
        help_text="Allowlisted post-callback return route key (settings, integrations, apps, inbox, compose, sent).",
    )
    draft_id = serializers.UUIDField(
        required=False,
        allow_null=True,
        default=None,
        help_text="Optional local draft UUID to restore when returning to the Compose editor after authorization.",
    )


class GoogleScopeDetailSerializer(serializers.Serializer):
    scope = serializers.CharField(read_only=True)
    label = serializers.CharField(read_only=True)
    description = serializers.CharField(read_only=True)
    category = serializers.CharField(read_only=True)


class GoogleConnectResponseSerializer(serializers.Serializer):
    authorization_url = serializers.URLField(read_only=True)
    provider = serializers.CharField(read_only=True)
    mode = serializers.CharField(read_only=True)
    expires_in_seconds = serializers.IntegerField(read_only=True)
    requested_scopes = serializers.ListField(child=serializers.CharField(), read_only=True)
    scope_details = GoogleScopeDetailSerializer(many=True, read_only=True)


class GoogleAccountSafeSerializer(serializers.Serializer):
    id = serializers.UUIDField(read_only=True)
    provider = serializers.CharField(read_only=True)
    google_email = serializers.EmailField(read_only=True)
    google_email_verified = serializers.BooleanField(read_only=True)
    google_display_name = serializers.CharField(read_only=True)
    google_profile_picture_url = serializers.CharField(read_only=True, allow_blank=True)
    connection_status = serializers.CharField(read_only=True)
    is_active = serializers.BooleanField(read_only=True)
    connected_at = serializers.DateTimeField(read_only=True, allow_null=True)
    last_verified_at = serializers.DateTimeField(read_only=True, allow_null=True)
    disconnected_at = serializers.DateTimeField(read_only=True, allow_null=True)
    granted_scopes = serializers.ListField(child=serializers.CharField(), read_only=True)
    scope_details = GoogleScopeDetailSerializer(many=True, read_only=True)
    gmail_mailbox_access_granted = serializers.BooleanField(read_only=True)
    gmail_send_access_granted = serializers.BooleanField(read_only=True)
    requires_reauthorization = serializers.BooleanField(read_only=True)
    last_error_code = serializers.CharField(read_only=True, allow_null=True)


class GoogleStatusResponseSerializer(serializers.Serializer):
    provider = serializers.CharField(read_only=True)
    connected = serializers.BooleanField(read_only=True)
    connection_status = serializers.CharField(read_only=True)
    oauth_enabled = serializers.BooleanField(read_only=True)
    oauth_configured = serializers.BooleanField(read_only=True)
    requires_reauthorization = serializers.BooleanField(read_only=True)
    connection_id = serializers.UUIDField(read_only=True, required=False)
    google_email = serializers.EmailField(read_only=True, allow_null=True)
    google_display_name = serializers.CharField(read_only=True, allow_null=True)
    google_profile_picture_url = serializers.CharField(read_only=True, allow_null=True)
    connected_at = serializers.DateTimeField(read_only=True, allow_null=True)
    last_verified_at = serializers.DateTimeField(read_only=True, allow_null=True)
    granted_scopes = serializers.ListField(child=serializers.CharField(), read_only=True)
    scope_details = GoogleScopeDetailSerializer(many=True, read_only=True)
    requested_phase_scopes = GoogleScopeDetailSerializer(many=True, read_only=True)
    gmail_mailbox_access_granted = serializers.BooleanField(read_only=True)
    gmail_send_access_granted = serializers.BooleanField(read_only=True)
    last_error_code = serializers.CharField(read_only=True, allow_null=True)
