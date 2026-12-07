"""URL routes for Phase 19 Plans, Subscriptions, and Billing APIs."""

from django.urls import path

from apps.billing.views import (
    BillingInvoiceDetailView,
    BillingInvoiceListView,
    BillingTransactionsListView,
    CurrentSubscriptionView,
    PaymentWebhookView,
    PlanListView,
    SubscriptionCancelView,
    SubscriptionChangePlanView,
    SubscriptionCheckoutView,
    SubscriptionHistoryView,
    SubscriptionResumeView,
)

plan_urlpatterns = [
    path("", PlanListView.as_view(), name="billing-plan-list"),
]

subscription_urlpatterns = [
    path("current/", CurrentSubscriptionView.as_view(), name="billing-subscription-current"),
    path("checkout/", SubscriptionCheckoutView.as_view(), name="billing-subscription-checkout"),
    path("change-plan/", SubscriptionChangePlanView.as_view(), name="billing-subscription-change-plan"),
    path("cancel/", SubscriptionCancelView.as_view(), name="billing-subscription-cancel"),
    path("resume/", SubscriptionResumeView.as_view(), name="billing-subscription-resume"),
    path("history/", SubscriptionHistoryView.as_view(), name="billing-subscription-history"),
]

billing_urlpatterns = [
    path("transactions/", BillingTransactionsListView.as_view(), name="billing-transaction-list"),
    path("invoices/", BillingInvoiceListView.as_view(), name="billing-invoice-list"),
    path("invoices/<uuid:invoice_id>/", BillingInvoiceDetailView.as_view(), name="billing-invoice-detail"),
    path("webhooks/<str:provider>/", PaymentWebhookView.as_view(), name="billing-webhook"),
]
