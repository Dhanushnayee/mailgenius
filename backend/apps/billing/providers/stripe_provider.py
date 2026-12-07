"""Isolated Stripe payment provider adapter using stdlib HTTPS & HMAC-SHA256 verification.

Security invariants:
- Secrets (`STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`) are strictly server-side.
- Verifies `Stripe-Signature` header (`t=<ts>,v1=<hex>`) with constant-time `hmac.compare_digest`
  and timestamp replay tolerance (`300s` default).
- Never stores raw card numbers, CVV, or payment secrets.
- Fails closed (`PaymentProviderNotConfiguredError` / HTTP 503) when credentials are absent;
  never fabricates checkout URLs or payment success.
"""

from __future__ import annotations

from datetime import datetime, timezone as dt_timezone
from decimal import Decimal
import hashlib
import hmac
import json
import logging
import time
import urllib.error
import urllib.parse
import urllib.request

from apps.billing.constants import PaymentProviderName
from apps.billing.exceptions import (
    InvalidWebhookSignatureError,
    PaymentProviderNotConfiguredError,
    PaymentVerificationError,
)
from apps.billing.providers.base import (
    BasePaymentProvider,
    CheckoutSessionResult,
    VerifiedWebhookPayload,
)

logger = logging.getLogger("mailgenius.billing.stripe")

STRIPE_CHECKOUT_SESSIONS_URL = "https://api.stripe.com/v1/checkout/sessions"

_PLACEHOLDER_PREFIXES = ("replace-", "your_", "sk_test_placeholder", "whsec_placeholder")


def _is_usable_secret(value: str) -> bool:
    cleaned = (value or "").strip()
    if not cleaned or len(cleaned) < 12:
        return False
    lower = cleaned.lower()
    return not any(lower.startswith(prefix) for prefix in _PLACEHOLDER_PREFIXES)


def verify_stripe_webhook_signature(
    *,
    raw_body: bytes,
    signature_header: str,
    webhook_secret: str,
    tolerance_seconds: int = 300,
    now_timestamp: int | None = None,
) -> bool:
    """Pure-Python constant-time Stripe HMAC-SHA256 webhook signature verification."""
    if not _is_usable_secret(webhook_secret):
        raise PaymentProviderNotConfiguredError(
            "Stripe webhook signing secret is not configured on the server."
        )
    if not signature_header or not raw_body:
        raise InvalidWebhookSignatureError("Missing Stripe-Signature header or request body.")

    timestamp_str = ""
    v1_signatures: list[str] = []
    for part in signature_header.split(","):
        piece = part.strip()
        if "=" not in piece:
            continue
        key, val = piece.split("=", 1)
        key = key.strip()
        val = val.strip()
        if key == "t":
            timestamp_str = val
        elif key == "v1" and val:
            v1_signatures.append(val)

    if not timestamp_str or not v1_signatures:
        raise InvalidWebhookSignatureError("Malformed Stripe-Signature header.")

    try:
        timestamp_int = int(timestamp_str)
    except ValueError as exc:
        raise InvalidWebhookSignatureError("Invalid timestamp in Stripe-Signature header.") from exc

    current_ts = int(now_timestamp if now_timestamp is not None else time.time())
    if tolerance_seconds > 0 and abs(current_ts - timestamp_int) > tolerance_seconds:
        raise InvalidWebhookSignatureError(
            "Webhook signature timestamp is outside the allowed replay tolerance window."
        )

    signed_payload = f"{timestamp_int}.".encode("utf-8") + raw_body
    expected_sig = hmac.new(
        webhook_secret.encode("utf-8"),
        signed_payload,
        hashlib.sha256,
    ).hexdigest()

    matched = any(hmac.compare_digest(expected_sig, candidate) for candidate in v1_signatures)
    if not matched:
        raise InvalidWebhookSignatureError("Stripe webhook signature verification failed.")
    return True


def parse_stripe_webhook_payload(raw_body: bytes) -> VerifiedWebhookPayload:
    """Parse a verified Stripe event JSON body into a normalized VerifiedWebhookPayload."""
    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise PaymentVerificationError("Malformed JSON webhook payload.") from exc

    if not isinstance(payload, dict):
        raise PaymentVerificationError("Webhook payload must be a JSON object.")

    event_id = str(payload.get("id") or "").strip()
    event_type = str(payload.get("type") or "").strip()
    if not event_id or not event_type:
        raise PaymentVerificationError("Webhook payload is missing required event id or type.")

    created_ts = payload.get("created")
    event_timestamp = None
    if isinstance(created_ts, int | float) and created_ts > 0:
        event_timestamp = datetime.fromtimestamp(created_ts, tz=dt_timezone.utc)

    data_obj = (payload.get("data") or {}).get("object") or {}
    if not isinstance(data_obj, dict):
        data_obj = {}

    metadata = data_obj.get("metadata") if isinstance(data_obj.get("metadata"), dict) else {}

    # Normalize amount from smallest currency unit (cents) when present
    raw_amount = (
        data_obj.get("amount_total")
        if data_obj.get("amount_total") is not None
        else data_obj.get("amount_paid")
        if data_obj.get("amount_paid") is not None
        else data_obj.get("amount")
    )
    amount_decimal = None
    if isinstance(raw_amount, int | float) and raw_amount >= 0:
        amount_decimal = (Decimal(str(int(raw_amount))) / Decimal("100")).quantize(Decimal("0.01"))

    currency = str(data_obj.get("currency") or "USD").strip().upper()
    transaction_reference = str(
        metadata.get("transaction_id") or data_obj.get("client_reference_id") or ""
    ).strip()
    user_id = str(metadata.get("user_id") or "").strip()
    plan_code = str(metadata.get("plan_code") or "").strip()
    provider_payment_id = str(
        data_obj.get("payment_intent") or data_obj.get("charge") or data_obj.get("id") or ""
    ).strip()
    provider_subscription_id = str(
        data_obj.get("subscription")
        or (data_obj.get("id") if event_type.startswith("customer.subscription.") else "")
        or ""
    ).strip()
    provider_customer_id = str(data_obj.get("customer") or "").strip()

    failure_code = ""
    failure_message = ""
    payment_status = "subscription_updated"

    if event_type in ("checkout.session.completed", "invoice.paid", "payment_intent.succeeded"):
        # For checkout.session.completed, require payment_status == 'paid' or 'no_payment_required'
        session_pay_status = str(data_obj.get("payment_status") or "").lower()
        if event_type == "checkout.session.completed" and session_pay_status not in (
            "paid",
            "no_payment_required",
        ):
            payment_status = "pending"
        else:
            payment_status = "succeeded"
    elif event_type in (
        "invoice.payment_failed",
        "payment_intent.payment_failed",
        "checkout.session.async_payment_failed",
    ):
        payment_status = "failed"
        last_err = data_obj.get("last_payment_error") or {}
        if isinstance(last_err, dict):
            failure_code = str(last_err.get("code") or "payment_failed")[:64]
            failure_message = str(last_err.get("message") or "Payment failed.")[:250]
        else:
            failure_code = "payment_failed"
            failure_message = "Payment failed at provider."
    elif event_type in ("charge.refunded",):
        payment_status = "refunded"
    elif event_type in ("customer.subscription.deleted",):
        payment_status = "cancelled"

    safe_summary = {
        "event_id": event_id[:120],
        "event_type": event_type[:80],
        "payment_status": payment_status,
        "currency": currency[:8],
        "amount": str(amount_decimal) if amount_decimal is not None else None,
        "plan_code": plan_code[:48],
    }

    return VerifiedWebhookPayload(
        provider=PaymentProviderName.STRIPE.value,
        event_id=event_id,
        event_type=event_type,
        event_timestamp=event_timestamp,
        transaction_reference=transaction_reference,
        provider_payment_id=provider_payment_id,
        provider_subscription_id=provider_subscription_id,
        provider_customer_id=provider_customer_id,
        user_id=user_id,
        plan_code=plan_code,
        amount=amount_decimal,
        currency=currency,
        payment_status=payment_status,
        failure_code=failure_code,
        failure_message=failure_message,
        safe_summary=safe_summary,
    )


class StripePaymentProvider(BasePaymentProvider):
    """Stripe Checkout & Webhook provider implementation (sandbox/test & live modes)."""

    provider_name = PaymentProviderName.STRIPE.value

    def __init__(
        self,
        *,
        secret_key: str = "",
        webhook_secret: str = "",
        timeout_seconds: int = 20,
    ):
        self.secret_key = (secret_key or "").strip()
        self.webhook_secret = (webhook_secret or "").strip()
        self.timeout_seconds = max(5, min(int(timeout_seconds), 45))

    def is_configured(self) -> bool:
        return _is_usable_secret(self.secret_key)

    def is_webhook_configured(self) -> bool:
        return _is_usable_secret(self.webhook_secret)

    def get_mode(self) -> str:
        if not self.is_configured():
            return "unconfigured"
        if self.secret_key.startswith("sk_live_"):
            return "live"
        return "test"

    def create_checkout_session(
        self,
        *,
        user_id: str,
        user_email: str,
        plan_code: str,
        plan_name: str,
        amount: Decimal,
        currency: str,
        billing_interval: str,
        transaction_id: str,
        success_url: str,
        cancel_url: str,
        provider_price_id: str = "",
        idempotency_key: str = "",
    ) -> CheckoutSessionResult:
        if not self.is_configured():
            raise PaymentProviderNotConfiguredError(
                "Stripe payment processing is not configured in this environment. "
                "Configure PAYMENT_PROVIDER=stripe, STRIPE_SECRET_KEY, and STRIPE_WEBHOOK_SECRET."
            )

        if not STRIPE_CHECKOUT_SESSIONS_URL.startswith("https://"):
            raise PaymentVerificationError("Invalid payment provider endpoint scheme.")

        unit_amount = int((Decimal(str(amount)) * Decimal("100")).quantize(Decimal("1")))
        if unit_amount <= 0:
            raise PaymentVerificationError(
                "Paid checkout requires a configured positive plan price."
            )

        form_fields: dict[str, str] = {
            "mode": "subscription" if billing_interval in ("monthly", "yearly") else "payment",
            "success_url": success_url,
            "cancel_url": cancel_url,
            "customer_email": user_email,
            "client_reference_id": transaction_id,
            "metadata[transaction_id]": transaction_id,
            "metadata[user_id]": user_id,
            "metadata[plan_code]": plan_code,
            "line_items[0][quantity]": "1",
        }
        if provider_price_id:
            form_fields["line_items[0][price]"] = provider_price_id
        else:
            form_fields["line_items[0][price_data][currency]"] = currency.lower()
            form_fields["line_items[0][price_data][unit_amount]"] = str(unit_amount)
            form_fields["line_items[0][price_data][product_data][name]"] = f"MailGenius AI — {plan_name}"
            if billing_interval in ("monthly", "yearly"):
                form_fields["line_items[0][price_data][recurring][interval]"] = (
                    "month" if billing_interval == "monthly" else "year"
                )

        body_bytes = urllib.parse.urlencode(form_fields).encode("utf-8")
        headers = {
            "Authorization": f"Bearer {self.secret_key}",
            "Content-Type": "application/x-www-form-urlencoded",
            "User-Agent": "MailGenius-AI-Billing/1.0",
        }
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key[:128]

        req = urllib.request.Request(  # noqa: S310
            STRIPE_CHECKOUT_SESSIONS_URL,
            data=body_bytes,
            method="POST",
            headers=headers,
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:  # noqa: S310
                parsed = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            logger.error("Stripe checkout session creation HTTP error status=%s", exc.code)
            raise PaymentVerificationError(
                "Payment provider rejected checkout session creation."
            ) from exc
        except urllib.error.URLError as exc:
            logger.error("Stripe checkout session network error type=%s", exc.reason.__class__.__name__)
            raise PaymentVerificationError(
                "Unable to reach the payment provider. Please try again later."
            ) from exc

        session_id = str(parsed.get("id") or "").strip()
        checkout_url = str(parsed.get("url") or "").strip()
        if not session_id or not checkout_url:
            raise PaymentVerificationError("Payment provider returned an incomplete checkout response.")

        return CheckoutSessionResult(
            provider=self.provider_name,
            provider_order_id=session_id,
            provider_checkout_session_id=session_id,
            checkout_url=checkout_url,
            amount=Decimal(str(amount)).quantize(Decimal("0.01")),
            currency=currency.upper(),
            mode=self.get_mode(),
            metadata={"stripe_mode": parsed.get("mode", "")},
        )

    def verify_webhook_signature(
        self,
        *,
        raw_body: bytes,
        signature_header: str,
        tolerance_seconds: int = 300,
    ) -> bool:
        return verify_stripe_webhook_signature(
            raw_body=raw_body,
            signature_header=signature_header,
            webhook_secret=self.webhook_secret,
            tolerance_seconds=tolerance_seconds,
        )

    def parse_webhook_event(self, *, raw_body: bytes) -> VerifiedWebhookPayload:
        return parse_stripe_webhook_payload(raw_body)
