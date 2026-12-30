"""Pure-Python tests for production demo login defaults, isolation, CORS/CSRF normalization, and Render/GitHub deploy config.

Runs with zero Django runtime dependencies via:
    python3 -m unittest backend/apps/accounts/test_demo_production_pure.py -v
"""

from __future__ import annotations

import os
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

BACKEND_ROOT = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_ROOT.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from apps.accounts.services import demo_service
from core.env import get_env_origin_list, normalize_origin


class DemoServicePolicyPureTests(unittest.TestCase):
    """Verify server-side demo login policy defaults and account-isolation safeguards."""

    def test_demo_login_enabled_by_default_with_isolated_email(self):
        empty_settings = SimpleNamespace()
        self.assertTrue(demo_service.is_demo_login_enabled(empty_settings))

        user_cfg = demo_service.resolve_demo_user_config(empty_settings)
        self.assertTrue(user_cfg["enabled"])
        self.assertEqual(user_cfg["email"], "demo@mailgenius.ai")
        self.assertEqual(user_cfg["password"], "")
        self.assertEqual(user_cfg["full_name"], "Maya Lin")

        # Admin demo remains strictly opt-in until explicit server env credentials are provided
        admin_cfg = demo_service.resolve_demo_admin_config(empty_settings)
        self.assertTrue(admin_cfg["enabled"])
        self.assertFalse(admin_cfg["configured"])
        self.assertEqual(admin_cfg["email"], "")

    def test_explicit_false_disables_demo_login(self):
        disabled_settings = SimpleNamespace(
            DEMO_ACCOUNT_ENABLED=False,
            DEMO_LOGIN_ENABLED=False,
        )
        self.assertFalse(demo_service.is_demo_login_enabled(disabled_settings))
        self.assertFalse(demo_service.resolve_demo_user_config(disabled_settings)["enabled"])
        self.assertFalse(demo_service.resolve_demo_admin_config(disabled_settings)["enabled"])

    def test_standard_demo_isolation_blocks_privileged_accounts(self):
        for privileged in (
            SimpleNamespace(is_superuser=True, is_staff=False, role="professional"),
            SimpleNamespace(is_superuser=False, is_staff=True, role="professional"),
            SimpleNamespace(is_superuser=False, is_staff=False, role="admin"),
        ):
            with self.assertRaises(demo_service.DemoAuthError) as ctx:
                demo_service.validate_demo_account_isolation(privileged, is_admin_demo=False)
            self.assertEqual(ctx.exception.code, "DEMO_ACCOUNT_ISOLATION_CONFLICT")
            self.assertEqual(ctx.exception.status_code, 503)

        # Standard non-privileged demo account passes isolation check cleanly
        normal_demo = SimpleNamespace(
            is_superuser=False,
            is_staff=False,
            role="professional",
        )
        demo_service.validate_demo_account_isolation(normal_demo, is_admin_demo=False)

    def test_demo_account_email_alias_override_not_shadowed_by_default_user_email(self):
        # Simulates Django @override_settings(DEMO_ACCOUNT_EMAIL=..., DEMO_ACCOUNT_PASSWORD=...)
        # while settings.DEMO_USER_EMAIL still carries the default "demo@mailgenius.ai".
        overridden_settings = SimpleNamespace(
            DEMO_ACCOUNT_ENABLED=False,
            DEMO_LOGIN_ENABLED=True,
            DEMO_USER_EMAIL="demo@mailgenius.ai",
            DEMO_USER_PASSWORD="",
            DEMO_ACCOUNT_EMAIL="demo@mailgenius.test",
            DEMO_ACCOUNT_PASSWORD="Demo!TestPassword2026",
            DEMO_ACCOUNT_FULL_NAME="Maya Lin",
        )
        cfg = demo_service.resolve_demo_user_config(overridden_settings)
        self.assertTrue(cfg["enabled"])
        self.assertEqual(cfg["email"], "demo@mailgenius.test")
        self.assertEqual(cfg["password"], "Demo!TestPassword2026")
        self.assertEqual(cfg["full_name"], "Maya Lin")

        # Explicit custom DEMO_USER_EMAIL still takes precedence when customized
        custom_user_settings = SimpleNamespace(
            DEMO_ACCOUNT_ENABLED=True,
            DEMO_LOGIN_ENABLED=True,
            DEMO_USER_EMAIL="custom.demo@mailgenius.ai",
            DEMO_USER_PASSWORD="Custom!Password2026",
            DEMO_ACCOUNT_EMAIL="demo@mailgenius.ai",
            DEMO_ACCOUNT_PASSWORD="",
        )
        custom_cfg = demo_service.resolve_demo_user_config(custom_user_settings)
        self.assertEqual(custom_cfg["email"], "custom.demo@mailgenius.ai")
        self.assertEqual(custom_cfg["password"], "Custom!Password2026")

    def test_ci_regression_exports_and_constants_available(self):
        from apps.ai_engine.constants import AIFeatureCategory
        from apps.ai_engine.services.exceptions import (
            AIProviderTimeoutError,
            AITimeoutError,
            AIUsageLimitError,
            AIUsageLimitExceededError,
        )
        from apps.automation.constants import ACTIVE_FOLLOWUP_STATUSES, FollowUpStatus

        self.assertIs(AIUsageLimitExceededError, AIUsageLimitError)
        self.assertIs(AIProviderTimeoutError, AITimeoutError)
        self.assertEqual(
            ACTIVE_FOLLOWUP_STATUSES,
            frozenset(
                {
                    FollowUpStatus.PENDING.value,
                    FollowUpStatus.DUE.value,
                    FollowUpStatus.SNOOZED.value,
                }
            ),
        )
        # Ensure ai_service entitlement mapping only references real AIFeatureCategory attributes
        ai_service_src = (
            BACKEND_ROOT / "apps" / "ai_engine" / "services" / "ai_service.py"
        ).read_text(encoding="utf-8")
        for removed in (
            "AIFeatureCategory.WRITING_IMPROVEMENT",
            "AIFeatureCategory.SUMMARIZATION",
            "AIFeatureCategory.TRANSLATION",
            "AIFeatureCategory.RESUME_AI",
            "AIFeatureCategory.VOICE_TO_EMAIL",
            "AIFeatureCategory.FOLLOWUP_AI",
        ):
            self.assertNotIn(removed, ai_service_src)
        self.assertTrue(hasattr(AIFeatureCategory, "WRITING_IMPROVE"))
        self.assertTrue(hasattr(AIFeatureCategory, "VOICE_AI"))


class CORSAndProductionConfigPureTests(unittest.TestCase):
    """Verify CORS/CSRF origin normalization and production deployment configuration."""

    def test_origin_normalization_strips_trailing_slashes_and_subpaths(self):
        self.assertEqual(
            normalize_origin("https://username.github.io/MailGenius-AI/"),
            "https://username.github.io",
        )
        self.assertEqual(
            normalize_origin("HTTPS://App.MailGenius.Example:8443/"),
            "https://App.MailGenius.Example:8443",
        )
        # Wildcards are preserved verbatim so production.py rejects them fail-fast
        self.assertEqual(normalize_origin("*"), "*")

        with patch.dict(
            os.environ,
            {
                "TEST_CORS_ORIGINS": (
                    "https://user.github.io/MailGenius-AI/, "
                    "https://user.github.io/, "
                    "https://mailgenius.vercel.app/"
                )
            },
            clear=False,
        ):
            parsed = get_env_origin_list("TEST_CORS_ORIGINS")
            self.assertEqual(
                parsed,
                ["https://user.github.io", "https://mailgenius.vercel.app"],
            )

    def test_production_settings_and_render_blueprint_defaults(self):
        base_src = (BACKEND_ROOT / "config" / "settings" / "base.py").read_text(encoding="utf-8")
        prod_src = (BACKEND_ROOT / "config" / "settings" / "production.py").read_text(encoding="utf-8")
        render_src = (BACKEND_ROOT / "render.yaml").read_text(encoding="utf-8")
        views_src = (BACKEND_ROOT / "apps" / "accounts" / "views.py").read_text(encoding="utf-8")

        # Demo enabled by default in base, production, and Render blueprint
        self.assertIn('default=get_env_bool("DEMO_LOGIN_ENABLED", default=True)', base_src)
        self.assertIn('default=get_env_bool("DEMO_LOGIN_ENABLED", default=True)', prod_src)
        self.assertIn('default=get_env_str("DEMO_ACCOUNT_EMAIL", default="demo@mailgenius.ai")', base_src)
        self.assertIn('key: DEMO_ACCOUNT_ENABLED\n        value: "True"', render_src)
        self.assertIn("seed_demo_account", render_src)

        # Cross-origin HTTPS cookie & CORS/CSRF hardening in production
        self.assertIn('AUTH_COOKIE_SAMESITE = get_env_str("AUTH_COOKIE_SAMESITE", default="None")', prod_src)
        self.assertIn("AUTH_COOKIE_SECURE = True", prod_src)
        self.assertIn("CSRF_COOKIE_SECURE = True", prod_src)
        self.assertIn("SECURE_REDIRECT_EXEMPT", prod_src)
        self.assertIn("Wildcard origins are forbidden in CORS_ALLOWED_ORIGINS", prod_src)
        self.assertIn("CORS_ALLOW_ALL_ORIGINS = False", base_src)
        self.assertIn("CORS_ALLOW_CREDENTIALS = True", base_src)
        self.assertIn('"x-csrftoken"', base_src)
        self.assertIn('key: AUTH_COOKIE_SAMESITE\n        value: "None"', render_src)

        # Auth views return csrf_token for cross-origin SPAs (GitHub Pages / Vercel -> Render)
        self.assertGreaterEqual(views_src.count('"csrf_token": csrf_token'), 5)

    def test_ci_and_pages_workflows_do_not_disable_demo_login(self):
        ci_src = (REPO_ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        pages_src = (REPO_ROOT / ".github" / "workflows" / "deploy-pages.yml").read_text(
            encoding="utf-8"
        )
        self.assertNotIn('VITE_DEMO_LOGIN_ENABLED: "false"', ci_src)
        self.assertIn("requirements/production.txt", ci_src)
        self.assertIn('DB_SSL_REQUIRE: "False"', ci_src)
        self.assertIn("VITE_API_BASE_URL", pages_src)
        self.assertIn("VITE_BASE_PATH", pages_src)
        self.assertIn(
            "vars.VITE_API_BASE_URL || 'https://mailgenius-backend-yt8a.onrender.com/api/v1'",
            pages_src,
        )

    def test_cross_site_cookie_samesite_and_origin_helpers(self):
        from core.env import (
            ImproperlyConfigured,
            has_cross_site_origins,
            merge_origin_into_list,
            normalize_cookie_samesite,
        )

        self.assertEqual(normalize_cookie_samesite("", default="None"), "None")
        self.assertEqual(normalize_cookie_samesite("none", default="Lax"), "None")
        self.assertEqual(normalize_cookie_samesite("lax", default="None"), "Lax")
        self.assertEqual(normalize_cookie_samesite("STRICT", default="None"), "Strict")
        with self.assertRaises(ImproperlyConfigured):
            normalize_cookie_samesite("invalid")

        # GitHub Pages -> Render is cross-site; subdomain pairs on the same domain are same-site.
        self.assertTrue(
            has_cross_site_origins(
                ["mailgenius-backend-yt8a.onrender.com"],
                ["https://dhanushnayee.github.io"],
            )
        )
        self.assertFalse(
            has_cross_site_origins(
                ["api.mailgenius.example"],
                ["https://app.mailgenius.example"],
            )
        )
        self.assertEqual(
            merge_origin_into_list(
                ["https://other.example/"],
                "https://dhanushnayee.github.io/MailGenius-AI/",
            ),
            ["https://other.example", "https://dhanushnayee.github.io"],
        )

        base_src = (BACKEND_ROOT / "config" / "settings" / "base.py").read_text(encoding="utf-8")
        prod_src = (BACKEND_ROOT / "config" / "settings" / "production.py").read_text(encoding="utf-8")
        render_src = (BACKEND_ROOT / "render.yaml").read_text(encoding="utf-8")
        tok_src = (
            BACKEND_ROOT / "apps" / "accounts" / "services" / "token_service.py"
        ).read_text(encoding="utf-8")

        self.assertIn('AUTH_ACCESS_COOKIE_PATH = "/"', base_src)
        self.assertIn('AUTH_REFRESH_COOKIE_PATH = "/api/v1/auth/"', base_src)
        self.assertIn('CSRF_COOKIE_PATH = "/"', base_src)
        self.assertIn("CSRF_COOKIE_HTTPONLY = False", prod_src)
        self.assertIn("CORS_ALLOW_CREDENTIALS = True", prod_src)
        self.assertIn("has_cross_site_origins", prod_src)
        self.assertIn("if samesite == \"None\":\n        secure = True", tok_src)
        self.assertIn("https://dhanushnayee.github.io", render_src)
        self.assertIn("mailgenius-backend-yt8a.onrender.com", render_src)

    def test_single_domain_render_blueprint_and_spa_routing_invariants(self):
        from core.env import has_cross_site_origins, merge_host_into_list
        from core.spa_utils import resolve_safe_file as _resolve_safe_file
        import tempfile

        self.assertEqual(
            merge_host_into_list(["existing.example"], "mailgenius-ai-ue8o.onrender.com"),
            ["existing.example", "mailgenius-ai-ue8o.onrender.com"],
        )
        # Reject unsafe host values
        self.assertEqual(
            merge_host_into_list(["a.example"], "*.onrender.com"),
            ["a.example"],
        )
        self.assertEqual(
            merge_host_into_list(["a.example"], "https://bad.example/path"),
            ["a.example"],
        )

        # Single-domain Render deployment is same-site -> keeps SameSite=Lax
        self.assertFalse(
            has_cross_site_origins(
                ["mailgenius-ai-ue8o.onrender.com"],
                ["https://mailgenius-ai-ue8o.onrender.com"],
            )
        )

        root_render_src = (REPO_ROOT / "render.yaml").read_text(encoding="utf-8")
        urls_src = (BACKEND_ROOT / "config" / "urls.py").read_text(encoding="utf-8")
        prod_src = (BACKEND_ROOT / "config" / "settings" / "production.py").read_text(
            encoding="utf-8"
        )

        self.assertIn("VITE_API_BASE_URL=/api/v1", root_render_src)
        self.assertIn("VITE_BASE_PATH=/", root_render_src)
        self.assertIn("gunicorn --chdir backend config.wsgi:application", root_render_src)
        self.assertIn("https://mailgenius-ai-ue8o.onrender.com", root_render_src)
        self.assertIn('key: AUTH_COOKIE_SAMESITE\n        value: "Lax"', root_render_src)
        self.assertIn('key: SERVE_FRONTEND_SPA\n        value: "True"', root_render_src)
        self.assertIn('key: DJANGO_ADMIN_PATH\n        value: "django-admin/"', root_render_src)

        self.assertIn("spa_index_view", urls_src)
        self.assertIn("spa_asset_view", urls_src)
        self.assertIn("api|health|static|media|assets", urls_src)
        self.assertIn("RENDER_EXTERNAL_HOSTNAME", prod_src)
        self.assertIn("WHITENOISE_ROOT = FRONTEND_DIST_DIR", prod_src)

        base_src = (BACKEND_ROOT / "config" / "settings" / "base.py").read_text(encoding="utf-8")
        views_src = (BACKEND_ROOT / "apps" / "accounts" / "views.py").read_text(encoding="utf-8")
        self.assertIn('DEMO_ACCOUNT_EMAIL = get_env_str("DEMO_ACCOUNT_EMAIL", default=DEMO_USER_EMAIL)', base_src)
        self.assertIn('DEMO_ACCOUNT_PASSWORD = get_env_str("DEMO_ACCOUNT_PASSWORD", default=DEMO_USER_PASSWORD)', base_src)
        self.assertIn("key: DEMO_ACCOUNT_EMAIL", root_render_src)
        self.assertIn("key: DEMO_ACCOUNT_PASSWORD", root_render_src)
        self.assertIn("python backend/manage.py migrate --noinput && python backend/manage.py seed_demo_account", root_render_src)
        self.assertIn("ensure_demo_account(", views_src)

        with tempfile.TemporaryDirectory() as tmpdir:
            base = Path(tmpdir)
            (base / "assets").mkdir()
            (base / "assets" / "app.js").write_text("ok", encoding="utf-8")
            (base / ".secret").write_text("hidden", encoding="utf-8")
            self.assertIsNotNone(_resolve_safe_file(base / "assets", "app.js"))
            self.assertIsNone(_resolve_safe_file(base / "assets", "../.secret"))
            self.assertIsNone(_resolve_safe_file(base, ".secret"))


if __name__ == "__main__":
    unittest.main()
