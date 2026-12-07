"""Initial additive PostgreSQL migration for Phase 19 Billing & Subscriptions."""

from decimal import Decimal
import uuid

from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion

from apps.billing.constants import DEFAULT_TAX_DISCLOSURE


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="SubscriptionPlan",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("code", models.SlugField(max_length=48, unique=True, verbose_name="unique plan code")),
                ("name", models.CharField(max_length=80, verbose_name="plan name")),
                ("description", models.TextField(blank=True, default="", max_length=600, verbose_name="description")),
                (
                    "billing_interval",
                    models.CharField(
                        choices=[
                            ("none", "Free / No recurring charge"),
                            ("monthly", "Monthly"),
                            ("yearly", "Yearly"),
                            ("custom", "Custom / Enterprise"),
                        ],
                        default="monthly",
                        max_length=16,
                        verbose_name="billing interval",
                    ),
                ),
                (
                    "price_amount",
                    models.DecimalField(decimal_places=2, default=Decimal("0.00"), max_digits=10, verbose_name="price amount"),
                ),
                ("currency", models.CharField(default="USD", max_length=8, verbose_name="ISO 4217 currency")),
                ("is_active", models.BooleanField(db_index=True, default=True, verbose_name="active")),
                ("is_public", models.BooleanField(db_index=True, default=True, verbose_name="publicly listed")),
                ("is_default_free", models.BooleanField(db_index=True, default=False, verbose_name="default free plan")),
                ("is_initial_seed_config", models.BooleanField(default=False, verbose_name="initial seed configuration")),
                ("display_order", models.PositiveSmallIntegerField(default=10, verbose_name="display order")),
                ("trial_days", models.PositiveSmallIntegerField(default=0, verbose_name="trial days")),
                ("grace_period_days", models.PositiveSmallIntegerField(default=0, verbose_name="grace period days")),
                ("features", models.JSONField(blank=True, default=dict, verbose_name="feature entitlements")),
                ("limits", models.JSONField(blank=True, default=dict, verbose_name="usage limits")),
                ("provider_price_ids", models.JSONField(blank=True, default=dict, verbose_name="provider price references")),
            ],
            options={
                "db_table": "billing_subscription_plan",
                "ordering": ["display_order", "price_amount", "code"],
                "constraints": [
                    models.CheckConstraint(condition=models.Q(price_amount__gte=Decimal("0.00")), name="ck_billing_plan_price_non_neg"),
                    models.CheckConstraint(
                        condition=models.Q(billing_interval__in=["none", "monthly", "yearly", "custom"]),
                        name="ck_billing_plan_valid_interval",
                    ),
                    models.UniqueConstraint(
                        condition=models.Q(is_default_free=True),
                        fields=["is_default_free"],
                        name="uq_billing_single_default_free",
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name="Subscription",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("trialing", "Trialing"),
                            ("active", "Active"),
                            ("past_due", "Past due"),
                            ("cancelled", "Cancelled"),
                            ("expired", "Expired"),
                            ("paused", "Paused"),
                            ("pending_payment", "Pending payment"),
                        ],
                        db_index=True,
                        default="active",
                        max_length=24,
                        verbose_name="subscription status",
                    ),
                ),
                (
                    "billing_interval",
                    models.CharField(
                        choices=[
                            ("none", "Free / No recurring charge"),
                            ("monthly", "Monthly"),
                            ("yearly", "Yearly"),
                            ("custom", "Custom / Enterprise"),
                        ],
                        default="none",
                        max_length=16,
                        verbose_name="billing interval",
                    ),
                ),
                ("current_period_start", models.DateTimeField(blank=True, null=True)),
                ("current_period_end", models.DateTimeField(blank=True, db_index=True, null=True)),
                ("trial_end", models.DateTimeField(blank=True, null=True)),
                ("grace_period_end", models.DateTimeField(blank=True, null=True)),
                ("cancel_at_period_end", models.BooleanField(default=False)),
                ("cancelled_at", models.DateTimeField(blank=True, null=True)),
                ("cancel_reason", models.CharField(blank=True, default="", max_length=240)),
                (
                    "provider",
                    models.CharField(
                        choices=[("none", "None (Free / Manual)"), ("stripe", "Stripe")],
                        default="none",
                        max_length=24,
                    ),
                ),
                ("provider_subscription_id", models.CharField(blank=True, db_index=True, default="", max_length=160)),
                ("provider_customer_id", models.CharField(blank=True, default="", max_length=160)),
                ("last_webhook_event_at", models.DateTimeField(blank=True, null=True)),
                ("metadata", models.JSONField(blank=True, default=dict)),
                (
                    "pending_plan",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="pending_subscriptions",
                        to="billing.subscriptionplan",
                    ),
                ),
                (
                    "plan",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="subscriptions",
                        to="billing.subscriptionplan",
                    ),
                ),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="subscriptions",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "db_table": "billing_subscription",
                "ordering": ["-created_at"],
                "indexes": [
                    models.Index(fields=["user", "status", "-created_at"], name="idx_sub_user_stat_cr"),
                    models.Index(fields=["status", "current_period_end"], name="idx_sub_stat_period_end"),
                ],
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(
                            status__in=["trialing", "active", "past_due", "cancelled", "expired", "paused", "pending_payment"]
                        ),
                        name="ck_billing_sub_valid_status",
                    ),
                    models.UniqueConstraint(
                        condition=models.Q(status__in=["active", "past_due", "paused", "pending_payment", "trialing"]),
                        fields=["user"],
                        name="uq_billing_one_open_sub_per_user",
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name="PaymentTransaction",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "provider",
                    models.CharField(
                        choices=[("none", "None (Free / Manual)"), ("stripe", "Stripe")],
                        default="stripe",
                        max_length=24,
                    ),
                ),
                ("provider_order_id", models.CharField(blank=True, db_index=True, default="", max_length=160)),
                ("provider_checkout_session_id", models.CharField(blank=True, db_index=True, default="", max_length=160)),
                ("provider_payment_id", models.CharField(blank=True, db_index=True, default="", max_length=160)),
                ("idempotency_key", models.CharField(max_length=128)),
                ("amount", models.DecimalField(decimal_places=2, max_digits=10)),
                ("currency", models.CharField(default="USD", max_length=8)),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("initiated", "Initiated"),
                            ("pending", "Pending"),
                            ("succeeded", "Succeeded"),
                            ("failed", "Failed"),
                            ("refunded", "Refunded"),
                            ("cancelled", "Cancelled"),
                        ],
                        db_index=True,
                        default="initiated",
                        max_length=24,
                    ),
                ),
                ("signature_verified", models.BooleanField(default=False)),
                ("amount_verified", models.BooleanField(default=False)),
                ("failure_code", models.CharField(blank=True, default="", max_length=64)),
                ("failure_message", models.CharField(blank=True, default="", max_length=300)),
                ("verified_at", models.DateTimeField(blank=True, null=True)),
                ("metadata", models.JSONField(blank=True, default=dict)),
                (
                    "plan",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="transactions",
                        to="billing.subscriptionplan",
                    ),
                ),
                (
                    "subscription",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="transactions",
                        to="billing.subscription",
                    ),
                ),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="payment_transactions",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "db_table": "billing_payment_transaction",
                "ordering": ["-created_at"],
                "indexes": [
                    models.Index(fields=["user", "-created_at"], name="idx_pay_tx_user_cr"),
                    models.Index(fields=["provider", "provider_order_id"], name="idx_pay_tx_prov_order"),
                ],
                "constraints": [
                    models.UniqueConstraint(fields=["user", "idempotency_key"], name="uq_billing_tx_user_idem"),
                    models.CheckConstraint(condition=models.Q(amount__gte=Decimal("0.00")), name="ck_billing_tx_amount_non_neg"),
                    models.CheckConstraint(
                        condition=models.Q(status__in=["initiated", "pending", "succeeded", "failed", "refunded", "cancelled"]),
                        name="ck_billing_tx_valid_status",
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name="SubscriptionEvent",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("event_type", models.CharField(db_index=True, max_length=32)),
                ("from_status", models.CharField(blank=True, default="", max_length=24)),
                ("to_status", models.CharField(blank=True, default="", max_length=24)),
                ("from_plan_code", models.CharField(blank=True, default="", max_length=48)),
                ("to_plan_code", models.CharField(blank=True, default="", max_length=48)),
                ("reason", models.CharField(blank=True, default="", max_length=300)),
                ("metadata", models.JSONField(blank=True, default=dict)),
                (
                    "actor_user",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="acted_subscription_events",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "subscription",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="events",
                        to="billing.subscription",
                    ),
                ),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="subscription_events",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "db_table": "billing_subscription_event",
                "ordering": ["-created_at"],
                "indexes": [
                    models.Index(fields=["user", "-created_at"], name="idx_sub_evt_user_cr"),
                    models.Index(fields=["subscription", "-created_at"], name="idx_sub_evt_sub_cr"),
                ],
            },
        ),
        migrations.CreateModel(
            name="PaymentWebhookEvent",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("provider", models.CharField(db_index=True, max_length=24)),
                ("event_id", models.CharField(db_index=True, max_length=160)),
                ("event_type", models.CharField(blank=True, default="", max_length=100)),
                ("event_timestamp", models.DateTimeField(blank=True, null=True)),
                ("signature_valid", models.BooleanField(default=False)),
                ("processing_status", models.CharField(db_index=True, default="received", max_length=32)),
                ("payload_sha256", models.CharField(max_length=64)),
                ("safe_summary", models.JSONField(blank=True, default=dict)),
                ("processed_at", models.DateTimeField(blank=True, null=True)),
                ("error_message", models.CharField(blank=True, default="", max_length=300)),
                (
                    "related_transaction",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="webhook_events",
                        to="billing.paymenttransaction",
                    ),
                ),
            ],
            options={
                "db_table": "billing_payment_webhook_event",
                "ordering": ["-created_at"],
                "indexes": [
                    models.Index(fields=["provider", "processing_status", "-created_at"], name="idx_wh_prov_stat_cr"),
                ],
                "constraints": [
                    models.UniqueConstraint(fields=["provider", "event_id"], name="uq_billing_webhook_prov_evt"),
                ],
            },
        ),
        migrations.CreateModel(
            name="Invoice",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("invoice_number", models.CharField(db_index=True, max_length=48, unique=True)),
                ("plan_name_snapshot", models.CharField(max_length=120)),
                ("billing_interval_snapshot", models.CharField(default="monthly", max_length=24)),
                ("subtotal_amount", models.DecimalField(decimal_places=2, max_digits=10)),
                ("tax_amount", models.DecimalField(blank=True, decimal_places=2, max_digits=10, null=True)),
                ("total_amount", models.DecimalField(decimal_places=2, max_digits=10)),
                ("currency", models.CharField(default="USD", max_length=8)),
                (
                    "status",
                    models.CharField(
                        choices=[("paid", "Paid"), ("refunded", "Refunded"), ("void", "Void")],
                        db_index=True,
                        default="paid",
                        max_length=20,
                    ),
                ),
                ("issued_at", models.DateTimeField(db_index=True)),
                ("period_start", models.DateTimeField(blank=True, null=True)),
                ("period_end", models.DateTimeField(blank=True, null=True)),
                ("tax_disclosure", models.CharField(default=DEFAULT_TAX_DISCLOSURE, max_length=320)),
                ("line_items", models.JSONField(blank=True, default=list)),
                (
                    "subscription",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="invoices",
                        to="billing.subscription",
                    ),
                ),
                (
                    "transaction",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="invoice",
                        to="billing.paymenttransaction",
                    ),
                ),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="invoices",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "db_table": "billing_invoice",
                "ordering": ["-issued_at"],
                "indexes": [
                    models.Index(fields=["user", "-issued_at"], name="idx_invoice_user_issued"),
                ],
                "constraints": [
                    models.CheckConstraint(condition=models.Q(total_amount__gte=Decimal("0.00")), name="ck_billing_invoice_total_non_neg"),
                    models.CheckConstraint(
                        condition=models.Q(status__in=["paid", "refunded", "void"]),
                        name="ck_billing_invoice_valid_status",
                    ),
                ],
            },
        ),
    ]
