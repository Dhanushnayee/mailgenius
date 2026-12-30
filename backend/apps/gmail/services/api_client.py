"""Read-only Gmail API v1 client reusing Phase 14 Google OAuth credentials.

Security & reliability guarantees:
- Strictly enforces an active `GoogleAccountConnection` AND verified `gmail.readonly` scope
  before issuing any Gmail API request.
- Reuses `GoogleTokenService` for encrypted refresh-token decryption & atomic token refresh.
- Supports read-only GET operations ONLY (zero modify/compose/send/delete endpoints).
- Handles token expiration with single automatic refresh + retry, bounded exponential backoff
  for 429/5xx/rate-limit responses, and clean error normalization without exposing raw provider data.
- Never logs OAuth access tokens, refresh tokens, or email message bodies.
"""

from __future__ import annotations

import logging
import time
from urllib.parse import quote

from django.conf import settings

from apps.gmail.constants import GmailSyncStatus
from apps.gmail.exceptions import (
    GmailConnectionRequiredError,
    GmailHistoryExpiredError,
    GmailIntegrationError,
    GmailNotFoundError,
    GmailProviderUnavailableError,
    GmailRateLimitError,
    GmailReauthorizationRequiredError,
    GmailScopeRequiredError,
    GmailSendAmbiguousError,
    GmailSendQuotaError,
    GmailSendScopeRequiredError,
    GmailSendValidationError,
)
from apps.gmail.helpers import (
    GMAIL_API_BASE_URL,
    classify_gmail_api_error,
    compute_backoff_seconds,
)
from apps.gmail.models import GmailSyncState
from apps.integrations.constants import ConnectionStatus
from apps.integrations.exceptions import (
    GoogleOAuthExchangeError,
    GoogleOAuthNotConfiguredError,
    GoogleTokenEncryptionConfigError,
    GoogleTokenRevokedError,
)
from apps.integrations.helpers import has_gmail_readonly_scope, has_gmail_send_scope
from apps.integrations.models import GoogleAccountConnection
from apps.integrations.services.account_service import GoogleAccountService
from apps.integrations.services.token_service import GoogleTokenService

logger = logging.getLogger("mailgenius.gmail.api_client")

try:
    import requests
except ImportError:  # pragma: no cover
    requests = None


def _safe_path_segment(value: str) -> str:
    cleaned = str(value or "").strip()
    if not cleaned or len(cleaned) > 160 or "/" in cleaned or ".." in cleaned:
        raise GmailNotFoundError("Invalid Gmail resource identifier.")
    return quote(cleaned, safe="")


class GmailAPIClient:
    """Authorized read-only Gmail REST API v1 client bound to one user's Google connection."""

    def __init__(
        self,
        *,
        user,
        connection: GoogleAccountConnection | None = None,
        token_service: GoogleTokenService | None = None,
        account_service: GoogleAccountService | None = None,
        http_client=None,
        sleep_fn=None,
    ):
        self.user = user
        self.http_client = http_client
        self.token_service = token_service or GoogleTokenService(http_client=http_client)
        self.account_service = account_service or GoogleAccountService(
            token_service=self.token_service,
            http_client=http_client,
        )
        self.sleep_fn = sleep_fn or time.sleep
        self.connection = connection or self.account_service.get_active_connection(user)
        self._access_token: str | None = None
        self._token_expires_at = None

    def _get_http_client(self):
        client = self.http_client or requests
        if client is None:
            raise GmailProviderUnavailableError(
                "HTTP client dependency (`requests`) is not installed on this server."
            )
        return client

    def validate_connection_and_scope(self) -> GoogleAccountConnection:
        """Ensure an active, owned Google connection exists and holds `gmail.readonly`."""
        conn = self.connection
        if conn is None or not conn.is_active or conn.user_id != self.user.id:
            raise GmailConnectionRequiredError()

        if conn.connection_status in {
            ConnectionStatus.REVOKED,
            ConnectionStatus.EXPIRED,
            ConnectionStatus.REAUTHORIZATION_REQUIRED,
        }:
            raise GmailReauthorizationRequiredError()

        if conn.connection_status != ConnectionStatus.CONNECTED:
            raise GmailConnectionRequiredError(
                "Your Google account is not currently connected. Reconnect before accessing Gmail."
            )

        if not has_gmail_readonly_scope(conn.granted_scopes):
            raise GmailScopeRequiredError()

        return conn

    def _mark_reauth_required(self, error_code: str) -> None:
        conn = self.connection
        if not conn:
            return
        self.token_service.mark_connection_status(
            conn,
            status=ConnectionStatus.REAUTHORIZATION_REQUIRED,
            error_code=error_code,
        )
        GmailSyncState.objects.filter(google_connection=conn, user=self.user).update(
            sync_status=GmailSyncStatus.REAUTHORIZATION_REQUIRED,
            last_error_code=error_code[:64],
            last_error_message="Gmail authorization expired or was revoked. Reauthorization required.",
        )

    def _ensure_access_token(self, *, force_refresh: bool = False) -> str:
        conn = self.validate_connection_and_scope()
        if not force_refresh and self._access_token:
            return self._access_token

        try:
            refresh_result = self.token_service.refresh_access_token(conn.id)
        except GoogleTokenRevokedError as exc:
            self._mark_reauth_required("token_revoked")
            raise GmailReauthorizationRequiredError(exc.message) from exc
        except (GoogleOAuthNotConfiguredError, GoogleTokenEncryptionConfigError) as exc:
            raise GmailProviderUnavailableError(exc.message) from exc
        except GoogleOAuthExchangeError as exc:
            raise GmailProviderUnavailableError(exc.message) from exc

        self._access_token = refresh_result["access_token"]
        self._token_expires_at = refresh_result.get("expires_at")
        if refresh_result.get("connection") is not None:
            self.connection = refresh_result["connection"]
        return self._access_token

    def _request_get(
        self,
        path: str,
        *,
        params: dict | None = None,
        history_endpoint: bool = False,
    ) -> dict:
        """Execute a strictly read-only GET request against Gmail API v1 with retries."""
        self.validate_connection_and_scope()
        http = self._get_http_client()
        timeout = int(getattr(settings, "GMAIL_API_TIMEOUT_SECONDS", 20) or 20)
        max_retries = max(0, min(int(getattr(settings, "GMAIL_API_MAX_RETRIES", 3) or 3), 5))
        url = f"{GMAIL_API_BASE_URL}/{path.lstrip('/')}"

        refreshed_after_401 = False
        attempt = 0

        while True:
            access_token = self._ensure_access_token(force_refresh=refreshed_after_401 and attempt == 0)
            try:
                response = http.get(
                    url,
                    params=params,
                    headers={
                        "Authorization": f"Bearer {access_token}",
                        "Accept": "application/json",
                    },
                    timeout=timeout,
                )
            except Exception as exc:
                if attempt < max_retries:
                    delay = compute_backoff_seconds(attempt)
                    attempt += 1
                    logger.warning(
                        "gmail_api_network_retry path=%s attempt=%s delay=%.2f",
                        path.split("?")[0],
                        attempt,
                        delay,
                    )
                    self.sleep_fn(delay)
                    continue
                logger.warning("gmail_api_network_error path=%s", path.split("?")[0])
                raise GmailProviderUnavailableError() from exc

            status_code = int(getattr(response, "status_code", 500))
            try:
                payload = response.json()
            except ValueError:
                payload = {}

            if status_code == 200:
                return payload if isinstance(payload, dict) else {}

            classification = classify_gmail_api_error(status_code, payload)
            category = classification["category"]

            if category == "unauthorized":
                if not refreshed_after_401:
                    refreshed_after_401 = True
                    self._access_token = None
                    self._ensure_access_token(force_refresh=True)
                    continue
                self._mark_reauth_required("gmail_unauthorized")
                raise GmailReauthorizationRequiredError()

            if category == "permission_denied":
                self._mark_reauth_required("gmail_permission_denied")
                raise GmailScopeRequiredError(
                    "Gmail read-only permission is missing or was revoked. Please reauthorize Gmail access."
                )

            if category == "not_found":
                if history_endpoint:
                    raise GmailHistoryExpiredError()
                raise GmailNotFoundError()

            if category == "rate_limit":
                retry_after = None
                headers = getattr(response, "headers", None) or {}
                if isinstance(headers, dict):
                    retry_after = headers.get("Retry-After") or headers.get("retry-after")
                if attempt < max_retries:
                    delay = compute_backoff_seconds(attempt, retry_after=retry_after)
                    attempt += 1
                    logger.warning(
                        "gmail_api_rate_limit_retry path=%s attempt=%s delay=%.2f",
                        path.split("?")[0],
                        attempt,
                        delay,
                    )
                    self.sleep_fn(delay)
                    continue
                raise GmailRateLimitError(retry_after=retry_after)

            if category == "server_error":
                if attempt < max_retries:
                    delay = compute_backoff_seconds(attempt)
                    attempt += 1
                    logger.warning(
                        "gmail_api_upstream_retry path=%s status=%s attempt=%s",
                        path.split("?")[0],
                        status_code,
                        attempt,
                    )
                    self.sleep_fn(delay)
                    continue
                raise GmailProviderUnavailableError()

            raise GmailIntegrationError(
                "Unable to complete Gmail request at this time.",
                code=classification["code"],
                status_code=502 if status_code >= 500 else 400,
                retryable=False,
            )

    # ---- Strictly Read-Only Gmail API v1 Methods ----

    def get_profile(self) -> dict:
        """GET /users/me/profile — minimum mailbox profile metadata + current historyId."""
        data = self._request_get("profile")
        return {
            "email_address": str(data.get("emailAddress") or "").strip().lower(),
            "messages_total": max(0, int(data.get("messagesTotal") or 0)),
            "threads_total": max(0, int(data.get("threadsTotal") or 0)),
            "history_id": str(data.get("historyId") or "").strip()[:64],
        }

    def list_labels(self) -> list[dict]:
        """GET /users/me/labels — list system and user-created Gmail labels."""
        data = self._request_get("labels")
        labels = data.get("labels")
        return labels if isinstance(labels, list) else []

    def get_label(self, label_id: str) -> dict:
        """GET /users/me/labels/{id} — detailed label counters and visibility metadata."""
        safe_id = _safe_path_segment(label_id)
        return self._request_get(f"labels/{safe_id}")

    def list_messages(
        self,
        *,
        q: str = "",
        label_ids: list[str] | None = None,
        max_results: int = 25,
        page_token: str | None = None,
        include_spam_trash: bool = False,
    ) -> dict:
        """GET /users/me/messages — paginated message ID listing."""
        params: dict = {
            "maxResults": max(1, min(int(max_results), 100)),
            "includeSpamTrash": "true" if include_spam_trash else "false",
        }
        if q:
            params["q"] = str(q)[:500]
        if label_ids:
            params["labelIds"] = list(label_ids)
        if page_token:
            params["pageToken"] = str(page_token)
        return self._request_get("messages", params=params)

    def get_message(self, message_id: str, *, fmt: str = "full") -> dict:
        """GET /users/me/messages/{id} — retrieve full or metadata message resource."""
        safe_id = _safe_path_segment(message_id)
        safe_fmt = fmt if fmt in {"full", "metadata", "minimal"} else "full"
        return self._request_get(f"messages/{safe_id}", params={"format": safe_fmt})

    def get_thread(self, thread_id: str, *, fmt: str = "full") -> dict:
        """GET /users/me/threads/{id} — retrieve conversation thread and messages."""
        safe_id = _safe_path_segment(thread_id)
        safe_fmt = fmt if fmt in {"full", "metadata", "minimal"} else "full"
        return self._request_get(f"threads/{safe_id}", params={"format": safe_fmt})

    def list_drafts(
        self,
        *,
        max_results: int = 25,
        page_token: str | None = None,
        include_spam_trash: bool = False,
    ) -> dict:
        """GET /users/me/drafts — read-only listing of Gmail draft IDs."""
        params: dict = {
            "maxResults": max(1, min(int(max_results), 100)),
            "includeSpamTrash": "true" if include_spam_trash else "false",
        }
        if page_token:
            params["pageToken"] = str(page_token)
        return self._request_get("drafts", params=params)

    def get_draft(self, draft_id: str, *, fmt: str = "full") -> dict:
        """GET /users/me/drafts/{id} — read-only draft detail."""
        safe_id = _safe_path_segment(draft_id)
        safe_fmt = fmt if fmt in {"full", "metadata", "minimal"} else "full"
        return self._request_get(f"drafts/{safe_id}", params={"format": safe_fmt})

    def list_history(
        self,
        *,
        start_history_id: str,
        max_results: int = 100,
        page_token: str | None = None,
        label_id: str | None = None,
    ) -> dict:
        """GET /users/me/history — incremental mailbox changes since startHistoryId."""
        params: dict = {
            "startHistoryId": str(start_history_id).strip(),
            "maxResults": max(1, min(int(max_results), 500)),
            "historyTypes": ["messageAdded", "messageDeleted", "labelAdded", "labelRemoved"],
        }
        if page_token:
            params["pageToken"] = str(page_token)
        if label_id:
            params["labelId"] = str(label_id)
        return self._request_get("history", params=params, history_endpoint=True)

    # ---- Phase 16 Gmail Sending Methods (Strictly Gated by gmail.send Scope) ----

    def validate_send_connection_and_scope(self) -> GoogleAccountConnection:
        """Ensure an active, owned Google connection exists and explicitly holds `gmail.send`."""
        conn = self.connection
        if conn is None or not conn.is_active or conn.user_id != self.user.id:
            raise GmailConnectionRequiredError(
                "Connect a Google account before sending emails via Gmail."
            )

        if conn.connection_status in {
            ConnectionStatus.REVOKED,
            ConnectionStatus.EXPIRED,
            ConnectionStatus.REAUTHORIZATION_REQUIRED,
        }:
            raise GmailReauthorizationRequiredError(
                "Your Google authorization expired or was revoked. Reauthorize before sending."
            )

        if conn.connection_status != ConnectionStatus.CONNECTED:
            raise GmailConnectionRequiredError(
                "Your Google account is not currently connected. Reconnect before sending."
            )

        if not has_gmail_send_scope(conn.granted_scopes):
            raise GmailSendScopeRequiredError()

        return conn

    def _ensure_send_access_token(self, *, force_refresh: bool = False) -> str:
        conn = self.validate_send_connection_and_scope()
        if not force_refresh and self._access_token:
            return self._access_token

        try:
            refresh_result = self.token_service.refresh_access_token(conn.id)
        except GoogleTokenRevokedError as exc:
            self._mark_reauth_required("token_revoked")
            raise GmailReauthorizationRequiredError(exc.message) from exc
        except (GoogleOAuthNotConfiguredError, GoogleTokenEncryptionConfigError) as exc:
            raise GmailProviderUnavailableError(exc.message) from exc
        except GoogleOAuthExchangeError as exc:
            raise GmailProviderUnavailableError(exc.message) from exc

        self._access_token = refresh_result["access_token"]
        self._token_expires_at = refresh_result.get("expires_at")
        if refresh_result.get("connection") is not None:
            self.connection = refresh_result["connection"]
        return self._access_token

    def send_raw_message(
        self,
        *,
        raw_base64url: str,
        thread_id: str | None = None,
    ) -> dict:
        """POST /users/me/messages/send — submit a base64url-encoded RFC 5322 email.

        Safety guarantees:
        - Strictly requires verified `gmail.send` scope (never falls back to `gmail.readonly`).
        - Refreshes the access token at most ONCE if Gmail returns HTTP 401 before sending.
        - NEVER retries automatically on network timeout, connection reset, or ambiguous 5xx
          when Gmail may have already accepted the message (raises `GmailSendAmbiguousError`).
        - Never logs raw MIME bytes, email bodies, BCC addresses, or bearer tokens.
        """
        self.validate_send_connection_and_scope()
        http = self._get_http_client()
        timeout = int(getattr(settings, "GMAIL_SEND_TIMEOUT_SECONDS", 25) or 25)
        url = f"{GMAIL_API_BASE_URL}/messages/send"

        request_body: dict = {"raw": raw_base64url}
        if thread_id and str(thread_id).strip():
            request_body["threadId"] = str(thread_id).strip()[:160]

        refreshed_after_401 = False
        while True:
            access_token = self._ensure_send_access_token(force_refresh=refreshed_after_401)
            try:
                response = http.post(
                    url,
                    json=request_body,
                    headers={
                        "Authorization": f"Bearer {access_token}",
                        "Accept": "application/json",
                        "Content-Type": "application/json",
                    },
                    timeout=timeout,
                )
            except Exception as exc:
                # CRITICAL: Never auto-resend after a dropped/timed-out POST to messages.send.
                # Gmail may have already received and queued the message.
                logger.warning(
                    "gmail_send_ambiguous_network_error error_type=%s",
                    exc.__class__.__name__,
                )
                raise GmailSendAmbiguousError() from exc

            status_code = int(getattr(response, "status_code", 500))
            try:
                payload = response.json()
            except ValueError:
                payload = {}

            if status_code == 200 and isinstance(payload, dict) and str(payload.get("id") or "").strip():
                raw_labels = payload.get("labelIds")
                return {
                    "id": str(payload.get("id")).strip()[:160],
                    "threadId": str(payload.get("threadId") or "").strip()[:160],
                    "labelIds": [str(lbl) for lbl in raw_labels] if isinstance(raw_labels, list) else [],
                }

            if status_code == 200:
                # 200 without a valid message ID is ambiguous — never retry blindly
                logger.warning("gmail_send_ambiguous_empty_id")
                raise GmailSendAmbiguousError(
                    "Gmail returned an incomplete confirmation response. Check your Sent folder before trying again."
                )

            classification = classify_gmail_api_error(status_code, payload)
            category = classification["category"]
            err_block = payload.get("error") if isinstance(payload, dict) else {}
            err_reasons: set[str] = set()
            if isinstance(err_block, dict):
                for item in err_block.get("errors") or []:
                    if isinstance(item, dict) and item.get("reason"):
                        err_reasons.add(str(item["reason"]).strip().lower())

            if category == "unauthorized":
                # HTTP 401 means Google rejected authentication before accepting the message,
                # so a single token refresh retry is safe.
                if not refreshed_after_401:
                    refreshed_after_401 = True
                    self._access_token = None
                    self._ensure_send_access_token(force_refresh=True)
                    continue
                self._mark_reauth_required("gmail_send_unauthorized")
                raise GmailReauthorizationRequiredError(
                    "Your Google authorization expired or was revoked. Reauthorize Gmail sending and try again."
                )

            if category == "permission_denied":
                if "insufficientpermissions" in err_reasons:
                    raise GmailSendScopeRequiredError(
                        "Your Google token does not include Gmail sending permission. Authorize Gmail send access and try again."
                    )
                self._mark_reauth_required("gmail_send_permission_denied")
                raise GmailSendScopeRequiredError(
                    "Gmail sending permission was revoked or rejected. Please reauthorize Gmail access."
                )

            if category == "rate_limit" or status_code == 429 or (
                err_reasons & {"dailylimitexceeded", "userratelimitexceeded", "quotaexceeded", "ratelimitexceeded"}
            ):
                headers = getattr(response, "headers", None) or {}
                retry_after = (
                    headers.get("Retry-After") or headers.get("retry-after")
                    if isinstance(headers, dict)
                    else None
                )
                is_quota = bool(err_reasons & {"dailylimitexceeded", "quotaexceeded"})
                raise GmailSendQuotaError(
                    message=(
                        "Your Gmail daily sending quota has been reached. Your draft is saved; try again later."
                        if is_quota
                        else "Gmail rate limit reached while sending. Your draft is saved; please wait a moment and try again."
                    ),
                    code="gmail_quota_exceeded" if is_quota else "gmail_rate_limited",
                    retry_after=retry_after,
                )

            if status_code == 413:
                raise GmailSendValidationError(
                    "This email exceeds Gmail's maximum message size limit after attachment encoding. Remove or compress files and try again.",
                    code="gmail_message_too_large",
                )

            if status_code == 400:
                raise GmailSendValidationError(
                    "Gmail rejected the email message format or recipient addresses. Check recipients and attachments and try again.",
                    code="gmail_invalid_message",
                )

            if status_code in {502, 503, 504}:
                # Upstream gateway timeout/bad gateway during POST may leave outcome uncertain
                raise GmailSendAmbiguousError(
                    "Gmail experienced a temporary server interruption while processing your send request. "
                    "Check status or your Gmail Sent folder before sending again."
                )

            logger.warning("gmail_send_failed status=%s code=%s", status_code, classification["code"])
            raise GmailProviderUnavailableError(
                "Gmail could not accept this email right now. Your draft has been preserved; try again shortly.",
                code=classification["code"],
            )

