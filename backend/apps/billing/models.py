"""PostgreSQL models for Phase 19 Subscriptions, Entitlements, Payments, Webhooks & Invoices."""

from __future__ import annotations

from decimal import Decimal
import uuid

from django.conf import settings
from django.db import models

from apps.billing.constants import (
    DEFAULT_TAX_DISCLOSURE,
    NON_TERMINAL_SUBSCRIPTION_STATUSES,
    BillingInterval,
    InvoiceStatus,
    PaymentProviderName,
    PaymentTransactionStatus,
    SubscriptionEventType,
    SubscriptionStatus,
    WebhookProcessingStatus,
)
from core.models import BaseModel


class SubscriptionPlan(BaseModel):
    """Administrator-configurable subscription plan with feature entitlements and usage caps."""

    code = models.SlugField("unique plan code", max_length=48, unique=True, db_index=True)
    name = models.CharField("plan name", max_length=80)
    description = models.TextField("description", max_length=600, blank=True, default="")
    billing_interval = models.CharField(
        "billing interval",
        max_length=16,
        choices=BillingInterval.choices(),
        default=BillingInterval.MONTHLY.value,
    )
    price_amount = models.DecimalField(
        "price amount",
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    currency = models.CharField("ISO 4217 currency", max_length=8, default="USD")
    is_active = models.BooleanField("active", default=True, db_index=True)
    is_public = models.BooleanField("publicly listed", default=True, db_index=True)
    is_default_free = models.BooleanField("default free plan", default=False, db_index=True)
    is_initial_seed_config = models.BooleanField(
        "initial seed configuration",
        default=False,
        help_text="Indicates initial baseline config before commercial pricing is finalized.",
    )
    display_order = models.PositiveSmallIntegerField("display order", default=10)
    trial_days = models.PositiveSmallIntegerField("trial days", default=0)
    grace_period_days = models.PositiveSmallIntegerField("grace period days", default=0)
    features = models.JSONField("feature entitlements", default=dict, blank=True)
    limits = models.JSONField("usage limits", default=dict, blank=True)
    provider_price_ids = models.JSONField("provider price references", default=dict, blank=True)

    class Meta:
        db_table = "billing_subscription_plan"
        ordering = ["display_order", "price_amount", "code"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(price_amount__gte=Decimal("0.00")),
                name="ck_billing_plan_price_non_neg",
            ),
            models.CheckConstraint(
                condition=models.Q(billing_interval__in=[item.value for item in BillingInterval]),
                name="ck_billing_plan_valid_interval",
            ),
            models.UniqueConstraint(
                fields=["is_default_free"],
                condition=models.Q(is_default_free=True),
                name="uq_billing_single_default_free",
            ),
        ]

    @property
    def is_paid_plan(self) -> bool:
        return not self.is_default_free and self.price_amount > Decimal("0.00")

    def __str__(self) -> str:
        return f"SubscriptionPlan<{self.code}> ({self.price_amount} {self.currency}/{self.billing_interval})"


class Subscription(BaseModel):
    """Per-user subscription lifecycle record linked to a SubscriptionPlan."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="subscriptions",
        db_index=True,
    )
    plan = models.ForeignKey(
        SubscriptionPlan,
        on_delete=models.PROTECT,
        related_name="subscriptions",
    )
    pending_plan = models.ForeignKey(
        SubscriptionPlan,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="pending_subscriptions",
        help_text="Target plan scheduled to take effect at current_period_end (e.g. downgrade).",
    )
    status = models.CharField(
        "subscription status",
        max_length=24,
        choices=SubscriptionStatus.choices(),
        default=SubscriptionStatus.ACTIVE.value,
        db_index=True,
    )
    billing_interval = models.CharField(
        "billing interval",
        max_length=16,
        choices=BillingInterval.choices(),
        default=BillingInterval.NONE.value,
    )
    current_period_start = models.DateTimeField(null=True, blank=True)
    current_period_end = models.DateTimeField(null=True, blank=True, db_index=True)
    trial_end = models.DateTimeField(null=True, blank=True)
    grace_period_end = models.DateTimeField(null=True, blank=True)
    cancel_at_period_end = models.BooleanField(default=False)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancel_reason = models.CharField(max_length=240, blank=True, default="")
    provider = models.CharField(
        max_length=24,
        choices=PaymentProviderName.choices(),
        default=PaymentProviderName.NONE.value,
    )
    provider_subscription_id = models.CharField(max_length=160, blank=True, default="", db_index=True)
    provider_customer_id = models.CharField(max_length=160, blank=True, default="")
    last_webhook_event_at = models.DateTimeField(null=True, blank=True)
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        db_table = "billing_subscription"
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(status__in=[item.value for item in SubscriptionStatus]),
                name="ck_billing_sub_valid_status",
            ),
            models.UniqueConstraint(
                fields=["user"],
                condition=models.Q(status__in=sorted(NON_TERMINAL_SUBSCRIPTION_STATUSES)),
                name="uq_billing_one_open_sub_per_user",
            ),
        ]
        indexes = [
            models.Index(fields=["user", "status", "-created_at"], name="idx_sub_user_stat_cr"),
            models.Index(fields=["status", "current_period_end"], name="idx_sub_stat_period_end"),
        ]

    def __str__(self) -> str:
        return f"Subscription<{self.id}> user={self.user_id} plan={self.plan_id} [{self.status}]"


class SubscriptionEvent(BaseModel):
    """Immutable audit trail of every subscription lifecycle transition."""

    subscription = models.ForeignKey(
        Subscription,
        on_delete=models.CASCADE,
        related_name="events",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="subscription_events",
        db_index=True,
    )
    actor_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="acted_subscription_events",
    )
    event_type = models.CharField(
        max_length=32,
        choices=SubscriptionEventType.choices(),
        db_index=True,
    )
    from_status = models.CharField(max_length=24, blank=True, default="")
    to_status = models.CharField(max_length=24, blank=True, default="")
    from_plan_code = models.CharField(max_length=48, blank=True, default="")
    to_plan_code = models.CharField(max_length=48, blank=True, default="")
    reason = models.CharField(max_length=300, blank=True, default="")
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        db_table = "billing_subscription_event"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "-created_at"], name="idx_sub_evt_user_cr"),
            models.Index(fields=["subscription", "-created_at"], name="idx_sub_evt_sub_cr"),
        ]

    def __str__(self) -> str:
        return f"SubscriptionEvent<{self.event_type}> {self.from_status}->{self.to_status}"


class PaymentTransaction(BaseModel):
    """Server-verified payment transaction record (never stores card PAN, CVV, or secrets)."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="payment_transactions",
        db_index=True,
    )
    subscription = models.ForeignKey(
        Subscription,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="transactions",
    )
    plan = models.ForeignKey(
        SubscriptionPlan,
        on_delete=models.PROTECT,
        related_name="transactions",
    )
    provider = models.CharField(
        max_length=24,
        choices=PaymentProviderName.choices(),
        default=PaymentProviderName.STRIPE.value,
    )
    provider_order_id = models.CharField(max_length=160, blank=True, default="", db_index=True)
    provider_checkout_session_id = models.CharField(
        max_length=160, blank=True, default="", db_index=True
    )
    provider_payment_id = models.CharField(max_length=160, blank=True, default="", db_index=True)
    idempotency_key = models.CharField(max_length=128)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(max_length=8, default="USD")
    status = models.CharField(
        max_length=24,
        choices=PaymentTransactionStatus.choices(),
        default=PaymentTransactionStatus.INITIATED.value,
        db_index=True,
    )
    signature_verified = models.BooleanField(default=False)
    amount_verified = models.BooleanField(default=False)
    failure_code = models.CharField(max_length=64, blank=True, default="")
    failure_message = models.CharField(max_length=300, blank=True, default="")
    verified_at = models.DateTimeField(null=True, blank=True)
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        db_table = "billing_payment_transaction"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "idempotency_key"],
                name="uq_billing_tx_user_idem",
            ),
            models.CheckConstraint(
                condition=models.Q(amount__gte=Decimal("0.00")),
                name="ck_billing_tx_amount_non_neg",
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=[item.value for item in PaymentTransactionStatus]),
                name="ck_billing_tx_valid_status",
            ),
        ]
        indexes = [
            models.Index(fields=["user", "-created_at"], name="idx_pay_tx_user_cr"),
            models.Index(fields=["provider", "provider_order_id"], name="idx_pay_tx_prov_order"),
        ]

    def __str__(self) -> str:
        return f"PaymentTransaction<{self.id}> {self.amount} {self.currency} [{self.status}]"


class PaymentWebhookEvent(BaseModel):
    """Idempotent webhook ingestion ledger deduplicating replays and out-of-order deliveries."""

    provider = models.CharField(max_length=24, db_index=True)
    event_id = models.CharField(max_length=160, db_index=True)
    event_type = models.CharField(max_length=100, blank=True, default="")
    event_timestamp = models.DateTimeField(null=True, blank=True)
    signature_valid = models.BooleanField(default=False)
    processing_status = models.CharField(
        max_length=32,
        choices=WebhookProcessingStatus.choices(),
        default=WebhookProcessingStatus.RECEIVED.value,
        db_index=True,
    )
    payload_sha256 = models.CharField(max_length=64)
    safe_summary = models.JSONField(default=dict, blank=True)
    related_transaction = models.ForeignKey(
        PaymentTransaction,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="webhook_events",
    )
    processed_at = models.DateTimeField(null=True, blank=True)
    error_message = models.CharField(max_length=300, blank=True, default="")

    class Meta:
        db_table = "billing_payment_webhook_event"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["provider", "event_id"],
                name="uq_billing_webhook_prov_evt",
            ),
        ]
        indexes = [
            models.Index(
                fields=["provider", "processing_status", "-created_at"],
                name="idx_wh_prov_stat_cr",
            ),
        ]

    def __str__(self) -> str:
        return f"PaymentWebhookEvent<{self.provider}:{self.event_id}> [{self.processing_status}]"


class Invoice(BaseModel):
    """Invoice generated strictly from a server-verified succeeded PaymentTransaction."""

    invoice_number = models.CharField(max_length=48, unique=True, db_index=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="invoices",
        db_index=True,
    )
    subscription = models.ForeignKey(
        Subscription,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="invoices",
    )
    transaction = models.OneToOneField(
        PaymentTransaction,
        on_delete=models.PROTECT,
        related_name="invoice",
    )
    plan_name_snapshot = models.CharField(max_length=120)
    billing_interval_snapshot = models.CharField(max_length=24, default="monthly")
    subtotal_amount = models.DecimalField(max_digits=10, decimal_places=2)
    tax_amount = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    total_amount = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(max_length=8, default="USD")
    status = models.CharField(
        max_length=20,
        choices=InvoiceStatus.choices(),
        default=InvoiceStatus.PAID.value,
        db_index=True,
    )
    issued_at = models.DateTimeField(db_index=True)
    period_start = models.DateTimeField(null=True, blank=True)
    period_end = models.DateTimeField(null=True, blank=True)
    tax_disclosure = models.CharField(
        max_length=320,
        default=DEFAULT_TAX_DISCLOSURE,
    )
    line_items = models.JSONField(default=list, blank=True)

    class Meta:
        db_table = "billing_invoice"
        ordering = ["-issued_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(total_amount__gte=Decimal("0.00")),
                name="ck_billing_invoice_total_non_neg",
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=[item.value for item in InvoiceStatus]),
                name="ck_billing_invoice_valid_status",
            ),
        ]
        indexes = [
            models.Index(fields=["user", "-issued_at"], name="idx_invoice_user_issued"),
        ]

    @staticmethod
    def generate_invoice_number(issued_at) -> str:
        stamp = issued_at.strftime("%Y%m%d")
        return f"MG-{stamp}-{uuid.uuid4().hex[:8].upper()}"

    def __str__(self) -> str:
        return f"Invoice<{self.invoice_number}> {self.total_amount} {self.currency} [{self.status}]"
