"""Comprehensive automated tests for Phase 07 Workspace, Dashboard, Navigation,
Notifications, RBAC enforcement, and Demo Account management command/config APIs.
"""

from io import StringIO

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.constants import AuditAction, UserRole
from apps.accounts.models import AccountAuditLog
from apps.accounts.services.profile_service import (
    get_or_create_preferences,
    get_or_create_profile,
)

User = get_user_model()

STRONG_PASSWORD = "Valid!Password2026"
DEMO_TEST_EMAIL = "demo@mailgenius.test"
DEMO_TEST_PASSWORD = "Demo!TestPassword2026"

RELAXED_THROTTLES = {
    **settings.REST_FRAMEWORK,
    "DEFAULT_THROTTLE_RATES": {
        **settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"],
        "anon": "1000/min",
        "user": "1000/min",
        "auth_login": "200/min",
    },
}


@override_settings(REST_FRAMEWORK=RELAXED_THROTTLES)
class Phase7WorkspaceAPITests(TestCase):
    """Verify Phase 07 dashboard, navigation, notification, RBAC, and demo APIs."""

    def setUp(self):
        super().setUp()
        cache.clear()

    def _create_verified_user(
        self,
        *,
        email="alice@example.com",
        password=STRONG_PASSWORD,
        first_name="Alice",
        last_name="Walker",
        role=UserRole.INDIVIDUAL,
        is_staff=False,
    ):
        now = timezone.now()
        user = User.objects.create_user(
            email=email,
            password=password,
            first_name=first_name,
            last_name=last_name,
            is_active=True,
            is_email_verified=True,
            email_verified_at=now,
            terms_accepted_at=now,
        )
        if role != UserRole.INDIVIDUAL or is_staff:
            user.role = role
            user.is_staff = is_staff
            user.save(update_fields=["role", "is_staff", "updated_at"])
        return user

    def _login_client(self, email, password=STRONG_PASSWORD):
        client = APIClient()
        res = client.post(
            "/api/v1/auth/login/",
            {"email": email, "password": password, "remember_me": False},
            format="json",
        )
        self.assertEqual(res.status_code, 200, res.data)
        return client

    def test_unauthenticated_requests_are_rejected(self):
        client = APIClient()
        endpoints = [
            "/api/v1/dashboard/overview/",
            "/api/v1/dashboard/activity/",
            "/api/v1/dashboard/productivity/",
            "/api/v1/dashboard/getting-started/",
            "/api/v1/dashboard/admin-summary/",
            "/api/v1/navigation/",
            "/api/v1/notifications/",
            "/api/v1/notifications/unread-count/",
        ]
        for endpoint in endpoints:
            res = client.get(endpoint)
            self.assertEqual(res.status_code, 401, f"Expected 401 for {endpoint}, got {res.status_code}")

    def test_dashboard_overview_returns_real_user_metrics_and_honest_future_states(self):
        user = self._create_verified_user(email="overview@example.com")
        profile = get_or_create_profile(user)
        profile.job_title = "Engineering Manager"
        profile.company = "Acme Corp"
        profile.onboarding_completed = True
        profile.save()

        AccountAuditLog.objects.create(
            user=user,
            user_id_snapshot=user.id,
            action=AuditAction.PROFILE_UPDATED,
            metadata={"fields": ["job_title", "company"]},
        )

        client = self._login_client(user.email)
        res = client.get("/api/v1/dashboard/overview/")
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.data["success"])

        data = res.data["data"]
        self.assertEqual(data["user_summary"]["email"], "overview@example.com")
        self.assertEqual(data["user_summary"]["full_name"], "Alice Walker")
        self.assertTrue(data["user_summary"]["onboarding_completed"])
        self.assertEqual(data["account_metrics"]["account_activity_events"], 1)

        # Verify all 6 required dashboard metrics exist and never fabricate counts
        metric_keys = [m["key"] for m in data["metrics"]]
        self.assertEqual(
            metric_keys,
            [
                "total_emails_created",
                "emails_sent",
                "draft_emails",
                "ai_generations",
                "scheduled_emails",
                "connected_gmail_accounts",
            ],
        )
        metrics_by_key = {m["key"]: m for m in data["metrics"]}
        # Phase 08 activates live PostgreSQL draft counts; future modules stay honestly unavailable
        self.assertTrue(metrics_by_key["total_emails_created"]["available"])
        self.assertEqual(metrics_by_key["total_emails_created"]["value"], 0)
        self.assertTrue(metrics_by_key["draft_emails"]["available"])
        self.assertEqual(metrics_by_key["draft_emails"]["value"], 0)

        for key in ("emails_sent", "ai_generations", "scheduled_emails", "connected_gmail_accounts"):
            self.assertFalse(metrics_by_key[key]["available"])
            self.assertIn("planned_phase", metrics_by_key[key])

    def test_dashboard_activity_enforces_strict_user_isolation_and_empty_states(self):
        alice = self._create_verified_user(email="alice.iso@example.com")
        bob = self._create_verified_user(email="bob.iso@example.com")

        AccountAuditLog.objects.create(
            user=alice,
            user_id_snapshot=alice.id,
            action=AuditAction.PROFILE_UPDATED,
            metadata={"fields": ["bio"]},
        )
        AccountAuditLog.objects.create(
            user=bob,
            user_id_snapshot=bob.id,
            action=AuditAction.PASSWORD_CHANGED,
            metadata={},
        )

        alice_client = self._login_client(alice.email)
        res = alice_client.get("/api/v1/dashboard/activity/")
        self.assertEqual(res.status_code, 200)
        items = res.data["data"]["items"]
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["action"], AuditAction.PROFILE_UPDATED)

        # Future email category returns honest empty list without fabricating records
        future_res = alice_client.get("/api/v1/dashboard/activity/?category=email_sent")
        self.assertEqual(future_res.status_code, 200)
        self.assertEqual(future_res.data["data"]["items"], [])
        self.assertFalse(future_res.data["data"]["source_available"])

        # Fresh user with zero audit logs returns clean empty state
        charlie = self._create_verified_user(email="charlie.empty@example.com")
        charlie_client = self._login_client(charlie.email)
        empty_res = charlie_client.get("/api/v1/dashboard/activity/")
        self.assertEqual(empty_res.status_code, 200)
        self.assertEqual(empty_res.data["data"]["items"], [])
        self.assertEqual(empty_res.data["data"]["total_count"], 0)

    def test_dashboard_productivity_and_getting_started_track_real_db_state(self):
        user = self._create_verified_user(email="progress@example.com")
        prefs = get_or_create_preferences(user)
        prefs.default_signature_text = "Regards,\nAlice"
        prefs.version = 2
        prefs.save()

        client = self._login_client(user.email)

        prod_res = client.get("/api/v1/dashboard/productivity/")
        self.assertEqual(prod_res.status_code, 200)
        prod_data = prod_res.data["data"]
        self.assertFalse(prod_data["email_creation_trends"]["available"])
        self.assertFalse(prod_data["ai_usage_overview"]["available"])
        self.assertEqual(len(prod_data["workspace_readiness"]["daily_account_activity"]), 7)

        gs_res = client.get("/api/v1/dashboard/getting-started/")
        self.assertEqual(gs_res.status_code, 200)
        steps = {step["id"]: step for step in gs_res.data["data"]["steps"]}
        self.assertTrue(steps["configure_preferences"]["completed"])
        self.assertFalse(steps["connect_gmail"]["completed"])
        self.assertFalse(steps["connect_gmail"]["available"])

    def test_navigation_and_notifications_apis_never_fabricate_counts(self):
        user = self._create_verified_user(email="nav@example.com")
        client = self._login_client(user.email)

        nav_res = client.get("/api/v1/navigation/")
        self.assertEqual(nav_res.status_code, 200)
        nav_data = nav_res.data["data"]
        self.assertEqual(nav_data["role"], UserRole.INDIVIDUAL)
        self.assertFalse(nav_data["is_admin"])
        group_labels = [g["label"] for g in nav_data["groups"]]
        self.assertEqual(
            group_labels,
            [
                "OVERVIEW",
                "EMAIL WORKSPACE",
                "AI TOOLS",
                "PRODUCTIVITY",
                "INTEGRATIONS",
                "INSIGHTS",
                "ACCOUNT",
            ],
        )
        for group in nav_data["groups"]:
            for item in group["items"]:
                self.assertIsNone(item["badge_count"])

        notif_res = client.get("/api/v1/notifications/")
        self.assertEqual(notif_res.status_code, 200)
        self.assertEqual(notif_res.data["data"]["notifications"], [])
        self.assertEqual(notif_res.data["data"]["unread_count"], 0)
        self.assertTrue(notif_res.data["data"]["mark_as_read_supported"])

        unread_res = client.get("/api/v1/notifications/unread-count/")
        self.assertEqual(unread_res.status_code, 200)
        self.assertEqual(unread_res.data["data"]["unread_count"], 0)

    def test_rbac_enforcement_on_admin_endpoint(self):
        regular = self._create_verified_user(email="regular@example.com", role=UserRole.INDIVIDUAL)
        admin = self._create_verified_user(
            email="admin@example.com", role=UserRole.ADMIN, is_staff=True
        )

        regular_client = self._login_client(regular.email)
        denied = regular_client.get("/api/v1/dashboard/admin-summary/")
        self.assertEqual(denied.status_code, 403)

        admin_client = self._login_client(admin.email)
        allowed = admin_client.get("/api/v1/dashboard/admin-summary/")
        self.assertEqual(allowed.status_code, 200)
        self.assertEqual(allowed.data["data"]["role"], UserRole.ADMIN)

    @override_settings(
        DEMO_LOGIN_ENABLED=True,
        DEMO_ACCOUNT_EMAIL=DEMO_TEST_EMAIL,
        DEMO_ACCOUNT_PASSWORD=DEMO_TEST_PASSWORD,
        DEMO_ACCOUNT_FULL_NAME="Maya Lin",
    )
    def test_seed_demo_account_is_idempotent_and_authenticates_through_real_login(self):
        out1 = StringIO()
        call_command("seed_demo_account", stdout=out1)
        self.assertIn("Created demo account", out1.getvalue())

        # Second invocation must not create duplicates
        out2 = StringIO()
        call_command("seed_demo_account", stdout=out2)
        self.assertIn("Updated demo account", out2.getvalue())
        self.assertEqual(User.objects.filter(email=DEMO_TEST_EMAIL).count(), 1)

        demo_user = User.objects.get(email=DEMO_TEST_EMAIL)
        self.assertTrue(demo_user.password.startswith("argon2$"))
        self.assertTrue(demo_user.is_email_verified)
        self.assertTrue(demo_user.profile.onboarding_completed)

        # Demo config endpoint NEVER exposes credentials publicly
        client = APIClient()
        cfg_res = client.get("/api/v1/auth/demo-config/")
        self.assertEqual(cfg_res.status_code, 200)
        self.assertTrue(cfg_res.data["data"]["enabled"])
        self.assertTrue(cfg_res.data["data"]["account_ready"])
        self.assertNotIn("email", cfg_res.data["data"])
        self.assertNotIn("password", cfg_res.data["data"])

        # Authenticate server-side through the dedicated real demo-login API
        login_res = client.post("/api/v1/auth/demo-login/", {}, format="json")
        self.assertEqual(login_res.status_code, 200)
        self.assertEqual(login_res.data["data"]["user"]["email"], DEMO_TEST_EMAIL)

    @override_settings(
        DEMO_ACCOUNT_ENABLED=False,
        DEMO_LOGIN_ENABLED=False,
        DEMO_ACCOUNT_EMAIL=DEMO_TEST_EMAIL,
        DEMO_ACCOUNT_PASSWORD=DEMO_TEST_PASSWORD,
    )
    def test_demo_config_and_seeding_disabled_when_flag_is_false(self):
        with self.assertRaises(CommandError):
            call_command("seed_demo_account")

        client = APIClient()
        cfg_res = client.get("/api/v1/auth/demo-config/")
        self.assertEqual(cfg_res.status_code, 200)
        self.assertFalse(cfg_res.data["data"]["enabled"])
        self.assertFalse(cfg_res.data["data"]["account_ready"])
        self.assertNotIn("email", cfg_res.data["data"])
        self.assertNotIn("password", cfg_res.data["data"])

        denied = client.post("/api/v1/auth/demo-login/", {}, format="json")
        self.assertEqual(denied.status_code, 403)
