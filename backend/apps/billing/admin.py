"""Django Admin registration for Phase 19 Billing models (secret-safe)."""

from django.contrib import admin

from apps.billing.models import (
    Invoice,
    PaymentTransaction,
    PaymentWebhookEvent,
    Subscription,
    SubscriptionEvent,
    SubscriptionPlan,
)


@admin.register(SubscriptionPlan)
class SubscriptionPlanAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "name",
        "billing_interval",
        "price_amount",
        "currency",
        "is_active",
        "is_default_free",
        "display_order",
    )
    list_filter = ("billing_interval", "is_active", "is_public", "is_default_free")
    search_fields = ("code", "name")
    ordering = ("display_order", "code")


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "plan", "status", "billing_interval", "current_period_end", "cancel_at_period_end")
    list_filter = ("status", "billing_interval", "provider", "cancel_at_period_end")
    search_fields = ("user__email", "provider_subscription_id")
    readonly_fields = ("created_at", "updated_at", "last_webhook_event_at")


@admin.register(SubscriptionEvent)
class SubscriptionEventAdmin(admin.ModelAdmin):
    list_display = ("created_at", "user", "event_type", "from_status", "to_status", "to_plan_code")
    list_filter = ("event_type",)
    readonly_fields = (
        "subscription",
        "user",
        "actor_user",
        "event_type",
        "from_status",
        "to_status",
        "from_plan_code",
        "to_plan_code",
        "reason",
        "metadata",
        "created_at",
    )


@admin.register(PaymentTransaction)
class PaymentTransactionAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "plan", "provider", "amount", "currency", "status", "signature_verified", "created_at")
    list_filter = ("provider", "status", "signature_verified", "amount_verified")
    search_fields = ("user__email", "provider_order_id", "provider_payment_id")
    readonly_fields = ("created_at", "updated_at", "verified_at")


@admin.register(PaymentWebhookEvent)
class PaymentWebhookEventAdmin(admin.ModelAdmin):
    list_display = ("created_at", "provider", "event_id", "event_type", "signature_valid", "processing_status")
    list_filter = ("provider", "signature_valid", "processing_status")
    search_fields = ("event_id", "event_type")
    readonly_fields = ("provider", "event_id", "event_type", "payload_sha256", "safe_summary", "created_at", "processed_at")


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = ("invoice_number", "user", "plan_name_snapshot", "total_amount", "currency", "status", "issued_at")
    list_filter = ("status", "currency")
    search_fields = ("invoice_number", "user__email")
    readonly_fields = ("invoice_number", "transaction", "issued_at", "created_at")
