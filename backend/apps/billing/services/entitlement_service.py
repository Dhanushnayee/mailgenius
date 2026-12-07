"""Centralized backend entitlement service consulted across MailGenius AI modules (Phase 19)."""

from __future__ import annotations

from django.db.models import Sum
from django.utils import timezone

from apps.billing.constants import INITIAL_PLAN_CONFIGS, NON_TERMINAL_SUBSCRIPTION_STATUSES
from apps.billing.entitlement_rules import (
    EffectiveEntitlementResult,
    PlanEntitlementSpec,
    evaluate_limit_check,
    resolve_effective_entitlements,
)
from apps.billing.exceptions import EntitlementDeniedError, PlanLimitExceededError
from apps.billing.models import Subscription, SubscriptionPlan


def _plan_to_spec(plan: SubscriptionPlan | None) -> PlanEntitlementSpec | None:
    if plan is None:
        return None
    return PlanEntitlementSpec(
        code=plan.code,
        name=plan.name,
        billing_interval=plan.billing_interval,
        is_default_free=bool(plan.is_default_free),
        features=plan.features if isinstance(plan.features, dict) else {},
        limits=plan.limits if isinstance(plan.limits, dict) else {},
    )


def ensure_default_plans_seeded() -> list[SubscriptionPlan]:
    """Idempotently ensure the initial configurable plan records exist in PostgreSQL."""
    created_or_existing = []
    for cfg in INITIAL_PLAN_CONFIGS:
        plan, _ = SubscriptionPlan.objects.get_or_create(
            code=cfg["code"],
            defaults={
                "name": cfg["name"],
                "description": cfg["description"],
                "billing_interval": cfg["billing_interval"],
                "price_amount": cfg["price_amount"],
                "currency": cfg["currency"],
                "is_active": cfg["is_active"],
                "is_public": cfg["is_public"],
                "is_default_free": cfg["is_default_free"],
                "is_initial_seed_config": cfg["is_initial_seed_config"],
                "display_order": cfg["display_order"],
                "trial_days": cfg["trial_days"],
                "grace_period_days": cfg["grace_period_days"],
                "features": dict(cfg["features"]),
                "limits": dict(cfg["limits"]),
            },
        )
        created_or_existing.append(plan)
    return created_or_existing


class EntitlementService:
    """Single source of truth for subscription-based feature access and usage caps."""

    def get_default_free_plan(self) -> SubscriptionPlan | None:
        return (
            SubscriptionPlan.objects.filter(is_default_free=True, is_active=True)
            .order_by("display_order")
            .first()
        )

    def get_latest_user_subscription(self, user) -> Subscription | None:
        if user is None or not getattr(user, "is_authenticated", False):
            return None
        open_sub = (
            Subscription.objects.select_related("plan", "pending_plan")
            .filter(user=user, status__in=NON_TERMINAL_SUBSCRIPTION_STATUSES)
            .order_by("-created_at")
            .first()
        )
        if open_sub is not None:
            return open_sub
        return (
            Subscription.objects.select_related("plan", "pending_plan")
            .filter(user=user)
            .order_by("-created_at")
            .first()
        )

    def get_effective_entitlements(self, user) -> EffectiveEntitlementResult:
        """Resolve effective features and usage caps for `user`."""
        is_active = bool(getattr(user, "is_active", False))
        is_suspended = bool(getattr(user, "suspended_at", None) is not None)

        sub = self.get_latest_user_subscription(user)
        free_plan = self.get_default_free_plan()

        return resolve_effective_entitlements(
            is_user_active=is_active,
            is_user_suspended=is_suspended,
            subscription_status=sub.status if sub else None,
            plan_spec=_plan_to_spec(sub.plan) if sub else None,
            current_period_end=sub.current_period_end if sub else None,
            trial_end=sub.trial_end if sub else None,
            grace_period_end=sub.grace_period_end if sub else None,
            free_plan_spec=_plan_to_spec(free_plan),
            now=timezone.now(),
        )

    def check_feature_access(self, user, feature_key: str) -> EffectiveEntitlementResult:
        """Raise EntitlementDeniedError if `feature_key` is unavailable for `user`."""
        entitlements = self.get_effective_entitlements(user)
        if entitlements.account_suspended:
            raise EntitlementDeniedError(
                "Your account is currently suspended.",
                code="account_suspended",
                details={"feature": feature_key, "plan_code": entitlements.effective_plan_code},
            )
        if not entitlements.features.get(feature_key, False):
            raise EntitlementDeniedError(
                f"The '{feature_key.replace('_', ' ')}' feature is not included in your "
                f"current {entitlements.effective_plan_name} plan.",
                code="feature_not_entitled",
                details={
                    "feature": feature_key,
                    "plan_code": entitlements.effective_plan_code,
                    "plan_name": entitlements.effective_plan_name,
                },
            )
        return entitlements

    def check_usage_limit(
        self,
        user,
        *,
        limit_key: str,
        current_usage: int,
        increment: int = 1,
    ) -> dict:
        """Enforce numeric plan limit without ever deleting existing user data."""
        entitlements = self.get_effective_entitlements(user)
        allowed, details = evaluate_limit_check(
            entitlements=entitlements,
            limit_key=limit_key,
            current_usage=current_usage,
            increment=increment,
        )
        if not allowed:
            if details.get("code") == "account_suspended":
                raise EntitlementDeniedError(details["message"], code="account_suspended", details=details)
            raise PlanLimitExceededError(details["message"], code="plan_limit_exceeded", details=details)
        return details

    def enforce_feature_if_plans_seeded(self, user, feature_key: str) -> EffectiveEntitlementResult | None:
        """Enforce a plan feature flag whenever subscription plans are seeded in the database.

        Preserves backward compatibility for isolated unit tests that do not seed billing tables,
        while enforcing entitlements authoritatively in seeded development and production environments.
        """
        if user is None or not getattr(user, "is_authenticated", False):
            return None
        if not SubscriptionPlan.objects.exists():
            return None
        return self.check_feature_access(user, feature_key)

    def enforce_limit_if_plans_seeded(
        self,
        user,
        *,
        limit_key: str,
        current_usage: int,
        increment: int = 1,
    ) -> dict | None:
        """Enforce a numeric usage cap whenever subscription plans are seeded."""
        if user is None or not getattr(user, "is_authenticated", False):
            return None
        if not SubscriptionPlan.objects.exists():
            return None
        return self.check_usage_limit(
            user,
            limit_key=limit_key,
            current_usage=current_usage,
            increment=increment,
        )

    def get_current_storage_bytes(self, user) -> int:
        """Return total private storage consumption in bytes strictly scoped to `user`."""
        from apps.document_ai.models import AIDocument, ResumeDocument
        from apps.emails.models import EmailAttachment
        from apps.gmail.models import GmailOutgoingAttachment

        draft_att_bytes = EmailAttachment.objects.filter(user=user).aggregate(total=Sum("file_size")).get("total") or 0
        gmail_att_bytes = GmailOutgoingAttachment.objects.filter(user=user).aggregate(total=Sum("file_size")).get("total") or 0
        doc_bytes = AIDocument.objects.filter(user=user).aggregate(total=Sum("file_size")).get("total") or 0
        resume_bytes = ResumeDocument.objects.filter(user=user).aggregate(total=Sum("file_size")).get("total") or 0
        return int(draft_att_bytes + gmail_att_bytes + doc_bytes + resume_bytes)

    def enforce_storage_if_plans_seeded(self, user, *, additional_bytes: int = 0) -> dict | None:
        """Enforce the user's effective `storage_mb` cap without deleting existing files."""
        if user is None or not getattr(user, "is_authenticated", False):
            return None
        if not SubscriptionPlan.objects.exists():
            return None
        entitlements = self.get_effective_entitlements(user)
        if entitlements.account_suspended:
            raise EntitlementDeniedError(
                "Your account is currently suspended.",
                code="account_suspended",
                details={"limit_key": "storage_mb", "plan_code": entitlements.effective_plan_code},
            )
        limit_mb = int(entitlements.limits.get("storage_mb", 0))
        current_bytes = self.get_current_storage_bytes(user)
        projected_bytes = current_bytes + max(0, int(additional_bytes or 0))
        limit_bytes = limit_mb * 1024 * 1024
        if limit_mb <= 0 or projected_bytes > limit_bytes:
            current_mb = round(current_bytes / (1024 * 1024), 2)
            raise PlanLimitExceededError(
                f"Your current {entitlements.effective_plan_name} plan allows up to {limit_mb} MB "
                f"of private file storage (currently using {current_mb} MB). "
                "Existing files are preserved; upgrade your plan or delete unused files to upload more.",
                code="plan_limit_exceeded",
                details={
                    "limit_key": "storage_mb",
                    "limit": limit_mb,
                    "current_usage_mb": current_mb,
                    "current_usage_bytes": current_bytes,
                    "additional_bytes": max(0, int(additional_bytes or 0)),
                    "plan_code": entitlements.effective_plan_code,
                    "plan_name": entitlements.effective_plan_name,
                    "existing_data_preserved": True,
                },
            )
        return {
            "limit_key": "storage_mb",
            "limit": limit_mb,
            "current_usage_bytes": current_bytes,
            "remaining_bytes": max(0, limit_bytes - projected_bytes),
            "plan_code": entitlements.effective_plan_code,
        }

    def get_current_usage_snapshot(self, user) -> dict:
        """Compute verified current resource consumption strictly scoped to `user`."""
        now = timezone.now()
        today = now.date()
        month_start = today.replace(day=1)

        from apps.ai_engine.models import AIUsage
        from apps.automation.constants import ACTIVE_FOLLOWUP_STATUSES, ScheduledEmailStatus
        from apps.automation.models import EmailAutomation, FollowUp, ScheduledEmail
        from apps.document_ai.models import AIDocument, ResumeDocument
        from apps.emails.models import EmailAttachment
        from apps.gmail.models import GmailOutgoingAttachment

        ai_today = (
            AIUsage.objects.filter(user=user, usage_date=today)
            .aggregate(total=Sum("request_count"))
            .get("total")
            or 0
        )
        ai_month_agg = AIUsage.objects.filter(user=user, usage_date__gte=month_start).aggregate(
            requests=Sum("request_count"),
            tokens=Sum("total_tokens"),
        )
        active_scheduled = ScheduledEmail.objects.filter(
            user=user,
            status__in=[ScheduledEmailStatus.SCHEDULED.value, ScheduledEmailStatus.PROCESSING.value],
        ).count()
        active_followups = FollowUp.objects.filter(
            user=user,
            status__in=list(ACTIVE_FOLLOWUP_STATUSES),
        ).count()
        active_automations = EmailAutomation.objects.filter(
            user=user,
            is_enabled=True,
            is_paused=False,
        ).count()
        doc_count = AIDocument.objects.filter(user=user).count()
        resume_count = ResumeDocument.objects.filter(user=user).count()

        draft_att_bytes = EmailAttachment.objects.filter(user=user).aggregate(total=Sum("file_size")).get("total") or 0
        gmail_att_bytes = GmailOutgoingAttachment.objects.filter(user=user).aggregate(total=Sum("file_size")).get("total") or 0
        doc_bytes = AIDocument.objects.filter(user=user).aggregate(total=Sum("file_size")).get("total") or 0
        resume_bytes = ResumeDocument.objects.filter(user=user).aggregate(total=Sum("file_size")).get("total") or 0
        total_storage_bytes = int(draft_att_bytes + gmail_att_bytes + doc_bytes + resume_bytes)

        return {
            "ai_daily_requests": int(ai_today),
            "ai_monthly_requests": int(ai_month_agg["requests"] or 0),
            "ai_monthly_tokens": ai_month_agg["tokens"],  # None if provider didn't report tokens
            "active_scheduled_emails": int(active_scheduled),
            "active_followups": int(active_followups),
            "active_automations": int(active_automations),
            "document_ai_documents": int(doc_count),
            "resume_ai_resumes": int(resume_count),
            "storage_bytes": total_storage_bytes,
            "storage_mb": round(total_storage_bytes / (1024 * 1024), 2),
        }
