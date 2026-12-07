"""Django TestCase suite for Phase 19 Module C (Subscriptions, Entitlements, Billing, Webhooks).

Note: Requires Django + PostgreSQL test database runtime (`python manage.py test apps.billing.tests_phase19`).
"""

from __future__ import annotations

from decimal import Decimal
import hashlib
import hmac
import json
import time

from django.contrib.auth import get_user_model
from django.test import override_settings
from django.urls import reverse
from rest_framework.test import APITestCase

from apps.ai_engine.services.usage_tracker import AIUsageTracker
from apps.billing.constants import SubscriptionStatus, TransactionStatus
from apps.billing.models import (
    Invoice,
    PaymentTransaction,
    PaymentWebhookEvent,
    Subscription,
    SubscriptionPlan,
)
from apps.billing.services.entitlement_service import ensure_default_plans_seeded

User = get_user_model()


def _sign_stripe(raw_body: bytes, secret: str, ts: int | None = None) -> str:
    stamp = int(ts if ts is not None else time.time())
    sig = hmac.new(
        secret.encode("utf-8"),
        f"{stamp}.".encode("utf-8") + raw_body,
        hashlib.sha256,
    ).hexdigest()
    return f"t={stamp},v1={sig}"


class Phase19BillingAPITests(APITestCase):
    def setUp(self):
        ensure_default_plans_seeded()
        self.user = User.objects.create_user(
            email="subscriber@example.com",
            password="Strong!Password2026",
            full_name="Subscriber One",
            is_email_verified=True,
            is_active=True,
        )
        self.other_user = User.objects.create_user(
            email="other@example.com",
            password="Strong!Password2026",
            full_name="Other User",
            is_email_verified=True,
            is_active=True,
        )
        self.client.force_authenticate(user=self.user)

    def test_list_public_plans_and_current_free_subscription(self):
        plans_res = self.client.get("/api/v1/plans/")
        self.assertEqual(plans_res.status_code, 200)
        plan_codes = [p["code"] for p in plans_res.data["data"]["plans"]]
        self.assertIn("free", plan_codes)
        self.assertIn("professional", plan_codes)

        curr_res = self.client.get("/api/v1/subscriptions/current/")
        self.assertEqual(curr_res.status_code, 200)
        self.assertEqual(curr_res.data["data"]["entitlements"]["effective_plan_code"], "free")
        self.assertFalse(curr_res.data["data"]["payment_provider"]["configured"])

    @override_settings(PAYMENT_PROVIDER="unconfigured", STRIPE_SECRET_KEY="", STRIPE_WEBHOOK_SECRET="")
    def test_paid_checkout_fails_closed_when_provider_unconfigured(self):
        res = self.client.post(
            "/api/v1/subscriptions/checkout/",
            {"plan_code": "professional"},
            format="json",
        )
        self.assertEqual(res.status_code, 503)
        self.assertFalse(
            Subscription.objects.filter(
                user=self.user,
                plan__code="professional",
                status=SubscriptionStatus.ACTIVE.value,
            ).exists()
        )

    @override_settings(
        PAYMENT_PROVIDER="stripe",
        STRIPE_SECRET_KEY="sk_test_valid_secret_key_for_tests_12345",
        STRIPE_WEBHOOK_SECRET="whsec_test_valid_webhook_secret_12345",
    )
    def test_webhook_rejects_invalid_signature_and_processes_verified_payment_idempotently(self):
        pro_plan = SubscriptionPlan.objects.get(code="professional")
        pro_plan.price_amount = Decimal("29.00")
        pro_plan.is_initial_seed_config = False
        pro_plan.save()

        sub = Subscription.objects.create(
            user=self.user,
            plan=pro_plan,
            status=SubscriptionStatus.PENDING_PAYMENT.value,
            billing_interval=pro_plan.billing_interval,
            provider="stripe",
        )
        tx = PaymentTransaction.objects.create(
            user=self.user,
            subscription=sub,
            plan=pro_plan,
            provider="stripe",
            amount=Decimal("29.00"),
            currency="USD",
            status=TransactionStatus.PENDING.value,
        )

        payload = {
            "id": "evt_verified_001",
            "type": "checkout.session.completed",
            "created": int(time.time()),
            "data": {
                "object": {
                    "id": "cs_test_verified_001",
                    "payment_status": "paid",
                    "amount_total": 2900,
                    "currency": "usd",
                    "customer": "cus_verified_001",
                    "subscription": "sub_verified_001",
                    "client_reference_id": str(tx.id),
                    "metadata": {
                        "transaction_id": str(tx.id),
                        "user_id": str(self.user.id),
                        "plan_code": "professional",
                    },
                }
            },
        }
        raw = json.dumps(payload).encode("utf-8")

        # Invalid signature rejected with 400
        bad_res = self.client.post(
            "/api/v1/billing/webhooks/stripe/",
            data=raw,
            content_type="application/json",
            HTTP_STRIPE_SIGNATURE="t=12345,v1=invalid",
        )
        self.assertEqual(bad_res.status_code, 400)

        # Valid signature activates subscription & creates verified invoice
        good_sig = _sign_stripe(raw, "whsec_test_valid_webhook_secret_12345")
        ok_res = self.client.post(
            "/api/v1/billing/webhooks/stripe/",
            data=raw,
            content_type="application/json",
            HTTP_STRIPE_SIGNATURE=good_sig,
        )
        self.assertEqual(ok_res.status_code, 200)
        sub.refresh_from_db()
        tx.refresh_from_db()
        self.assertEqual(sub.status, SubscriptionStatus.ACTIVE.value)
        self.assertEqual(tx.status, TransactionStatus.SUCCEEDED.value)
        self.assertTrue(tx.signature_verified)
        self.assertEqual(Invoice.objects.filter(user=self.user).count(), 1)

        # Replay of identical event_id is idempotent (no duplicate invoice)
        dup_res = self.client.post(
            "/api/v1/billing/webhooks/stripe/",
            data=raw,
            content_type="application/json",
            HTTP_STRIPE_SIGNATURE=good_sig,
        )
        self.assertEqual(dup_res.status_code, 200)
        self.assertEqual(Invoice.objects.filter(user=self.user).count(), 1)
        self.assertEqual(PaymentWebhookEvent.objects.filter(event_id="evt_verified_001").count(), 1)

        # Invoice owner isolation: other_user receives 404
        inv = Invoice.objects.get(user=self.user)
        self.client.force_authenticate(user=self.other_user)
        iso_res = self.client.get(f"/api/v1/billing/invoices/{inv.id}/")
        self.assertEqual(iso_res.status_code, 404)

    def test_ai_usage_tracker_respects_plan_entitlements(self):
        tracker = AIUsageTracker()
        summary = tracker.get_user_usage_summary(self.user)
        self.assertIn("limits", summary)
        self.assertGreater(summary["limits"]["daily_requests"], 0)
