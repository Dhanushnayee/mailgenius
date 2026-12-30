"""Comprehensive Django + DRF automated tests for Phase 14 Google OAuth 2.0 integration.

All external Google OAuth, ID-token verification, userinfo, and revocation calls are mocked
deterministically—zero real network calls to Google are made during automated tests.
"""

from __future__ import annotations

import logging
import time
from datetime import timedelta
from unittest.mock import MagicMock, patch
from urllib.parse import parse_qs, urlparse

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.accounts.constants import AuditAction
from apps.accounts.models import AccountAuditLog
from apps.emails.models import EmailDraft
from apps.integrations.constants import ConnectionStatus, OAuthProvider
from apps.integrations.exceptions import GoogleTokenEncryptionConfigError
from apps.integrations.helpers import hash_oauth_state
from apps.integrations.models import GoogleAccountConnection, GoogleOAuthState
from apps.integrations.services.oauth_service import GoogleOAuthService
from apps.integrations.services.token_service import GoogleTokenService

try:
    from cryptography.fernet import Fernet
except ImportError:  # pragma: no cover
    Fernet = None

User = get_user_model()


def _generate_test_fernet_key() -> str:
    if Fernet is not None:
        return Fernet.generate_key().decode("ascii")
    return "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="


TEST_FERNET_KEY_1 = _generate_test_fernet_key()
TEST_FERNET_KEY_2 = _generate_test_fernet_key()

GOOGLE_OAUTH_TEST_SETTINGS = {
    "GOOGLE_OAUTH_ENABLED": True,
    "GOOGLE_CLIENT_ID": "test-client-123.apps.googleusercontent.com",
    "GOOGLE_CLIENT_SECRET": "test-google-client-secret-never-leaked",
    "GOOGLE_REDIRECT_URI": "http://localhost:8000/api/v1/integrations/google/callback/",
    "GOOGLE_TOKEN_ENCRYPTION_KEY": TEST_FERNET_KEY_1,
    "GOOGLE_OAUTH_STATE_TTL": 600,
    "FRONTEND_URL": "http://localhost:3000",
}


class _FakeHttpResponse:
    def __init__(self, status_code=200, json_data=None):
        self.status_code = status_code
        self._json = {} if json_data is None else json_data

    def json(self):
        return self._json


@override_settings(**GOOGLE_OAUTH_TEST_SETTINGS)
class Phase14GoogleOAuthAPITests(APITestCase):
    def setUp(self):
        cache.clear()
        self.user_a = User.objects.create_user(
            email="alice@mailgenius.test",
            password="StrongPassword!123",
            first_name="Alice",
            last_name="Carter",
            is_email_verified=True,
            is_active=True,
        )
        self.user_b = User.objects.create_user(
            email="bob@mailgenius.test",
            password="StrongPassword!123",
            first_name="Bob",
            last_name="Miller",
            is_email_verified=True,
            is_active=True,
        )
        self.client.force_authenticate(user=self.user_a)

    def _valid_claims(self, *, sub="google-sub-1001", email="alice.gmail@gmail.com", verified=True):
        return {
            "iss": "https://accounts.google.com",
            "aud": GOOGLE_OAUTH_TEST_SETTINGS["GOOGLE_CLIENT_ID"],
            "exp": time.time() + 3600,
            "sub": sub,
            "email": email,
            "email_verified": verified,
            "name": "Alice Gmail",
            "picture": "https://lh3.googleusercontent.com/a/alice-avatar",
        }

    def _initiate_and_extract_state(self, mode="connect", return_target="settings"):
        res = self.client.post(
            "/api/v1/integrations/google/connect/",
            {"mode": mode, "return_target": return_target},
            format="json",
        )
        self.assertEqual(res.status_code, 200)
        auth_url = res.data["data"]["authorization_url"]
        state = parse_qs(urlparse(auth_url).query)["state"][0]
        return res, auth_url, state

    # ------------------------------------------------------------------
    # 1. Authorization URL & OAuth State Lifecycle
    # ------------------------------------------------------------------
    def test_connect_generates_authorization_url_with_least_privilege_scopes_and_no_secrets(self):
        res, auth_url, state = self._initiate_and_extract_state()
        qs = parse_qs(urlparse(auth_url).query)
        self.assertEqual(qs["scope"], ["openid email profile"])
        self.assertEqual(qs["response_type"], ["code"])
        self.assertEqual(qs["access_type"], ["offline"])
        self.assertNotIn("gmail", auth_url.lower())

        serialized = str(res.data)
        self.assertNotIn(GOOGLE_OAUTH_TEST_SETTINGS["GOOGLE_CLIENT_SECRET"], serialized)
        self.assertNotIn(TEST_FERNET_KEY_1, serialized)

        # Database stores HMAC hash, never raw state
        state_obj = GoogleOAuthState.objects.get(user=self.user_a)
        self.assertNotEqual(state_obj.state_hash, state)
        self.assertEqual(
            state_obj.state_hash,
            hash_oauth_state(state, signing_secret=self.settings_secret()),
        )

    def settings_secret(self):
        from django.conf import settings

        return settings.SECRET_KEY

    def test_callback_rejects_invalid_expired_and_replayed_state(self):
        # Invalid state
        res_invalid = self.client.get(
            "/api/v1/integrations/google/callback/?state=nonexistent-state&code=abc&response_mode=json"
        )
        self.assertEqual(res_invalid.status_code, 400)
        self.assertEqual(res_invalid.data["errors"]["code"], "invalid_oauth_state")

        # Expired state
        _, _, expired_state = self._initiate_and_extract_state()
        GoogleOAuthState.objects.filter(user=self.user_a).update(
            expires_at=timezone.now() - timedelta(seconds=5)
        )
        res_exp = self.client.get(
            f"/api/v1/integrations/google/callback/?state={expired_state}&code=abc&response_mode=json"
        )
        self.assertEqual(res_exp.status_code, 400)
        self.assertEqual(res_exp.data["errors"]["code"], "oauth_state_expired")

        # Missing authorization code
        _, _, valid_state = self._initiate_and_extract_state()
        res_missing_code = self.client.get(
            f"/api/v1/integrations/google/callback/?state={valid_state}&response_mode=json"
        )
        self.assertEqual(res_missing_code.status_code, 400)
        self.assertEqual(res_missing_code.data["errors"]["code"], "missing_authorization_code")

        # Replayed state immediately rejected
        res_replay = self.client.get(
            f"/api/v1/integrations/google/callback/?state={valid_state}&code=abc&response_mode=json"
        )
        self.assertEqual(res_replay.status_code, 400)
        self.assertEqual(res_replay.data["errors"]["code"], "oauth_state_replayed")

    def test_callback_handles_consent_denial_cleanly(self):
        _, _, state = self._initiate_and_extract_state()
        res = self.client.get(
            f"/api/v1/integrations/google/callback/?state={state}&error=access_denied&response_mode=json"
        )
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.data["errors"]["code"], "access_denied")
        self.assertFalse(GoogleAccountConnection.objects.filter(user=self.user_a).exists())

        # Browser redirect mode redirects safely to Connected Accounts with cancelled status
        _, _, state2 = self._initiate_and_extract_state()
        res_browser = self.client.get(
            f"/api/v1/integrations/google/callback/?state={state2}&error=access_denied",
            HTTP_ACCEPT="text/html,application/xhtml+xml",
        )
        self.assertEqual(res_browser.status_code, 302)
        self.assertIn("/app/settings/connected-accounts?oauth_status=cancelled", res_browser["Location"])

    # ------------------------------------------------------------------
    # 2. Token Exchange, ID Token Verification & Successful Linking
    # ------------------------------------------------------------------
    @patch("apps.integrations.services.oauth_service.google_id_token")
    @patch("apps.integrations.services.oauth_service.google_auth_requests")
    @patch("apps.integrations.services.oauth_service.requests")
    def test_callback_success_links_account_encrypts_token_and_never_leaks_tokens(
        self, mock_requests, mock_gauth_req, mock_gid_token
    ):
        _, _, state = self._initiate_and_extract_state()
        mock_requests.post.return_value = _FakeHttpResponse(
            200,
            {
                "access_token": "ya29.secret-access-token",
                "refresh_token": "1//0g-secret-refresh-token",
                "expires_in": 3600,
                "id_token": "signed.jwt.idtoken",
                "scope": "openid https://www.googleapis.com/auth/userinfo.email https://www.googleapis.com/auth/userinfo.profile",
            },
        )
        mock_gid_token.verify_oauth2_token.return_value = self._valid_claims()

        with self.assertLogs("mailgenius", level="INFO") as captured_logs:
            res = self.client.get(
                f"/api/v1/integrations/google/callback/?state={state}&code=auth-code-xyz&response_mode=json"
            )

        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.data["success"])
        account = res.data["data"]["account"]
        self.assertEqual(account["google_email"], "alice.gmail@gmail.com")
        self.assertEqual(account["granted_scopes"], ["openid", "email", "profile"])
        self.assertFalse(account["gmail_mailbox_access_granted"])

        # MailGenius AI login email must remain untouched
        self.user_a.refresh_from_db()
        self.assertEqual(self.user_a.email, "alice@mailgenius.test")

        # Refresh token is encrypted at rest and never exposed in response or logs
        conn = GoogleAccountConnection.objects.get(user=self.user_a, is_active=True)
        self.assertIsNotNone(conn.encrypted_refresh_token)
        self.assertNotIn("1//0g-secret-refresh-token", conn.encrypted_refresh_token)
        self.assertEqual(
            GoogleTokenService().decrypt_refresh_token(conn.encrypted_refresh_token),
            "1//0g-secret-refresh-token",
        )
        self.assertNotIn("1//0g-secret-refresh-token", str(res.data))
        self.assertNotIn("ya29.secret-access-token", str(res.data))
        self.assertNotIn("signed.jwt.idtoken", str(res.data))
        combined_logs = "\n".join(captured_logs.output)
        self.assertNotIn("1//0g-secret-refresh-token", combined_logs)
        self.assertNotIn("ya29.secret-access-token", combined_logs)
        self.assertNotIn("auth-code-xyz", combined_logs)

        self.assertTrue(
            AccountAuditLog.objects.filter(
                user=self.user_a,
                action=AuditAction.GOOGLE_ACCOUNT_CONNECTED,
            ).exists()
        )

    @patch("apps.integrations.services.oauth_service.requests")
    def test_callback_handles_token_exchange_failure(self, mock_requests):
        _, _, state = self._initiate_and_extract_state()
        mock_requests.post.return_value = _FakeHttpResponse(400, {"error": "invalid_grant"})

        res = self.client.get(
            f"/api/v1/integrations/google/callback/?state={state}&code=expired-code&response_mode=json"
        )
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.data["errors"]["code"], "authorization_code_expired")

    @patch("apps.integrations.services.oauth_service.google_id_token")
    @patch("apps.integrations.services.oauth_service.google_auth_requests")
    @patch("apps.integrations.services.oauth_service.requests")
    def test_callback_rejects_invalid_id_token_variants(
        self, mock_requests, mock_gauth_req, mock_gid_token
    ):
        mock_requests.post.return_value = _FakeHttpResponse(
            200,
            {"access_token": "ya29.abc", "id_token": "jwt.token", "expires_in": 3600},
        )

        # Invalid signature
        _, _, s1 = self._initiate_and_extract_state()
        mock_gid_token.verify_oauth2_token.side_effect = ValueError("Invalid signature")
        res1 = self.client.get(
            f"/api/v1/integrations/google/callback/?state={s1}&code=c1&response_mode=json"
        )
        self.assertEqual(res1.status_code, 400)
        self.assertEqual(res1.data["errors"]["code"], "identity_verification_failed")

        # Wrong audience, expired token, invalid issuer, unverified email
        mock_gid_token.verify_oauth2_token.side_effect = None
        invalid_claim_sets = [
            {**self._valid_claims(), "aud": "wrong-client-id"},
            {**self._valid_claims(), "exp": time.time() - 300},
            {**self._valid_claims(), "iss": "https://untrusted.example"},
            self._valid_claims(verified=False),
        ]
        for claims in invalid_claim_sets:
            _, _, st = self._initiate_and_extract_state()
            mock_gid_token.verify_oauth2_token.return_value = claims
            res = self.client.get(
                f"/api/v1/integrations/google/callback/?state={st}&code=c2&response_mode=json"
            )
            self.assertEqual(res.status_code, 400)
            self.assertEqual(res.data["errors"]["code"], "identity_verification_failed")

    # ------------------------------------------------------------------
    # 3. Duplicate Linking Conflict & Cross-User Isolation
    # ------------------------------------------------------------------
    @patch("apps.integrations.services.oauth_service.google_id_token")
    @patch("apps.integrations.services.oauth_service.google_auth_requests")
    @patch("apps.integrations.services.oauth_service.requests")
    def test_duplicate_google_account_cannot_be_linked_to_second_user_and_isolates_access(
        self, mock_requests, mock_gauth_req, mock_gid_token
    ):
        # Link to User A first
        GoogleAccountConnection.objects.create(
            user=self.user_a,
            provider=OAuthProvider.GOOGLE,
            google_subject_id="google-sub-shared-999",
            google_email="shared@gmail.com",
            google_display_name="Shared User",
            granted_scopes=["openid", "email", "profile"],
            connection_status=ConnectionStatus.CONNECTED,
            is_active=True,
            connected_at=timezone.now(),
        )

        # User B tries to inspect status -> must NOT see User A's account
        self.client.force_authenticate(user=self.user_b)
        status_b = self.client.get("/api/v1/integrations/google/status/")
        self.assertEqual(status_b.status_code, 200)
        self.assertFalse(status_b.data["data"]["connected"])
        self.assertIsNone(status_b.data["data"]["google_email"])

        account_b = self.client.get("/api/v1/integrations/google/account/")
        self.assertEqual(account_b.status_code, 404)

        # User B tries to link same Google subject -> 409 conflict without leaking User A's email
        _, _, state_b = self._initiate_and_extract_state()
        mock_requests.post.return_value = _FakeHttpResponse(
            200, {"access_token": "ya29.b", "id_token": "jwt.b", "expires_in": 3600}
        )
        mock_gid_token.verify_oauth2_token.return_value = self._valid_claims(
            sub="google-sub-shared-999",
            email="shared@gmail.com",
        )
        res_conflict = self.client.get(
            f"/api/v1/integrations/google/callback/?state={state_b}&code=cb&response_mode=json"
        )
        self.assertEqual(res_conflict.status_code, 409)
        self.assertEqual(res_conflict.data["errors"]["code"], "google_account_already_linked")
        self.assertNotIn("alice@mailgenius.test", res_conflict.data["message"])

        # Cross-user state hijacking rejected (User A creates state, User B calls callback)
        self.client.force_authenticate(user=self.user_a)
        _, _, state_a = self._initiate_and_extract_state()
        self.client.force_authenticate(user=self.user_b)
        res_hijack = self.client.get(
            f"/api/v1/integrations/google/callback/?state={state_a}&code=hijack&response_mode=json"
        )
        self.assertEqual(res_hijack.status_code, 403)
        self.assertEqual(res_hijack.data["errors"]["code"], "oauth_state_user_mismatch")

    # ------------------------------------------------------------------
    # 4. Token Encryption, Key Rotation & Missing Encryption Config
    # ------------------------------------------------------------------
    def test_token_encryption_rotation_and_missing_key_fails_securely(self):
        token_service = GoogleTokenService()
        ciphertext = token_service.encrypt_refresh_token("1//0g-original-token")
        self.assertNotEqual(ciphertext, "1//0g-original-token")
        self.assertEqual(token_service.decrypt_refresh_token(ciphertext), "1//0g-original-token")

        # Key rotation via comma-separated MultiFernet keys decrypts legacy ciphertext cleanly
        with override_settings(GOOGLE_TOKEN_ENCRYPTION_KEY=f"{TEST_FERNET_KEY_2},{TEST_FERNET_KEY_1}"):
            rotated_service = GoogleTokenService()
            self.assertEqual(
                rotated_service.decrypt_refresh_token(ciphertext),
                "1//0g-original-token",
            )

        # Missing encryption key fails securely (503 / GoogleTokenEncryptionConfigError)
        with override_settings(GOOGLE_TOKEN_ENCRYPTION_KEY=""):
            with self.assertRaises(GoogleTokenEncryptionConfigError):
                GoogleTokenService().encrypt_refresh_token("1//0g-token")
            res = self.client.post("/api/v1/integrations/google/connect/", {}, format="json")
            self.assertEqual(res.status_code, 503)

    # ------------------------------------------------------------------
    # 5. Status, Account Details, Verify, Reauthorization & Disconnect
    # ------------------------------------------------------------------
    @patch("apps.integrations.services.token_service.requests")
    @patch("apps.integrations.services.account_service.requests")
    def test_status_account_verify_and_disconnect_preserve_user_drafts(
        self, mock_account_req, mock_token_req
    ):
        encrypted = GoogleTokenService().encrypt_refresh_token("1//0g-live-refresh")
        conn = GoogleAccountConnection.objects.create(
            user=self.user_a,
            provider=OAuthProvider.GOOGLE,
            google_subject_id="google-sub-verify-1",
            google_email="alice.gmail@gmail.com",
            google_display_name="Alice Gmail",
            encrypted_refresh_token=encrypted,
            granted_scopes=["openid", "email", "profile"],
            connection_status=ConnectionStatus.CONNECTED,
            is_active=True,
            connected_at=timezone.now(),
        )
        draft = EmailDraft.objects.create(
            user=self.user_a,
            subject="Keep this draft",
            body_html="<p>Important draft</p>",
            body_text="Important draft",
        )

        # GET status & account
        st_res = self.client.get("/api/v1/integrations/google/status/")
        self.assertEqual(st_res.status_code, 200)
        self.assertTrue(st_res.data["data"]["connected"])
        self.assertNotIn("encrypted_refresh_token", str(st_res.data))

        acc_res = self.client.get("/api/v1/integrations/google/account/")
        self.assertEqual(acc_res.status_code, 200)
        self.assertEqual(acc_res.data["data"]["account"]["google_email"], "alice.gmail@gmail.com")
        self.assertNotIn("1//0g-live-refresh", str(acc_res.data))

        # POST verify success
        mock_token_req.post.return_value = _FakeHttpResponse(
            200, {"access_token": "ya29.refreshed", "expires_in": 3600}
        )
        mock_account_req.get.return_value = _FakeHttpResponse(
            200,
            {
                "sub": "google-sub-verify-1",
                "email": "alice.gmail@gmail.com",
                "email_verified": True,
                "name": "Alice Verified",
            },
        )
        ver_res = self.client.post("/api/v1/integrations/google/verify/", {}, format="json")
        self.assertEqual(ver_res.status_code, 200)
        self.assertEqual(ver_res.data["data"]["google_display_name"], "Alice Verified")

        # POST disconnect gracefully succeeds even when Google revocation endpoint returns 500
        mock_token_req.post.return_value = _FakeHttpResponse(500, {"error": "server_error"})
        disc_res = self.client.post("/api/v1/integrations/google/disconnect/", {}, format="json")
        self.assertEqual(disc_res.status_code, 200)
        self.assertTrue(disc_res.data["data"]["disconnected"])
        self.assertFalse(disc_res.data["data"]["provider_revoked"])

        conn.refresh_from_db()
        self.assertFalse(conn.is_active)
        self.assertEqual(conn.connection_status, ConnectionStatus.DISCONNECTED)
        self.assertIsNone(conn.encrypted_refresh_token)
        # User account and drafts remain completely intact
        self.assertTrue(EmailDraft.objects.filter(id=draft.id).exists())
        self.assertTrue(User.objects.filter(id=self.user_a.id, is_active=True).exists())

    @patch("apps.integrations.services.oauth_service.google_id_token")
    @patch("apps.integrations.services.oauth_service.google_auth_requests")
    @patch("apps.integrations.services.oauth_service.requests")
    def test_reauthorization_updates_existing_connection_without_duplicates(
        self, mock_requests, mock_gauth_req, mock_gid_token
    ):
        existing = GoogleAccountConnection.objects.create(
            user=self.user_a,
            provider=OAuthProvider.GOOGLE,
            google_subject_id="google-sub-reauth-1",
            google_email="alice.gmail@gmail.com",
            google_display_name="Alice Old",
            connection_status=ConnectionStatus.REVOKED,
            is_active=True,
            connected_at=timezone.now() - timedelta(days=10),
        )
        _, _, state = self._initiate_and_extract_state(mode="reauthorize")
        mock_requests.post.return_value = _FakeHttpResponse(
            200,
            {
                "access_token": "ya29.new",
                "refresh_token": "1//0g-fresh-token",
                "id_token": "jwt.reauth",
                "expires_in": 3600,
            },
        )
        mock_gid_token.verify_oauth2_token.return_value = self._valid_claims(
            sub="google-sub-reauth-1",
            email="alice.gmail@gmail.com",
        )
        res = self.client.get(
            f"/api/v1/integrations/google/callback/?state={state}&code=reauth-code&response_mode=json"
        )
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.data["data"]["is_reauthorization"])
        self.assertEqual(
            GoogleAccountConnection.objects.filter(user=self.user_a, is_active=True).count(),
            1,
        )
        existing.refresh_from_db()
        self.assertEqual(existing.connection_status, ConnectionStatus.CONNECTED)
        self.assertTrue(existing.has_refresh_token)

    def test_connect_rate_limiting_enforced(self):
        with override_settings(
            REST_FRAMEWORK={
                **self.get_drf_settings(),
                "DEFAULT_THROTTLE_RATES": {
                    **self.get_drf_settings()["DEFAULT_THROTTLE_RATES"],
                    "integrations_google_connect": "2/min",
                },
            }
        ):
            cache.clear()
            self.assertEqual(
                self.client.post("/api/v1/integrations/google/connect/", {}, format="json").status_code,
                200,
            )
            self.assertEqual(
                self.client.post("/api/v1/integrations/google/connect/", {}, format="json").status_code,
                200,
            )
            third = self.client.post("/api/v1/integrations/google/connect/", {}, format="json")
            self.assertEqual(third.status_code, 429)

    def get_drf_settings(self):
        from django.conf import settings

        return settings.REST_FRAMEWORK
