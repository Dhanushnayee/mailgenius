"""Google OAuth 2.0 Authorization Code Flow service (Phase 14 — identity scopes only)."""

from __future__ import annotations

import logging
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.accounts.constants import AuditAction
from apps.accounts.services.audit_service import record_audit_event
from apps.integrations.constants import (
    GMAIL_READONLY_SCOPE,
    GMAIL_SEND_SCOPE,
    GOOGLE_TOKEN_ENDPOINT,
    OAuthActionMode,
    OAuthProvider,
    PHASE_14_IDENTITY_SCOPES,
    PHASE_15_GMAIL_READONLY_SCOPES,
    PHASE_16_GMAIL_COMBINED_SCOPES,
    PHASE_16_GMAIL_SEND_SCOPES,
)
from apps.integrations.exceptions import (
    GoogleIdentityVerificationError,
    GoogleOAuthConsentDeniedError,
    GoogleOAuthExchangeError,
    GoogleOAuthNotConfiguredError,
    GoogleOAuthStateError,
)
from apps.integrations.helpers import (
    build_google_authorization_url,
    build_scope_details,
    clamp_state_ttl,
    generate_oauth_state_token,
    has_gmail_readonly_scope,
    has_gmail_send_scope,
    hash_oauth_state,
    normalize_and_validate_phase14_scopes,
    normalize_and_validate_phase15_scopes,
    normalize_and_validate_phase16_scopes,
    normalize_oauth_mode,
    normalize_return_target,
    validate_google_id_token_claims,
    validate_google_oauth_config,
)
from apps.integrations.models import GoogleOAuthState
from apps.integrations.services.account_service import GoogleAccountService
from apps.integrations.services.token_service import GoogleTokenService

logger = logging.getLogger("mailgenius.integrations.oauth")

try:
    import requests
except ImportError:  # pragma: no cover
    requests = None

try:
    from google.auth.transport import requests as google_auth_requests
    from google.oauth2 import id_token as google_id_token
except ImportError:  # pragma: no cover
    google_auth_requests = None
    google_id_token = None


class GoogleOAuthService:
    """Orchestrates Google OAuth 2.0 URL generation, state lifecycle, code exchange, and ID verification."""

    def __init__(self, *, account_service=None, token_service=None, http_client=None, id_token_verifier=None):
        self.http_client = http_client
        self.id_token_verifier = id_token_verifier
        self.token_service = token_service or GoogleTokenService(http_client=http_client)
        self.account_service = account_service or GoogleAccountService(
            token_service=self.token_service,
            http_client=http_client,
        )

    def _get_signing_secret(self) -> str:
        secret = (getattr(settings, "SECRET_KEY", "") or "").strip()
        if not secret:
            raise GoogleOAuthNotConfiguredError("Server signing secret is not configured.")
        return secret

    def _get_http_client(self):
        client = self.http_client or requests
        if client is None:
            raise GoogleOAuthNotConfiguredError(
                "HTTP client dependency (`requests`) is not installed on this server."
            )
        return client

    def require_configured(self) -> dict:
        """Fail securely if Google OAuth or token encryption configuration is incomplete."""
        is_prod = bool(getattr(settings, "IS_PRODUCTION_ENV", False))
        cfg = validate_google_oauth_config(
            enabled=bool(getattr(settings, "GOOGLE_OAUTH_ENABLED", False)),
            client_id=getattr(settings, "GOOGLE_CLIENT_ID", ""),
            client_secret=getattr(settings, "GOOGLE_CLIENT_SECRET", ""),
            redirect_uri=getattr(settings, "GOOGLE_REDIRECT_URI", ""),
            encryption_key=getattr(settings, "GOOGLE_TOKEN_ENCRYPTION_KEY", ""),
            state_ttl=getattr(settings, "GOOGLE_OAUTH_STATE_TTL", 600),
            is_production=is_prod,
        )
        if not cfg["configured"]:
            raise GoogleOAuthNotConfiguredError(
                "Google OAuth is not configured on this server. Contact an administrator or complete backend .env setup."
            )
        # Ensure real cryptography Fernet cipher is available and initialized cleanly
        self.token_service.validate_encryption_ready()
        return {
            "client_id": getattr(settings, "GOOGLE_CLIENT_ID", "").strip(),
            "client_secret": getattr(settings, "GOOGLE_CLIENT_SECRET", "").strip(),
            "redirect_uri": getattr(settings, "GOOGLE_REDIRECT_URI", "").strip(),
            "state_ttl": clamp_state_ttl(getattr(settings, "GOOGLE_OAUTH_STATE_TTL", 600)),
            "timeout": int(getattr(settings, "GOOGLE_OAUTH_TIMEOUT_SECONDS", 15) or 15),
        }

    def prune_expired_states(self) -> int:
        """Delete expired or consumed state records past retention so state never lingers."""
        now = timezone.now()
        deleted_count, _ = GoogleOAuthState.objects.filter(expires_at__lte=now).delete()
        return deleted_count

    def initiate_oauth(
        self,
        *,
        user,
        mode: str = "connect",
        return_target: str = "settings",
        draft_id=None,
        ip_address: str | None = None,
    ) -> dict:
        """Create a cryptographic single-use state and build Google's official OAuth 2.0 URL."""
        cfg = self.require_configured()
        self.prune_expired_states()

        normalized_mode = normalize_oauth_mode(mode)
        normalized_target = normalize_return_target(return_target)
        active = self.account_service.get_active_connection(user)
        active_scopes = active.granted_scopes if active else []
        existing_readonly = has_gmail_readonly_scope(active_scopes)
        existing_send = has_gmail_send_scope(active_scopes)

        # Request Gmail scopes ONLY when explicitly requested via incremental authorization
        # or when reauthorizing an account that previously held those scopes.
        if normalized_mode == OAuthActionMode.AUTHORIZE_GMAIL_SEND:
            scopes = (
                list(PHASE_16_GMAIL_COMBINED_SCOPES)
                if existing_readonly
                else list(PHASE_16_GMAIL_SEND_SCOPES)
            )
        elif normalized_mode == OAuthActionMode.AUTHORIZE_GMAIL:
            # Phase 15 read-only request; include_granted_scopes=true preserves any prior gmail.send
            scopes = list(PHASE_15_GMAIL_READONLY_SCOPES)
        elif normalized_mode == OAuthActionMode.REAUTHORIZE and active:
            if existing_readonly and existing_send:
                scopes = list(PHASE_16_GMAIL_COMBINED_SCOPES)
            elif existing_send:
                scopes = list(PHASE_16_GMAIL_SEND_SCOPES)
            elif existing_readonly:
                scopes = list(PHASE_15_GMAIL_READONLY_SCOPES)
            else:
                scopes = list(PHASE_14_IDENTITY_SCOPES)
        else:
            scopes = list(PHASE_14_IDENTITY_SCOPES)

        raw_state = generate_oauth_state_token()
        state_digest = hash_oauth_state(raw_state, signing_secret=self._get_signing_secret())
        expires_at = timezone.now() + timedelta(seconds=cfg["state_ttl"])

        login_hint = None
        if normalized_mode in {
            OAuthActionMode.REAUTHORIZE,
            OAuthActionMode.AUTHORIZE_GMAIL,
            OAuthActionMode.AUTHORIZE_GMAIL_SEND,
        }:
            if active and active.google_email:
                login_hint = active.google_email

        preserved_draft_id = draft_id if normalized_target == "compose" and draft_id else None

        GoogleOAuthState.objects.create(
            user=user,
            state_hash=state_digest,
            action_mode=normalized_mode,
            return_target=normalized_target,
            return_draft_id=preserved_draft_id,
            requested_scopes=scopes,
            expires_at=expires_at,
            ip_address=ip_address,
        )

        authorization_url = build_google_authorization_url(
            client_id=cfg["client_id"],
            redirect_uri=cfg["redirect_uri"],
            state=raw_state,
            mode=normalized_mode,
            login_hint=login_hint,
            scopes=scopes,
        )

        return {
            "authorization_url": authorization_url,
            "provider": OAuthProvider.GOOGLE,
            "mode": normalized_mode,
            "expires_in_seconds": cfg["state_ttl"],
            "requested_scopes": scopes,
            "scope_details": build_scope_details(scopes),
        }

    def exchange_code_for_tokens(self, *, code: str, cfg: dict) -> dict:
        """Exchange the one-time authorization code at Google's official token endpoint."""
        http = self._get_http_client()
        try:
            response = http.post(
                GOOGLE_TOKEN_ENDPOINT,
                data={
                    "code": code,
                    "client_id": cfg["client_id"],
                    "client_secret": cfg["client_secret"],
                    "redirect_uri": cfg["redirect_uri"],
                    "grant_type": "authorization_code",
                },
                headers={"Accept": "application/json"},
                timeout=cfg["timeout"],
            )
        except Exception as exc:
            logger.warning("google_oauth_code_exchange_network_error")
            raise GoogleOAuthExchangeError(
                "Unable to communicate with Google authorization servers. Please try again."
            ) from exc

        try:
            payload = response.json()
        except ValueError:
            payload = {}

        if response.status_code != 200:
            provider_err = str(payload.get("error") or "").strip().lower()
            logger.warning(
                "google_oauth_code_exchange_failed status=%s error=%s",
                response.status_code,
                provider_err or "unknown",
            )
            if provider_err == "invalid_grant":
                raise GoogleOAuthExchangeError(
                    "The Google authorization code expired or was already used. Please try connecting again.",
                    code="authorization_code_expired",
                    status_code=400,
                )
            raise GoogleOAuthExchangeError()

        if not payload.get("id_token"):
            raise GoogleIdentityVerificationError(
                "Google did not return an identity token. Please reconnect and approve identity access."
            )

        return payload

    def verify_google_identity(self, *, raw_id_token: str, expected_client_id: str) -> dict:
        """Verify Google ID token signature, issuer, audience, expiry, and verified email."""
        try:
            if self.id_token_verifier is not None:
                claims = self.id_token_verifier(raw_id_token, expected_client_id)
            else:
                if google_id_token is None or google_auth_requests is None:
                    raise GoogleOAuthNotConfiguredError(
                        "Google identity verification library (`google-auth`) is not installed."
                    )
                request_adapter = google_auth_requests.Request()
                claims = google_id_token.verify_oauth2_token(
                    raw_id_token,
                    request_adapter,
                    audience=expected_client_id,
                )
        except GoogleOAuthNotConfiguredError:
            raise
        except Exception as exc:
            logger.warning(
                "google_id_token_signature_verification_failed "
                "error_type=%s error=%s",
                type(exc).__name__,
                str(exc)[:300],
            )
            raise GoogleIdentityVerificationError() from exc

        try:
            return validate_google_id_token_claims(
                claims,
                expected_client_id=expected_client_id,
            )
        except ValueError as exc:
            logger.warning("google_id_token_claims_rejected reason=%s", str(exc))
            raise GoogleIdentityVerificationError(str(exc)) from exc

    def _consume_state(self, *, raw_state: str, authenticated_user) -> GoogleOAuthState:
        """Atomically validate and mark an OAuth state as consumed (blocks CSRF & replays)."""
        if not raw_state or not str(raw_state).strip():
            raise GoogleOAuthStateError("Missing OAuth state parameter.")

        state_digest = hash_oauth_state(
            str(raw_state).strip(),
            signing_secret=self._get_signing_secret(),
        )
        now = timezone.now()

        with transaction.atomic():
            state_obj = (
                GoogleOAuthState.objects.select_for_update()
                .filter(state_hash=state_digest)
                .first()
            )
            if not state_obj:
                raise GoogleOAuthStateError()

            if state_obj.consumed_at is not None:
                raise GoogleOAuthStateError(
                    "This Google authorization request has already been processed.",
                    code="oauth_state_replayed",
                )

            if state_obj.expires_at <= now:
                state_obj.delete()
                raise GoogleOAuthStateError(
                    "Your Google authorization session expired. Please start again.",
                    code="oauth_state_expired",
                )

            if authenticated_user is None or not getattr(authenticated_user, "is_authenticated", False):
                raise GoogleOAuthStateError(
                    "Your MailGenius AI session is required to complete linking. Please sign in and try again.",
                    code="session_required",
                    status_code=401,
                )

            if state_obj.user_id != authenticated_user.id:
                raise GoogleOAuthStateError(
                    "Authorization session does not match the signed-in account.",
                    code="oauth_state_user_mismatch",
                    status_code=403,
                )

            state_obj.consumed_at = now
            state_obj.save(update_fields=["consumed_at", "updated_at"])
            return state_obj

    def handle_callback(
        self,
        *,
        authenticated_user,
        query_params,
        ip_address: str | None = None,
        user_agent: str = "",
    ) -> dict:
        """Process Google's OAuth 2.0 callback safely and link the verified account."""
        raw_state = (query_params.get("state") or "").strip()
        raw_code = (query_params.get("code") or "").strip()
        raw_error = (query_params.get("error") or "").strip().lower()

        # Always validate & consume state FIRST (never accept code or error without valid state)
        state_obj = self._consume_state(
            raw_state=raw_state,
            authenticated_user=authenticated_user,
        )
        return_target = state_obj.return_target
        return_draft_id = str(state_obj.return_draft_id) if state_obj.return_draft_id else None

        if raw_error:
            record_audit_event(
                user=authenticated_user,
                action=AuditAction.GOOGLE_OAUTH_FAILED,
                ip_address=ip_address,
                user_agent=user_agent,
                metadata={
                    "provider": OAuthProvider.GOOGLE,
                    "reason": "access_denied" if raw_error == "access_denied" else "provider_error",
                },
            )
            if raw_error == "access_denied":
                err = GoogleOAuthConsentDeniedError()
                err.return_target = return_target
                err.return_draft_id = return_draft_id
                raise err
            err = GoogleOAuthExchangeError(
                "Google returned an authorization error. Please try connecting again.",
                code="google_provider_error",
                status_code=400,
            )
            err.return_target = return_target
            err.return_draft_id = return_draft_id
            raise err

        if not raw_code:
            err = GoogleOAuthExchangeError(
                "Missing authorization code from Google. Please try connecting again.",
                code="missing_authorization_code",
                status_code=400,
            )
            err.return_target = return_target
            err.return_draft_id = return_draft_id
            raise err

        try:
            cfg = self.require_configured()
            token_payload = self.exchange_code_for_tokens(code=raw_code, cfg=cfg)
            identity = self.verify_google_identity(
                raw_id_token=token_payload["id_token"],
                expected_client_id=cfg["client_id"],
            )

            existing_active = self.account_service.get_active_connection(authenticated_user)
            same_google_subject = bool(
                existing_active
                and existing_active.google_subject_id == identity["google_subject_id"]
            )
            prior_scopes = existing_active.granted_scopes if same_google_subject else []

            # Enforce strict scope validation matching the requested flow tier
            requested_gmail_send = (
                state_obj.action_mode == OAuthActionMode.AUTHORIZE_GMAIL_SEND
                or has_gmail_send_scope(state_obj.requested_scopes)
            )
            requested_gmail_readonly = (
                state_obj.action_mode == OAuthActionMode.AUTHORIZE_GMAIL
                or has_gmail_readonly_scope(state_obj.requested_scopes)
            )
            raw_scope_str = token_payload.get("scope") or " ".join(
                state_obj.requested_scopes or PHASE_14_IDENTITY_SCOPES
            )

            if requested_gmail_send:
                try:
                    granted_scopes = normalize_and_validate_phase16_scopes(raw_scope_str)
                except ValueError:
                    # Drop any unexpected broader scopes rather than claiming broader privileges
                    lowered_raw = raw_scope_str.lower()
                    granted_scopes = [
                        s
                        for s in PHASE_16_GMAIL_COMBINED_SCOPES
                        if s in lowered_raw or s in PHASE_14_IDENTITY_SCOPES
                    ]
                if not has_gmail_send_scope(granted_scopes):
                    # User unchecked Gmail send permission on Google's granular consent screen.
                    # Preserve existing Google account connection intact and return draft safely.
                    err = GoogleOAuthConsentDeniedError(
                        "Gmail sending permission was not granted. Your draft and existing Google account link remain unchanged.",
                        code="gmail_send_scope_not_granted",
                    )
                    err.return_target = return_target
                    err.return_draft_id = return_draft_id
                    raise err
                # Preserve previously granted gmail.readonly when upgrading the same Google account
                if (
                    has_gmail_readonly_scope(prior_scopes)
                    and not has_gmail_readonly_scope(granted_scopes)
                    and has_gmail_readonly_scope(raw_scope_str)
                ):
                    granted_scopes.append(GMAIL_READONLY_SCOPE)
            elif requested_gmail_readonly:
                try:
                    granted_scopes = normalize_and_validate_phase15_scopes(raw_scope_str)
                except ValueError:
                    # Drop any unexpected non-allowlisted scopes; preserve gmail.send ONLY if same account
                    # already held it and Google returned it via include_granted_scopes=true.
                    lowered_raw = raw_scope_str.lower()
                    granted_scopes = [
                        s
                        for s in PHASE_15_GMAIL_READONLY_SCOPES
                        if s in lowered_raw or s in PHASE_14_IDENTITY_SCOPES
                    ]
                    if has_gmail_send_scope(prior_scopes) and has_gmail_send_scope(raw_scope_str):
                        granted_scopes.append(GMAIL_SEND_SCOPE)
                if not has_gmail_readonly_scope(granted_scopes):
                    # User unchecked Gmail read-only permission on Google's granular consent screen.
                    # Preserve existing Google identity connection intact and report a safe error.
                    err = GoogleOAuthConsentDeniedError(
                        "Gmail read-only permission was not granted. Your existing Google account link remains unchanged.",
                        code="gmail_scope_not_granted",
                    )
                    err.return_target = return_target
                    err.return_draft_id = return_draft_id
                    raise err
            else:
                try:
                    granted_scopes = normalize_and_validate_phase14_scopes(raw_scope_str)
                except ValueError:
                    # Preserve previously authorized Gmail scopes only if the existing active link
                    # for the same Google subject already held them; otherwise record identity scopes.
                    granted_scopes = list(PHASE_14_IDENTITY_SCOPES)
                    if has_gmail_readonly_scope(prior_scopes) and has_gmail_readonly_scope(
                        raw_scope_str
                    ):
                        granted_scopes.append(GMAIL_READONLY_SCOPE)
                    if has_gmail_send_scope(prior_scopes) and has_gmail_send_scope(raw_scope_str):
                        granted_scopes.append(GMAIL_SEND_SCOPE)
                if not granted_scopes:
                    granted_scopes = list(PHASE_14_IDENTITY_SCOPES)

            expires_in = token_payload.get("expires_in")
            try:
                token_expires_at = timezone.now() + timedelta(seconds=max(60, int(expires_in)))
            except (TypeError, ValueError):
                token_expires_at = timezone.now() + timedelta(minutes=55)

            connection, is_reauth = self.account_service.link_verified_google_account(
                user=authenticated_user,
                identity=identity,
                refresh_token=token_payload.get("refresh_token"),
                token_expires_at=token_expires_at,
                granted_scopes=granted_scopes,
                mode=state_obj.action_mode,
                ip_address=ip_address,
                user_agent=user_agent,
            )
            if requested_gmail_readonly and has_gmail_readonly_scope(connection.granted_scopes):
                record_audit_event(
                    user=authenticated_user,
                    action=AuditAction.GMAIL_SCOPE_AUTHORIZED,
                    ip_address=ip_address,
                    user_agent=user_agent,
                    metadata={
                        "provider": OAuthProvider.GOOGLE,
                        "connection_id": str(connection.id),
                        "granted_scopes": list(connection.granted_scopes),
                    },
                )
            if requested_gmail_send and has_gmail_send_scope(connection.granted_scopes):
                record_audit_event(
                    user=authenticated_user,
                    action=AuditAction.GMAIL_SEND_SCOPE_AUTHORIZED,
                    ip_address=ip_address,
                    user_agent=user_agent,
                    metadata={
                        "provider": OAuthProvider.GOOGLE,
                        "connection_id": str(connection.id),
                        "granted_scopes": list(connection.granted_scopes),
                    },
                )
        except Exception as exc:
            if not hasattr(exc, "return_target"):
                exc.return_target = return_target
            if not hasattr(exc, "return_draft_id"):
                exc.return_draft_id = return_draft_id
            record_audit_event(
                user=authenticated_user,
                action=AuditAction.GOOGLE_OAUTH_FAILED,
                ip_address=ip_address,
                user_agent=user_agent,
                metadata={
                    "provider": OAuthProvider.GOOGLE,
                    "reason": getattr(exc, "code", "oauth_callback_failed"),
                },
            )
            raise

        return {
            "connection": connection,
            "account": self.account_service.serialize_safe_account(connection),
            "is_reauthorization": is_reauth,
            "gmail_authorized": has_gmail_readonly_scope(connection.granted_scopes),
            "gmail_send_authorized": has_gmail_send_scope(connection.granted_scopes),
            "return_target": return_target,
            "return_draft_id": return_draft_id,
        }
