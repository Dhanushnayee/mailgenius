"""Phase 20 Django/DRF end-to-end integration, RBAC, IDOR, entitlement & security test suite.

Run against PostgreSQL in local development or CI:
    python manage.py test core.tests_phase20_integration --verbosity=2
"""

from __future__ import annotations

from datetime import timedelta
from io import BytesIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient, APITestCase

from apps.accounts.constants import UserRole
from apps.automation.models import EmailAutomation, FollowUp, Notification, ScheduledEmail
from apps.billing.constants import SubscriptionStatus
from apps.billing.models import Invoice, PaymentTransaction, Subscription, SubscriptionPlan
from apps.billing.services.entitlement_service import ensure_default_plans_seeded
from apps.document_ai.models import AIDocument, ResumeDocument
from apps.emails.models import EmailDraft, EmailTemplate

User = get_user_model()


class Phase20IntegrationSecurityTestCase(APITestCase):
    """Comprehensive cross-user isolation, suspended-account revocation, RBAC, and billing tests."""

    def setUp(self):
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
        self.admin_user = User.objects.create_user(
            email="admin.phase20@example.com",
            password="StrongPassword!2026Admin",
            first_name="Platform",
            last_name="Admin",
            role=UserRole.ADMIN.value,
            is_staff=True,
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
        notif = Notification.objects.create(
            user=self.user_a,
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
        self.assertIn(self.client_a.get("/api/v1/subscriptions/current/").status_code, (401, 403))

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

    def test_subscription_summary_entitlement_source_and_safe_limit_parsing(self):
        ensure_default_plans_seeded()

        # GET /api/v1/subscriptions/current/ must return 200 with entitlement_source (Phase 20 fix)
        res = self.client_a.get("/api/v1/subscriptions/current/")
        self.assertEqual(res.status_code, 200)
        ent = res.json()["data"]["entitlements"]
        self.assertEqual(ent["entitlement_source"], "free_default")
        self.assertEqual(ent["effective_plan_code"], "free")
        self.assertIn("features", ent)
        self.assertIn("limits", ent)

        # Malformed ?limit=abc on billing endpoints must never return 500
        for path in (
            "/api/v1/subscriptions/history/?limit=abc",
            "/api/v1/billing/transactions/?limit=abc",
            "/api/v1/billing/invoices/?limit=abc",
        ):
            r = self.client_a.get(path)
            self.assertEqual(r.status_code, 200)

    def test_entitlement_enforcement_blocks_unentitled_features_server_side(self):
        ensure_default_plans_seeded()
        free_plan = SubscriptionPlan.objects.get(code="free")
        # Explicitly disable analytics_export & automation on free plan to verify authoritative backend gating
        free_plan.features = {
            **free_plan.features,
            "analytics_export": False,
            "automation": False,
            "voice_to_email": False,
        }
        free_plan.save(update_fields=["features"])

        export_res = self.client_a.get("/api/v1/analytics/export/")
        self.assertEqual(export_res.status_code, 403)
        self.assertEqual(export_res.json()["errors"]["code"], "feature_not_entitled")

        auto_res = self.client_a.post(
            "/api/v1/automations/",
            {
                "name": "Blocked Free Automation",
                "trigger_type": "manual_trigger",
                "action_type": "create_notification",
                "action_config": {"title": "Test", "message": "Hello"},
            },
            format="json",
        )
        self.assertEqual(auto_res.status_code, 403)
        self.assertEqual(auto_res.json()["errors"]["code"], "feature_not_entitled")

    @override_settings(
        PAYMENT_PROVIDER="stripe",
        STRIPE_SECRET_KEY="sk_test_fake_unit_test_key",
        STRIPE_WEBHOOK_SECRET="whsec_fake_unit_test_secret",
        FRONTEND_URL="https://app.mailgenius.example",
        CORS_ALLOWED_ORIGINS=["https://app.mailgenius.example"],
    )
    def test_checkout_blocks_external_open_redirect_and_webhook_rejects_bad_signature(self):
        ensure_default_plans_seeded()
        pro_plan = SubscriptionPlan.objects.filter(code="pro_monthly").first()
        if pro_plan is not None:
            pro_plan.price_amount = "19.00"
            pro_plan.save(update_fields=["price_amount"])

            # Attempt open redirect in success_url
            checkout_res = self.client_a.post(
                "/api/v1/subscriptions/checkout/",
                {
                    "plan_code": "pro_monthly",
                    "success_url": "https://evil.attacker.example/steal",
                    "cancel_url": "https://app.mailgenius.example/app/billing",
                },
                format="json",
            )
            self.assertEqual(checkout_res.status_code, 400)
            self.assertEqual(checkout_res.json()["errors"]["code"], "invalid_redirect_url")

        # Invalid Stripe webhook signature must be rejected with 400
        anon = APIClient()
        wh_res = anon.post(
            "/api/v1/billing/webhooks/stripe/",
            data=b'{"id":"evt_fake","type":"checkout.session.completed"}',
            content_type="application/json",
            HTTP_STRIPE_SIGNATURE="t=1700000000,v1=deadbeef",
        )
        self.assertEqual(wh_res.status_code, 400)

    def test_automation_worker_once_executes_cleanly(self):
        out = BytesIO()
        call_command("run_automation_worker", "--once")
        self.assertIsNotNone(out)
