"""Platform Administrator Dashboard, User Governance, Audit & Health Service (Phase 19 Module B)."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
import logging

from django.conf import settings
from django.core.files.storage import default_storage
from django.db import connection, transaction
from django.db.models import Count, Q, Sum
from django.utils import timezone

from apps.accounts.constants import AuditAction, UserRole
from apps.accounts.models import User
from apps.accounts.profile_models import AccountAuditLog
from apps.accounts.services.audit_service import record_audit_event
from apps.ai_engine.constants import AIRequestStatus
from apps.ai_engine.models import AIRequest
from apps.analytics.calculations import ResolvedDateRange, compute_rate
from apps.analytics.constants import ComponentHealthStatus, SENSITIVE_AUDIT_KEYS
from apps.automation.constants import AutomationExecutionStatus, ScheduledEmailStatus
from apps.automation.models import (
    AutomationExecution,
    EmailAutomation,
    FollowUp,
    ScheduledEmail,
    ScheduledEmailAttempt,
)
from apps.billing.constants import (
    BillingInterval,
    NON_TERMINAL_SUBSCRIPTION_STATUSES,
    SubscriptionStatus,
)
from apps.billing.entitlement_rules import normalize_plan_features, normalize_plan_limits
from apps.billing.models import (
    Invoice,
    PaymentTransaction,
    Subscription,
    SubscriptionPlan,
)
from apps.billing.providers.registry import get_payment_provider_status
from apps.billing.services.entitlement_service import ensure_default_plans_seeded
from apps.gmail.constants import EmailSendStatus
from apps.gmail.models import EmailSendAttempt
from apps.integrations.constants import ConnectionStatus
from apps.integrations.models import GoogleAccountConnection

logger = logging.getLogger(__name__)


class AdminActionError(Exception):
    def __init__(self, message: str, *, code: str = "admin_action_error", status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code


def _extract_request_meta(request) -> tuple[str | None, str]:
    if request is None:
        return None, ""
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    ip_address = forwarded.split(",")[0].strip() if forwarded else request.META.get("REMOTE_ADDR")
    user_agent = str(request.META.get("HTTP_USER_AGENT", "") or "")
    return ip_address, user_agent


def _safe_int(value, *, default: int, minimum: int = 1, maximum: int = 100) -> int:
    try:
        parsed = int(value if value not in (None, "") else default)
    except (TypeError, ValueError):
        parsed = default
    return min(max(parsed, minimum), maximum)


def _safe_iso_date(raw: str | None) -> date | None:
    if not raw or not str(raw).strip():
        return None
    try:
        return date.fromisoformat(str(raw).strip())
    except ValueError:
        return None


def _is_sensitive_key(key: str) -> bool:
    lowered = str(key).lower()
    if lowered in SENSITIVE_AUDIT_KEYS:
        return True
    return any(
        needle in lowered
        for needle in ("password", "secret", "token", "api_key", "apikey", "authorization", "cookie")
    )


def _redact_value(value, *, depth: int = 0):
    if depth > 6:
        return "[TRUNCATED]"
    if isinstance(value, dict):
        return {
            str(k): "[REDACTED]" if _is_sensitive_key(k) else _redact_value(v, depth=depth + 1)
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [_redact_value(item, depth=depth + 1) for item in value[:50]]
    return value


def _redact_audit_metadata(metadata) -> dict:
    if not isinstance(metadata, dict):
        return {}
    return _redact_value(metadata, depth=0)


def _count_active_admins(exclude_user_id=None) -> int:
    qs = User.objects.filter(
        is_active=True,
        suspended_at__isnull=True,
    ).filter(Q(role=UserRole.ADMIN.value) | Q(is_staff=True) | Q(is_superuser=True))
    if exclude_user_id is not None:
        qs = qs.exclude(id=exclude_user_id)
    return qs.count()


def _revoke_user_jwt_tokens(user) -> int:
    """Revoke all active SimpleJWT refresh tokens for a suspended account."""
    revoked = 0
    try:
        from rest_framework_simplejwt.token_blacklist.models import (
            BlacklistedToken,
            OutstandingToken,
        )

        for token in OutstandingToken.objects.filter(user=user):
            _, created = BlacklistedToken.objects.get_or_create(token=token)
            if created:
                revoked += 1
    except Exception:
        logger.warning("Could not blacklist SimpleJWT tokens for user=%s", user.id)
    return revoked


def _emit_security_notification(user, title: str, message: str, metadata: dict | None = None) -> None:
    try:
        from apps.automation.services.notification_service import create_workspace_notification

        create_workspace_notification(
            user=user,
            category="security",
            title=title,
            message=message,
            severity="warning",
            metadata=metadata or {},
            is_mandatory=True,
        )
    except Exception:
        logger.exception("Failed to emit admin security notification for user=%s", user.id)


class AdminPlatformService:
    """Backend service powering /api/v1/admin/* with strict RBAC and safety guards."""

    def get_dashboard_overview(self, date_range: ResolvedDateRange) -> dict:
        if not SubscriptionPlan.objects.exists():
            ensure_default_plans_seeded()

        start_utc, end_utc = date_range.start_utc, date_range.end_utc
        now = timezone.now()
        last_30_days = now - timedelta(days=30)

        total_users = User.objects.count()
        verified_users = User.objects.filter(is_email_verified=True).count()
        suspended_users = User.objects.filter(suspended_at__isnull=False, is_active=False).count()
        active_users_30d = User.objects.filter(is_active=True, last_login__gte=last_30_days).count()
        new_signups_period = User.objects.filter(
            created_at__gte=start_utc, created_at__lt=end_utc
        ).count()

        sub_qs = Subscription.objects.select_related("plan").filter(
            status__in=NON_TERMINAL_SUBSCRIPTION_STATUSES
        )
        paid_active_subs = sub_qs.filter(
            status__in=[SubscriptionStatus.ACTIVE.value, SubscriptionStatus.TRIALING.value],
            plan__is_default_free=False,
        ).count()
        free_subs = max(0, total_users - paid_active_subs)

        plan_distribution_rows = (
            sub_qs.values("plan__code", "plan__name")
            .annotate(count=Count("id"))
            .order_by("-count")
        )
        plan_distribution = [
            {"plan_code": r["plan__code"], "plan_name": r["plan__name"], "count": r["count"]}
            for r in plan_distribution_rows
        ]

        ai_qs = AIRequest.objects.filter(created_at__gte=start_utc, created_at__lt=end_utc)
        ai_total = ai_qs.count()
        ai_success = ai_qs.filter(request_status=AIRequestStatus.SUCCEEDED.value).count()
        ai_failed = max(0, ai_total - ai_success)

        send_qs = EmailSendAttempt.objects.filter(created_at__gte=start_utc, created_at__lt=end_utc)
        emails_sent = send_qs.filter(status=EmailSendStatus.SENT).count()
        emails_failed = send_qs.filter(status=EmailSendStatus.FAILED).count()

        sched_qs = ScheduledEmail.objects.filter(created_at__gte=start_utc, created_at__lt=end_utc)
        sched_total = sched_qs.count()
        sched_failed = sched_qs.filter(status=ScheduledEmailStatus.FAILED.value).count()

        auto_qs = AutomationExecution.objects.filter(started_at__gte=start_utc, started_at__lt=end_utc)
        auto_total = auto_qs.count()
        auto_failed = auto_qs.filter(status=AutomationExecutionStatus.FAILED.value).count()

        gmail_connected = GoogleAccountConnection.objects.filter(
            is_active=True, connection_status=ConnectionStatus.CONNECTED
        ).count()

        verified_revenue = (
            Invoice.objects.filter(
                issued_at__gte=start_utc,
                issued_at__lt=end_utc,
                status="paid",
            )
            .aggregate(total=Sum("total_amount"))
            .get("total")
            or Decimal("0.00")
        )

        return {
            "date_range": date_range.to_dict(),
            "users": {
                "total": total_users,
                "active_last_30d": active_users_30d,
                "verified": verified_users,
                "suspended": suspended_users,
                "new_signups_period": new_signups_period,
            },
            "subscriptions": {
                "paid_active": paid_active_subs,
                "free_or_unassigned": free_subs,
                "plan_distribution": plan_distribution,
                "verified_revenue_period": str(verified_revenue),
                "verified_revenue_currency": "USD",
            },
            "platform_activity": {
                "ai_requests": ai_total,
                "ai_success_rate": compute_rate(ai_success, ai_total),
                "ai_failed": ai_failed,
                "emails_accepted_by_gmail": emails_sent,
                "email_send_failures": emails_failed,
                "scheduled_emails_created": sched_total,
                "scheduled_email_failures": sched_failed,
                "automation_executions": auto_total,
                "automation_failures": auto_failed,
                "active_gmail_connections": gmail_connected,
            },
            "health_summary": self.get_system_health()["overall_status"],
        }

    def list_users(
        self,
        *,
        search: str = "",
        role: str = "",
        status_filter: str = "",
        verified: str = "",
        plan_code: str = "",
        page: int = 1,
        page_size: int = 20,
    ) -> dict:
        qs = User.objects.all().order_by("-created_at")

        if search and search.strip():
            term = search.strip()
            qs = qs.filter(
                Q(email__icontains=term)
                | Q(first_name__icontains=term)
                | Q(last_name__icontains=term)
            )
        if role and role.strip():
            qs = qs.filter(role=role.strip())
        if status_filter == "active":
            qs = qs.filter(is_active=True, suspended_at__isnull=True)
        elif status_filter == "suspended":
            qs = qs.filter(is_active=False, suspended_at__isnull=False)
        elif status_filter == "inactive":
            qs = qs.filter(is_active=False, suspended_at__isnull=True)
        if verified in {"true", "1", "yes"}:
            qs = qs.filter(is_email_verified=True)
        elif verified in {"false", "0", "no"}:
            qs = qs.filter(is_email_verified=False)
        if plan_code and plan_code.strip():
            qs = qs.filter(
                subscriptions__plan__code=plan_code.strip().lower(),
                subscriptions__status__in=NON_TERMINAL_SUBSCRIPTION_STATUSES,
            ).distinct()

        safe_page = _safe_int(page, default=1, minimum=1, maximum=10000)
        safe_size = _safe_int(page_size, default=20, minimum=1, maximum=100)
        total = qs.count()
        offset = (safe_page - 1) * safe_size
        users = list(qs[offset : offset + safe_size])

        user_ids = [u.id for u in users]
        subs_by_user = {}
        for sub in (
            Subscription.objects.select_related("plan")
            .filter(user_id__in=user_ids, status__in=NON_TERMINAL_SUBSCRIPTION_STATUSES)
            .order_by("created_at")
        ):
            subs_by_user[sub.user_id] = sub

        items = []
        for u in users:
            sub = subs_by_user.get(u.id)
            items.append(
                {
                    "id": str(u.id),
                    "email": u.email,
                    "full_name": u.full_name,
                    "role": u.role,
                    "is_staff": bool(u.is_staff),
                    "is_active": bool(u.is_active),
                    "is_email_verified": bool(u.is_email_verified),
                    "account_status": u.account_status,
                    "suspended_at": u.suspended_at.isoformat() if u.suspended_at else None,
                    "suspension_reason": u.suspension_reason or "",
                    "subscription_plan_code": sub.plan.code if sub else "free",
                    "subscription_plan_name": sub.plan.name if sub else "Free",
                    "subscription_status": sub.status if sub else "free_default",
                    "last_login": u.last_login.isoformat() if u.last_login else None,
                    "created_at": u.created_at.isoformat() if u.created_at else None,
                }
            )

        return {
            "items": items,
            "pagination": {
                "page": safe_page,
                "page_size": safe_size,
                "total": total,
                "total_pages": max(1, (total + safe_size - 1) // safe_size),
            },
        }

    def get_user_detail(self, user_id) -> dict:
        u = User.objects.filter(id=user_id).first()
        if u is None:
            raise AdminActionError("User not found.", code="user_not_found", status_code=404)

        sub = (
            Subscription.objects.select_related("plan", "pending_plan")
            .filter(user=u)
            .order_by("-created_at")
            .first()
        )
        ai_requests = AIRequest.objects.filter(user=u).count()
        emails_sent = EmailSendAttempt.objects.filter(user=u, status=EmailSendStatus.SENT).count()
        scheduled_emails = ScheduledEmail.objects.filter(user=u).count()
        active_automations = EmailAutomation.objects.filter(user=u, is_enabled=True, is_paused=False).count()
        gmail_connections = GoogleAccountConnection.objects.filter(
            user=u, is_active=True, connection_status=ConnectionStatus.CONNECTED
        ).count()

        return {
            "user": {
                "id": str(u.id),
                "email": u.email,
                "full_name": u.full_name,
                "role": u.role,
                "is_staff": bool(u.is_staff),
                "is_active": bool(u.is_active),
                "is_email_verified": bool(u.is_email_verified),
                "account_status": u.account_status,
                "suspended_at": u.suspended_at.isoformat() if u.suspended_at else None,
                "suspension_reason": u.suspension_reason or "",
                "last_login": u.last_login.isoformat() if u.last_login else None,
                "created_at": u.created_at.isoformat() if u.created_at else None,
            },
            "subscription": (
                {
                    "id": str(sub.id),
                    "plan_code": sub.plan.code,
                    "plan_name": sub.plan.name,
                    "status": sub.status,
                    "current_period_end": sub.current_period_end.isoformat() if sub.current_period_end else None,
                }
                if sub
                else None
            ),
            "usage_summary": {
                "ai_requests_total": ai_requests,
                "emails_accepted_by_gmail": emails_sent,
                "scheduled_emails_total": scheduled_emails,
                "active_automations": active_automations,
                "active_gmail_connections": gmail_connections,
            },
        }

    @transaction.atomic
    def suspend_user(self, *, actor, user_id, reason: str, confirmed: bool, request=None) -> dict:
        if not confirmed:
            raise AdminActionError("Explicit confirmation is required to suspend a user.", code="confirmation_required")
        cleaned_reason = (reason or "").strip()[:300]
        if len(cleaned_reason) < 5:
            raise AdminActionError("A clear suspension reason (at least 5 characters) is required.", code="reason_required")

        target = User.objects.select_for_update().filter(id=user_id).first()
        if target is None:
            raise AdminActionError("User not found.", code="user_not_found", status_code=404)
        if str(target.id) == str(actor.id):
            raise AdminActionError("Administrators cannot suspend their own account.", code="self_lockout_blocked", status_code=409)

        target_is_admin = bool(target.role == UserRole.ADMIN.value or target.is_staff or target.is_superuser)
        if target_is_admin and _count_active_admins(exclude_user_id=target.id) < 1:
            raise AdminActionError(
                "Cannot suspend the last remaining active administrator.",
                code="last_admin_protected",
                status_code=409,
            )

        now = timezone.now()
        target.is_active = False
        target.suspended_at = now
        target.suspension_reason = cleaned_reason
        target.save(update_fields=["is_active", "suspended_at", "suspension_reason", "updated_at"])

        revoked_tokens = _revoke_user_jwt_tokens(target)

        ip_addr, ua = _extract_request_meta(request)
        record_audit_event(
            user=actor,
            action=AuditAction.ADMIN_USER_SUSPENDED.value,
            ip_address=ip_addr,
            user_agent=ua,
            metadata={
                "target_type": "user",
                "target_user_id": str(target.id),
                "target_email": target.email,
                "reason": cleaned_reason,
                "revoked_tokens": revoked_tokens,
                "result": "success",
            },
        )
        _emit_security_notification(
            target,
            title="Account suspended by administrator",
            message=f"Your MailGenius AI account was suspended. Reason: {cleaned_reason}",
            metadata={"actor_id": str(actor.id)},
        )
        return self.get_user_detail(target.id)

    @transaction.atomic
    def reactivate_user(self, *, actor, user_id, reason: str = "", request=None) -> dict:
        target = User.objects.select_for_update().filter(id=user_id).first()
        if target is None:
            raise AdminActionError("User not found.", code="user_not_found", status_code=404)

        cleaned_reason = (reason or "Administrator reactivated account.").strip()[:300]
        target.is_active = True
        target.suspended_at = None
        target.suspension_reason = ""
        target.save(update_fields=["is_active", "suspended_at", "suspension_reason", "updated_at"])

        ip_addr, ua = _extract_request_meta(request)
        record_audit_event(
            user=actor,
            action=AuditAction.ADMIN_USER_REACTIVATED.value,
            ip_address=ip_addr,
            user_agent=ua,
            metadata={
                "target_type": "user",
                "target_user_id": str(target.id),
                "target_email": target.email,
                "reason": cleaned_reason,
                "result": "success",
            },
        )
        _emit_security_notification(
            target,
            title="Account reactivated",
            message="Your MailGenius AI account has been reactivated by an administrator.",
            metadata={"actor_id": str(actor.id)},
        )
        return self.get_user_detail(target.id)

    @transaction.atomic
    def change_user_role(
        self, *, actor, user_id, new_role: str, reason: str, confirmed: bool, request=None
    ) -> dict:
        if not confirmed:
            raise AdminActionError("Explicit confirmation is required to change a user's role.", code="confirmation_required")
        valid_roles = {item.value for item in UserRole}
        cleaned_role = (new_role or "").strip().lower()
        if cleaned_role not in valid_roles:
            raise AdminActionError(f"Unsupported role '{cleaned_role}'.", code="invalid_role")

        target = User.objects.select_for_update().filter(id=user_id).first()
        if target is None:
            raise AdminActionError("User not found.", code="user_not_found", status_code=404)

        if str(target.id) == str(actor.id) and cleaned_role != UserRole.ADMIN.value:
            raise AdminActionError(
                "Administrators cannot remove their own administrator role.",
                code="self_demotion_blocked",
                status_code=409,
            )

        was_admin = bool(target.role == UserRole.ADMIN.value or target.is_staff or target.is_superuser)
        if was_admin and cleaned_role != UserRole.ADMIN.value and _count_active_admins(exclude_user_id=target.id) < 1:
            raise AdminActionError(
                "Cannot demote the last remaining active administrator.",
                code="last_admin_protected",
                status_code=409,
            )

        old_role = target.role
        target.role = cleaned_role
        if cleaned_role == UserRole.ADMIN.value:
            target.is_staff = True
        elif not target.is_superuser:
            target.is_staff = False
        target.save(update_fields=["role", "is_staff", "updated_at"])

        ip_addr, ua = _extract_request_meta(request)
        record_audit_event(
            user=actor,
            action=AuditAction.ADMIN_USER_ROLE_CHANGED.value,
            ip_address=ip_addr,
            user_agent=ua,
            metadata={
                "target_type": "user",
                "target_user_id": str(target.id),
                "target_email": target.email,
                "from_role": old_role,
                "to_role": cleaned_role,
                "reason": (reason or "").strip()[:300],
                "result": "success",
            },
        )
        _emit_security_notification(
            target,
            title="Account role updated",
            message=f"An administrator updated your account role from '{old_role}' to '{cleaned_role}'.",
            metadata={"from_role": old_role, "to_role": cleaned_role},
        )
        return self.get_user_detail(target.id)

    def list_subscriptions(self, *, status_filter: str = "", plan_code: str = "", page: int = 1, page_size: int = 25) -> dict:
        qs = Subscription.objects.select_related("user", "plan", "pending_plan").order_by("-updated_at")
        if status_filter and status_filter.strip():
            qs = qs.filter(status=status_filter.strip())
        if plan_code and plan_code.strip():
            qs = qs.filter(plan__code=plan_code.strip().lower())

        safe_page = _safe_int(page, default=1, minimum=1, maximum=10000)
        safe_size = _safe_int(page_size, default=25, minimum=1, maximum=100)
        total = qs.count()
        offset = (safe_page - 1) * safe_size
        rows = list(qs[offset : offset + safe_size])

        return {
            "items": [
                {
                    "id": str(sub.id),
                    "user_id": str(sub.user_id),
                    "user_email": sub.user.email,
                    "plan_code": sub.plan.code,
                    "plan_name": sub.plan.name,
                    "pending_plan_code": sub.pending_plan.code if sub.pending_plan else None,
                    "status": sub.status,
                    "billing_interval": sub.billing_interval,
                    "provider": sub.provider,
                    "cancel_at_period_end": bool(sub.cancel_at_period_end),
                    "current_period_start": sub.current_period_start.isoformat() if sub.current_period_start else None,
                    "current_period_end": sub.current_period_end.isoformat() if sub.current_period_end else None,
                    "grace_period_end": sub.grace_period_end.isoformat() if sub.grace_period_end else None,
                    "updated_at": sub.updated_at.isoformat() if sub.updated_at else None,
                }
                for sub in rows
            ],
            "pagination": {
                "page": safe_page,
                "page_size": safe_size,
                "total": total,
                "total_pages": max(1, (total + safe_size - 1) // safe_size),
            },
        }

    def list_all_plans(self) -> list[SubscriptionPlan]:
        if not SubscriptionPlan.objects.exists():
            ensure_default_plans_seeded()
        return list(SubscriptionPlan.objects.all().order_by("display_order", "price_amount", "code"))

    @transaction.atomic
    def upsert_plan(self, *, actor, data: dict, plan_id=None, request=None) -> SubscriptionPlan:
        if plan_id is not None:
            plan = SubscriptionPlan.objects.filter(id=plan_id).first()
            if plan is None:
                raise AdminActionError("Subscription plan not found.", code="plan_not_found", status_code=404)
            is_create = False
        else:
            code = str(data.get("code") or "").strip().lower()
            if not code:
                raise AdminActionError("Plan code is required.", code="invalid_plan")
            if SubscriptionPlan.objects.filter(code=code).exists():
                raise AdminActionError(f"Plan code '{code}' already exists.", code="duplicate_plan_code", status_code=409)
            plan = SubscriptionPlan(code=code)
            is_create = True

        if "name" in data:
            plan.name = str(data["name"]).strip()[:80]
        if "description" in data:
            plan.description = str(data["description"]).strip()[:600]
        if "billing_interval" in data:
            interval = str(data["billing_interval"]).strip().lower()
            if interval not in {i.value for i in BillingInterval}:
                raise AdminActionError("Invalid billing_interval.", code="invalid_plan")
            plan.billing_interval = interval
        if "price_amount" in data:
            try:
                price = Decimal(str(data["price_amount"]))
            except (InvalidOperation, ValueError) as exc:
                raise AdminActionError("price_amount must be a valid decimal.", code="invalid_plan") from exc
            if price < Decimal("0.00"):
                raise AdminActionError("price_amount cannot be negative.", code="invalid_plan")
            plan.price_amount = price
            if price > Decimal("0.00"):
                plan.is_initial_seed_config = False
        if "currency" in data:
            plan.currency = str(data["currency"]).strip().upper()[:8] or "USD"
        if "is_active" in data:
            plan.is_active = bool(data["is_active"])
        if "is_public" in data:
            plan.is_public = bool(data["is_public"])
        if "display_order" in data:
            plan.display_order = max(0, int(data["display_order"]))
        if "trial_days" in data:
            plan.trial_days = max(0, int(data["trial_days"]))
        if "grace_period_days" in data:
            plan.grace_period_days = max(0, int(data["grace_period_days"]))
        if "features" in data and isinstance(data["features"], dict):
            plan.features = normalize_plan_features(data["features"])
        if "limits" in data and isinstance(data["limits"], dict):
            plan.limits = normalize_plan_limits(data["limits"])

        plan.save()
        ip_addr, ua = _extract_request_meta(request)
        record_audit_event(
            user=actor,
            action=(AuditAction.ADMIN_PLAN_CREATED.value if is_create else AuditAction.ADMIN_PLAN_UPDATED.value),
            ip_address=ip_addr,
            user_agent=ua,
            metadata={
                "target_type": "subscription_plan",
                "plan_id": str(plan.id),
                "plan_code": plan.code,
                "price_amount": str(plan.price_amount),
                "currency": plan.currency,
                "is_active": plan.is_active,
            },
        )
        return plan

    def get_platform_usage(self, date_range: ResolvedDateRange) -> dict:
        start_utc, end_utc = date_range.start_utc, date_range.end_utc
        ai_qs = AIRequest.objects.filter(created_at__gte=start_utc, created_at__lt=end_utc)
        by_feature = list(
            ai_qs.values("feature")
            .annotate(requests=Count("id"), tokens=Sum("total_token_count"))
            .order_by("-requests")
        )
        send_breakdown = {
            row["status"]: row["count"]
            for row in EmailSendAttempt.objects.filter(
                created_at__gte=start_utc, created_at__lt=end_utc
            )
            .values("status")
            .annotate(count=Count("id"))
        }
        sched_breakdown = {
            row["status"]: row["count"]
            for row in ScheduledEmail.objects.filter(
                created_at__gte=start_utc, created_at__lt=end_utc
            )
            .values("status")
            .annotate(count=Count("id"))
        }
        auto_breakdown = {
            row["status"]: row["count"]
            for row in AutomationExecution.objects.filter(
                started_at__gte=start_utc, started_at__lt=end_utc
            )
            .values("status")
            .annotate(count=Count("id"))
        }
        tx_breakdown = {
            row["status"]: row["count"]
            for row in PaymentTransaction.objects.filter(
                created_at__gte=start_utc, created_at__lt=end_utc
            )
            .values("status")
            .annotate(count=Count("id"))
        }

        return {
            "date_range": date_range.to_dict(),
            "ai_by_feature": [
                {
                    "feature": r["feature"],
                    "requests": int(r["requests"] or 0),
                    "tokens": r["tokens"],
                }
                for r in by_feature
            ],
            "email_sending": send_breakdown,
            "scheduled_emails": sched_breakdown,
            "automation_executions": auto_breakdown,
            "payment_transactions": tx_breakdown,
        }

    def list_audit_logs(
        self,
        *,
        actor_email: str = "",
        action: str = "",
        search: str = "",
        date_from: str = "",
        date_to: str = "",
        page: int = 1,
        page_size: int = 30,
    ) -> dict:
        qs = AccountAuditLog.objects.select_related("user").order_by("-created_at")

        if actor_email and actor_email.strip():
            qs = qs.filter(user__email__icontains=actor_email.strip())
        if action and action.strip():
            qs = qs.filter(action=action.strip())
        if search and search.strip():
            term = search.strip()
            qs = qs.filter(Q(action__icontains=term) | Q(user__email__icontains=term))
        parsed_from = _safe_iso_date(date_from)
        parsed_to = _safe_iso_date(date_to)
        if parsed_from is not None:
            qs = qs.filter(created_at__date__gte=parsed_from)
        if parsed_to is not None:
            qs = qs.filter(created_at__date__lte=parsed_to)

        safe_page = _safe_int(page, default=1, minimum=1, maximum=10000)
        safe_size = _safe_int(page_size, default=30, minimum=1, maximum=100)
        total = qs.count()
        offset = (safe_page - 1) * safe_size
        rows = list(qs[offset : offset + safe_size])

        return {
            "read_only": True,
            "items": [
                {
                    "id": str(row.id),
                    "actor_email": row.user.email if row.user else None,
                    "user_id_snapshot": str(row.user_id_snapshot),
                    "action": row.action,
                    "ip_address": row.ip_address,
                    "user_agent": (row.user_agent or "")[:160],
                    "metadata": _redact_audit_metadata(row.metadata),
                    "created_at": row.created_at.isoformat() if row.created_at else None,
                }
                for row in rows
            ],
            "pagination": {
                "page": safe_page,
                "page_size": safe_size,
                "total": total,
                "total_pages": max(1, (total + safe_size - 1) // safe_size),
            },
        }

    def get_system_health(self) -> dict:
        """Return strictly truthful, secret-free operational & configuration health."""
        now = timezone.now()
        components = []

        # 1. Backend runtime
        components.append(
            {
                "key": "backend",
                "label": "Django API Service",
                "status": ComponentHealthStatus.HEALTHY.value,
                "detail": "API runtime is responding.",
            }
        )

        # 2. Database connectivity check
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
            db_status = ComponentHealthStatus.HEALTHY.value
            db_detail = f"Database engine '{connection.vendor}' responded to SELECT 1."
        except Exception as exc:
            db_status = ComponentHealthStatus.UNHEALTHY.value
            db_detail = f"Database connectivity check failed ({type(exc).__name__})."
        components.append(
            {"key": "database", "label": "PostgreSQL Database", "status": db_status, "detail": db_detail}
        )

        # 3. Background worker & scheduler observability (truthful — never fakes running daemon)
        scheduler_enabled = bool(getattr(settings, "SCHEDULER_ENABLED", True))
        stale_claims = ScheduledEmail.objects.filter(
            status=ScheduledEmailStatus.PROCESSING.value,
            claim_expires_at__lt=now,
        ).count()
        overdue_unclaimed = ScheduledEmail.objects.filter(
            status=ScheduledEmailStatus.SCHEDULED.value,
            scheduled_for_utc__lt=now - timedelta(minutes=15),
        ).count()
        latest_attempt = ScheduledEmailAttempt.objects.order_by("-created_at").first()

        if not scheduler_enabled:
            worker_status = ComponentHealthStatus.NOT_CONFIGURED.value
            worker_detail = "SCHEDULER_ENABLED is set to False."
        elif stale_claims > 0 or overdue_unclaimed > 0:
            worker_status = ComponentHealthStatus.DEGRADED.value
            worker_detail = (
                f"{stale_claims} stale worker claim(s) and {overdue_unclaimed} overdue scheduled email(s) detected."
            )
        elif latest_attempt is not None:
            worker_status = ComponentHealthStatus.HEALTHY.value
            worker_detail = f"Last recorded worker attempt at {latest_attempt.created_at.isoformat()}."
        else:
            worker_status = ComponentHealthStatus.UNKNOWN.value
            worker_detail = (
                "No worker execution heartbeat recorded yet; run `manage.py run_automation_worker` "
                "or Celery beat to process due jobs."
            )
        components.append(
            {
                "key": "background_worker",
                "label": "Automation & Scheduling Worker",
                "status": worker_status,
                "detail": worker_detail,
            }
        )

        # 4. Gemini AI Provider configuration (never exposes GEMINI_API_KEY)
        ai_enabled = bool(getattr(settings, "AI_ENGINE_ENABLED", True))
        gemini_configured = bool(str(getattr(settings, "GEMINI_API_KEY", "") or "").strip())
        if ai_enabled and gemini_configured:
            ai_status = ComponentHealthStatus.CONFIGURED.value
            ai_detail = f"Gemini model '{getattr(settings, 'GEMINI_MODEL', 'configured')}' has server-side credentials set."
        else:
            ai_status = ComponentHealthStatus.NOT_CONFIGURED.value
            ai_detail = "GEMINI_API_KEY is not configured or AI_ENGINE_ENABLED is false."
        components.append(
            {"key": "ai_provider", "label": "Gemini AI Provider", "status": ai_status, "detail": ai_detail}
        )

        # 5. Google / Gmail OAuth configuration (never exposes client secret)
        google_client_id = bool(str(getattr(settings, "GOOGLE_CLIENT_ID", "") or "").strip())
        google_client_secret = bool(str(getattr(settings, "GOOGLE_CLIENT_SECRET", "") or "").strip())
        if google_client_id and google_client_secret:
            gmail_status = ComponentHealthStatus.CONFIGURED.value
            gmail_detail = "Google OAuth client credentials are configured."
        else:
            gmail_status = ComponentHealthStatus.NOT_CONFIGURED.value
            gmail_detail = "Google OAuth client credentials are not configured."
        components.append(
            {"key": "gmail_oauth", "label": "Google / Gmail Integration", "status": gmail_status, "detail": gmail_detail}
        )

        # 6. Email notification provider configuration
        email_provider = str(getattr(settings, "EMAIL_PROVIDER", "unconfigured") or "unconfigured").strip().lower()
        email_enabled = bool(getattr(settings, "NOTIFICATION_EMAIL_DELIVERY_ENABLED", False))
        if email_provider in {"smtp", "resend", "django_test"} and email_enabled:
            email_status = ComponentHealthStatus.CONFIGURED.value
            email_detail = f"Email notification delivery configured via '{email_provider}'."
        else:
            email_status = ComponentHealthStatus.NOT_CONFIGURED.value
            email_detail = (
                f"Email notifications are currently in-app only (EMAIL_PROVIDER='{email_provider}', "
                f"NOTIFICATION_EMAIL_DELIVERY_ENABLED={email_enabled})."
            )
        components.append(
            {
                "key": "email_notifications",
                "label": "Email Notification Delivery",
                "status": email_status,
                "detail": email_detail,
            }
        )

        # 7. Payment provider configuration (never exposes Stripe keys)
        pay = get_payment_provider_status()
        components.append(
            {
                "key": "payment_provider",
                "label": "Payment Provider",
                "status": pay["status"],
                "detail": pay["message"],
            }
        )

        # 8. Private File Storage accessibility (never exposes raw filesystem paths)
        try:
            storage_cls = default_storage.__class__.__name__
            if hasattr(default_storage, "location"):
                import os

                loc = default_storage.location
                os.makedirs(loc, exist_ok=True)
                writable = os.access(loc, os.W_OK)
                storage_status = (
                    ComponentHealthStatus.HEALTHY.value
                    if writable
                    else ComponentHealthStatus.DEGRADED.value
                )
                storage_detail = (
                    f"Private storage backend ({storage_cls}) is accessible and writable."
                    if writable
                    else f"Private storage backend ({storage_cls}) is not writable."
                )
            else:
                storage_status = ComponentHealthStatus.CONFIGURED.value
                storage_detail = f"External storage backend ({storage_cls}) is configured."
        except Exception as exc:
            storage_status = ComponentHealthStatus.UNHEALTHY.value
            storage_detail = f"Private storage verification failed ({type(exc).__name__})."
        components.append(
            {
                "key": "storage",
                "label": "Private File Storage",
                "status": storage_status,
                "detail": storage_detail,
            }
        )

        # 9. Scheduler queue readiness
        pending_scheduled_count = ScheduledEmail.objects.filter(
            status=ScheduledEmailStatus.SCHEDULED.value
        ).count()
        components.append(
            {
                "key": "scheduler",
                "label": "Email Scheduler Queue",
                "status": (
                    ComponentHealthStatus.NOT_CONFIGURED.value
                    if not scheduler_enabled
                    else (
                        ComponentHealthStatus.DEGRADED.value
                        if overdue_unclaimed > 0
                        else ComponentHealthStatus.HEALTHY.value
                    )
                ),
                "detail": (
                    "Email scheduling is disabled by configuration."
                    if not scheduler_enabled
                    else f"Scheduler enabled ({pending_scheduled_count} pending, {overdue_unclaimed} overdue)."
                ),
            }
        )
        statuses = {c["status"] for c in components}
        if ComponentHealthStatus.UNHEALTHY.value in statuses:
            overall = ComponentHealthStatus.UNHEALTHY.value
        elif ComponentHealthStatus.DEGRADED.value in statuses:
            overall = ComponentHealthStatus.DEGRADED.value
        elif ComponentHealthStatus.NOT_CONFIGURED.value in statuses or ComponentHealthStatus.UNKNOWN.value in statuses:
            overall = "partially_configured"
        else:
            overall = ComponentHealthStatus.HEALTHY.value

        return {
            "overall_status": overall,
            "checked_at": now.isoformat(),
            "components": components,
        }
