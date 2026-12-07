"""Pure-Python domain constants, lifecycle enums, and initial plan seed config (Phase 19).

No Django ORM dependency at import time so pure-Python unit tests can validate
state transitions, entitlements, and provider logic directly.
"""

from __future__ import annotations

from enum import Enum


class BillingInterval(str, Enum):
    NONE = "none"
    MONTHLY = "monthly"
    YEARLY = "yearly"
    CUSTOM = "custom"

    @classmethod
    def choices(cls):
        return [
            (cls.NONE.value, "Free / No recurring charge"),
            (cls.MONTHLY.value, "Monthly"),
            (cls.YEARLY.value, "Yearly"),
            (cls.CUSTOM.value, "Custom / Enterprise"),
        ]


class SubscriptionStatus(str, Enum):
    TRIALING = "trialing"
    ACTIVE = "active"
    PAST_DUE = "past_due"
    CANCELLED = "cancelled"
    EXPIRED = "expired"
    PAUSED = "paused"
    PENDING_PAYMENT = "pending_payment"

    @classmethod
    def choices(cls):
        return [
            (cls.TRIALING.value, "Trialing"),
            (cls.ACTIVE.value, "Active"),
            (cls.PAST_DUE.value, "Past due"),
            (cls.CANCELLED.value, "Cancelled"),
            (cls.EXPIRED.value, "Expired"),
            (cls.PAUSED.value, "Paused"),
            (cls.PENDING_PAYMENT.value, "Pending payment"),
        ]


ACTIVE_ENTITLEMENT_STATUSES = frozenset(
    {
        SubscriptionStatus.TRIALING.value,
        SubscriptionStatus.ACTIVE.value,
    }
)

NON_TERMINAL_SUBSCRIPTION_STATUSES = frozenset(
    {
        SubscriptionStatus.TRIALING.value,
        SubscriptionStatus.ACTIVE.value,
        SubscriptionStatus.PAST_DUE.value,
        SubscriptionStatus.PAUSED.value,
        SubscriptionStatus.PENDING_PAYMENT.value,
    }
)

TERMINAL_SUBSCRIPTION_STATUSES = frozenset(
    {
        SubscriptionStatus.CANCELLED.value,
        SubscriptionStatus.EXPIRED.value,
    }
)


class PaymentProviderName(str, Enum):
    NONE = "none"
    STRIPE = "stripe"

    @classmethod
    def choices(cls):
        return [
            (cls.NONE.value, "None (Free / Manual)"),
            (cls.STRIPE.value, "Stripe"),
        ]


class PaymentTransactionStatus(str, Enum):
    INITIATED = "initiated"
    PENDING = "pending"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    REFUNDED = "refunded"
    CANCELLED = "cancelled"

    @classmethod
    def choices(cls):
        return [
            (cls.INITIATED.value, "Initiated"),
            (cls.PENDING.value, "Pending"),
            (cls.SUCCEEDED.value, "Succeeded"),
            (cls.FAILED.value, "Failed"),
            (cls.REFUNDED.value, "Refunded"),
            (cls.CANCELLED.value, "Cancelled"),
        ]


class WebhookProcessingStatus(str, Enum):
    RECEIVED = "received"
    PROCESSED = "processed"
    IGNORED_DUPLICATE = "ignored_duplicate"
    IGNORED_STALE = "ignored_stale"
    REJECTED_SIGNATURE = "rejected_signature"
    FAILED = "failed"

    @classmethod
    def choices(cls):
        return [
            (cls.RECEIVED.value, "Received"),
            (cls.PROCESSED.value, "Processed"),
            (cls.IGNORED_DUPLICATE.value, "Ignored (Duplicate)"),
            (cls.IGNORED_STALE.value, "Ignored (Out-of-order / Stale)"),
            (cls.REJECTED_SIGNATURE.value, "Rejected (Invalid signature)"),
            (cls.FAILED.value, "Failed"),
        ]


class InvoiceStatus(str, Enum):
    PAID = "paid"
    REFUNDED = "refunded"
    VOID = "void"

    @classmethod
    def choices(cls):
        return [
            (cls.PAID.value, "Paid"),
            (cls.REFUNDED.value, "Refunded"),
            (cls.VOID.value, "Void"),
        ]


class SubscriptionEventType(str, Enum):
    CREATED = "created"
    ACTIVATED = "activated"
    TRIAL_STARTED = "trial_started"
    UPGRADED = "upgraded"
    DOWNGRADE_SCHEDULED = "downgrade_scheduled"
    DOWNGRADED = "downgraded"
    CANCEL_SCHEDULED = "cancel_scheduled"
    CANCELLED = "cancelled"
    RESUMED = "resumed"
    RENEWED = "renewed"
    PAYMENT_FAILED = "payment_failed"
    GRACE_STARTED = "grace_started"
    EXPIRED = "expired"
    PAUSED = "paused"
    ADMIN_UPDATED = "admin_updated"

    @classmethod
    def choices(cls):
        return [(item.value, item.value.replace("_", " ").title()) for item in cls]


# Canonical Phase 1–18 capability entitlement keys
FEATURE_ENTITLEMENT_KEYS = (
    "ai_email_generation",
    "ai_writing_tools",
    "resume_ai",
    "document_ai",
    "voice_to_email",
    "gmail_integration",
    "email_scheduling",
    "follow_ups",
    "automation",
    "analytics_export",
    "advanced_analytics",
)

USAGE_LIMIT_KEYS = (
    "ai_daily_requests",
    "ai_monthly_requests",
    "ai_monthly_tokens",
    "active_scheduled_emails",
    "active_followups",
    "active_automations",
    "document_ai_documents",
    "resume_ai_resumes",
    "storage_mb",
)

# Valid subscription lifecycle transitions (source -> allowed destinations)
ALLOWED_SUBSCRIPTION_TRANSITIONS = {
    SubscriptionStatus.PENDING_PAYMENT.value: frozenset(
        {
            SubscriptionStatus.ACTIVE.value,
            SubscriptionStatus.TRIALING.value,
            SubscriptionStatus.CANCELLED.value,
            SubscriptionStatus.EXPIRED.value,
        }
    ),
    SubscriptionStatus.TRIALING.value: frozenset(
        {
            SubscriptionStatus.ACTIVE.value,
            SubscriptionStatus.PAST_DUE.value,
            SubscriptionStatus.CANCELLED.value,
            SubscriptionStatus.EXPIRED.value,
        }
    ),
    SubscriptionStatus.ACTIVE.value: frozenset(
        {
            SubscriptionStatus.ACTIVE.value,
            SubscriptionStatus.PAST_DUE.value,
            SubscriptionStatus.PAUSED.value,
            SubscriptionStatus.CANCELLED.value,
            SubscriptionStatus.EXPIRED.value,
        }
    ),
    SubscriptionStatus.PAST_DUE.value: frozenset(
        {
            SubscriptionStatus.ACTIVE.value,
            SubscriptionStatus.CANCELLED.value,
            SubscriptionStatus.EXPIRED.value,
        }
    ),
    SubscriptionStatus.PAUSED.value: frozenset(
        {
            SubscriptionStatus.ACTIVE.value,
            SubscriptionStatus.CANCELLED.value,
            SubscriptionStatus.EXPIRED.value,
        }
    ),
    SubscriptionStatus.CANCELLED.value: frozenset(
        {
            SubscriptionStatus.EXPIRED.value,
        }
    ),
    SubscriptionStatus.EXPIRED.value: frozenset(),
}

DEFAULT_TAX_DISCLOSURE = (
    "Tax fields (VAT/GST/sales tax IDs and statutory tax breakdown) are not configured "
    "in this environment. This receipt reflects verified provider payment records only."
)

# Initial configurable plan catalog seed records (clearly marked as initial configuration;
# administrators configure commercial pricing via Django Admin or /api/v1/admin/plans/).
INITIAL_PLAN_CONFIGS = [
    {
        "code": "free",
        "name": "Free",
        "description": (
            "Core email workspace, foundational Gemini AI assistance, and personal productivity "
            "tracking with conservative usage allowances."
        ),
        "billing_interval": BillingInterval.NONE.value,
        "price_amount": "0.00",
        "currency": "USD",
        "is_active": True,
        "is_public": True,
        "is_default_free": True,
        "display_order": 1,
        "trial_days": 0,
        "grace_period_days": 0,
        "is_initial_seed_config": True,
        "features": {
            "ai_email_generation": True,
            "ai_writing_tools": True,
            "resume_ai": True,
            "document_ai": True,
            "voice_to_email": True,
            "gmail_integration": True,
            "email_scheduling": True,
            "follow_ups": True,
            "automation": True,
            "analytics_export": True,
            "advanced_analytics": False,
        },
        "limits": {
            "ai_daily_requests": 25,
            "ai_monthly_requests": 250,
            "ai_monthly_tokens": 100000,
            "active_scheduled_emails": 10,
            "active_followups": 25,
            "active_automations": 3,
            "document_ai_documents": 5,
            "resume_ai_resumes": 3,
            "storage_mb": 50,
        },
    },
    {
        "code": "starter",
        "name": "Starter",
        "description": (
            "Expanded monthly AI requests, scheduling capacity, and automated follow-ups for "
            "individual professionals."
        ),
        "billing_interval": BillingInterval.MONTHLY.value,
        "price_amount": "0.00",
        "currency": "USD",
        "is_active": True,
        "is_public": True,
        "is_default_free": False,
        "display_order": 2,
        "trial_days": 7,
        "grace_period_days": 3,
        "is_initial_seed_config": True,
        "features": {
            "ai_email_generation": True,
            "ai_writing_tools": True,
            "resume_ai": True,
            "document_ai": True,
            "voice_to_email": True,
            "gmail_integration": True,
            "email_scheduling": True,
            "follow_ups": True,
            "automation": True,
            "analytics_export": True,
            "advanced_analytics": True,
        },
        "limits": {
            "ai_daily_requests": 100,
            "ai_monthly_requests": 1500,
            "ai_monthly_tokens": 500000,
            "active_scheduled_emails": 50,
            "active_followups": 100,
            "active_automations": 10,
            "document_ai_documents": 25,
            "resume_ai_resumes": 15,
            "storage_mb": 250,
        },
    },
    {
        "code": "professional",
        "name": "Professional",
        "description": (
            "High-volume AI generation, full document & resume intelligence, advanced analytics, "
            "and extended workflow automation."
        ),
        "billing_interval": BillingInterval.MONTHLY.value,
        "price_amount": "0.00",
        "currency": "USD",
        "is_active": True,
        "is_public": True,
        "is_default_free": False,
        "display_order": 3,
        "trial_days": 14,
        "grace_period_days": 5,
        "is_initial_seed_config": True,
        "features": {
            "ai_email_generation": True,
            "ai_writing_tools": True,
            "resume_ai": True,
            "document_ai": True,
            "voice_to_email": True,
            "gmail_integration": True,
            "email_scheduling": True,
            "follow_ups": True,
            "automation": True,
            "analytics_export": True,
            "advanced_analytics": True,
        },
        "limits": {
            "ai_daily_requests": 250,
            "ai_monthly_requests": 5000,
            "ai_monthly_tokens": 2000000,
            "active_scheduled_emails": 200,
            "active_followups": 500,
            "active_automations": 25,
            "document_ai_documents": 100,
            "resume_ai_resumes": 50,
            "storage_mb": 1024,
        },
    },
    {
        "code": "business",
        "name": "Business",
        "description": (
            "High-throughput communication workflows, expanded scheduling & automation limits, "
            "and full operational reporting."
        ),
        "billing_interval": BillingInterval.MONTHLY.value,
        "price_amount": "0.00",
        "currency": "USD",
        "is_active": True,
        "is_public": True,
        "is_default_free": False,
        "display_order": 4,
        "trial_days": 14,
        "grace_period_days": 7,
        "is_initial_seed_config": True,
        "features": {
            "ai_email_generation": True,
            "ai_writing_tools": True,
            "resume_ai": True,
            "document_ai": True,
            "voice_to_email": True,
            "gmail_integration": True,
            "email_scheduling": True,
            "follow_ups": True,
            "automation": True,
            "analytics_export": True,
            "advanced_analytics": True,
        },
        "limits": {
            "ai_daily_requests": 600,
            "ai_monthly_requests": 15000,
            "ai_monthly_tokens": 5000000,
            "active_scheduled_emails": 500,
            "active_followups": 1500,
            "active_automations": 75,
            "document_ai_documents": 300,
            "resume_ai_resumes": 150,
            "storage_mb": 5120,
        },
    },
    {
        "code": "enterprise",
        "name": "Enterprise",
        "description": (
            "Custom contract quotas, dedicated governance, and administrator-configured "
            "commercial terms."
        ),
        "billing_interval": BillingInterval.CUSTOM.value,
        "price_amount": "0.00",
        "currency": "USD",
        "is_active": True,
        "is_public": True,
        "is_default_free": False,
        "display_order": 5,
        "trial_days": 0,
        "grace_period_days": 14,
        "is_initial_seed_config": True,
        "features": {
            "ai_email_generation": True,
            "ai_writing_tools": True,
            "resume_ai": True,
            "document_ai": True,
            "voice_to_email": True,
            "gmail_integration": True,
            "email_scheduling": True,
            "follow_ups": True,
            "automation": True,
            "analytics_export": True,
            "advanced_analytics": True,
        },
        "limits": {
            "ai_daily_requests": 2000,
            "ai_monthly_requests": 50000,
            "ai_monthly_tokens": 20000000,
            "active_scheduled_emails": 2000,
            "active_followups": 5000,
            "active_automations": 200,
            "document_ai_documents": 1000,
            "resume_ai_resumes": 500,
            "storage_mb": 20480,
        },
    },
]
