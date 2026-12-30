"""Pure-Python Phase 20 regression, security, migration-graph, and production-config tests.

Runs with zero third-party/Django runtime dependencies via:
    python3 -m unittest backend/core/tests_pure_phase20.py -v
"""

from __future__ import annotations

import ast
from pathlib import Path
import re
import sys
import unittest

BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_ROOT.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))


class Phase20BillingRemovalRegressionTests(unittest.TestCase):
    """Verify paid billing/subscription modules and gates are cleanly removed."""

    def test_billing_app_and_urls_are_removed(self):
        self.assertFalse((BACKEND_ROOT / "apps" / "billing").exists())

        base_settings = (BACKEND_ROOT / "config/settings/base.py").read_text(encoding="utf-8")
        self.assertNotIn("apps.billing", base_settings)
        self.assertNotIn("PAYMENT_PROVIDER", base_settings)
        self.assertNotIn("STRIPE_SECRET_KEY", base_settings)

        api_urls = (BACKEND_ROOT / "config/api_v1_urls.py").read_text(encoding="utf-8")
        self.assertNotIn("apps.billing", api_urls)
        self.assertNotIn("subscriptions/", api_urls)
        self.assertNotIn("billing/", api_urls)
        self.assertNotIn("plans/", api_urls)

    def test_ai_and_admin_services_have_no_subscription_gates(self):
        ai_service = (BACKEND_ROOT / "apps/ai_engine/services/ai_service.py").read_text(encoding="utf-8")
        usage_tracker = (BACKEND_ROOT / "apps/ai_engine/services/usage_tracker.py").read_text(encoding="utf-8")
        admin_service = (BACKEND_ROOT / "apps/analytics/services/admin_service.py").read_text(encoding="utf-8")

        for src in (ai_service, usage_tracker, admin_service):
            self.assertNotIn("apps.billing", src)
            self.assertNotIn("EntitlementService", src)
            self.assertNotIn("SubscriptionPlan", src)

        # Suspended account guard and non-billing safety limits remain intact
        self.assertIn("suspended_at", usage_tracker)
        self.assertIn("AI_DAILY_REQUEST_LIMIT", usage_tracker)
        self.assertIn("AI_MONTHLY_TOKEN_LIMIT", usage_tracker)
        self.assertNotIn("payment_provider", admin_service)

    def test_billing_notifications_field_removed_with_matching_migration(self):
        profile_models = (BACKEND_ROOT / "apps/accounts/profile_models.py").read_text(encoding="utf-8")
        self.assertNotIn("billing_notifications", profile_models)

        mig_0012 = (
            BACKEND_ROOT / "apps/accounts/migrations/0012_remove_billing_notifications.py"
        ).read_text(encoding="utf-8")
        self.assertIn("0011_resend_otp_tracking_and_purpose", mig_0012)
        self.assertIn("RemoveField", mig_0012)
        self.assertIn("billing_notifications", mig_0012)
        self.assertIn("DROP COLUMN IF EXISTS", mig_0012)

    def test_no_billing_notifications_across_serializers_services_and_frontend(self):
        forbidden_tokens = (
            "billing_notifications",
            "admin_billing_notifications",
            "billing_notification",
        )
        backend_targets = [
            BACKEND_ROOT / "apps/accounts/models.py",
            BACKEND_ROOT / "apps/accounts/admin.py",
            BACKEND_ROOT / "apps/accounts/profile_models.py",
            BACKEND_ROOT / "apps/accounts/profile_serializers.py",
            BACKEND_ROOT / "apps/accounts/profile_views.py",
            BACKEND_ROOT / "apps/accounts/services/profile_service.py",
            BACKEND_ROOT / "apps/accounts/services/demo_service.py",
            BACKEND_ROOT / "apps/accounts/management/commands/seed_demo_account.py",
            BACKEND_ROOT / "apps/accounts/services/account_service.py",
            BACKEND_ROOT / "apps/accounts/services/email_service.py",
            BACKEND_ROOT / "apps/automation/constants.py",
            BACKEND_ROOT / "apps/automation/models.py",
            BACKEND_ROOT / "apps/automation/services/notification_delivery.py",
            BACKEND_ROOT / "apps/automation/services/notification_service.py",
            BACKEND_ROOT / "apps/workspace/services.py",
            BACKEND_ROOT / "apps/analytics/constants.py",
            BACKEND_ROOT / "apps/analytics/serializers.py",
            BACKEND_ROOT / "apps/analytics/views.py",
            BACKEND_ROOT / "apps/analytics/services/admin_service.py",
        ]
        frontend_targets = [
            REPO_ROOT / "src/pages/app/settings/NotificationPreferencesPage.jsx",
            REPO_ROOT / "src/pages/app/notifications/NotificationsPage.jsx",
            REPO_ROOT / "src/pages/admin/AdminDashboardPage.jsx",
            REPO_ROOT / "src/services/profileService.js",
            REPO_ROOT / "src/services/notificationService.js",
            REPO_ROOT / "src/services/adminService.js",
            REPO_ROOT / "src/context/UserProfileContext.jsx",
        ]

        for path in [*backend_targets, *frontend_targets]:
            self.assertTrue(path.exists(), f"Expected audited file to exist: {path}")
            content = path.read_text(encoding="utf-8").lower()
            for token in forbidden_tokens:
                self.assertNotIn(token, content, f"Forbidden token '{token}' found in {path}")


class Phase20MigrationAndStaticSecurityAuditTests(unittest.TestCase):
    """Static verification of migration graph, security invariants, and zero-TS frontend policy."""

    def test_migration_graph_integrity_and_unique_db_tables(self):
        mig_paths = sorted((BACKEND_ROOT / "apps").glob("*/migrations/0*.py"))
        self.assertGreaterEqual(len(mig_paths), 25)

        nodes = set()
        by_app: dict[str, list[str]] = {}
        same_app_referenced: set[tuple[str, str]] = set()
        all_deps: list[tuple[tuple[str, str], tuple[str, str]]] = []
        db_tables: dict[str, str] = {}

        for path in mig_paths:
            app_name = path.parts[-3]
            mig_name = path.stem
            nodes.add((app_name, mig_name))
            by_app.setdefault(app_name, []).append(mig_name)

            source = path.read_text(encoding="utf-8")
            tree = ast.parse(source, str(path))
            for node in ast.walk(tree):
                if isinstance(node, ast.ClassDef) and node.name == "Migration":
                    for stmt in node.body:
                        if isinstance(stmt, ast.Assign):
                            for target in stmt.targets:
                                if isinstance(target, ast.Name) and target.id == "dependencies":
                                    if isinstance(stmt.value, ast.List):
                                        for elt in stmt.value.elts:
                                            if isinstance(elt, ast.Tuple) and len(elt.elts) == 2:
                                                dep_app = getattr(elt.elts[0], "value", None)
                                                dep_mig = getattr(elt.elts[1], "value", None)
                                                if dep_app and dep_mig:
                                                    all_deps.append(((app_name, mig_name), (dep_app, dep_mig)))
                                                    if dep_app == app_name:
                                                        same_app_referenced.add((dep_app, dep_mig))

            for tbl in re.findall(r"""['"]db_table['"]\s*:\s*['"]([^'"]+)['"]""", source):
                self.assertNotIn(
                    tbl,
                    db_tables,
                    f"Duplicate db_table '{tbl}' in {path} and {db_tables.get(tbl)}",
                )
                db_tables[tbl] = str(path)

        local_apps = set(by_app.keys())
        for src, dep in all_deps:
            if dep[0] in local_apps:
                self.assertIn(dep, nodes, f"Missing migration dependency {dep} referenced by {src}")

        for app_name, migs in by_app.items():
            leaves = [m for m in migs if (app_name, m) not in same_app_referenced]
            self.assertEqual(
                len(leaves),
                1,
                f"App '{app_name}' has {len(leaves)} migration leaves ({leaves}); expected exactly 1.",
            )

        self.assertGreaterEqual(len(db_tables), 34)

    def test_admin_service_no_longer_queries_property_full_name_in_orm(self):
        admin_service_src = (BACKEND_ROOT / "apps/analytics/services/admin_service.py").read_text(
            encoding="utf-8"
        )
        self.assertNotIn("full_name__icontains", admin_service_src)
        self.assertIn("first_name__icontains", admin_service_src)
        self.assertIn("last_name__icontains", admin_service_src)

    def test_production_settings_hardening_invariants(self):
        prod_src = (BACKEND_ROOT / "config/settings/production.py").read_text(encoding="utf-8")
        self.assertIn("DEBUG = False", prod_src)
        self.assertIn("CSRF_TRUSTED_ORIGINS", prod_src)
        self.assertIn("SECURE_REFERRER_POLICY", prod_src)
        self.assertNotIn("STRIPE_WEBHOOK_SECRET", prod_src)
        self.assertNotIn("PAYMENT_PROVIDER", prod_src)
        self.assertIn("AUTH_COOKIE_SECURE = True", prod_src)
        self.assertIn("X_FRAME_OPTIONS = \"DENY\"", prod_src)

    def test_frontend_pure_javascript_policy_enforced(self):
        src_dir = REPO_ROOT / "src"
        ts_files = list(src_dir.rglob("*.ts")) + list(src_dir.rglob("*.tsx"))
        self.assertEqual(ts_files, [], f"Forbidden TypeScript files found in src/: {ts_files}")

    def test_render_blueprints_python_version_frontend_url_and_demo_defaults_on(self):
        from unittest.mock import patch
        from core.env import get_env_bool

        backend_render = (BACKEND_ROOT / "render.yaml").read_text(encoding="utf-8")
        root_render = (REPO_ROOT / "render.yaml").read_text(encoding="utf-8")

        self.assertNotIn('value: "3.11.2"', backend_render)
        self.assertNotIn('value: "3.11.2"', root_render)
        self.assertIn('value: "3.11.11"', backend_render)
        self.assertIn('value: "3.11.11"', root_render)

        self.assertIn(
            'key: FRONTEND_URL\n        value: "https://mailgenius-ai-ue8o.onrender.com"',
            backend_render,
        )
        self.assertIn("https://dhanushnayee.github.io,https://mailgenius-ai-ue8o.onrender.com", backend_render)

        # Both preDeployCommand and startCommand run migrate + seed_demo_account for Free & Starter plans
        self.assertEqual(backend_render.count("python manage.py migrate --noinput"), 2)
        self.assertEqual(backend_render.count("python manage.py seed_demo_account"), 2)
        self.assertEqual(root_render.count("python backend/manage.py migrate --noinput"), 2)
        self.assertEqual(root_render.count("python backend/manage.py seed_demo_account"), 2)

        # All demo account settings default to ON across web & worker services
        self.assertNotIn('key: DEMO_ACCOUNT_ENABLED\n        value: "False"', backend_render)
        self.assertNotIn('key: DEMO_ACCOUNT_ENABLED\n        value: "False"', root_render)
        self.assertEqual(backend_render.count('key: DEMO_ACCOUNT_ENABLED\n        value: "True"'), 2)
        self.assertEqual(backend_render.count('key: DEMO_LOGIN_ENABLED\n        value: "True"'), 2)
        self.assertEqual(root_render.count('key: DEMO_ACCOUNT_ENABLED\n        value: "True"'), 2)
        self.assertEqual(root_render.count('key: DEMO_LOGIN_ENABLED\n        value: "True"'), 2)

        # Blank env vars preserve default=True in get_env_bool
        with patch.dict("os.environ", {"DEMO_ACCOUNT_ENABLED": "", "DEMO_LOGIN_ENABLED": "   "}, clear=False):
            self.assertTrue(get_env_bool("DEMO_ACCOUNT_ENABLED", default=True))
            self.assertTrue(get_env_bool("DEMO_LOGIN_ENABLED", default=True))

    def test_analytics_csv_export_sets_nosniff_and_workspace_logs_errors(self):
        analytics_views = (BACKEND_ROOT / "apps/analytics/views.py").read_text(encoding="utf-8")
        self.assertIn('response["X-Content-Type-Options"] = "nosniff"', analytics_views)

        workspace_views = (BACKEND_ROOT / "apps/workspace/views.py").read_text(encoding="utf-8")
        self.assertIn("logger.warning(", workspace_views)

    def test_seed_demo_account_has_no_unused_top_level_imports(self):
        seed_path = BACKEND_ROOT / "apps/accounts/management/commands/seed_demo_account.py"
        source = seed_path.read_text(encoding="utf-8")
        tree = ast.parse(source, str(seed_path))

        imported_names: dict[str, int] = {}
        for node in tree.body:
            if isinstance(node, ast.ImportFrom):
                for alias in node.names:
                    imported_names[alias.asname or alias.name] = node.lineno
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    imported_names[alias.asname or alias.name.split(".")[0]] = node.lineno

        referenced_names = {
            node.id for node in ast.walk(tree) if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load)
        }
        unused = [name for name in imported_names if name not in referenced_names]
        self.assertEqual(unused, [], f"Unused imports found in seed_demo_account.py: {unused}")

    def test_production_settings_does_not_import_drf_or_models_early(self):
        prod_src = (BACKEND_ROOT / "config/settings/production.py").read_text(encoding="utf-8")
        self.assertIn("from core.spa_utils import whitenoise_spa_headers", prod_src)
        self.assertNotIn("from core.spa import whitenoise_spa_headers", prod_src)

        spa_utils_src = (BACKEND_ROOT / "core/spa_utils.py").read_text(encoding="utf-8")
        for forbidden in ("django", "rest_framework", "apps.", "core.exceptions"):
            self.assertNotIn(forbidden, spa_utils_src)

        spa_src = (BACKEND_ROOT / "core/spa.py").read_text(encoding="utf-8")
        tree = ast.parse(spa_src)
        top_level_imports = [
            node.module for node in tree.body if isinstance(node, ast.ImportFrom) and node.module
        ]
        self.assertNotIn("core.exceptions", top_level_imports)


if __name__ == "__main__":
    unittest.main()
