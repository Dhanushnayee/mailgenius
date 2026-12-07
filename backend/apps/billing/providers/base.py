"""Provider-agnostic payment interface for Phase 19 Billing."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any


@dataclass(frozen=True)
class CheckoutSessionResult:
    provider: str
    provider_order_id: str
    provider_checkout_session_id: str
    checkout_url: str
    amount: Decimal
    currency: str
    mode: str  # "test" or "live"
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class VerifiedWebhookPayload:
    provider: str
    event_id: str
    event_type: str
    event_timestamp: datetime | None
    transaction_reference: str
    provider_payment_id: str
    provider_subscription_id: str
    provider_customer_id: str
    user_id: str
    plan_code: str
    amount: Decimal | None
    currency: str
    payment_status: str  # "succeeded", "failed", "refunded", "cancelled", "subscription_updated"
    failure_code: str = ""
    failure_message: str = ""
    safe_summary: dict[str, Any] = field(default_factory=dict)


class BasePaymentProvider(ABC):
    """Abstract interface isolating payment-gateway-specific logic from core billing."""

    provider_name: str = "unconfigured"

    @abstractmethod
    def is_configured(self) -> bool:
        """Return True only when required server-side credentials are present."""

    @abstractmethod
    def get_mode(self) -> str:
        """Return 'test', 'live', or 'unconfigured'."""

    @abstractmethod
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
        """Create a real hosted checkout session with the configured payment provider."""

    @abstractmethod
    def verify_webhook_signature(
        self,
        *,
        raw_body: bytes,
        signature_header: str,
        tolerance_seconds: int = 300,
    ) -> bool:
        """Cryptographically verify the authenticity and freshness of a webhook payload."""

    @abstractmethod
    def parse_webhook_event(self, *, raw_body: bytes) -> VerifiedWebhookPayload:
        """Parse a signature-verified webhook payload into a normalized domain event."""
