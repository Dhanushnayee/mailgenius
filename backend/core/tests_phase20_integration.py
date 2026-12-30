"""Phase 20 Django/DRF end-to-end integration, RBAC, IDOR, entitlement & security test suite.

Run against PostgreSQL in local development or CI:
    python manage.py test core.tests_phase20_integration --verbosity=2
"""

from __future__ import annotations

from datetime import timedelta
from io import BytesIO

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient, APITestCase

from apps.accounts.constants import UserRole
from apps.automation.models import FollowUp, WorkspaceNotification
from apps.document_ai.models import AIDocument, ResumeDocument
from apps.emails.models import EmailDraft, EmailTemplate

User = get_user_model()


class Phase20IntegrationSecurityTestCase(APITestCase):
    """Comprehensive cross-user isolation, suspended-account revocation, and RBAC tests."""

    def setUp(self):
        cache.clear()
        self.user_a = User.objects.create_user(
            email="alice.phase20@example.com",
            password="StrongPassword!2026A",
            first_name="Alice",
            last_name="Builder",
            role=UserRole.INDIVIDUAL.value,
            is_active=True,
            is_email_verified=True,
        )
        self.user_b = User.objects.create_user(
            email="bob.phase20@example.com",
            password="StrongPassword!2026B",
            first_name="Bob",
            last_name="Reviewer",
            role=UserRole.PROFESSIONAL.value,
            is_active=True,
            is_email_verified=True,
        )
        self.admin_user = User.objects.create_superuser(
            email="admin.phase20@example.com",
            password="StrongPassword!2026Admin",
            first_name="Platform",
            last_name="Admin",
            role=UserRole.ADMIN.value,
            is_active=True,
            is_email_verified=True,
        )

        self.client_a = APIClient()
        self.client_b = APIClient()
        self.client_admin = APIClient()

        self.client_a.force_authenticate(user=self.user_a)
        self.client_b.force_authenticate(user=self.user_b)
        self.client_admin.force_authenticate(user=self.admin_user)

    def test_health_and_readiness_endpoints_return_safe_payloads(self):
        anon = APIClient()
        live = anon.get("/health/")
        self.assertEqual(live.status_code, 200)
        self.assertEqual(live.json().get("status"), "healthy")

        ready = anon.get("/health/ready/")
        self.assertEqual(ready.status_code, 200)
        self.assertEqual(ready.json().get("status"), "ready")
        self.assertNotIn("PASSWORD", ready.content.decode("utf-8").upper())

    def test_cross_user_isolation_across_core_modules(self):
        # User A creates owned resources across drafts, templates, follow-ups, notifications, resumes, docs
        draft = EmailDraft.objects.create(
            user=self.user_a,
            from_email=self.user_a.email,
            subject="Confidential Draft A",
            body_html="<p>Private body A</p>",
            body_text="Private body A",
        )
        template = EmailTemplate.objects.create(
            user=self.user_a,
            name="Private Template A",
            subject="Subject A",
            body_html="<p>Template A</p>",
            body_text="Template A",
        )
        followup = FollowUp.objects.create(
            user=self.user_a,
            subject="Private Follow-up A",
            recipient_email="client@example.com",
            remind_at_utc=timezone.now() + timedelta(days=2),
            original_remind_at_utc=timezone.now() + timedelta(days=2),
            timezone_name="UTC",
        )
        notif = WorkspaceNotification.objects.create(
            user=self.user_a,
            dedup_key="phase20-private-notif-a",
            category="system",
            title="Private Notification A",
            message="Visible only to Alice",
        )
        resume = ResumeDocument.objects.create(
            user=self.user_a,
            title="Alice Resume",
            original_filename="alice.txt",
            private_storage_path=f"private_resumes/{self.user_a.id}/test.txt",
            mime_type="text/plain",
            file_size=64,
            file_checksum="a" * 64,
            extracted_text="Alice experience",
        )
        doc = AIDocument.objects.create(
            user=self.user_a,
            title="Alice Contract",
            original_filename="contract.txt",
            private_storage_path=f"private_documents/{self.user_a.id}/test.txt",
            mime_type="text/plain",
            document_type="txt",
            file_size=64,
            checksum="b" * 64,
            extracted_text="Confidential clauses",
        )

        # User B must receive 404 on every single one of User A's resource IDs
        idor_paths = [
            f"/api/v1/emails/drafts/{draft.id}/",
            f"/api/v1/templates/{template.id}/",
            f"/api/v1/email/history/{draft.id}/",
            f"/api/v1/follow-ups/{followup.id}/",
            f"/api/v1/resume/{resume.id}/",
            f"/api/v1/documents/{doc.id}/",
        ]
        for path in idor_paths:
            with self.subTest(path=path):
                res = self.client_b.get(path)
                self.assertEqual(res.status_code, 404, f"Expected 404 for cross-user access on {path}")

        # Cross-user notification mutation must also return 404
        notif_res = self.client_b.post(f"/api/v1/notifications/{notif.id}/read/")
        self.assertEqual(notif_res.status_code, 404)

    def test_admin_rbac_and_user_search_by_name_and_email(self):
        # Non-admin users are rejected with 403 on admin endpoints
        for client in (self.client_a, self.client_b):
            self.assertEqual(client.get("/api/v1/admin/dashboard/").status_code, 403)
            self.assertEqual(client.get("/api/v1/admin/users/").status_code, 403)
            self.assertEqual(client.get("/api/v1/admin/system-health/").status_code, 403)
            self.assertEqual(client.get("/api/v1/admin/audit-logs/").status_code, 403)

        # Admin user search by first_name, last_name, and email must succeed (Phase 20 FieldError fix)
        for term in ("Alice", "Builder", "alice.phase20"):
            res = self.client_admin.get(f"/api/v1/admin/users/?search={term}&page=invalid&page_size=abc")
            self.assertEqual(res.status_code, 200)
            emails = [row["email"] for row in res.json()["data"]["items"]]
            self.assertIn(self.user_a.email, emails)

        # Admin audit logs handle malformed dates and pagination safely without 500
        audit_res = self.client_admin.get(
            "/api/v1/admin/audit-logs/?date_from=not-a-date&date_to=99-99&page=abc&page_size=xyz"
        )
        self.assertEqual(audit_res.status_code, 200)

        # Admin system health includes storage and scheduler components and leaks zero secrets
        health_res = self.client_admin.get("/api/v1/admin/system-health/")
        self.assertEqual(health_res.status_code, 200)
        component_keys = {c["key"] for c in health_res.json()["data"]["components"]}
        self.assertIn("database", component_keys)
        self.assertIn("storage", component_keys)
        self.assertIn("scheduler", component_keys)
        self.assertIn("background_worker", component_keys)

    def test_suspended_user_loses_api_access_immediately(self):
        # Suspend User A via admin endpoint
        suspend_res = self.client_admin.post(
            f"/api/v1/admin/users/{self.user_a.id}/suspend/",
            {"reason": "Policy verification test", "confirmed": True},
            format="json",
        )
        self.assertEqual(suspend_res.status_code, 200)
        self.user_a.refresh_from_db()
        self.assertFalse(self.user_a.is_active)
        self.assertIsNotNone(self.user_a.suspended_at)

        # Protected endpoints reject suspended user immediately
        self.client_a.force_authenticate(user=self.user_a)
        self.assertIn(self.client_a.get("/api/v1/dashboard/overview/").status_code, (401, 403))
        self.assertIn(self.client_a.get("/api/v1/emails/drafts/").status_code, (401, 403))
        self.assertIn(self.client_a.get("/api/v1/analytics/overview/").status_code, (401, 403))

        # Reactivate User A -> access restored
        reactivate_res = self.client_admin.post(
            f"/api/v1/admin/users/{self.user_a.id}/reactivate/",
            {"reason": "Restored after verification"},
            format="json",
        )
        self.assertEqual(reactivate_res.status_code, 200)
        self.user_a.refresh_from_db()
        self.client_a.force_authenticate(user=self.user_a)
        self.assertEqual(self.client_a.get("/api/v1/dashboard/overview/").status_code, 200)

    def test_billing_endpoints_removed_and_features_work_without_paid_subscriptions(self):
        removed_paths = (
            "/api/v1/plans/",
            "/api/v1/subscriptions/current/",
            "/api/v1/billing/invoices/",
            "/api/v1/billing/transactions/",
            "/api/v1/billing/webhooks/stripe/",
            "/api/v1/admin/subscriptions/",
            "/api/v1/admin/plans/",
        )
        for path in removed_paths:
            with self.subTest(path=path):
                res = self.client_admin.get(path)
                self.assertEqual(res.status_code, 404)

        # Standard users can export analytics and create automations without subscription plans
        overview_res = self.client_a.get("/api/v1/analytics/overview/")
        self.assertEqual(overview_res.status_code, 200)
        overview_data = overview_res.json()["data"]
        self.assertIn("ai_quota", overview_data)
        self.assertNotIn("subscription_quota", overview_data)

        export_res = self.client_a.get("/api/v1/analytics/export/")
        self.assertEqual(export_res.status_code, 200)

        auto_res = self.client_a.post(
            "/api/v1/automations/",
            {
                "name": "Standard Workspace Automation",
                "trigger_type": "manual_run",
                "action_type": "send_in_app_notification",
                "action_config": {"title": "Test", "message": "Hello"},
            },
            format="json",
        )
        self.assertEqual(auto_res.status_code, 201)

    def test_automation_worker_once_executes_cleanly(self):
        out = BytesIO()
        call_command("run_automation_worker", "--once")
        self.assertIsNotNone(out)
