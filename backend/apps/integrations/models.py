"""PostgreSQL models for Phase 14 Google OAuth 2.0 account linking and state management."""

from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.integrations.constants import ConnectionStatus, OAuthActionMode, OAuthProvider
from core.models import BaseModel


class GoogleAccountConnection(BaseModel):
    """Links a verified Google identity to a specific MailGenius AI user.

    Security invariants:
    - Uses stable `google_subject_id` (OIDC `sub`) as external identity key, never email alone.
    - Stores `encrypted_refresh_token` exclusively as Fernet/MultiFernet ciphertext.
    - Never stores raw authorization codes or unnecessary raw access tokens.
    - Enforces partial unique constraints preventing duplicate active links per user
      and preventing one active Google subject from being linked to multiple MailGenius users.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="google_connections",
    )
    provider = models.CharField(
        "OAuth provider",
        max_length=32,
        choices=OAuthProvider.choices,
        default=OAuthProvider.GOOGLE,
        db_index=True,
    )
    google_subject_id = models.CharField(
        "Google subject identifier",
        max_length=255,
        db_index=True,
        help_text="Stable verified OIDC `sub` claim from Google.",
    )
    google_email = models.EmailField(
        "verified Google email",
        max_length=254,
        db_index=True,
    )
    google_email_verified = models.BooleanField(
        "Google email verified",
        default=True,
    )
    google_display_name = models.CharField(
        "Google display name",
        max_length=255,
        blank=True,
        default="",
    )
    google_profile_picture_url = models.URLField(
        "Google profile picture URL",
        max_length=1024,
        blank=True,
        default="",
    )
    encrypted_refresh_token = models.TextField(
        "encrypted refresh token",
        null=True,
        blank=True,
        help_text="Authenticated Fernet/MultiFernet ciphertext. Never plaintext or returned in APIs.",
    )
    token_expires_at = models.DateTimeField(
        "last known access token expiration",
        null=True,
        blank=True,
    )
    granted_scopes = models.JSONField(
        "granted OAuth scopes",
        default=list,
        blank=True,
        help_text="Canonical list of user-approved scopes for incremental authorization tracking.",
    )
    connection_status = models.CharField(
        "connection status",
        max_length=32,
        choices=ConnectionStatus.choices,
        default=ConnectionStatus.CONNECTED,
        db_index=True,
    )
    is_active = models.BooleanField(
        "active connection",
        default=True,
        db_index=True,
    )
    connected_at = models.DateTimeField(
        "connected at",
        null=True,
        blank=True,
    )
    last_verified_at = models.DateTimeField(
        "last verified at",
        null=True,
        blank=True,
    )
    last_error_code = models.CharField(
        "last safe error code",
        max_length=64,
        blank=True,
        default="",
    )
    disconnected_at = models.DateTimeField(
        "disconnected at",
        null=True,
        blank=True,
    )

    class Meta:
        db_table = "integrations_google_account_connection"
        verbose_name = "Google account connection"
        verbose_name_plural = "Google account connections"
        ordering = ["-updated_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "provider"],
                condition=models.Q(is_active=True),
                name="uq_google_conn_active_user_provider",
            ),
            models.UniqueConstraint(
                fields=["provider", "google_subject_id"],
                condition=models.Q(is_active=True),
                name="uq_google_conn_active_subject",
            ),
            models.CheckConstraint(
                condition=models.Q(connection_status__in=ConnectionStatus.values),
                name="ck_google_conn_valid_status",
            ),
            models.CheckConstraint(
                condition=models.Q(is_active=False) | ~models.Q(google_subject_id=""),
                name="ck_google_conn_active_has_subject",
            ),
        ]
        indexes = [
            models.Index(
                fields=["user", "is_active", "-updated_at"],
                name="idx_gconn_user_active_upd",
            ),
            models.Index(
                fields=["provider", "google_subject_id"],
                name="idx_gconn_provider_subject",
            ),
            models.Index(
                fields=["connection_status", "is_active"],
                name="idx_gconn_status_active",
            ),
        ]

    @property
    def has_refresh_token(self):
        return bool((self.encrypted_refresh_token or "").strip())

    @property
    def requires_reauthorization(self):
        return self.is_active and self.connection_status in {
            ConnectionStatus.EXPIRED,
            ConnectionStatus.REVOKED,
            ConnectionStatus.REAUTHORIZATION_REQUIRED,
            ConnectionStatus.ERROR,
        }

    def __str__(self):
        return (
            f"GoogleAccountConnection(user={self.user_id}, "
            f"status={self.connection_status}, active={self.is_active})"
        )


class GoogleOAuthState(BaseModel):
    """Short-lived, single-use OAuth 2.0 state record bound to the initiating user.

    Stores only the HMAC-SHA256 hash of the state value (never plaintext state) and
    enforces TTL expiration + atomic single-use consumption to block CSRF and replays.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="google_oauth_states",
    )
    state_hash = models.CharField(
        "HMAC-SHA256 state hash",
        max_length=128,
        unique=True,
        db_index=True,
    )
    action_mode = models.CharField(
        "OAuth flow mode",
        max_length=32,
        choices=OAuthActionMode.choices,
        default=OAuthActionMode.CONNECT,
    )
    return_target = models.CharField(
        "allowlisted return target key",
        max_length=32,
        default="settings",
    )
    return_draft_id = models.UUIDField(
        "optional compose draft UUID",
        null=True,
        blank=True,
        help_text="Preserved non-sensitive local draft UUID so Compose reopens the pending email after incremental Gmail send authorization.",
    )
    requested_scopes = models.JSONField(
        "requested scopes",
        default=list,
        blank=True,
    )
    expires_at = models.DateTimeField("expires at", db_index=True)
    consumed_at = models.DateTimeField("consumed at", null=True, blank=True)
    ip_address = models.GenericIPAddressField("initiator IP", null=True, blank=True)

    class Meta:
        db_table = "integrations_google_oauth_state"
        verbose_name = "Google OAuth state"
        verbose_name_plural = "Google OAuth states"
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["user", "-created_at"],
                name="idx_goauth_state_user_created",
            ),
            models.Index(
                fields=["expires_at", "consumed_at"],
                name="idx_goauth_state_exp_cons",
            ),
        ]

    @property
    def is_expired(self):
        return timezone.now() >= self.expires_at

    @property
    def is_consumed(self):
        return self.consumed_at is not None

    def __str__(self):
        return f"GoogleOAuthState(user={self.user_id}, mode={self.action_mode}, consumed={self.is_consumed})"
