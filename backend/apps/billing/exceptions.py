"""Structured domain exceptions for Phase 19 Billing, Subscriptions & Entitlements."""

from __future__ import annotations


class BillingError(Exception):
    """Base structured error for billing, subscription, and entitlement operations."""

    default_code = "billing_error"
    default_status_code = 400

    def __init__(self, message: str, *, code: str | None = None, status_code: int | None = None, details: dict | None = None):
        super().__init__(message)
        self.message = message
        self.code = code or self.default_code
        self.status_code = status_code or self.default_status_code
        self.details = details or {}


class EntitlementDeniedError(BillingError):
    default_code = "entitlement_denied"
    default_status_code = 403


class PlanLimitExceededError(BillingError):
    default_code = "plan_limit_exceeded"
    default_status_code = 429


class PaymentProviderNotConfiguredError(BillingError):
    default_code = "payment_provider_not_configured"
    default_status_code = 503


class PaymentVerificationError(BillingError):
    default_code = "payment_verification_failed"
    default_status_code = 400


class InvalidWebhookSignatureError(BillingError):
    default_code = "invalid_webhook_signature"
    default_status_code = 400


class SubscriptionStateError(BillingError):
    default_code = "invalid_subscription_state"
    default_status_code = 409


class BillingResourceNotFoundError(BillingError):
    default_code = "billing_resource_not_found"
    default_status_code = 404
