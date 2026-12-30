"""Pure-Python regression tests for project-wide audit fixes (CI, routing config, audit sanitization, account status gates).

Runs with zero Django runtime dependencies via:
    PYTHONPATH=backend python3 -m unittest backend/apps/accounts/test_security_fixes_pure.py -v
"""

from __future__ import annotations

import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest

BACKEND_ROOT = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_ROOT.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from apps.accounts.services.account_security_pure import (
    get_account_restriction_error,
    is_user_account_eligible,
    sanitize_audit_metadata,
)


class AuditMetadataSanitizationPureTests(unittest.TestCase):
    """Verify recursive redaction strips secrets inside nested dicts and lists."""

    def test_strips_top_level_and_nested_secrets_across_dicts_and_lists(self):
        payload = {
            "event_source": "oauth_callback",
            "password": "PlainPassword!123",
            "nested": {
                "refresh_token": "rt_secret_value",
                "api_key": "AIzaSyExampleSecret",
                "provider": "google",
                "deep": {
                    "client_secret": "GOCSPX-topsecret",
                    "authorization_code": "4/0AY0e-secret",
                    "safe_flag": True,
                },
            },
            "events": [
                {"token": "jwt-leak", "step": "exchange"},
                {"otp": "123456", "attempt": 2},
                "benign-note",
            ],
            "x_custom_secret": "should-never-survive",
        }

        sanitized = sanitize_audit_metadata(payload)
        serialized = json.dumps(sanitized)

        self.assertEqual(sanitized["event_source"], "oauth_callback")
        self.assertEqual(sanitized["nested"]["provider"], "google")
        self.assertEqual(sanitized["nested"]["deep"]["safe_flag"], True)
        self.assertEqual(sanitized["events"][0], {"step": "exchange"})
        self.assertEqual(sanitized["events"][1], {"attempt": 2})
        self.assertEqual(sanitized["events"][2], "benign-note")

        for leaked_value in (
            "PlainPassword!123",
            "rt_secret_value",
            "AIzaSyExampleSecret",
            "GOCSPX-topsecret",
            "4/0AY0e-secret",
            "jwt-leak",
            "123456",
            "should-never-survive",
        ):
            self.assertNotIn(leaked_value, serialized)

    def test_truncates_excessive_nesting_depth_safely(self):
        deep = {"ok": "val"}
        for _ in range(10):
            deep = {"child": deep}
        sanitized = sanitize_audit_metadata(deep)
        self.assertIn("[TRUNCATED]", json.dumps(sanitized))


class AccountEligibilityGatePureTests(unittest.TestCase):
    """Verify suspended, soft-deleted, inactive, and unverified accounts are rejected."""

    def test_eligible_user_passes(self):
        user = SimpleNamespace(
            is_active=True,
            is_email_verified=True,
            suspended_at=None,
            deleted_at=None,
        )
        self.assertTrue(is_user_account_eligible(user))
        self.assertIsNone(get_account_restriction_error(user))

    def test_suspended_user_blocked_even_if_is_active_stale_true(self):
        user = SimpleNamespace(
            is_active=True,
            is_email_verified=True,
            suspended_at="2026-12-01T00:00:00Z",
            deleted_at=None,
        )
        self.assertFalse(is_user_account_eligible(user))
        code, _ = get_account_restriction_error(user)
        self.assertEqual(code, "ACCOUNT_SUSPENDED")

    def test_deleted_user_blocked_even_if_is_active_stale_true(self):
        user = SimpleNamespace(
            is_active=True,
            is_email_verified=True,
            suspended_at=None,
            deleted_at="2026-12-01T00:00:00Z",
        )
        self.assertFalse(is_user_account_eligible(user))
        code, _ = get_account_restriction_error(user)
        self.assertEqual(code, "ACCOUNT_DELETED")

    def test_unverified_pending_user_preserves_verification_error_code(self):
        user = SimpleNamespace(
            is_active=False,
            is_email_verified=False,
            suspended_at=None,
            deleted_at=None,
        )
        self.assertFalse(is_user_account_eligible(user))
        code, _ = get_account_restriction_error(user)
        self.assertEqual(code, "EMAIL_NOT_VERIFIED")


class CIConfigAndPlaywrightWiringPureTests(unittest.TestCase):
    """Verify CI lockfile configuration, Playwright package dependency, and baseURL wiring."""

    def test_workflows_match_bun_lockfile_instead_of_missing_package_lock(self):
        self.assertTrue((REPO_ROOT / "bun.lock").exists())
        self.assertFalse((REPO_ROOT / "package-lock.json").exists())

        ci_src = (REPO_ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        pages_src = (REPO_ROOT / ".github" / "workflows" / "deploy-pages.yml").read_text(
            encoding="utf-8"
        )
        for src in (ci_src, pages_src):
            self.assertNotIn("cache: npm", src)
            self.assertNotIn("npm ci", src)
            self.assertIn("oven-sh/setup-bun@v2", src)
            self.assertIn("bun install --frozen-lockfile", src)
            self.assertIn('node-version: "22"', src)
            self.assertNotIn('node-version: "20"', src)

    def test_playwright_dependency_and_base_url_env_wiring(self):
        pkg = json.loads((REPO_ROOT / "package.json").read_text(encoding="utf-8"))
        self.assertIn("@playwright/test", pkg.get("devDependencies", {}))

        pw_cfg = (REPO_ROOT / "playwright.config.js").read_text(encoding="utf-8")
        self.assertIn("PLAYWRIGHT_BASE_URL", pw_cfg)
        self.assertIn("E2E_BASE_URL", pw_cfg)

        e2e_src = (REPO_ROOT / "e2e" / "mailgenius.spec.js").read_text(encoding="utf-8")
        self.assertNotIn("'/app/admin'", e2e_src)
        self.assertIn("'/admin'", e2e_src)
        self.assertIn("'/app/email/compose'", e2e_src)

    def test_backend_services_wire_account_security_pure_helpers(self):
        auth_src = (
            BACKEND_ROOT / "apps" / "accounts" / "services" / "auth_service.py"
        ).read_text(encoding="utf-8")
        tok_src = (
            BACKEND_ROOT / "apps" / "accounts" / "services" / "token_service.py"
        ).read_text(encoding="utf-8")
        authn_src = (BACKEND_ROOT / "apps" / "accounts" / "authentication.py").read_text(
            encoding="utf-8"
        )
        audit_src = (
            BACKEND_ROOT / "apps" / "accounts" / "services" / "audit_service.py"
        ).read_text(encoding="utf-8")

        self.assertIn("get_account_restriction_error", auth_src)
        self.assertIn("is_user_account_eligible", auth_src)
        self.assertIn("is_user_account_eligible", tok_src)
        self.assertIn("is_user_account_eligible", authn_src)
        self.assertIn("sanitize_audit_metadata", audit_src)

    def test_email_draft_serializer_uses_user_editable_choices_tuples_directly(self):
        emails_serializers = (
            BACKEND_ROOT / "apps" / "emails" / "serializers.py"
        ).read_text(encoding="utf-8")
        self.assertIn("choices=USER_EDITABLE_DRAFT_STATUSES", emails_serializers)
        self.assertNotIn("DraftStatus(s)", emails_serializers)


if __name__ == "__main__":
    unittest.main()
