"""Secure server-side Google OAuth token encryption, refresh, and revocation service.

Security guarantees:
- Uses authenticated symmetric encryption via `cryptography.fernet.Fernet` / `MultiFernet`
  (AES-128-CBC + HMAC-SHA256) with environment-sourced keys.
- Supports zero-downtime key rotation via comma-separated Fernet keys (first key encrypts).
- Fails securely (`GoogleTokenEncryptionConfigError`) if keys or `cryptography` are missing;
  never falls back to plaintext or base64 encoding.
- Uses `transaction.atomic()` + `select_for_update()` during token refresh to prevent
  concurrent refresh races from corrupting stored credentials.
- Never returns or logs raw refresh tokens, access tokens, or client secrets.
"""

from __future__ import annotations

import logging
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.integrations.constants import ConnectionStatus, GOOGLE_REVOKE_ENDPOINT, GOOGLE_TOKEN_ENDPOINT
from apps.integrations.exceptions import (
    GoogleOAuthExchangeError,
    GoogleOAuthNotConfiguredError,
    GoogleTokenEncryptionConfigError,
    GoogleTokenRevokedError,
)
from apps.integrations.helpers import parse_fernet_keys
from apps.integrations.models import GoogleAccountConnection

logger = logging.getLogger("mailgenius.integrations.tokens")

try:
    from cryptography.fernet import Fernet, InvalidToken, MultiFernet
except ImportError:  # pragma: no cover - surfaced cleanly via fail-closed config error
    Fernet = None
    MultiFernet = None
    InvalidToken = Exception

try:
    import requests
except ImportError:  # pragma: no cover - handled cleanly at runtime
    requests = None


class GoogleTokenService:
    """Reusable backend service for encrypting, refreshing, and revoking Google OAuth tokens."""

    def __init__(self, *, http_client=None):
        self.http_client = http_client

    def _get_http_client(self):
        client = self.http_client or requests
        if client is None:
            raise GoogleOAuthNotConfiguredError(
                "HTTP client dependency (`requests`) is not installed on this server."
            )
        return client

    def _build_cipher(self):
        if Fernet is None or MultiFernet is None:
            raise GoogleTokenEncryptionConfigError(
                "Cryptographic library (`cryptography`) is required for Google token storage."
            )

        raw_key_config = getattr(settings, "GOOGLE_TOKEN_ENCRYPTION_KEY", "") or ""
        try:
            key_list = parse_fernet_keys(raw_key_config)
            fernets = [Fernet(key_bytes) for key_bytes in key_list]
        except Exception as exc:
            raise GoogleTokenEncryptionConfigError(
                "GOOGLE_TOKEN_ENCRYPTION_KEY is missing or invalid."
            ) from exc

        return MultiFernet(fernets) if len(fernets) > 1 else fernets[0]

    def validate_encryption_ready(self) -> bool:
        """Verify encryption cipher initializes cleanly; raises fail-closed config error otherwise."""
        self._build_cipher()
        return True

    def encrypt_refresh_token(self, raw_refresh_token: str | None) -> str | None:
        """Encrypt a refresh token before database persistence."""
        if raw_refresh_token is None:
            return None
        cleaned = str(raw_refresh_token).strip()
        if not cleaned:
            return None
        cipher = self._build_cipher()
        return cipher.encrypt(cleaned.encode("utf-8")).decode("ascii")

    def decrypt_refresh_token(self, encrypted_refresh_token: str | None) -> str:
        """Decrypt an encrypted refresh token strictly inside trusted backend services."""
        if not encrypted_refresh_token or not str(encrypted_refresh_token).strip():
            raise GoogleTokenRevokedError(
                "No refresh token is stored for this Google account. Please reconnect."
            )
        cipher = self._build_cipher()
        try:
            plaintext_bytes = cipher.decrypt(str(encrypted_refresh_token).encode("ascii"))
        except InvalidToken as exc:
            logger.warning("google_token_decryption_failed reason=invalid_ciphertext")
            raise GoogleTokenRevokedError(
                "Stored Google credentials can no longer be verified. Please reconnect your account."
            ) from exc
        return plaintext_bytes.decode("utf-8")

    def is_token_expired(self, connection: GoogleAccountConnection, *, skew_seconds: int = 60) -> bool:
        """Return True if the last recorded access token expiration has passed or is imminent."""
        if not connection.token_expires_at:
            return True
        return timezone.now() >= (connection.token_expires_at - timedelta(seconds=skew_seconds))

    def mark_connection_status(
        self,
        connection: GoogleAccountConnection,
        *,
        status: str,
        error_code: str = "",
        clear_token: bool = False,
    ) -> GoogleAccountConnection:
        """Update connection health metadata safely without leaking sensitive fields."""
        update_fields = ["connection_status", "last_error_code", "updated_at"]
        connection.connection_status = status
        connection.last_error_code = (error_code or "")[:64]
        if clear_token:
            connection.encrypted_refresh_token = None
            connection.token_expires_at = None
            update_fields.extend(["encrypted_refresh_token", "token_expires_at"])
        connection.save(update_fields=update_fields)
        return connection

    def refresh_access_token(self, connection_id) -> dict:
        """Exchange the stored encrypted refresh token for a short-lived Google access token.

        Acquires a row lock (`select_for_update`) inside `transaction.atomic()` to prevent
        concurrent refresh operations from racing or overwriting rotated refresh tokens.
        Returns `{ 'access_token': ..., 'expires_at': ..., 'scope': ... }` strictly to backend callers.
        """
        client_id = (getattr(settings, "GOOGLE_CLIENT_ID", "") or "").strip()
        client_secret = (getattr(settings, "GOOGLE_CLIENT_SECRET", "") or "").strip()
        timeout = int(getattr(settings, "GOOGLE_OAUTH_TIMEOUT_SECONDS", 15) or 15)

        if not client_id or not client_secret:
            raise GoogleOAuthNotConfiguredError()

        http = self._get_http_client()

        with transaction.atomic():
            connection = (
                GoogleAccountConnection.objects.select_for_update()
                .filter(id=connection_id, is_active=True)
                .first()
            )
            if not connection:
                raise GoogleTokenRevokedError("No active Google connection found.")

            try:
                refresh_token = self.decrypt_refresh_token(connection.encrypted_refresh_token)
            except GoogleTokenRevokedError:
                self.mark_connection_status(
                    connection,
                    status=ConnectionStatus.REAUTHORIZATION_REQUIRED,
                    error_code="missing_or_invalid_refresh_token",
                    clear_token=True,
                )
                raise

            try:
                response = http.post(
                    GOOGLE_TOKEN_ENDPOINT,
                    data={
                        "client_id": client_id,
                        "client_secret": client_secret,
                        "refresh_token": refresh_token,
                        "grant_type": "refresh_token",
                    },
                    headers={"Accept": "application/json"},
                    timeout=timeout,
                )
            except Exception as exc:
                logger.warning("google_token_refresh_network_error connection_id=%s", connection.id)
                self.mark_connection_status(
                    connection,
                    status=ConnectionStatus.ERROR,
                    error_code="provider_unreachable",
                )
                raise GoogleOAuthExchangeError(
                    "Unable to reach Google to verify your connection. Please try again shortly."
                ) from exc

            try:
                payload = response.json()
            except ValueError:
                payload = {}

            if response.status_code != 200 or not payload.get("access_token"):
                provider_error = str(payload.get("error") or "").strip().lower()
                if provider_error in {"invalid_grant", "unauthorized_client"}:
                    logger.info(
                        "google_token_revoked connection_id=%s provider_error=%s",
                        connection.id,
                        provider_error,
                    )
                    self.mark_connection_status(
                        connection,
                        status=ConnectionStatus.REVOKED,
                        error_code=provider_error,
                        clear_token=True,
                    )
                    raise GoogleTokenRevokedError(
                        "Your Google authorization was revoked or expired. Please reconnect your Google account."
                    )

                self.mark_connection_status(
                    connection,
                    status=ConnectionStatus.ERROR,
                    error_code=provider_error or f"http_{response.status_code}",
                )
                raise GoogleOAuthExchangeError(
                    "Google could not verify your connection at this time. Please try again."
                )

            now = timezone.now()
            expires_in = payload.get("expires_in")
            try:
                expires_at = now + timedelta(seconds=max(60, int(expires_in)))
            except (TypeError, ValueError):
                expires_at = now + timedelta(minutes=55)

            update_fields = [
                "token_expires_at",
                "connection_status",
                "last_error_code",
                "updated_at",
            ]
            connection.token_expires_at = expires_at
            connection.connection_status = ConnectionStatus.CONNECTED
            connection.last_error_code = ""

            rotated_refresh = payload.get("refresh_token")
            if rotated_refresh and str(rotated_refresh).strip():
                connection.encrypted_refresh_token = self.encrypt_refresh_token(rotated_refresh)
                update_fields.append("encrypted_refresh_token")

            connection.save(update_fields=update_fields)

            return {
                "access_token": str(payload["access_token"]),
                "expires_at": expires_at,
                "scope": str(payload.get("scope") or ""),
                "connection": connection,
            }

    def revoke_connection_token(self, connection: GoogleAccountConnection) -> bool:
        """Attempt best-effort provider-side revocation at Google's revocation endpoint.

        Returns True if Google acknowledged revocation (HTTP 200) or already revoked (400 invalid_token).
        Returns False on transient network failures without blocking local disconnection.
        """
        if not connection.has_refresh_token:
            return False

        try:
            raw_token = self.decrypt_refresh_token(connection.encrypted_refresh_token)
        except (GoogleTokenRevokedError, GoogleTokenEncryptionConfigError):
            return False

        try:
            http = self._get_http_client()
            timeout = int(getattr(settings, "GOOGLE_OAUTH_TIMEOUT_SECONDS", 15) or 15)
            response = http.post(
                GOOGLE_REVOKE_ENDPOINT,
                data={"token": raw_token},
                headers={"Content-Type": "application/x-www-form-urlencoded"},
                timeout=timeout,
            )
            if response.status_code == 200:
                return True
            try:
                body = response.json()
            except ValueError:
                body = {}
            # Google returns 400 invalid_token when token was already revoked by user
            if response.status_code == 400 and body.get("error") == "invalid_token":
                return True
            logger.warning(
                "google_token_revoke_non_200 connection_id=%s status=%s",
                connection.id,
                response.status_code,
            )
            return False
        except Exception:
            logger.warning("google_token_revoke_failed connection_id=%s", connection.id)
            return False
