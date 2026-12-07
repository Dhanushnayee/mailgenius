"""Pure-Python stdlib unit tests for Phase 19 (zero Django runtime required).

Covers:
- Module A: User analytics timezone date boundaries, DST handling, zero-denominator safety, CSV formula neutralization
- Module C: Centralized entitlement rules, grace periods, downgrades, suspended lockout, Stripe HMAC-SHA256 webhook verification & parsing, out-of-order webhook guard
- Module D: Mandatory security/billing notification override & email error classification
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone as dt_timezone
from decimal import Decimal
import hashlib
import hmac
import json
import pathlib
import sys
import unittest

BACKEND_DIR = pathlib.Path(__file__).resolve().parents[2]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from apps.analytics.calculations import (  # noqa: E402
    AnalyticsValidationError,
    build_daily_series_skeleton,
    build_metric_definitions,
    compute_rate,
    render_analytics_csv,
    resolve_date_range,
    sanitize_csv_cell,
)
from apps.automation.services.notification_delivery import (  # noqa: E402
    classify_email_delivery_error,
    should_deliver_notification,
)
from apps.billing.constants import INITIAL_PLAN_CONFIGS, SubscriptionStatus  # noqa: E402
from apps.billing.entitlement_rules import (  # noqa: E402
    PlanEntitlementSpec,
    evaluate_limit_check,
    is_stale_webhook_event,
    is_valid_subscription_transition,
    resolve_effective_entitlements,
)
from apps.billing.exceptions import (  # noqa: E402
    InvalidWebhookSignatureError,
    PaymentProviderNotConfiguredError,
)
from apps.billing.providers.stripe_provider import (  # noqa: E402
    StripePaymentProvider,
    parse_stripe_webhook_payload,
    verify_stripe_webhook_signature,
)


def _make_stripe_signature(raw_body: bytes, secret: str, ts: int) -> str:
    payload = f"{ts}.".encode("utf-8") + raw_body
    sig = hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()
    return f"t={ts},v1={sig}"


class Phase19EntitlementRulesTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 6, 15, 12, 0, tzinfo=dt_timezone.utc)
        pro = next(p for p in INITIAL_PLAN_CONFIGS if p["code"] == "professional")
        self.pro_spec = PlanEntitlementSpec(
            code=pro["code"],
            name=pro["name"],
            billing_interval=pro["billing_interval"],
            is_default_free=False,
            features=pro["features"],
            limits=pro["limits"],
        )

    def test_default_free_plan_applied_when_no_subscription(self):
        res = resolve_effective_entitlements(
            is_user_active=True,
            is_user_suspended=False,
            subscription_status=None,
            plan_spec=None,
            now=self.now,
        )
        self.assertEqual(res.effective_plan_code, "free")
        self.assertTrue(res.fallback_to_free)
        self.assertFalse(res.account_suspended)
        self.assertGreater(res.limits["ai_daily_requests"], 0)

    def test_active_paid_subscription_grants_plan_limits(self):
        res = resolve_effective_entitlements(
            is_user_active=True,
            is_user_suspended=False,
            subscription_status=SubscriptionStatus.ACTIVE.value,
            plan_spec=self.pro_spec,
            current_period_end=self.now + timedelta(days=20),
            now=self.now,
        )
        self.assertEqual(res.effective_plan_code, "professional")
        self.assertFalse(res.fallback_to_free)
        self.assertEqual(res.limits["ai_monthly_requests"], self.pro_spec.limits["ai_monthly_requests"])

    def test_pending_payment_never_grants_paid_entitlements(self):
        res = resolve_effective_entitlements(
            is_user_active=True,
            is_user_suspended=False,
            subscription_status=SubscriptionStatus.PENDING_PAYMENT.value,
            plan_spec=self.pro_spec,
            now=self.now,
        )
        self.assertEqual(res.effective_plan_code, "free")
        self.assertTrue(res.fallback_to_free)

    def test_past_due_within_grace_retains_paid_then_falls_back_after_grace(self):
        in_grace = resolve_effective_entitlements(
            is_user_active=True,
            is_user_suspended=False,
            subscription_status=SubscriptionStatus.PAST_DUE.value,
            plan_spec=self.pro_spec,
            grace_period_end=self.now + timedelta(days=2),
            now=self.now,
        )
        self.assertEqual(in_grace.effective_plan_code, "professional")
        self.assertTrue(in_grace.in_grace_period)

        after_grace = resolve_effective_entitlements(
            is_user_active=True,
            is_user_suspended=False,
            subscription_status=SubscriptionStatus.PAST_DUE.value,
            plan_spec=self.pro_spec,
            grace_period_end=self.now - timedelta(hours=1),
            now=self.now,
        )
        self.assertEqual(after_grace.effective_plan_code, "free")
        self.assertTrue(after_grace.fallback_to_free)
        self.assertFalse(after_grace.in_grace_period)

    def test_cancelled_retains_paid_until_period_end_only(self):
        until_end = resolve_effective_entitlements(
            is_user_active=True,
            is_user_suspended=False,
            subscription_status=SubscriptionStatus.CANCELLED.value,
            plan_spec=self.pro_spec,
            current_period_end=self.now + timedelta(days=5),
            now=self.now,
        )
        self.assertEqual(until_end.effective_plan_code, "professional")

        past_end = resolve_effective_entitlements(
            is_user_active=True,
            is_user_suspended=False,
            subscription_status=SubscriptionStatus.CANCELLED.value,
            plan_spec=self.pro_spec,
            current_period_end=self.now - timedelta(minutes=1),
            now=self.now,
        )
        self.assertEqual(past_end.effective_plan_code, "free")
        self.assertTrue(past_end.fallback_to_free)

    def test_suspended_account_receives_zero_access(self):
        res = resolve_effective_entitlements(
            is_user_active=False,
            is_user_suspended=True,
            subscription_status=SubscriptionStatus.ACTIVE.value,
            plan_spec=self.pro_spec,
            current_period_end=self.now + timedelta(days=20),
            now=self.now,
        )
        self.assertTrue(res.account_suspended)
        self.assertTrue(all(v is False for v in res.features.values()))
        self.assertTrue(all(v == 0 for v in res.limits.values()))

    def test_downgrade_limit_check_preserves_data_and_blocks_new_creation(self):
        free_res = resolve_effective_entitlements(
            is_user_active=True,
            is_user_suspended=False,
            subscription_status=None,
            plan_spec=None,
            now=self.now,
        )
        free_cap = free_res.limits["active_automations"]
        allowed, details = evaluate_limit_check(
            entitlements=free_res,
            limit_key="active_automations",
            current_usage=free_cap + 5,
            increment=1,
        )
        self.assertFalse(allowed)
        self.assertEqual(details["code"], "plan_limit_exceeded")
        self.assertTrue(details["existing_data_preserved"])
        self.assertTrue(details["over_limit_after_downgrade"])

    def test_subscription_transitions_and_stale_webhook_guard(self):
        self.assertTrue(is_valid_subscription_transition("pending_payment", "active"))
        self.assertTrue(is_valid_subscription_transition("active", "past_due"))
        self.assertFalse(is_valid_subscription_transition("expired", "trialing"))

        older = datetime(2026, 6, 14, 10, 0, tzinfo=dt_timezone.utc)
        newer = datetime(2026, 6, 15, 10, 0, tzinfo=dt_timezone.utc)
        self.assertTrue(is_stale_webhook_event(incoming_timestamp=older, last_processed_timestamp=newer))
        self.assertFalse(is_stale_webhook_event(incoming_timestamp=newer, last_processed_timestamp=older))


class Phase19StripeProviderTests(unittest.TestCase):
    def setUp(self):
        self.secret = "whsec_test_real_looking_secret_123456"
        self.now_ts = 1_750_000_000
        self.raw_body = json.dumps(
            {
                "id": "evt_1234567890",
                "type": "checkout.session.completed",
                "created": self.now_ts,
                "data": {
                    "object": {
                        "id": "cs_test_999",
                        "payment_status": "paid",
                        "amount_total": 2900,
                        "currency": "usd",
                        "customer": "cus_123",
                        "subscription": "sub_123",
                        "client_reference_id": "tx_001",
                        "metadata": {
                            "transaction_id": "tx_001",
                            "user_id": "user_001",
                            "plan_code": "professional",
                        },
                    }
                },
            }
        ).encode("utf-8")

    def test_valid_hmac_signature_passes(self):
        sig = _make_stripe_signature(self.raw_body, self.secret, self.now_ts)
        self.assertTrue(
            verify_stripe_webhook_signature(
                raw_body=self.raw_body,
                signature_header=sig,
                webhook_secret=self.secret,
                now_timestamp=self.now_ts + 10,
            )
        )

    def test_tampered_body_rejected(self):
        sig = _make_stripe_signature(self.raw_body, self.secret, self.now_ts)
        tampered = self.raw_body.replace(b"2900", b"100")
        with self.assertRaises(InvalidWebhookSignatureError):
            verify_stripe_webhook_signature(
                raw_body=tampered,
                signature_header=sig,
                webhook_secret=self.secret,
                now_timestamp=self.now_ts + 10,
            )

    def test_expired_timestamp_replay_rejected(self):
        sig = _make_stripe_signature(self.raw_body, self.secret, self.now_ts - 600)
        with self.assertRaises(InvalidWebhookSignatureError):
            verify_stripe_webhook_signature(
                raw_body=self.raw_body,
                signature_header=sig,
                webhook_secret=self.secret,
                tolerance_seconds=300,
                now_timestamp=self.now_ts,
            )

    def test_unconfigured_provider_fails_closed(self):
        provider = StripePaymentProvider(secret_key="", webhook_secret="")
        self.assertFalse(provider.is_configured())
        with self.assertRaises(PaymentProviderNotConfiguredError):
            provider.create_checkout_session(
                user_id="u1",
                user_email="u1@example.com",
                plan_code="starter",
                plan_name="Starter",
                amount=Decimal("12.00"),
                currency="USD",
                billing_interval="monthly",
                transaction_id="tx1",
                success_url="https://example.com/ok",
                cancel_url="https://example.com/cancel",
            )

    def test_parse_webhook_payload_normalizes_amount_and_status(self):
        parsed = parse_stripe_webhook_payload(self.raw_body)
        self.assertEqual(parsed.event_id, "evt_1234567890")
        self.assertEqual(parsed.amount, Decimal("29.00"))
        self.assertEqual(parsed.currency, "USD")
        self.assertEqual(parsed.payment_status, "succeeded")
        self.assertEqual(parsed.transaction_reference, "tx_001")
        self.assertEqual(parsed.plan_code, "professional")


class Phase19AnalyticsCalculationsTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 4, 10, 15, 0, tzinfo=dt_timezone.utc)

    def test_all_date_presets_and_timezone_boundaries(self):
        r7 = resolve_date_range(preset="7d", timezone_name="Asia/Kolkata", now_utc=self.now)
        self.assertEqual(r7.day_count, 7)
        self.assertEqual(r7.timezone_name, "Asia/Kolkata")
        # 00:00 IST is 18:30 UTC of previous day
        self.assertEqual(r7.start_utc.hour, 18)
        self.assertEqual(r7.start_utc.minute, 30)

        r_prev = resolve_date_range(preset="previous_month", timezone_name="UTC", now_utc=self.now)
        self.assertEqual(r_prev.start_local_date.isoformat(), "2026-03-01")
        self.assertEqual(r_prev.end_local_date.isoformat(), "2026-03-31")
        self.assertEqual(len(build_daily_series_skeleton(r_prev)), 31)

        r_this = resolve_date_range(preset="this_month", timezone_name="UTC", now_utc=self.now)
        self.assertEqual(r_this.start_local_date.isoformat(), "2026-04-01")
        self.assertEqual(r_this.end_local_date.isoformat(), "2026-04-10")

    def test_invalid_custom_ranges_and_timezones_rejected(self):
        with self.assertRaises(AnalyticsValidationError):
            resolve_date_range(preset="custom", date_from="2026-04-10", date_to="2026-04-01", now_utc=self.now)
        with self.assertRaises(AnalyticsValidationError):
            resolve_date_range(preset="custom", date_from="2024-01-01", date_to="2026-04-01", now_utc=self.now)
        with self.assertRaises(AnalyticsValidationError):
            resolve_date_range(preset="7d", timezone_name="Mars/Olympus", now_utc=self.now)

    def test_zero_denominator_rates_and_documented_formulas(self):
        self.assertIsNone(compute_rate(0, 0))
        self.assertIsNone(compute_rate(5, 0))
        self.assertEqual(compute_rate(3, 4), 75.0)
        defs = build_metric_definitions()
        self.assertIn("followup_completion_rate", defs)
        self.assertIn("scheduled_email_success_rate", defs)

    def test_csv_formula_injection_neutralized(self):
        self.assertEqual(sanitize_csv_cell("=SUM(A1:A5)"), "'=SUM(A1:A5)")
        self.assertEqual(sanitize_csv_cell("+cmd|' /C calc'!A0"), "'+cmd|' /C calc'!A0")
        self.assertEqual(sanitize_csv_cell("-2+3"), "'-2+3")
        self.assertEqual(sanitize_csv_cell("@HYPERLINK()"), "'@HYPERLINK()")
        self.assertEqual(sanitize_csv_cell("Safe text"), "Safe text")

        dr = resolve_date_range(preset="7d", timezone_name="UTC", now_utc=self.now)
        csv_output = render_analytics_csv(
            date_range=dr,
            summary_rows=[("Test", "=EVIL()", "+123")],
            daily_rows=[{"date": "2026-04-10", "emails_generated": 2, "emails_sent": 1}],
        )
        self.assertIn("'=EVIL()", csv_output)
        self.assertIn("'+123", csv_output)


class Phase19NotificationDeliveryTests(unittest.TestCase):
    def test_mandatory_security_and_billing_override_user_opt_out(self):
        in_app, email = should_deliver_notification(
            category="security",
            is_mandatory=False,
            in_app_enabled=False,
            email_enabled=False,
            category_enabled=False,
        )
        self.assertTrue(in_app)
        self.assertTrue(email)

        in_app_b, email_b = should_deliver_notification(
            category="billing",
            is_mandatory=False,
            in_app_enabled=False,
            email_enabled=False,
            category_enabled=False,
        )
        self.assertTrue(in_app_b)
        self.assertTrue(email_b)

    def test_optional_categories_respect_preferences(self):
        in_app, email = should_deliver_notification(
            category="automation",
            is_mandatory=False,
            in_app_enabled=True,
            email_enabled=False,
            category_enabled=True,
        )
        self.assertTrue(in_app)
        self.assertFalse(email)

        in_app_off, email_off = should_deliver_notification(
            category="automation",
            is_mandatory=False,
            in_app_enabled=True,
            email_enabled=True,
            category_enabled=False,
        )
        self.assertFalse(in_app_off)
        self.assertFalse(email_off)

    def test_email_delivery_error_classification(self):
        self.assertEqual(
            classify_email_delivery_error("EmailNotConfiguredError", "SMTP not configured"),
            "pending_config",
        )
        self.assertEqual(
            classify_email_delivery_error("TimeoutError", "503 temporary network timeout"),
            "retryable",
        )
        self.assertEqual(
            classify_email_delivery_error("ValueError", "Invalid recipient mailbox"),
            "permanent",
        )


if __name__ == "__main__":
    unittest.main()
