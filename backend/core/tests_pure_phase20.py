"""Pure-Python Phase 20 regression, security, migration-graph, and production-config tests.

Runs with zero third-party/Django runtime dependencies via:
    python3 -m unittest backend/core/tests_pure_phase20.py -v
"""

from __future__ import annotations

import ast
from datetime import datetime, timedelta, timezone
from pathlib import Path
import re
import sys
import unittest

BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_ROOT.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from apps.billing.constants import SubscriptionStatus
from apps.billing.entitlement_rules import (
    PlanEntitlementSpec,
    evaluate_limit_check,
    resolve_effective_entitlements,
    validate_allowed_redirect_url,
)


class Phase20EntitlementAndRedirectSecurityTests(unittest.TestCase):
    """Verify Phase 20 fixes for entitlement_source and Stripe open-redirect protection."""

    def _pro_spec(self) -> PlanEntitlementSpec:
        return PlanEntitlementSpec(
            code="pro_monthly",
            name="Pro",
            billing_interval="monthly",
            is_default_free=False,
            features={
                "ai_email_generation": True,
                "ai_writing_tools": True,
                "gmail_integration": True,
                "resume_ai": True,
                "document_ai": True,
                "voice_to_email": True,
                "email_scheduling": True,
                "follow_ups": True,
                "automation": True,
                "analytics_export": True,
                "advanced_analytics": True,
            },
            limits={
                "ai_daily_requests": 200,
                "ai_monthly_requests": 3000,
                "ai_monthly_tokens": 1000000,
                "active_scheduled_emails": 100,
                "active_followups": 200,
                "active_automations": 25,
                "document_ai_documents": 100,
                "resume_ai_resumes": 25,
                "storage_mb": 500,
            },
        )

    def test_entitlement_source_property_across_all_states(self):
        now = datetime(2026, 6, 1, 12, 0, tzinfo=timezone.utc)

        # 1. Suspended user -> "suspended", all features False, all limits 0
        suspended = resolve_effective_entitlements(
            is_user_active=False,
            is_user_suspended=True,
            subscription_status=SubscriptionStatus.ACTIVE.value,
            plan_spec=self._pro_spec(),
            current_period_end=now + timedelta(days=15),
            now=now,
        )
        self.assertEqual(suspended.entitlement_source, "suspended")
        self.assertTrue(suspended.account_suspended)
        self.assertFalse(any(suspended.features.values()))
        self.assertTrue(all(v == 0 for v in suspended.limits.values()))

        # 2. No subscription -> "free_default"
        free_default = resolve_effective_entitlements(
            is_user_active=True,
            is_user_suspended=False,
            subscription_status=None,
            plan_spec=None,
            now=now,
        )
        self.assertEqual(free_default.entitlement_source, "free_default")
        self.assertTrue(free_default.fallback_to_free)

        # 3. Past-due within grace period -> "grace_period"
        grace = resolve_effective_entitlements(
            is_user_active=True,
            is_user_suspended=False,
            subscription_status=SubscriptionStatus.PAST_DUE.value,
            plan_spec=self._pro_spec(),
            grace_period_end=now + timedelta(days=3),
            now=now,
        )
        self.assertEqual(grace.entitlement_source, "grace_period")
        self.assertTrue(grace.in_grace_period)

        # 4. Active paid subscription -> "subscription"
        paid = resolve_effective_entitlements(
            is_user_active=True,
            is_user_suspended=False,
            subscription_status=SubscriptionStatus.ACTIVE.value,
            plan_spec=self._pro_spec(),
            current_period_end=now + timedelta(days=20),
            now=now,
        )
        self.assertEqual(paid.entitlement_source, "subscription")
        self.assertFalse(paid.fallback_to_free)

    def test_checkout_redirect_url_blocks_open_redirects_and_xss_schemes(self):
        allowed = ["https://app.mailgenius.example", "http://localhost:3000"]

        # Valid allowlisted absolute URL
        ok_abs = validate_allowed_redirect_url(
            "https://app.mailgenius.example/app/billing?checkout=success",
            field_name="success_url",
            allowed_origins=allowed,
            default_origin="https://app.mailgenius.example",
        )
        self.assertEqual(ok_abs, "https://app.mailgenius.example/app/billing?checkout=success")

        # Valid root-relative path resolved to default_origin
        ok_rel = validate_allowed_redirect_url(
            "/app/billing?checkout=cancelled",
            field_name="cancel_url",
            allowed_origins=allowed,
            default_origin="https://app.mailgenius.example",
        )
        self.assertEqual(ok_rel, "https://app.mailgenius.example/app/billing?checkout=cancelled")

        # Malicious external origins, protocol-relative, javascript:, data:, CRLF
        malicious_urls = [
            "https://evil.attacker.test/phish",
            "http://app.mailgenius.example/downgrade-scheme",
            "//evil.attacker.test/protocol-relative",
            "javascript:alert(1)",
            "data:text/html,<script>alert(1)</script>",
            "https://app.mailgenius.example/ok\r\nSet-Cookie: evil=1",
            "",
        ]
        for bad_url in malicious_urls:
            with self.subTest(bad_url=bad_url):
                with self.assertRaises(ValueError):
                    validate_allowed_redirect_url(
                        bad_url,
                        field_name="success_url",
                        allowed_origins=allowed,
                        default_origin="https://app.mailgenius.example",
                    )

    def test_limit_check_preserves_existing_data_on_downgrade(self):
        now = datetime(2026, 6, 1, 12, 0, tzinfo=timezone.utc)
        free_ent = resolve_effective_entitlements(
            is_user_active=True,
            is_user_suspended=False,
            subscription_status=None,
            plan_spec=None,
            now=now,
        )
        allowed, details = evaluate_limit_check(
            entitlements=free_ent,
            limit_key="active_automations",
            current_usage=10,
            increment=1,
        )
        self.assertFalse(allowed)
        self.assertEqual(details["code"], "plan_limit_exceeded")
        self.assertTrue(details["existing_data_preserved"])


class Phase20MigrationAndStaticSecurityAuditTests(unittest.TestCase):
    """Static verification of migration graph, security invariants, and zero-TS frontend policy."""

    def test_migration_graph_integrity_and_unique_db_tables(self):
        mig_paths = sorted((BACKEND_ROOT / "apps").glob("*/migrations/0*.py"))
        self.assertGreaterEqual(len(mig_paths), 26)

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

        self.assertGreaterEqual(len(db_tables), 40)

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
        self.assertIn("STRIPE_WEBHOOK_SECRET", prod_src)
        self.assertIn("AUTH_COOKIE_SECURE = True", prod_src)
        self.assertIn("X_FRAME_OPTIONS = \"DENY\"", prod_src)

    def test_frontend_pure_javascript_policy_enforced(self):
        src_dir = REPO_ROOT / "src"
        ts_files = list(src_dir.rglob("*.ts")) + list(src_dir.rglob("*.tsx"))
        self.assertEqual(ts_files, [], f"Forbidden TypeScript files found in src/: {ts_files}")


if __name__ == "__main__":
    unittest.main()
