"""User-scoped Google account linking, status inspection, verification, and disconnection."""

from __future__ import annotations

import logging

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.accounts.constants import AuditAction
from apps.accounts.services.audit_service import record_audit_event
from apps.integrations.constants import (
    ConnectionStatus,
    GOOGLE_USERINFO_ENDPOINT,
    OAuthProvider,
    PHASE_14_IDENTITY_SCOPES,
)
from apps.integrations.exceptions import (
    GoogleAccountConflictError,
    GoogleIdentityVerificationError,
    GoogleOAuthExchangeError,
    GoogleOAuthNotConfiguredError,
    GoogleTokenRevokedError,
)
from apps.integrations.helpers import (
    build_scope_details,
    has_gmail_readonly_scope,
    has_gmail_send_scope,
    sanitize_google_picture_url,
    validate_google_oauth_config,
)
from apps.integrations.models import GoogleAccountConnection
from apps.integrations.services.token_service import GoogleTokenService

logger = logging.getLogger("mailgenius.integrations.account")

try:
    import requests
except ImportError:  # pragma: no cover
    requests = None


class GoogleAccountService:
    """Manages linked GoogleAccountConnection records strictly scoped to authenticated users."""

    def __init__(self, *, token_service=None, http_client=None):
        self.http_client = http_client
        self.token_service = token_service or GoogleTokenService(http_client=http_client)

    def _get_http_client(self):
        client = self.http_client or requests
        if client is None:
            raise GoogleOAuthNotConfiguredError(
                "HTTP client dependency (`requests`) is not installed on this server."
            )
        return client

    def get_configuration_summary(self) -> dict:
        """Return safe non-secret OAuth readiness metadata for status endpoints."""
        config = validate_google_oauth_config(
            enabled=bool(getattr(settings, "GOOGLE_OAUTH_ENABLED", False)),
            client_id=getattr(settings, "GOOGLE_CLIENT_ID", ""),
            client_secret=getattr(settings, "GOOGLE_CLIENT_SECRET", ""),
            redirect_uri=getattr(settings, "GOOGLE_REDIRECT_URI", ""),
            encryption_key=getattr(settings, "GOOGLE_TOKEN_ENCRYPTION_KEY", ""),
            state_ttl=getattr(settings, "GOOGLE_OAUTH_STATE_TTL", 600),
            is_production=bool(getattr(settings, "IS_PRODUCTION_ENV", False)),
        )
        return {
            "oauth_enabled": config["enabled"],
            "oauth_configured": config["configured"],
        }

    def get_active_connection(self, user) -> GoogleAccountConnection | None:
        """Return the authenticated user's active Google connection, if any."""
        return (
            GoogleAccountConnection.objects.filter(
                user=user,
                provider=OAuthProvider.GOOGLE,
                is_active=True,
            )
            .order_by("-updated_at")
            .first()
        )

    def serialize_safe_account(self, connection: GoogleAccountConnection) -> dict:
        """Return safe, non-sensitive account metadata (strictly zero tokens or secrets)."""
        scopes = connection.granted_scopes if isinstance(connection.granted_scopes, list) else []
        return {
            "id": str(connection.id),
            "provider": connection.provider,
            "google_email": connection.google_email,
            "google_email_verified": bool(connection.google_email_verified),
            "google_display_name": connection.google_display_name or connection.google_email,
            "google_profile_picture_url": connection.google_profile_picture_url or "",
            "connection_status": connection.connection_status,
            "is_active": bool(connection.is_active),
            "connected_at": connection.connected_at.isoformat() if connection.connected_at else None,
            "last_verified_at": (
                connection.last_verified_at.isoformat() if connection.last_verified_at else None
            ),
            "disconnected_at": (
                connection.disconnected_at.isoformat() if connection.disconnected_at else None
            ),
            "granted_scopes": list(scopes),
            "scope_details": build_scope_details(scopes),
            "gmail_mailbox_access_granted": has_gmail_readonly_scope(scopes),
            "gmail_send_access_granted": has_gmail_send_scope(scopes),
            "requires_reauthorization": bool(connection.requires_reauthorization),
            "last_error_code": connection.last_error_code or None,
        }

    def build_status_payload(self, user) -> dict:
        """Build the GET /api/v1/integrations/google/status/ response payload."""
        cfg = self.get_configuration_summary()
        connection = self.get_active_connection(user)
        if not connection:
            return {
                "provider": OAuthProvider.GOOGLE,
                "connected": False,
                "connection_status": ConnectionStatus.DISCONNECTED,
                "oauth_enabled": cfg["oauth_enabled"],
                "oauth_configured": cfg["oauth_configured"],
                "requires_reauthorization": False,
                "google_email": None,
                "google_display_name": None,
                "google_profile_picture_url": None,
                "connected_at": None,
                "last_verified_at": None,
                "granted_scopes": [],
                "scope_details": [],
                "requested_phase_scopes": build_scope_details(PHASE_14_IDENTITY_SCOPES),
                "gmail_mailbox_access_granted": False,
                "gmail_send_access_granted": False,
                "last_error_code": None,
            }

        safe = self.serialize_safe_account(connection)
        return {
            "provider": OAuthProvider.GOOGLE,
            "connected": connection.connection_status == ConnectionStatus.CONNECTED,
            "connection_status": safe["connection_status"],
            "oauth_enabled": cfg["oauth_enabled"],
            "oauth_configured": cfg["oauth_configured"],
            "requires_reauthorization": safe["requires_reauthorization"],
            "connection_id": safe["id"],
            "google_email": safe["google_email"],
            "google_display_name": safe["google_display_name"],
            "google_profile_picture_url": safe["google_profile_picture_url"],
            "connected_at": safe["connected_at"],
            "last_verified_at": safe["last_verified_at"],
            "granted_scopes": safe["granted_scopes"],
            "scope_details": safe["scope_details"],
            "requested_phase_scopes": build_scope_details(PHASE_14_IDENTITY_SCOPES),
            "gmail_mailbox_access_granted": safe["gmail_mailbox_access_granted"],
            "gmail_send_access_granted": safe["gmail_send_access_granted"],
            "last_error_code": safe["last_error_code"],
        }

    def link_verified_google_account(
        self,
        *,
        user,
        identity: dict,
        refresh_token: str | None,
        token_expires_at,
        granted_scopes: list[str],
        mode: str = "connect",
        ip_address: str | None = None,
        user_agent: str = "",
    ) -> tuple[GoogleAccountConnection, bool]:
        """Atomically link or reauthorize a verified Google account for the authenticated user.

        Rules:
        - Uses stable `google_subject_id` (OIDC `sub`), never email alone.
        - Rejects linking if another MailGenius AI user already actively owns that `google_subject_id`
          with a safe non-leaking 409 conflict message.
        - Updates existing active connection cleanly when `google_subject_id` matches (reauthorization).
        - If the user already has a different active Google account linked, safely deactivates/revokes
          the old connection before activating the new verified account (supports explicit switch).
        - Never merges MailGenius AI users or alters `user.email`.
        Returns `(connection, is_reauthorization)`.
        """
        subject_id = identity["google_subject_id"]
        encrypted_token = (
            self.token_service.encrypt_refresh_token(refresh_token)
            if refresh_token
            else None
        )
        now = timezone.now()

        try:
            with transaction.atomic():
                # 1. Cross-user duplicate check (locked)
                conflict_exists = (
                    GoogleAccountConnection.objects.select_for_update()
                    .filter(
                        provider=OAuthProvider.GOOGLE,
                        google_subject_id=subject_id,
                        is_active=True,
                    )
                    .exclude(user=user)
                    .exists()
                )
                if conflict_exists:
                    raise GoogleAccountConflictError()

                # 2. Check current user's active connection (locked)
                existing_active = (
                    GoogleAccountConnection.objects.select_for_update()
                    .filter(
                        user=user,
                        provider=OAuthProvider.GOOGLE,
                        is_active=True,
                    )
                    .first()
                )

                is_reauth = False
                if existing_active and existing_active.google_subject_id == subject_id:
                    # Same verified Google identity: update cleanly without creating duplicates
                    existing_active.google_email = identity["google_email"]
                    existing_active.google_email_verified = bool(
                        identity.get("google_email_verified", True)
                    )
                    existing_active.google_display_name = identity.get("google_display_name", "")
                    existing_active.google_profile_picture_url = identity.get(
                        "google_profile_picture_url", ""
                    )
                    if encrypted_token:
                        existing_active.encrypted_refresh_token = encrypted_token
                    existing_active.token_expires_at = token_expires_at
                    existing_active.granted_scopes = list(granted_scopes)
                    existing_active.connection_status = ConnectionStatus.CONNECTED
                    existing_active.is_active = True
                    existing_active.connected_at = existing_active.connected_at or now
                    existing_active.last_verified_at = now
                    existing_active.last_error_code = ""
                    existing_active.disconnected_at = None
                    existing_active.save()
                    connection = existing_active
                    is_reauth = True
                else:
                    # Switching to a different Google account for the same user: deactivate previous active link
                    previous_to_revoke = None
                    if existing_active:
                        previous_to_revoke = existing_active
                        existing_active.is_active = False
                        existing_active.connection_status = ConnectionStatus.DISCONNECTED
                        existing_active.disconnected_at = now
                        existing_active.encrypted_refresh_token = None
                        existing_active.token_expires_at = None
                        existing_active.save(
                            update_fields=[
                                "is_active",
                                "connection_status",
                                "disconnected_at",
                                "encrypted_refresh_token",
                                "token_expires_at",
                                "updated_at",
                            ]
                        )

                    connection = GoogleAccountConnection.objects.create(
                        user=user,
                        provider=OAuthProvider.GOOGLE,
                        google_subject_id=subject_id,
                        google_email=identity["google_email"],
                        google_email_verified=bool(identity.get("google_email_verified", True)),
                        google_display_name=identity.get("google_display_name", ""),
                        google_profile_picture_url=identity.get("google_profile_picture_url", ""),
                        encrypted_refresh_token=encrypted_token,
                        token_expires_at=token_expires_at,
                        granted_scopes=list(granted_scopes),
                        connection_status=ConnectionStatus.CONNECTED,
                        is_active=True,
                        connected_at=now,
                        last_verified_at=now,
                        last_error_code="",
                        disconnected_at=None,
                    )
                    if previous_to_revoke is not None:
                        logger.info(
                            "google_account_switched user_id=%s new_connection_id=%s",
                            user.id,
                            connection.id,
                        )
        except IntegrityError as exc:
            raise GoogleAccountConflictError() from exc

        record_audit_event(
            user=user,
            action=(
                AuditAction.GOOGLE_ACCOUNT_REAUTHORIZED
                if is_reauth or mode == "reauthorize"
                else AuditAction.GOOGLE_ACCOUNT_CONNECTED
            ),
            ip_address=ip_address,
            user_agent=user_agent,
            metadata={
                "provider": OAuthProvider.GOOGLE,
                "connection_id": str(connection.id),
                "granted_scopes": list(granted_scopes),
                "mode": mode,
            },
        )
        return connection, is_reauth

    def verify_connection(
        self,
        user,
        *,
        ip_address: str | None = None,
        user_agent: str = "",
    ) -> GoogleAccountConnection:
        """Verify an existing Google connection using stored refresh credentials & OIDC userinfo."""
        connection = self.get_active_connection(user)
        if not connection:
            raise GoogleTokenRevokedError("No connected Google account was found to verify.")

        refresh_result = self.token_service.refresh_access_token(connection.id)
        access_token = refresh_result["access_token"]
        connection = refresh_result["connection"]

        http = self._get_http_client()
        timeout = int(getattr(settings, "GOOGLE_OAUTH_TIMEOUT_SECONDS", 15) or 15)

        try:
            response = http.get(
                GOOGLE_USERINFO_ENDPOINT,
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "Accept": "application/json",
                },
                timeout=timeout,
            )
        except Exception as exc:
            self.token_service.mark_connection_status(
                connection,
                status=ConnectionStatus.ERROR,
                error_code="userinfo_unreachable",
            )
            raise GoogleOAuthExchangeError(
                "Unable to reach Google to verify your account details. Please try again."
            ) from exc

        if response.status_code in {401, 403}:
            self.token_service.mark_connection_status(
                connection,
                status=ConnectionStatus.REVOKED,
                error_code="userinfo_unauthorized",
                clear_token=True,
            )
            raise GoogleTokenRevokedError(
                "Your Google authorization is no longer valid. Please reconnect your account."
            )

        if response.status_code != 200:
            self.token_service.mark_connection_status(
                connection,
                status=ConnectionStatus.ERROR,
                error_code=f"userinfo_http_{response.status_code}",
            )
            raise GoogleOAuthExchangeError("Google account verification returned an unexpected error.")

        try:
            userinfo = response.json()
        except ValueError as exc:
            raise GoogleIdentityVerificationError("Invalid response received from Google.") from exc

        returned_sub = str(userinfo.get("sub") or "").strip()
        if not returned_sub or returned_sub != connection.google_subject_id:
            self.token_service.mark_connection_status(
                connection,
                status=ConnectionStatus.REAUTHORIZATION_REQUIRED,
                error_code="identity_subject_mismatch",
            )
            raise GoogleIdentityVerificationError(
                "Verified Google account identity did not match your linked connection."
            )

        now = timezone.now()
        updated_email = str(userinfo.get("email") or "").strip().lower()
        if updated_email and userinfo.get("email_verified") is True:
            connection.google_email = updated_email
            connection.google_email_verified = True

        if userinfo.get("name"):
            connection.google_display_name = str(userinfo["name"]).strip()[:255]

        safe_picture = sanitize_google_picture_url(userinfo.get("picture"))
        if safe_picture:
            connection.google_profile_picture_url = safe_picture

        connection.connection_status = ConnectionStatus.CONNECTED
        connection.last_verified_at = now
        connection.last_error_code = ""
        connection.save(
            update_fields=[
                "google_email",
                "google_email_verified",
                "google_display_name",
                "google_profile_picture_url",
                "connection_status",
                "last_verified_at",
                "last_error_code",
                "updated_at",
            ]
        )

        record_audit_event(
            user=user,
            action=AuditAction.GOOGLE_ACCOUNT_VERIFIED,
            ip_address=ip_address,
            user_agent=user_agent,
            metadata={
                "provider": OAuthProvider.GOOGLE,
                "connection_id": str(connection.id),
                "status": connection.connection_status,
            },
        )
        return connection

    def disconnect_connection(
        self,
        user,
        *,
        ip_address: str | None = None,
        user_agent: str = "",
    ) -> dict:
        """Revoke provider token if available, scrub stored credentials, and mark disconnected.

        Never deletes the MailGenius AI user account or any email drafts, templates, or AI records.
        """
        connection = self.get_active_connection(user)
        if not connection:
            return {
                "disconnected": False,
                "provider_revoked": False,
                "already_disconnected": True,
            }

        provider_revoked = self.token_service.revoke_connection_token(connection)
        now = timezone.now()

        with transaction.atomic():
            locked = (
                GoogleAccountConnection.objects.select_for_update()
                .filter(id=connection.id, user=user)
                .first()
            )
            if locked:
                locked.encrypted_refresh_token = None
                locked.token_expires_at = None
                locked.connection_status = ConnectionStatus.DISCONNECTED
                locked.is_active = False
                locked.disconnected_at = now
                locked.last_error_code = ""
                locked.save(
                    update_fields=[
                        "encrypted_refresh_token",
                        "token_expires_at",
                        "connection_status",
                        "is_active",
                        "disconnected_at",
                        "last_error_code",
                        "updated_at",
                    ]
                )
                # Safely pause/disconnect any Phase 15 Gmail synchronization state tied to this connection
                # without touching MailGenius AI internal drafts, templates, or AI history.
                try:
                    from apps.gmail.constants import GmailSyncStatus
                    from apps.gmail.models import GmailSyncState

                    GmailSyncState.objects.filter(google_connection=locked, user=user).update(
                        sync_status=GmailSyncStatus.DISCONNECTED,
                        automatic_sync_enabled=False,
                        is_locked=False,
                        lock_acquired_at=None,
                        updated_at=now,
                    )
                except Exception:
                    logger.debug("gmail_sync_state_disconnect_skipped connection_id=%s", locked.id)

        record_audit_event(
            user=user,
            action=AuditAction.GOOGLE_ACCOUNT_DISCONNECTED,
            ip_address=ip_address,
            user_agent=user_agent,
            metadata={
                "provider": OAuthProvider.GOOGLE,
                "connection_id": str(connection.id),
                "provider_revoked": bool(provider_revoked),
            },
        )
        return {
            "disconnected": True,
            "provider_revoked": bool(provider_revoked),
            "already_disconnected": False,
        }
