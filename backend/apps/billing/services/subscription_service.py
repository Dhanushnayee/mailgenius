"""Subscription lifecycle, verified checkout, webhook processing & billing service (Phase 19)."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
import hashlib
import logging
from urllib.parse import urlparse
import uuid

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.accounts.constants import AuditAction
from apps.accounts.services.audit_service import record_audit_event
from apps.billing.constants import (
    BillingInterval,
    DEFAULT_TAX_DISCLOSURE,
    InvoiceStatus,
    NON_TERMINAL_SUBSCRIPTION_STATUSES,
    PaymentProviderName,
    PaymentTransactionStatus,
    SubscriptionEventType,
    SubscriptionStatus,
    WebhookProcessingStatus,
)
from apps.billing.entitlement_rules import (
    is_stale_webhook_event,
    is_valid_subscription_transition,
    validate_allowed_redirect_url,
)
from apps.billing.exceptions import (
    BillingError,
    BillingResourceNotFoundError,
    InvalidWebhookSignatureError,
    PaymentProviderNotConfiguredError,
    PaymentVerificationError,
    SubscriptionStateError,
)
from apps.billing.models import (
    Invoice,
    PaymentTransaction,
    PaymentWebhookEvent,
    Subscription,
    SubscriptionEvent,
    SubscriptionPlan,
)
from apps.billing.providers.registry import get_payment_provider, get_payment_provider_status
from apps.billing.services.entitlement_service import (
    EntitlementService,
    ensure_default_plans_seeded,
)

logger = logging.getLogger(__name__)


def _validate_redirect_url(url: str, *, field_name: str) -> str:
    frontend_origin = str(getattr(settings, "FRONTEND_URL", "http://localhost:3000") or "").rstrip("/")
    cors_origins = list(getattr(settings, "CORS_ALLOWED_ORIGINS", []) or [])
    allowed_origins = [o for o in [frontend_origin, *cors_origins] if o]
    try:
        return validate_allowed_redirect_url(
            url,
            field_name=field_name,
            allowed_origins=allowed_origins,
            default_origin=frontend_origin,
        )
    except ValueError as exc:
        raise BillingError(
            str(exc),
            code="invalid_redirect_url",
            status_code=400,
        ) from exc


def _period_duration_for_interval(billing_interval: str) -> timedelta:
    if billing_interval == BillingInterval.YEARLY.value:
        return timedelta(days=365)
    return timedelta(days=30)


def log_audit_event(*, action: str, user, request=None, metadata: dict | None = None) -> None:
    ip_address = None
    user_agent = ""
    if request is not None:
        forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
        ip_address = forwarded.split(",")[0].strip() if forwarded else request.META.get("REMOTE_ADDR")
        user_agent = str(request.META.get("HTTP_USER_AGENT", "") or "")
    record_audit_event(
        user=user,
        action=action,
        ip_address=ip_address,
        user_agent=user_agent,
        metadata=metadata or {},
    )


def _emit_billing_notification(
    *,
    user,
    category: str,
    title: str,
    message: str,
    severity: str = "info",
    metadata: dict | None = None,
    dedupe_key: str = "",
) -> None:
    try:
        from apps.automation.services.notification_service import create_workspace_notification

        create_workspace_notification(
            user=user,
            category=category,
            title=title,
            message=message,
            severity=severity,
            metadata=metadata or {},
            dedupe_key=dedupe_key,
            is_mandatory=True,
        )
    except Exception:  # pragma: no cover - never abort verified billing ledger writes
        logger.exception("Failed to emit billing notification for user=%s", getattr(user, "id", None))


class SubscriptionService:
    """Authoritative backend coordinator for subscriptions, payments, webhooks, and invoices."""

    def __init__(self, entitlement_service: EntitlementService | None = None):
        self.entitlement_service = entitlement_service or EntitlementService()

    def list_public_plans(self) -> list[SubscriptionPlan]:
        if not SubscriptionPlan.objects.exists():
            ensure_default_plans_seeded()
        return list(
            SubscriptionPlan.objects.filter(is_active=True, is_public=True).order_by(
                "display_order", "price_amount", "code"
            )
        )

    def get_current_subscription_summary(self, user) -> dict:
        if not SubscriptionPlan.objects.exists():
            ensure_default_plans_seeded()
        subscription = self.entitlement_service.get_latest_user_subscription(user)
        entitlements = self.entitlement_service.get_effective_entitlements(user)
        usage = self.entitlement_service.get_current_usage_snapshot(user)
        provider_status = get_payment_provider_status()

        return {
            "subscription": subscription,
            "entitlements": {
                "effective_plan_code": entitlements.effective_plan_code,
                "effective_plan_name": entitlements.effective_plan_name,
                "subscription_status": entitlements.subscription_status,
                "in_grace_period": entitlements.in_grace_period,
                "account_suspended": entitlements.account_suspended,
                "entitlement_source": entitlements.entitlement_source,
                "fallback_to_free": entitlements.fallback_to_free,
                "reason": entitlements.reason,
                "features": entitlements.features,
                "limits": entitlements.limits,
            },
            "usage": usage,
            "payment_provider": provider_status,
        }

    def _record_subscription_event(
        self,
        *,
        subscription: Subscription,
        event_type: str,
        from_status: str = "",
        to_status: str = "",
        from_plan_code: str = "",
        to_plan_code: str = "",
        reason: str = "",
        actor_user=None,
        metadata: dict | None = None,
    ) -> SubscriptionEvent:
        return SubscriptionEvent.objects.create(
            subscription=subscription,
            user=subscription.user,
            actor_user=actor_user,
            event_type=event_type,
            from_status=from_status,
            to_status=to_status,
            from_plan_code=from_plan_code,
            to_plan_code=to_plan_code,
            reason=(reason or "")[:300],
            metadata=metadata or {},
        )

    @transaction.atomic
    def activate_free_plan(self, user, plan: SubscriptionPlan, *, request=None, reason: str = "") -> Subscription:
        now = timezone.now()
        existing = self.entitlement_service.get_latest_user_subscription(user)
        if existing and existing.status in NON_TERMINAL_SUBSCRIPTION_STATUSES:
            from_status = existing.status
            from_plan = existing.plan.code
            existing.plan = plan
            existing.pending_plan = None
            existing.status = SubscriptionStatus.ACTIVE.value
            existing.billing_interval = BillingInterval.NONE.value
            existing.provider = PaymentProviderName.NONE.value
            existing.cancel_at_period_end = False
            existing.cancelled_at = None
            existing.grace_period_end = None
            existing.current_period_start = now
            existing.current_period_end = None
            existing.save()
            sub = existing
            event_type = SubscriptionEventType.ACTIVATED.value
        else:
            from_status = ""
            from_plan = ""
            sub = Subscription.objects.create(
                user=user,
                plan=plan,
                status=SubscriptionStatus.ACTIVE.value,
                billing_interval=BillingInterval.NONE.value,
                provider=PaymentProviderName.NONE.value,
                current_period_start=now,
            )
            event_type = SubscriptionEventType.CREATED.value

        self._record_subscription_event(
            subscription=sub,
            event_type=event_type,
            from_status=from_status,
            to_status=sub.status,
            from_plan_code=from_plan,
            to_plan_code=plan.code,
            reason=reason or "Activated default Free plan.",
            actor_user=user,
        )
        log_audit_event(
            action=AuditAction.SUBSCRIPTION_ACTIVATED.value,
            user=user,
            request=request,
            metadata={"plan_code": plan.code, "billing_interval": plan.billing_interval},
        )
        return sub

    def initiate_checkout(
        self,
        *,
        user,
        plan_code: str,
        success_url: str = "",
        cancel_url: str = "",
        idempotency_key: str = "",
        request=None,
    ) -> dict:
        if not SubscriptionPlan.objects.exists():
            ensure_default_plans_seeded()

        plan = SubscriptionPlan.objects.filter(code=plan_code.strip().lower(), is_active=True).first()
        if plan is None:
            raise BillingResourceNotFoundError("Selected subscription plan was not found.", code="plan_not_found")

        if plan.billing_interval == BillingInterval.CUSTOM.value:
            raise BillingError(
                "Enterprise / custom plans require administrator contract setup rather than self-serve checkout.",
                code="custom_plan_contact_required",
                status_code=400,
            )

        if plan.is_default_free:
            sub = self.activate_free_plan(user, plan, request=request)
            return {
                "mode": "free_plan_activated",
                "requires_payment": False,
                "checkout_url": None,
                "subscription_id": str(sub.id),
                "plan_code": plan.code,
                "transaction_id": None,
            }

        if plan.price_amount <= Decimal("0.00"):
            raise PaymentProviderNotConfiguredError(
                "Commercial pricing has not been configured for this plan yet. "
                "An administrator must set a verified price and payment provider credentials.",
                code="plan_pricing_not_configured",
                details={"plan_code": plan.code, "is_initial_seed_config": plan.is_initial_seed_config},
            )

        provider = get_payment_provider()
        if provider is None or not provider.is_configured() or not provider.is_webhook_configured():
            raise PaymentProviderNotConfiguredError(
                "Paid checkout is unavailable because server-side payment provider credentials "
                "and webhook verification are not configured in this environment.",
                code="payment_provider_not_configured",
                details=get_payment_provider_status(),
            )

        frontend_origin = str(getattr(settings, "FRONTEND_URL", "http://localhost:3000")).rstrip("/")
        safe_success = _validate_redirect_url(
            success_url or f"{frontend_origin}/app/billing?checkout=success",
            field_name="success_url",
        )
        safe_cancel = _validate_redirect_url(
            cancel_url or f"{frontend_origin}/app/billing?checkout=cancelled",
            field_name="cancel_url",
        )

        idem_key = (idempotency_key or "").strip()[:128] or f"chk-{user.id}-{plan.code}-{uuid.uuid4().hex[:12]}"
        existing_tx = PaymentTransaction.objects.filter(user=user, idempotency_key=idem_key).first()
        if existing_tx is not None:
            return {
                "mode": provider.get_mode(),
                "requires_payment": True,
                "provider": existing_tx.provider,
                "transaction_id": str(existing_tx.id),
                "transaction_status": existing_tx.status,
                "checkout_url": existing_tx.metadata.get("checkout_url"),
                "provider_checkout_session_id": existing_tx.provider_checkout_session_id,
                "amount": str(existing_tx.amount),
                "currency": existing_tx.currency,
                "plan_code": existing_tx.plan.code,
                "idempotent_replay": True,
            }

        with transaction.atomic():
            sub = self.entitlement_service.get_latest_user_subscription(user)
            if sub is None or sub.status not in NON_TERMINAL_SUBSCRIPTION_STATUSES:
                sub = Subscription.objects.create(
                    user=user,
                    plan=plan,
                    status=SubscriptionStatus.PENDING_PAYMENT.value,
                    billing_interval=plan.billing_interval,
                    provider=provider.provider_name,
                )
                self._record_subscription_event(
                    subscription=sub,
                    event_type=SubscriptionEventType.CREATED.value,
                    to_status=sub.status,
                    to_plan_code=plan.code,
                    reason="Checkout initiated; awaiting verified payment webhook.",
                    actor_user=user,
                )

            tx = PaymentTransaction.objects.create(
                user=user,
                subscription=sub,
                plan=plan,
                provider=provider.provider_name,
                idempotency_key=idem_key,
                amount=plan.price_amount,
                currency=plan.currency,
                status=PaymentTransactionStatus.INITIATED.value,
                metadata={"plan_code": plan.code, "billing_interval": plan.billing_interval},
            )

        provider_price_id = ""
        if isinstance(plan.provider_price_ids, dict):
            provider_price_id = str(plan.provider_price_ids.get(provider.provider_name, "") or "")

        try:
            session_result = provider.create_checkout_session(
                user_id=str(user.id),
                user_email=user.email,
                plan_code=plan.code,
                plan_name=plan.name,
                amount=plan.price_amount,
                currency=plan.currency,
                billing_interval=plan.billing_interval,
                transaction_id=str(tx.id),
                success_url=safe_success,
                cancel_url=safe_cancel,
                provider_price_id=provider_price_id,
                idempotency_key=idem_key,
            )
        except BillingError as exc:
            tx.status = PaymentTransactionStatus.FAILED.value
            tx.failure_code = exc.code[:64]
            tx.failure_message = exc.message[:300]
            tx.save(update_fields=["status", "failure_code", "failure_message", "updated_at"])
            raise

        tx.status = PaymentTransactionStatus.PENDING.value
        tx.provider_order_id = session_result.provider_order_id[:160]
        tx.provider_checkout_session_id = session_result.provider_checkout_session_id[:160]
        tx.metadata = {
            **tx.metadata,
            "mode": session_result.mode,
            "checkout_url": session_result.checkout_url,
        }
        tx.save(
            update_fields=[
                "status",
                "provider_order_id",
                "provider_checkout_session_id",
                "metadata",
                "updated_at",
            ]
        )

        log_audit_event(
            action=AuditAction.SUBSCRIPTION_CHECKOUT_INITIATED.value,
            user=user,
            request=request,
            metadata={
                "transaction_id": str(tx.id),
                "plan_code": plan.code,
                "amount": str(tx.amount),
                "currency": tx.currency,
                "provider": provider.provider_name,
            },
        )

        return {
            "mode": session_result.mode,
            "requires_payment": True,
            "provider": provider.provider_name,
            "transaction_id": str(tx.id),
            "transaction_status": tx.status,
            "checkout_url": session_result.checkout_url,
            "provider_checkout_session_id": session_result.provider_checkout_session_id,
            "amount": str(tx.amount),
            "currency": tx.currency,
            "plan_code": plan.code,
            "idempotent_replay": False,
        }

    @transaction.atomic
    def change_plan(self, *, user, target_plan_code: str, request=None) -> dict:
        if not SubscriptionPlan.objects.exists():
            ensure_default_plans_seeded()

        target = SubscriptionPlan.objects.filter(
            code=target_plan_code.strip().lower(), is_active=True
        ).first()
        if target is None:
            raise BillingResourceNotFoundError("Target plan was not found.", code="plan_not_found")

        current = self.entitlement_service.get_latest_user_subscription(user)
        now = timezone.now()

        if current and current.status in NON_TERMINAL_SUBSCRIPTION_STATUSES and current.plan_id == target.id:
            if not current.cancel_at_period_end and current.pending_plan_id is None:
                raise SubscriptionStateError(
                    f"You are already subscribed to the {target.name} plan.",
                    code="already_on_plan",
                )

        # Downgrade to Free (or lower-priced plan) when currently on an active paid cycle:
        # preserve existing user data and current paid access until current_period_end.
        if target.is_default_free:
            if (
                current
                and current.status in {SubscriptionStatus.ACTIVE.value, SubscriptionStatus.TRIALING.value}
                and not current.plan.is_default_free
                and current.current_period_end is not None
                and current.current_period_end > now
            ):
                current.pending_plan = target
                current.cancel_at_period_end = False
                current.save(update_fields=["pending_plan", "cancel_at_period_end", "updated_at"])
                self._record_subscription_event(
                    subscription=current,
                    event_type=SubscriptionEventType.DOWNGRADE_SCHEDULED.value,
                    from_status=current.status,
                    to_status=current.status,
                    from_plan_code=current.plan.code,
                    to_plan_code=target.code,
                    reason="Downgrade to Free scheduled for end of current billing period.",
                    actor_user=user,
                )
                log_audit_event(
                    action=AuditAction.SUBSCRIPTION_PLAN_CHANGED.value,
                    user=user,
                    request=request,
                    metadata={
                        "mode": "scheduled_downgrade",
                        "from_plan": current.plan.code,
                        "to_plan": target.code,
                        "effective_at": current.current_period_end.isoformat(),
                    },
                )
                _emit_billing_notification(
                    user=user,
                    category="subscription",
                    title="Plan downgrade scheduled",
                    message=(
                        f"Your subscription will switch to the {target.name} plan on "
                        f"{current.current_period_end.strftime('%Y-%m-%d')}. Your existing data will be preserved."
                    ),
                    severity="info",
                    metadata={"subscription_id": str(current.id), "target_plan": target.code},
                )
                return {
                    "action": "downgrade_scheduled",
                    "effective_at": current.current_period_end.isoformat(),
                    "current_plan_code": current.plan.code,
                    "pending_plan_code": target.code,
                    "data_preserved": True,
                }

            sub = self.activate_free_plan(user, target, request=request, reason="Switched to Free plan.")
            return {
                "action": "activated_free",
                "effective_at": now.isoformat(),
                "current_plan_code": sub.plan.code,
                "pending_plan_code": None,
                "data_preserved": True,
            }

        # Switching to a lower-priced paid plan while already on a higher-priced active paid plan
        if (
            current
            and current.status in {SubscriptionStatus.ACTIVE.value, SubscriptionStatus.TRIALING.value}
            and target.price_amount > Decimal("0.00")
            and current.plan.price_amount > target.price_amount
            and current.current_period_end is not None
            and current.current_period_end > now
        ):
            current.pending_plan = target
            current.cancel_at_period_end = False
            current.save(update_fields=["pending_plan", "cancel_at_period_end", "updated_at"])
            self._record_subscription_event(
                subscription=current,
                event_type=SubscriptionEventType.DOWNGRADE_SCHEDULED.value,
                from_status=current.status,
                to_status=current.status,
                from_plan_code=current.plan.code,
                to_plan_code=target.code,
                reason="Downgrade scheduled for end of current billing period.",
                actor_user=user,
            )
            log_audit_event(
                action=AuditAction.SUBSCRIPTION_PLAN_CHANGED.value,
                user=user,
                request=request,
                metadata={
                    "mode": "scheduled_downgrade",
                    "from_plan": current.plan.code,
                    "to_plan": target.code,
                },
            )
            return {
                "action": "downgrade_scheduled",
                "effective_at": current.current_period_end.isoformat(),
                "current_plan_code": current.plan.code,
                "pending_plan_code": target.code,
                "data_preserved": True,
            }

        # Paid upgrades must ALWAYS go through verified checkout — never instant self-activation.
        raise SubscriptionStateError(
            "Upgrading to a paid plan requires server-verified payment through checkout.",
            code="checkout_required_for_upgrade",
            status_code=402,
            details={"target_plan_code": target.code},
        )

    @transaction.atomic
    def cancel_subscription(
        self,
        *,
        user,
        at_period_end: bool = True,
        reason: str = "",
        confirmed: bool = False,
        request=None,
    ) -> Subscription:
        if not confirmed:
            raise BillingError(
                "Explicit confirmation is required to cancel a subscription.",
                code="confirmation_required",
                status_code=400,
            )

        sub = self.entitlement_service.get_latest_user_subscription(user)
        if sub is None or sub.status not in NON_TERMINAL_SUBSCRIPTION_STATUSES:
            raise SubscriptionStateError(
                "No active or open subscription was found to cancel.",
                code="no_cancellable_subscription",
            )

        now = timezone.now()
        from_status = sub.status
        cleaned_reason = (reason or "").strip()[:240]

        if (
            at_period_end
            and sub.status in {SubscriptionStatus.ACTIVE.value, SubscriptionStatus.TRIALING.value}
            and sub.current_period_end is not None
            and sub.current_period_end > now
        ):
            sub.cancel_at_period_end = True
            sub.cancel_reason = cleaned_reason
            sub.save(update_fields=["cancel_at_period_end", "cancel_reason", "updated_at"])
            self._record_subscription_event(
                subscription=sub,
                event_type=SubscriptionEventType.CANCEL_SCHEDULED.value,
                from_status=from_status,
                to_status=sub.status,
                from_plan_code=sub.plan.code,
                to_plan_code=sub.plan.code,
                reason=cleaned_reason or "Cancellation scheduled at end of period.",
                actor_user=user,
            )
            title = "Subscription cancellation scheduled"
            msg = (
                f"Your {sub.plan.name} plan will remain active until "
                f"{sub.current_period_end.strftime('%Y-%m-%d')} and will not renew."
            )
        else:
            if not is_valid_subscription_transition(from_status, SubscriptionStatus.CANCELLED.value):
                raise SubscriptionStateError(
                    f"Subscription in status '{from_status}' cannot transition to cancelled."
                )
            sub.status = SubscriptionStatus.CANCELLED.value
            sub.cancel_at_period_end = False
            sub.cancelled_at = now
            sub.cancel_reason = cleaned_reason
            sub.pending_plan = None
            sub.save(
                update_fields=[
                    "status",
                    "cancel_at_period_end",
                    "cancelled_at",
                    "cancel_reason",
                    "pending_plan",
                    "updated_at",
                ]
            )
            self._record_subscription_event(
                subscription=sub,
                event_type=SubscriptionEventType.CANCELLED.value,
                from_status=from_status,
                to_status=sub.status,
                from_plan_code=sub.plan.code,
                to_plan_code=sub.plan.code,
                reason=cleaned_reason or "Subscription cancelled immediately.",
                actor_user=user,
            )
            title = "Subscription cancelled"
            msg = (
                f"Your {sub.plan.name} subscription has been cancelled. "
                "Your existing emails, drafts, and history remain preserved."
            )

        log_audit_event(
            action=AuditAction.SUBSCRIPTION_CANCELLED.value,
            user=user,
            request=request,
            metadata={
                "subscription_id": str(sub.id),
                "plan_code": sub.plan.code,
                "at_period_end": at_period_end,
                "status": sub.status,
            },
        )
        _emit_billing_notification(
            user=user,
            category="subscription",
            title=title,
            message=msg,
            severity="warning",
            metadata={"subscription_id": str(sub.id), "status": sub.status},
        )
        return sub

    @transaction.atomic
    def resume_subscription(self, *, user, request=None) -> Subscription:
        sub = self.entitlement_service.get_latest_user_subscription(user)
        if sub is None or sub.status not in {
            SubscriptionStatus.ACTIVE.value,
            SubscriptionStatus.TRIALING.value,
        }:
            raise SubscriptionStateError(
                "Only an active or trialing subscription with a pending cancellation or downgrade can be resumed.",
                code="subscription_not_resumable",
            )
        if not sub.cancel_at_period_end and sub.pending_plan_id is None:
            raise SubscriptionStateError(
                "Your subscription is already active without a scheduled cancellation or downgrade.",
                code="subscription_already_active",
            )

        sub.cancel_at_period_end = False
        sub.pending_plan = None
        sub.save(update_fields=["cancel_at_period_end", "pending_plan", "updated_at"])
        self._record_subscription_event(
            subscription=sub,
            event_type=SubscriptionEventType.RESUMED.value,
            from_status=sub.status,
            to_status=sub.status,
            from_plan_code=sub.plan.code,
            to_plan_code=sub.plan.code,
            reason="User resumed subscription before period end.",
            actor_user=user,
        )
        log_audit_event(
            action=AuditAction.SUBSCRIPTION_RESUMED.value,
            user=user,
            request=request,
            metadata={"subscription_id": str(sub.id), "plan_code": sub.plan.code},
        )
        _emit_billing_notification(
            user=user,
            category="subscription",
            title="Subscription resumed",
            message=f"Your {sub.plan.name} subscription renewal has been restored.",
            severity="success",
            metadata={"subscription_id": str(sub.id)},
        )
        return sub

    def process_webhook(
        self,
        *,
        provider_name: str,
        raw_body: bytes,
        signature_header: str,
        request=None,
    ) -> dict:
        normalized_provider = (provider_name or "").strip().lower()
        provider = get_payment_provider(normalized_provider)
        if provider is None or not provider.is_webhook_configured():
            raise PaymentProviderNotConfiguredError(
                "Payment webhook receiver is not configured for this provider.",
                code="webhook_not_configured",
            )

        payload_hash = hashlib.sha256(raw_body or b"").hexdigest()
        tolerance = int(getattr(settings, "STRIPE_WEBHOOK_TOLERANCE_SECONDS", 300))

        is_valid = provider.verify_webhook_signature(
            raw_body=raw_body,
            signature_header=signature_header,
            tolerance_seconds=tolerance,
        )
        if not is_valid:
            PaymentWebhookEvent.objects.create(
                provider=normalized_provider,
                event_id=f"rejected-{uuid.uuid4().hex[:20]}",
                event_type="invalid_signature",
                signature_valid=False,
                processing_status=WebhookProcessingStatus.REJECTED_SIGNATURE.value,
                payload_sha256=payload_hash,
                safe_summary={"reason": "signature_verification_failed"},
                error_message="Cryptographic webhook signature verification failed.",
            )
            raise InvalidWebhookSignatureError("Invalid payment webhook signature.")

        parsed = provider.parse_webhook_event(raw_body=raw_body)
        if not parsed.event_id:
            raise PaymentVerificationError("Webhook payload is missing an event identifier.")

        with transaction.atomic():
            existing_event = (
                PaymentWebhookEvent.objects.select_for_update()
                .filter(provider=normalized_provider, event_id=parsed.event_id)
                .first()
            )
            if existing_event is not None:
                return {
                    "status": WebhookProcessingStatus.IGNORED_DUPLICATE.value,
                    "event_id": parsed.event_id,
                    "event_type": parsed.event_type,
                }

            try:
                webhook_record = PaymentWebhookEvent.objects.create(
                    provider=normalized_provider,
                    event_id=parsed.event_id,
                    event_type=parsed.event_type,
                    event_timestamp=parsed.event_timestamp,
                    signature_valid=True,
                    processing_status=WebhookProcessingStatus.RECEIVED.value,
                    payload_sha256=payload_hash,
                    safe_summary=parsed.safe_summary,
                )
            except IntegrityError:
                return {
                    "status": WebhookProcessingStatus.IGNORED_DUPLICATE.value,
                    "event_id": parsed.event_id,
                    "event_type": parsed.event_type,
                }

            tx = self._resolve_webhook_transaction(parsed)
            sub = self._resolve_webhook_subscription(parsed, tx)
            if tx is not None:
                webhook_record.related_transaction = tx

            if sub is not None and is_stale_webhook_event(sub.last_webhook_event_at, parsed.event_timestamp):
                webhook_record.processing_status = WebhookProcessingStatus.IGNORED_STALE.value
                webhook_record.processed_at = timezone.now()
                webhook_record.save(
                    update_fields=["related_transaction", "processing_status", "processed_at", "updated_at"]
                )
                return {
                    "status": WebhookProcessingStatus.IGNORED_STALE.value,
                    "event_id": parsed.event_id,
                    "event_type": parsed.event_type,
                }

            now = timezone.now()
            outcome = "no_op"

            if parsed.payment_status == "succeeded":
                outcome = self._handle_verified_payment_succeeded(
                    parsed=parsed, tx=tx, sub=sub, now=now, request=request
                )
            elif parsed.payment_status == "failed":
                outcome = self._handle_verified_payment_failed(
                    parsed=parsed, tx=tx, sub=sub, now=now, request=request
                )
            elif parsed.payment_status == "refunded":
                outcome = self._handle_verified_payment_refunded(
                    parsed=parsed, tx=tx, sub=sub, now=now, request=request
                )
            elif parsed.payment_status == "cancelled":
                outcome = self._handle_verified_subscription_cancelled(
                    parsed=parsed, sub=sub, now=now, request=request
                )

            if sub is not None and parsed.event_timestamp is not None:
                sub.last_webhook_event_at = parsed.event_timestamp
                sub.save(update_fields=["last_webhook_event_at", "updated_at"])

            webhook_record.processing_status = WebhookProcessingStatus.PROCESSED.value
            webhook_record.processed_at = now
            webhook_record.save(
                update_fields=["related_transaction", "processing_status", "processed_at", "updated_at"]
            )

            return {
                "status": WebhookProcessingStatus.PROCESSED.value,
                "event_id": parsed.event_id,
                "event_type": parsed.event_type,
                "outcome": outcome,
            }

    def _resolve_webhook_transaction(self, parsed) -> PaymentTransaction | None:
        if parsed.transaction_reference:
            try:
                tx_uuid = uuid.UUID(str(parsed.transaction_reference))
                tx = PaymentTransaction.objects.select_related("user", "plan", "subscription").filter(
                    id=tx_uuid
                ).first()
                if tx is not None:
                    return tx
            except ValueError:
                pass
        if parsed.provider_payment_id:
            tx = PaymentTransaction.objects.select_related("user", "plan", "subscription").filter(
                provider_payment_id=parsed.provider_payment_id
            ).first()
            if tx is not None:
                return tx
        session_id = str(parsed.safe_summary.get("session_id", "") or "")
        if session_id:
            return PaymentTransaction.objects.select_related("user", "plan", "subscription").filter(
                provider_checkout_session_id=session_id
            ).first()
        return None

    def _resolve_webhook_subscription(self, parsed, tx: PaymentTransaction | None) -> Subscription | None:
        if tx is not None and tx.subscription is not None:
            return tx.subscription
        if parsed.provider_subscription_id:
            sub = Subscription.objects.select_related("user", "plan").filter(
                provider_subscription_id=parsed.provider_subscription_id
            ).first()
            if sub is not None:
                return sub
        if tx is not None:
            return self.entitlement_service.get_latest_user_subscription(tx.user)
        return None

    def _handle_verified_payment_succeeded(self, *, parsed, tx, sub, now, request=None) -> str:
        if tx is None:
            raise PaymentVerificationError(
                "Webhook succeeded event does not match any server-initiated payment transaction.",
                code="transaction_not_found",
            )

        if parsed.amount is None or parsed.amount != tx.amount:
            raise PaymentVerificationError(
                "Webhook payment amount does not match the expected server transaction amount.",
                code="amount_mismatch",
            )
        if parsed.currency and parsed.currency.upper() != tx.currency.upper():
            raise PaymentVerificationError(
                "Webhook payment currency does not match the expected transaction currency.",
                code="currency_mismatch",
            )

        tx.status = PaymentTransactionStatus.SUCCEEDED.value
        tx.signature_verified = True
        tx.amount_verified = True
        tx.verified_at = now
        if parsed.provider_payment_id:
            tx.provider_payment_id = parsed.provider_payment_id[:160]
        tx.save(
            update_fields=[
                "status",
                "signature_verified",
                "amount_verified",
                "verified_at",
                "provider_payment_id",
                "updated_at",
            ]
        )

        period_end = now + _period_duration_for_interval(tx.plan.billing_interval)
        if sub is None:
            sub = Subscription.objects.create(
                user=tx.user,
                plan=tx.plan,
                status=SubscriptionStatus.ACTIVE.value,
                billing_interval=tx.plan.billing_interval,
                current_period_start=now,
                current_period_end=period_end,
                provider=tx.provider,
                provider_subscription_id=parsed.provider_subscription_id[:160],
                provider_customer_id=parsed.provider_customer_id[:160],
            )
            tx.subscription = sub
            tx.save(update_fields=["subscription", "updated_at"])
            from_status = ""
            from_plan = ""
            event_type = SubscriptionEventType.ACTIVATED.value
        else:
            from_status = sub.status
            from_plan = sub.plan.code
            sub.plan = tx.plan
            sub.pending_plan = None
            sub.status = SubscriptionStatus.ACTIVE.value
            sub.billing_interval = tx.plan.billing_interval
            sub.current_period_start = now
            sub.current_period_end = period_end
            sub.grace_period_end = None
            sub.cancel_at_period_end = False
            sub.cancelled_at = None
            if parsed.provider_subscription_id:
                sub.provider_subscription_id = parsed.provider_subscription_id[:160]
            if parsed.provider_customer_id:
                sub.provider_customer_id = parsed.provider_customer_id[:160]
            sub.save()
            event_type = (
                SubscriptionEventType.UPGRADED.value
                if from_plan and from_plan != tx.plan.code
                else SubscriptionEventType.ACTIVATED.value
            )

        self._record_subscription_event(
            subscription=sub,
            event_type=event_type,
            from_status=from_status,
            to_status=sub.status,
            from_plan_code=from_plan,
            to_plan_code=tx.plan.code,
            reason=f"Verified payment via {tx.provider} webhook ({parsed.event_id}).",
            metadata={"transaction_id": str(tx.id), "event_id": parsed.event_id},
        )

        # Generate verified invoice strictly once per succeeded PaymentTransaction
        invoice, created = Invoice.objects.get_or_create(
            transaction=tx,
            defaults={
                "invoice_number": Invoice.generate_invoice_number(now),
                "user": tx.user,
                "subscription": sub,
                "plan_name_snapshot": tx.plan.name,
                "billing_interval_snapshot": tx.plan.billing_interval,
                "subtotal_amount": tx.amount,
                "tax_amount": None,
                "total_amount": tx.amount,
                "currency": tx.currency,
                "status": InvoiceStatus.PAID.value,
                "issued_at": now,
                "period_start": sub.current_period_start,
                "period_end": sub.current_period_end,
                "tax_disclosure": DEFAULT_TAX_DISCLOSURE,
                "line_items": [
                    {
                        "description": f"MailGenius AI {tx.plan.name} ({tx.plan.billing_interval})",
                        "quantity": 1,
                        "unit_amount": str(tx.amount),
                        "total_amount": str(tx.amount),
                        "currency": tx.currency,
                    }
                ],
            },
        )

        log_audit_event(
            action=AuditAction.PAYMENT_VERIFIED.value,
            user=tx.user,
            request=request,
            metadata={
                "transaction_id": str(tx.id),
                "invoice_number": invoice.invoice_number,
                "amount": str(tx.amount),
                "currency": tx.currency,
                "plan_code": tx.plan.code,
            },
        )
        if created:
            log_audit_event(
                action=AuditAction.INVOICE_GENERATED.value,
                user=tx.user,
                request=request,
                metadata={"invoice_id": str(invoice.id), "invoice_number": invoice.invoice_number},
            )
        _emit_billing_notification(
            user=tx.user,
            category="payment",
            title="Payment confirmed & subscription active",
            message=(
                f"Your {tx.plan.name} subscription is now active. "
                f"Receipt {invoice.invoice_number} ({tx.amount} {tx.currency}) is ready in Billing."
            ),
            severity="success",
            metadata={"invoice_id": str(invoice.id), "subscription_id": str(sub.id)},
            dedupe_key=f"payment-verified-{tx.id}",
        )
        return "payment_verified_and_activated"

    def _handle_verified_payment_failed(self, *, parsed, tx, sub, now, request=None) -> str:
        target_user = tx.user if tx is not None else (sub.user if sub is not None else None)
        if tx is not None:
            tx.status = PaymentTransactionStatus.FAILED.value
            tx.failure_code = (parsed.failure_code or "payment_failed")[:64]
            tx.failure_message = (parsed.failure_message or "Payment was declined by provider.")[:300]
            tx.save(update_fields=["status", "failure_code", "failure_message", "updated_at"])

        if sub is not None and sub.status in {
            SubscriptionStatus.ACTIVE.value,
            SubscriptionStatus.TRIALING.value,
        }:
            from_status = sub.status
            sub.status = SubscriptionStatus.PAST_DUE.value
            grace_days = int(getattr(sub.plan, "grace_period_days", 0) or 0)
            if grace_days > 0:
                sub.grace_period_end = now + timedelta(days=grace_days)
            sub.save(update_fields=["status", "grace_period_end", "updated_at"])
            self._record_subscription_event(
                subscription=sub,
                event_type=SubscriptionEventType.PAYMENT_FAILED.value,
                from_status=from_status,
                to_status=sub.status,
                from_plan_code=sub.plan.code,
                to_plan_code=sub.plan.code,
                reason=parsed.failure_message or "Provider reported payment failure.",
                metadata={"event_id": parsed.event_id},
            )

        if target_user is not None:
            log_audit_event(
                action=AuditAction.PAYMENT_FAILED.value,
                user=target_user,
                request=request,
                metadata={
                    "event_id": parsed.event_id,
                    "failure_code": parsed.failure_code,
                    "transaction_id": str(tx.id) if tx else "",
                },
            )
            _emit_billing_notification(
                user=target_user,
                category="payment",
                title="Payment failed — action required",
                message=(
                    "We could not verify your recent subscription payment. "
                    "Please review your billing status to prevent interruption."
                ),
                severity="error",
                metadata={"event_id": parsed.event_id},
                dedupe_key=f"payment-failed-{parsed.event_id}",
            )
        return "payment_failure_recorded"

    def _handle_verified_payment_refunded(self, *, parsed, tx, sub, now, request=None) -> str:
        if tx is not None:
            tx.status = PaymentTransactionStatus.REFUNDED.value
            tx.save(update_fields=["status", "updated_at"])
            invoice = Invoice.objects.filter(transaction=tx).first()
            if invoice is not None:
                invoice.status = InvoiceStatus.REFUNDED.value
                invoice.save(update_fields=["status", "updated_at"])
            _emit_billing_notification(
                user=tx.user,
                category="billing",
                title="Payment refunded",
                message=f"A refund of {tx.amount} {tx.currency} has been recorded on your billing ledger.",
                severity="info",
                metadata={"transaction_id": str(tx.id)},
                dedupe_key=f"payment-refunded-{parsed.event_id}",
            )
        return "refund_recorded"

    def _handle_verified_subscription_cancelled(self, *, parsed, sub, now, request=None) -> str:
        if sub is None:
            return "no_matching_subscription"
        from_status = sub.status
        sub.status = SubscriptionStatus.CANCELLED.value
        sub.cancelled_at = now
        sub.cancel_at_period_end = False
        sub.save(update_fields=["status", "cancelled_at", "cancel_at_period_end", "updated_at"])
        self._record_subscription_event(
            subscription=sub,
            event_type=SubscriptionEventType.CANCELLED.value,
            from_status=from_status,
            to_status=sub.status,
            from_plan_code=sub.plan.code,
            to_plan_code=sub.plan.code,
            reason=f"Provider webhook cancelled subscription ({parsed.event_id}).",
        )
        log_audit_event(
            action=AuditAction.SUBSCRIPTION_CANCELLED.value,
            user=sub.user,
            request=request,
            metadata={"subscription_id": str(sub.id), "event_id": parsed.event_id},
        )
        _emit_billing_notification(
            user=sub.user,
            category="subscription",
            title="Subscription ended",
            message=f"Your {sub.plan.name} subscription has ended. Your account remains on Free access.",
            severity="warning",
            metadata={"subscription_id": str(sub.id)},
            dedupe_key=f"sub-cancelled-{parsed.event_id}",
        )
        return "subscription_cancelled"

    @staticmethod
    def render_invoice_text_receipt(invoice: Invoice) -> str:
        lines = [
            "MAILGENIUS AI — VERIFIED BILLING RECEIPT",
            "=" * 48,
            f"Invoice Number : {invoice.invoice_number}",
            f"Status         : {invoice.status.upper()}",
            f"Issued At (UTC): {invoice.issued_at.strftime('%Y-%m-%d %H:%M:%S UTC')}",
            f"Account Email  : {invoice.user.email}",
            f"Plan           : {invoice.plan_name_snapshot} ({invoice.billing_interval_snapshot})",
        ]
        if invoice.period_start and invoice.period_end:
            lines.append(
                f"Billing Period : {invoice.period_start.strftime('%Y-%m-%d')} to {invoice.period_end.strftime('%Y-%m-%d')}"
            )
        lines.extend(
            [
                "-" * 48,
                f"Subtotal       : {invoice.subtotal_amount} {invoice.currency}",
                f"Tax            : {invoice.tax_amount if invoice.tax_amount is not None else 'Not configured'}",
                f"Total Paid     : {invoice.total_amount} {invoice.currency}",
                "-" * 48,
                f"Payment Ref    : {invoice.transaction_id}",
                f"Disclosure     : {invoice.tax_disclosure}",
            ]
        )
        return "\n".join(lines) + "\n"
