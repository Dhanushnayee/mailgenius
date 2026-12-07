"""Django TestCase suite for Phase 19 Modules A (User Analytics), B (Admin), and D (Notifications).

Note: Requires Django + PostgreSQL test database runtime (`python manage.py test apps.analytics.tests_phase19`).
"""

from __future__ import annotations

from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from apps.accounts.constants import UserRole
from apps.accounts.profile_models import AccountAuditLog
from apps.automation.models import WorkspaceNotification
from apps.automation.services.notification_service import create_workspace_notification
from apps.billing.services.entitlement_service import ensure_default_plans_seeded

User = get_user_model()


class Phase19AnalyticsAdminNotificationsTests(APITestCase):
    def setUp(self):
        ensure_default_plans_seeded()
        self.user = User.objects.create_user(
            email="member@example.com",
            password="Strong!Password2026",
            full_name="Regular Member",
            role=UserRole.INDIVIDUAL.value,
            is_email_verified=True,
            is_active=True,
        )
        self.admin = User.objects.create_user(
            email="admin@example.com",
            password="Strong!Password2026",
            full_name="Platform Admin",
            role=UserRole.ADMIN.value,
            is_staff=True,
            is_email_verified=True,
            is_active=True,
        )

    def test_user_analytics_overview_and_csv_export(self):
        self.client.force_authenticate(user=self.user)
        res = self.client.get("/api/v1/analytics/overview/?preset=30d")
        self.assertEqual(res.status_code, 200)
        data = res.data["data"]
        self.assertIn("email_productivity", data)
        self.assertIn("ai_usage", data)
        self.assertIsNone(data["rates"]["followup_completion_rate"])

        bad_res = self.client.get("/api/v1/analytics/overview/?preset=custom&date_from=2026-05-10&date_to=2026-05-01")
        self.assertEqual(bad_res.status_code, 400)

        csv_res = self.client.get("/api/v1/analytics/export/?preset=7d")
        self.assertEqual(csv_res.status_code, 200)
        self.assertIn("text/csv", csv_res["Content-Type"])
        self.assertIn("MailGenius AI Personal Analytics Export", csv_res.content.decode("utf-8"))

    def test_admin_rbac_denies_non_admin_and_allows_admin(self):
        # Unauthenticated -> 401/403
        anon = self.client.get("/api/v1/admin/dashboard/")
        self.assertIn(anon.status_code, (401, 403))

        # Standard user -> 403
        self.client.force_authenticate(user=self.user)
        denied = self.client.get("/api/v1/admin/dashboard/")
        self.assertEqual(denied.status_code, 403)

        # Admin -> 200
        self.client.force_authenticate(user=self.admin)
        ok = self.client.get("/api/v1/admin/dashboard/")
        self.assertEqual(ok.status_code, 200)
        self.assertIn("users", ok.data["data"])

    def test_admin_user_suspend_reactivate_and_self_lockout_protection(self):
        self.client.force_authenticate(user=self.admin)

        # Self-suspension blocked
        self_res = self.client.post(
            f"/api/v1/admin/users/{self.admin.id}/suspend/",
            {"reason": "Testing self lockout guard", "confirmed": True},
            format="json",
        )
        self.assertEqual(self_res.status_code, 409)

        # Suspend regular user -> preserves user record, sets suspended_at, logs audit
        susp_res = self.client.post(
            f"/api/v1/admin/users/{self.user.id}/suspend/",
            {"reason": "Abuse investigation hold", "confirmed": True},
            format="json",
        )
        self.assertEqual(susp_res.status_code, 200)
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_active)
        self.assertIsNotNone(self.user.suspended_at)
        self.assertTrue(
            AccountAuditLog.objects.filter(user=self.admin, action="admin_user_suspended").exists()
        )

        # Reactivate regular user
        react_res = self.client.post(
            f"/api/v1/admin/users/{self.user.id}/reactivate/",
            {"reason": "Investigation cleared"},
            format="json",
        )
        self.assertEqual(react_res.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.is_active)
        self.assertIsNone(self.user.suspended_at)

    def test_admin_system_health_and_read_only_audit_logs(self):
        self.client.force_authenticate(user=self.admin)
        health_res = self.client.get("/api/v1/admin/system-health/")
        self.assertEqual(health_res.status_code, 200)
        keys = [c["key"] for c in health_res.data["data"]["components"]]
        self.assertIn("backend", keys)
        self.assertIn("database", keys)
        self.assertIn("payment_provider", keys)

        audit_res = self.client.get("/api/v1/admin/audit-logs/")
        self.assertEqual(audit_res.status_code, 200)
        self.assertTrue(audit_res.data["data"]["read_only"])

    def test_extended_notifications_read_unread_archive_delete_and_preferences(self):
        self.client.force_authenticate(user=self.user)
        notif = create_workspace_notification(
            user=self.user,
            category="security",
            title="New sign-in alert",
            message="Verified login detected.",
            is_mandatory=True,
        )
        self.assertIsNotNone(notif)

        list_res = self.client.get("/api/v1/notifications/?status=unread")
        self.assertEqual(list_res.status_code, 200)
        self.assertGreaterEqual(len(list_res.data["data"]["notifications"]), 1)

        # Mark read -> unread -> archive -> delete
        self.assertEqual(self.client.post(f"/api/v1/notifications/{notif.id}/read/").status_code, 200)
        self.assertEqual(self.client.post(f"/api/v1/notifications/{notif.id}/unread/").status_code, 200)
        self.assertEqual(self.client.post(f"/api/v1/notifications/{notif.id}/archive/").status_code, 200)
        self.assertEqual(self.client.delete(f"/api/v1/notifications/{notif.id}/").status_code, 200)
        notif.refresh_from_db()
        self.assertIsNotNone(notif.deleted_at)
        self.assertEqual(WorkspaceNotification.objects.filter(id=notif.id, deleted_at__isnull=True).count(), 0)
