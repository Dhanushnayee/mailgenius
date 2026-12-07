"""Initial Phase 14 migration creating GoogleAccountConnection and GoogleOAuthState tables."""

import uuid

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="GoogleAccountConnection",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "provider",
                    models.CharField(
                        choices=[("google", "Google")],
                        db_index=True,
                        default="google",
                        max_length=32,
                        verbose_name="OAuth provider",
                    ),
                ),
                (
                    "google_subject_id",
                    models.CharField(
                        db_index=True,
                        help_text="Stable verified OIDC `sub` claim from Google.",
                        max_length=255,
                        verbose_name="Google subject identifier",
                    ),
                ),
                (
                    "google_email",
                    models.EmailField(
                        db_index=True,
                        max_length=254,
                        verbose_name="verified Google email",
                    ),
                ),
                (
                    "google_email_verified",
                    models.BooleanField(default=True, verbose_name="Google email verified"),
                ),
                (
                    "google_display_name",
                    models.CharField(
                        blank=True,
                        default="",
                        max_length=255,
                        verbose_name="Google display name",
                    ),
                ),
                (
                    "google_profile_picture_url",
                    models.URLField(
                        blank=True,
                        default="",
                        max_length=1024,
                        verbose_name="Google profile picture URL",
                    ),
                ),
                (
                    "encrypted_refresh_token",
                    models.TextField(
                        blank=True,
                        help_text="Authenticated Fernet/MultiFernet ciphertext. Never plaintext or returned in APIs.",
                        null=True,
                        verbose_name="encrypted refresh token",
                    ),
                ),
                (
                    "token_expires_at",
                    models.DateTimeField(
                        blank=True,
                        null=True,
                        verbose_name="last known access token expiration",
                    ),
                ),
                (
                    "granted_scopes",
                    models.JSONField(
                        blank=True,
                        default=list,
                        help_text="Canonical list of user-approved scopes for incremental authorization tracking.",
                        verbose_name="granted OAuth scopes",
                    ),
                ),
                (
                    "connection_status",
                    models.CharField(
                        choices=[
                            ("connected", "Connected"),
                            ("expired", "Expired"),
                            ("revoked", "Revoked"),
                            ("disconnected", "Disconnected"),
                            ("error", "Error"),
                            ("reauthorization_required", "Reauthorization Required"),
                        ],
                        db_index=True,
                        default="connected",
                        max_length=32,
                        verbose_name="connection status",
                    ),
                ),
                (
                    "is_active",
                    models.BooleanField(
                        db_index=True, default=True, verbose_name="active connection"
                    ),
                ),
                (
                    "connected_at",
                    models.DateTimeField(blank=True, null=True, verbose_name="connected at"),
                ),
                (
                    "last_verified_at",
                    models.DateTimeField(blank=True, null=True, verbose_name="last verified at"),
                ),
                (
                    "last_error_code",
                    models.CharField(
                        blank=True,
                        default="",
                        max_length=64,
                        verbose_name="last safe error code",
                    ),
                ),
                (
                    "disconnected_at",
                    models.DateTimeField(blank=True, null=True, verbose_name="disconnected at"),
                ),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="google_connections",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "verbose_name": "Google account connection",
                "verbose_name_plural": "Google account connections",
                "db_table": "integrations_google_account_connection",
                "ordering": ["-updated_at"],
            },
        ),
        migrations.CreateModel(
            name="GoogleOAuthState",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "state_hash",
                    models.CharField(
                        db_index=True,
                        max_length=128,
                        unique=True,
                        verbose_name="HMAC-SHA256 state hash",
                    ),
                ),
                (
                    "action_mode",
                    models.CharField(
                        choices=[
                            ("connect", "Connect"),
                            ("reauthorize", "Reauthorize"),
                            ("switch", "Switch Account"),
                        ],
                        default="connect",
                        max_length=24,
                        verbose_name="OAuth flow mode",
                    ),
                ),
                (
                    "return_target",
                    models.CharField(
                        default="settings",
                        max_length=32,
                        verbose_name="allowlisted return target key",
                    ),
                ),
                (
                    "requested_scopes",
                    models.JSONField(blank=True, default=list, verbose_name="requested scopes"),
                ),
                ("expires_at", models.DateTimeField(db_index=True, verbose_name="expires at")),
                (
                    "consumed_at",
                    models.DateTimeField(blank=True, null=True, verbose_name="consumed at"),
                ),
                (
                    "ip_address",
                    models.GenericIPAddressField(
                        blank=True, null=True, verbose_name="initiator IP"
                    ),
                ),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="google_oauth_states",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "verbose_name": "Google OAuth state",
                "verbose_name_plural": "Google OAuth states",
                "db_table": "integrations_google_oauth_state",
                "ordering": ["-created_at"],
            },
        ),
        migrations.AddConstraint(
            model_name="googleaccountconnection",
            constraint=models.UniqueConstraint(
                condition=models.Q(("is_active", True)),
                fields=("user", "provider"),
                name="uq_google_conn_active_user_provider",
            ),
        ),
        migrations.AddConstraint(
            model_name="googleaccountconnection",
            constraint=models.UniqueConstraint(
                condition=models.Q(("is_active", True)),
                fields=("provider", "google_subject_id"),
                name="uq_google_conn_active_subject",
            ),
        ),
        migrations.AddConstraint(
            model_name="googleaccountconnection",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    (
                        "connection_status__in",
                        [
                            "connected",
                            "expired",
                            "revoked",
                            "disconnected",
                            "error",
                            "reauthorization_required",
                        ],
                    )
                ),
                name="ck_google_conn_valid_status",
            ),
        ),
        migrations.AddConstraint(
            model_name="googleaccountconnection",
            constraint=models.CheckConstraint(
                condition=models.Q(("is_active", False))
                | models.Q(("google_subject_id", ""), _negated=True),
                name="ck_google_conn_active_has_subject",
            ),
        ),
        migrations.AddIndex(
            model_name="googleaccountconnection",
            index=models.Index(
                fields=["user", "is_active", "-updated_at"],
                name="idx_gconn_user_active_upd",
            ),
        ),
        migrations.AddIndex(
            model_name="googleaccountconnection",
            index=models.Index(
                fields=["provider", "google_subject_id"],
                name="idx_gconn_provider_subject",
            ),
        ),
        migrations.AddIndex(
            model_name="googleaccountconnection",
            index=models.Index(
                fields=["connection_status", "is_active"],
                name="idx_gconn_status_active",
            ),
        ),
        migrations.AddIndex(
            model_name="googleoauthstate",
            index=models.Index(
                fields=["user", "-created_at"],
                name="idx_goauth_state_user_created",
            ),
        ),
        migrations.AddIndex(
            model_name="googleoauthstate",
            index=models.Index(
                fields=["expires_at", "consumed_at"],
                name="idx_goauth_state_exp_cons",
            ),
        ),
    ]
