"""Pure-Python stdlib unit tests for Phase 14 Google OAuth 2.0 helpers & log redaction.

Runs cleanly with `PYTHONPATH=backend python3 -m unittest backend/apps/integrations/tests_pure_phase14.py -v`
without requiring external packages or PostgreSQL.
"""

import base64
import os
import sys
import time
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlparse

BACKEND_DIR = Path(__file__).resolve().parents[2]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from apps.integrations.helpers import (  # noqa: E402
    FORBIDDEN_PHASE_14_SCOPES,
    PHASE_14_IDENTITY_SCOPES,
    build_frontend_callback_redirect_url,
    build_google_authorization_url,
    build_scope_details,
    clamp_state_ttl,
    generate_oauth_state_token,
    hash_oauth_state,
    normalize_and_validate_phase14_scopes,
    parse_fernet_keys,
    sanitize_google_picture_url,
    validate_google_id_token_claims,
    validate_google_oauth_config,
    validate_redirect_uri,
    verify_oauth_state_hash,
)
from core.logging import redact_sensitive_text  # noqa: E402


def _make_fake_fernet_key() -> str:
    return base64.urlsafe_b64encode(os.urandom(32)).decode("ascii")


class Phase14PureHelpersTests(unittest.TestCase):
    def test_fernet_key_validation_single_rotation_and_fail_closed(self):
        key1 = _make_fake_fernet_key()
        key2 = _make_fake_fernet_key()
        parsed_single = parse_fernet_keys(key1)
        self.assertEqual(len(parsed_single), 1)
        parsed_multi = parse_fernet_keys(f"{key1}, {key2}")
        self.assertEqual(len(parsed_multi), 2)

        for bad in ("", "   ", "not-base64!!!", base64.urlsafe_b64encode(b"too-short").decode()):
            with self.assertRaises(ValueError):
                parse_fernet_keys(bad)

    def test_redirect_uri_validation_rejects_wildcards_and_insecure_prod(self):
        ok, err = validate_redirect_uri(
            "https://api.mailgenius.example/api/v1/integrations/google/callback/",
            require_https=True,
        )
        self.assertTrue(ok)
        self.assertIsNone(err)

        ok_local, _ = validate_redirect_uri(
            "http://localhost:8000/api/v1/integrations/google/callback/",
            require_https=False,
        )
        self.assertTrue(ok_local)

        ok_prod_http, err_prod = validate_redirect_uri(
            "http://localhost:8000/api/v1/integrations/google/callback/",
            require_https=True,
        )
        self.assertFalse(ok_prod_http)
        self.assertIn("HTTPS", err_prod)

        ok_wild, err_wild = validate_redirect_uri(
            "https://*.mailgenius.example/api/v1/integrations/google/callback/",
            require_https=True,
        )
        self.assertFalse(ok_wild)
        self.assertIn("Wildcard", err_wild)

        ok_remote_http, _ = validate_redirect_uri(
            "http://api.mailgenius.example/api/v1/integrations/google/callback/",
            require_https=False,
        )
        self.assertFalse(ok_remote_http)

    def test_validate_google_oauth_config_requires_all_secrets_and_encryption_key(self):
        key = _make_fake_fernet_key()
        valid = validate_google_oauth_config(
            enabled=True,
            client_id="client-id.apps.googleusercontent.com",
            client_secret="test-secret-value",
            redirect_uri="https://api.mailgenius.example/api/v1/integrations/google/callback/",
            encryption_key=key,
            state_ttl=600,
            is_production=True,
        )
        self.assertTrue(valid["configured"])
        self.assertEqual(valid["issues"], [])

        missing_enc = validate_google_oauth_config(
            enabled=True,
            client_id="client-id.apps.googleusercontent.com",
            client_secret="test-secret-value",
            redirect_uri="https://api.mailgenius.example/api/v1/integrations/google/callback/",
            encryption_key="",
            state_ttl=600,
            is_production=True,
        )
        self.assertFalse(missing_enc["configured"])
        self.assertTrue(any("ENCRYPTION_KEY" in issue for issue in missing_enc["issues"]))

    def test_least_privilege_scopes_allow_identity_and_block_gmail_scopes(self):
        normalized = normalize_and_validate_phase14_scopes(
            "openid https://www.googleapis.com/auth/userinfo.email https://www.googleapis.com/auth/userinfo.profile"
        )
        self.assertEqual(normalized, ["openid", "email", "profile"])

        details = build_scope_details(normalized)
        self.assertEqual([item["scope"] for item in details], ["openid", "email", "profile"])

        for forbidden in FORBIDDEN_PHASE_14_SCOPES:
            with self.assertRaises(ValueError):
                normalize_and_validate_phase14_scopes(["openid", forbidden])

    def test_state_token_generation_hmac_hashing_and_verification(self):
        raw_state = generate_oauth_state_token()
        self.assertGreaterEqual(len(raw_state), 32)
        secret = "unit-test-signing-secret"
        digest = hash_oauth_state(raw_state, signing_secret=secret)
        self.assertEqual(len(digest), 64)
        self.assertNotEqual(digest, raw_state)
        self.assertTrue(verify_oauth_state_hash(raw_state, digest, signing_secret=secret))
        self.assertFalse(verify_oauth_state_hash("tampered-state", digest, signing_secret=secret))
        self.assertEqual(clamp_state_ttl(10), 60)
        self.assertEqual(clamp_state_ttl(99999), 1800)

    def test_build_google_authorization_url_identity_scopes_only(self):
        url = build_google_authorization_url(
            client_id="demo-client.apps.googleusercontent.com",
            redirect_uri="http://localhost:8000/api/v1/integrations/google/callback/",
            state="state-token-123",
            mode="reauthorize",
            login_hint="user@gmail.com",
            scopes=PHASE_14_IDENTITY_SCOPES,
        )
        parsed = urlparse(url)
        qs = parse_qs(parsed.query)
        self.assertEqual(parsed.scheme, "https")
        self.assertEqual(parsed.netloc, "accounts.google.com")
        self.assertEqual(qs["response_type"], ["code"])
        self.assertEqual(qs["scope"], ["openid email profile"])
        self.assertEqual(qs["access_type"], ["offline"])
        self.assertEqual(qs["state"], ["state-token-123"])
        self.assertEqual(qs["login_hint"], ["user@gmail.com"])
        self.assertNotIn("gmail", qs["scope"][0])

    def test_validate_google_id_token_claims_enforces_iss_aud_exp_sub_and_verified_email(self):
        now = time.time()
        base_claims = {
            "iss": "https://accounts.google.com",
            "aud": "my-client-id",
            "exp": now + 300,
            "sub": "109876543210987654321",
            "email": "Alice.Example@Gmail.com",
            "email_verified": True,
            "name": "Alice Example",
            "picture": "https://lh3.googleusercontent.com/a/avatar-123",
        }
        verified = validate_google_id_token_claims(
            base_claims,
            expected_client_id="my-client-id",
            now_timestamp=now,
        )
        self.assertEqual(verified["google_subject_id"], "109876543210987654321")
        self.assertEqual(verified["google_email"], "alice.example@gmail.com")
        self.assertEqual(
            verified["google_profile_picture_url"],
            "https://lh3.googleusercontent.com/a/avatar-123",
        )

        # Untrusted issuer
        with self.assertRaises(ValueError):
            validate_google_id_token_claims(
                {**base_claims, "iss": "https://evil.example.com"},
                expected_client_id="my-client-id",
                now_timestamp=now,
            )

        # Wrong audience
        with self.assertRaises(ValueError):
            validate_google_id_token_claims(
                {**base_claims, "aud": "other-client-id"},
                expected_client_id="my-client-id",
                now_timestamp=now,
            )

        # Expired token
        with self.assertRaises(ValueError):
            validate_google_id_token_claims(
                {**base_claims, "exp": now - 120},
                expected_client_id="my-client-id",
                now_timestamp=now,
            )

        # Unverified email
        with self.assertRaises(ValueError):
            validate_google_id_token_claims(
                {**base_claims, "email_verified": False},
                expected_client_id="my-client-id",
                now_timestamp=now,
            )

        # Untrusted picture URL is stripped cleanly
        self.assertEqual(sanitize_google_picture_url("javascript:alert(1)"), "")
        self.assertEqual(sanitize_google_picture_url("https://evil.example/pic.png"), "")

    def test_frontend_callback_redirect_blocks_open_redirects(self):
        safe_url = build_frontend_callback_redirect_url(
            frontend_base_url="https://app.mailgenius.example",
            return_target="https://evil.example/steal",
            oauth_status="connected",
        )
        self.assertEqual(
            safe_url,
            "https://app.mailgenius.example/app/settings/connected-accounts?oauth_status=connected",
        )

        err_url = build_frontend_callback_redirect_url(
            frontend_base_url="http://localhost:3000",
            return_target="integrations",
            oauth_status="error",
            error_code="invalid_oauth_state",
        )
        self.assertEqual(
            err_url,
            "http://localhost:3000/app/integrations/gmail?oauth_status=error&oauth_error=invalid_oauth_state",
        )

    def test_centralized_log_redaction_masks_google_oauth_secrets_and_callback_params(self):
        raw_log = (
            "callback url=http://localhost:8000/api/v1/integrations/google/callback/"
            "?code=4/0AbCD12345&state=secretstate999 "
            "google_client_secret=GOCSPX-supersecret "
            "refresh_token=1//0gRefreshTokenValue "
            "google_token_encryption_key=abcdef123456"
        )
        redacted = redact_sensitive_text(raw_log)
        self.assertNotIn("4/0AbCD12345", redacted)
        self.assertNotIn("secretstate999", redacted)
        self.assertNotIn("GOCSPX-supersecret", redacted)
        self.assertNotIn("1//0gRefreshTokenValue", redacted)
        self.assertNotIn("abcdef123456", redacted)


if __name__ == "__main__":
    unittest.main()
