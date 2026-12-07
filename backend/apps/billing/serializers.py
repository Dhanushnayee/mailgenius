"""DRF serializers for Phase 19 Subscription, Billing, Transactions, and Invoices."""

from __future__ import annotations

from rest_framework import serializers

from apps.billing.models import (
    Invoice,
    PaymentTransaction,
    Subscription,
    SubscriptionEvent,
    SubscriptionPlan,
)


class SubscriptionPlanSerializer(serializers.ModelSerializer):
    is_paid_plan = serializers.BooleanField(read_only=True)
    price_amount = serializers.DecimalField(max_digits=10, decimal_places=2, coerce_to_string=True)

    class Meta:
        model = SubscriptionPlan
        fields = [
            "id",
            "code",
            "name",
            "description",
            "billing_interval",
            "price_amount",
            "currency",
            "is_active",
            "is_public",
            "is_default_free",
            "is_paid_plan",
            "is_initial_seed_config",
            "display_order",
            "trial_days",
            "grace_period_days",
            "features",
            "limits",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class SubscriptionSerializer(serializers.ModelSerializer):
    plan = SubscriptionPlanSerializer(read_only=True)
    pending_plan = SubscriptionPlanSerializer(read_only=True)

    class Meta:
        model = Subscription
        fields = [
            "id",
            "plan",
            "pending_plan",
            "status",
            "billing_interval",
            "current_period_start",
            "current_period_end",
            "trial_end",
            "grace_period_end",
            "cancel_at_period_end",
            "cancelled_at",
            "cancel_reason",
            "provider",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class SubscriptionEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = SubscriptionEvent
        fields = [
            "id",
            "subscription_id",
            "event_type",
            "from_status",
            "to_status",
            "from_plan_code",
            "to_plan_code",
            "reason",
            "metadata",
            "created_at",
        ]
        read_only_fields = fields


class PaymentTransactionSerializer(serializers.ModelSerializer):
    plan_code = serializers.CharField(source="plan.code", read_only=True)
    plan_name = serializers.CharField(source="plan.name", read_only=True)
    amount = serializers.DecimalField(max_digits=10, decimal_places=2, coerce_to_string=True)

    class Meta:
        model = PaymentTransaction
        fields = [
            "id",
            "subscription_id",
            "plan_code",
            "plan_name",
            "provider",
            "amount",
            "currency",
            "status",
            "signature_verified",
            "amount_verified",
            "failure_code",
            "failure_message",
            "verified_at",
            "created_at",
        ]
        read_only_fields = fields


class InvoiceSerializer(serializers.ModelSerializer):
    subtotal_amount = serializers.DecimalField(max_digits=10, decimal_places=2, coerce_to_string=True)
    tax_amount = serializers.DecimalField(
        max_digits=10, decimal_places=2, coerce_to_string=True, allow_null=True
    )
    total_amount = serializers.DecimalField(max_digits=10, decimal_places=2, coerce_to_string=True)

    class Meta:
        model = Invoice
        fields = [
            "id",
            "invoice_number",
            "subscription_id",
            "transaction_id",
            "plan_name_snapshot",
            "billing_interval_snapshot",
            "subtotal_amount",
            "tax_amount",
            "total_amount",
            "currency",
            "status",
            "issued_at",
            "period_start",
            "period_end",
            "tax_disclosure",
            "line_items",
            "created_at",
        ]
        read_only_fields = fields


class CheckoutRequestSerializer(serializers.Serializer):
    plan_code = serializers.SlugField(max_length=48)
    success_url = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")
    cancel_url = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")
    idempotency_key = serializers.CharField(max_length=128, required=False, allow_blank=True, default="")


class ChangePlanRequestSerializer(serializers.Serializer):
    plan_code = serializers.SlugField(max_length=48)


class CancelSubscriptionRequestSerializer(serializers.Serializer):
    at_period_end = serializers.BooleanField(default=True)
    reason = serializers.CharField(max_length=240, required=False, allow_blank=True, default="")
    confirmed = serializers.BooleanField(default=False)
