"""API views for Phase 19 Plans, Subscriptions, Billing History, Invoices, and Webhooks."""

from __future__ import annotations

from django.http import HttpResponse
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView

from apps.accounts.permissions import IsVerifiedActiveUser
from apps.billing.exceptions import BillingError
from apps.billing.models import Invoice, PaymentTransaction, SubscriptionEvent
from apps.billing.serializers import (
    CancelSubscriptionRequestSerializer,
    ChangePlanRequestSerializer,
    CheckoutRequestSerializer,
    InvoiceSerializer,
    PaymentTransactionSerializer,
    SubscriptionEventSerializer,
    SubscriptionPlanSerializer,
    SubscriptionSerializer,
)
from apps.billing.services.subscription_service import SubscriptionService
from apps.billing.throttles import (
    BillingReadThrottle,
    BillingWebhookThrottle,
    BillingWriteThrottle,
)
from core.responses import error_response, success_response


def _billing_error_response(exc: BillingError):
    return error_response(
        message=exc.message,
        errors={"code": exc.code, "details": exc.details},
        status_code=exc.status_code,
    )


def _parse_limit(raw_value, *, default: int = 50, max_limit: int = 100) -> int:
    try:
        parsed = int(raw_value if raw_value not in (None, "") else default)
    except (TypeError, ValueError):
        parsed = default
    return min(max(parsed, 1), max_limit)


class PlanListView(APIView):
    """GET /api/v1/plans/ — Publicly list active subscription plans."""

    permission_classes = [AllowAny]

    def get(self, request):
        service = SubscriptionService()
        plans = service.list_public_plans()
        return success_response(
            data={
                "plans": SubscriptionPlanSerializer(plans, many=True).data,
                "pricing_notice": (
                    "Plan definitions marked with is_initial_seed_config=true reflect initial "
                    "configurable templates until commercial pricing is finalized by an administrator."
                ),
            },
            message="Subscription plans loaded.",
        )


class CurrentSubscriptionView(APIView):
    """GET /api/v1/subscriptions/current/ — Authenticated user's active subscription, entitlements & usage."""

    permission_classes = [IsVerifiedActiveUser]
    throttle_classes = [BillingReadThrottle]

    def get(self, request):
        service = SubscriptionService()
        summary = service.get_current_subscription_summary(request.user)
        sub = summary["subscription"]
        return success_response(
            data={
                "subscription": SubscriptionSerializer(sub).data if sub is not None else None,
                "entitlements": summary["entitlements"],
                "usage": summary["usage"],
                "payment_provider": summary["payment_provider"],
            },
            message="Subscription summary loaded.",
        )


class SubscriptionCheckoutView(APIView):
    """POST /api/v1/subscriptions/checkout/ — Initiate verified server-side checkout or Free activation."""

    permission_classes = [IsVerifiedActiveUser]
    throttle_classes = [BillingWriteThrottle]

    def post(self, request):
        serializer = CheckoutRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response(
                message="Invalid checkout request.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        service = SubscriptionService()
        try:
            result = service.initiate_checkout(
                user=request.user,
                plan_code=serializer.validated_data["plan_code"],
                success_url=serializer.validated_data.get("success_url", ""),
                cancel_url=serializer.validated_data.get("cancel_url", ""),
                idempotency_key=serializer.validated_data.get("idempotency_key", ""),
                request=request,
            )
        except BillingError as exc:
            return _billing_error_response(exc)

        return success_response(
            data=result,
            message="Checkout session initialized." if result.get("requires_payment") else "Free plan activated.",
            status_code=status.HTTP_201_CREATED if result.get("requires_payment") else status.HTTP_200_OK,
        )


class SubscriptionChangePlanView(APIView):
    """POST /api/v1/subscriptions/change-plan/ — Schedule downgrade or direct users to verified checkout."""

    permission_classes = [IsVerifiedActiveUser]
    throttle_classes = [BillingWriteThrottle]

    def post(self, request):
        serializer = ChangePlanRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response(
                message="Invalid plan change request.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        service = SubscriptionService()
        try:
            result = service.change_plan(
                user=request.user,
                target_plan_code=serializer.validated_data["plan_code"],
                request=request,
            )
        except BillingError as exc:
            return _billing_error_response(exc)

        return success_response(data=result, message="Plan change processed.")


class SubscriptionCancelView(APIView):
    """POST /api/v1/subscriptions/cancel/ — Cancel subscription immediately or at period end."""

    permission_classes = [IsVerifiedActiveUser]
    throttle_classes = [BillingWriteThrottle]

    def post(self, request):
        serializer = CancelSubscriptionRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response(
                message="Invalid cancellation request.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        service = SubscriptionService()
        try:
            sub = service.cancel_subscription(
                user=request.user,
                at_period_end=serializer.validated_data["at_period_end"],
                reason=serializer.validated_data.get("reason", ""),
                confirmed=serializer.validated_data["confirmed"],
                request=request,
            )
        except BillingError as exc:
            return _billing_error_response(exc)

        return success_response(
            data={"subscription": SubscriptionSerializer(sub).data},
            message="Subscription cancellation processed.",
        )


class SubscriptionResumeView(APIView):
    """POST /api/v1/subscriptions/resume/ — Clear pending cancellation or downgrade."""

    permission_classes = [IsVerifiedActiveUser]
    throttle_classes = [BillingWriteThrottle]

    def post(self, request):
        service = SubscriptionService()
        try:
            sub = service.resume_subscription(user=request.user, request=request)
        except BillingError as exc:
            return _billing_error_response(exc)

        return success_response(
            data={"subscription": SubscriptionSerializer(sub).data},
            message="Subscription resumed.",
        )


class SubscriptionHistoryView(APIView):
    """GET /api/v1/subscriptions/history/ — Authenticated user's immutable subscription lifecycle history."""

    permission_classes = [IsVerifiedActiveUser]
    throttle_classes = [BillingReadThrottle]

    def get(self, request):
        limit = _parse_limit(request.query_params.get("limit"), default=50, max_limit=100)
        events = SubscriptionEvent.objects.filter(user=request.user).order_by("-created_at")[:limit]
        return success_response(
            data={"events": SubscriptionEventSerializer(events, many=True).data},
            message="Subscription history loaded.",
        )


class BillingTransactionsListView(APIView):
    """GET /api/v1/billing/transactions/ — Authenticated user's payment transactions."""

    permission_classes = [IsVerifiedActiveUser]
    throttle_classes = [BillingReadThrottle]

    def get(self, request):
        limit = _parse_limit(request.query_params.get("limit"), default=50, max_limit=100)
        txs = (
            PaymentTransaction.objects.select_related("plan")
            .filter(user=request.user)
            .order_by("-created_at")[:limit]
        )
        return success_response(
            data={"transactions": PaymentTransactionSerializer(txs, many=True).data},
            message="Payment transactions loaded.",
        )


class BillingInvoiceListView(APIView):
    """GET /api/v1/billing/invoices/ — Authenticated user's verified invoices."""

    permission_classes = [IsVerifiedActiveUser]
    throttle_classes = [BillingReadThrottle]

    def get(self, request):
        limit = _parse_limit(request.query_params.get("limit"), default=50, max_limit=100)
        invoices = Invoice.objects.filter(user=request.user).order_by("-issued_at")[:limit]
        return success_response(
            data={"invoices": InvoiceSerializer(invoices, many=True).data},
            message="Billing invoices loaded.",
        )


class BillingInvoiceDetailView(APIView):
    """GET /api/v1/billing/invoices/<uuid:invoice_id>/ — Owner-scoped invoice detail or text receipt."""

    permission_classes = [IsVerifiedActiveUser]
    throttle_classes = [BillingReadThrottle]

    def get(self, request, invoice_id):
        invoice = Invoice.objects.select_related("user").filter(
            id=invoice_id, user=request.user
        ).first()
        if invoice is None:
            return error_response(
                message="Invoice not found.",
                errors={"code": "invoice_not_found"},
                status_code=status.HTTP_404_NOT_FOUND,
            )

        if str(request.query_params.get("download", "")).lower() in {"1", "true", "text"}:
            receipt = SubscriptionService.render_invoice_text_receipt(invoice)
            response = HttpResponse(receipt, content_type="text/plain; charset=utf-8")
            response["Content-Disposition"] = f'attachment; filename="{invoice.invoice_number}.txt"'
            return response

        return success_response(
            data={"invoice": InvoiceSerializer(invoice).data},
            message="Invoice detail loaded.",
        )


@method_decorator(csrf_exempt, name="dispatch")
class PaymentWebhookView(APIView):
    """POST /api/v1/billing/webhooks/<str:provider>/ — Cryptographically verified provider webhook."""

    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [BillingWebhookThrottle]

    def post(self, request, provider):
        signature_header = (
            request.headers.get("Stripe-Signature")
            or request.headers.get("X-Webhook-Signature")
            or ""
        )
        service = SubscriptionService()
        try:
            result = service.process_webhook(
                provider_name=provider,
                raw_body=request.body,
                signature_header=signature_header,
                request=request,
            )
        except BillingError as exc:
            return _billing_error_response(exc)

        return success_response(data=result, message="Webhook processed.")
