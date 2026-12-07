"""Atomic per-user AI request recording, daily usage aggregation, and quota foundation."""

from typing import Any, Dict, Optional

from django.conf import settings
from django.db import transaction
from django.db.models import Count, Sum
from django.utils import timezone

from apps.ai_engine.constants import (
    AIErrorCode,
    AIFeatureCategory,
    AIProviderName,
    AIRequestStatus,
)
from apps.ai_engine.models import AIRequest, AIUsage
from apps.ai_engine.services.base_provider import AIUsageMetrics
from apps.ai_engine.services.exceptions import AIUsageLimitError


def _add_nullable_int(current: Optional[int], increment: Optional[int]) -> Optional[int]:
    """Sum token counts while preserving None until real provider telemetry is available."""
    if increment is None:
        return current
    if current is None:
        return int(increment)
    return int(current) + int(increment)


class AIUsageTracker:
    """Tracks logical AI requests, maintains daily rollups, and enforces user limits."""

    def __init__(
        self,
        *,
        daily_request_limit: Optional[int] = None,
        monthly_token_limit: Optional[int] = None,
    ):
        self._explicit_daily_limit = daily_request_limit is not None
        self._explicit_monthly_token_limit = monthly_token_limit is not None
        self.daily_request_limit = (
            daily_request_limit
            if daily_request_limit is not None
            else int(getattr(settings, "AI_DAILY_REQUEST_LIMIT", 100))
        )
        self.monthly_token_limit = (
            monthly_token_limit
            if monthly_token_limit is not None
            else int(getattr(settings, "AI_MONTHLY_TOKEN_LIMIT", 250000))
        )

    def _resolve_effective_limits(self, user) -> tuple[int, Optional[int], int]:
        """Resolve (daily_request_limit, monthly_request_limit, monthly_token_limit).

        Honors explicit constructor overrides (for isolated tests), then consults
        Phase 19 EntitlementService when subscription plans are present, falling
        back cleanly to Phase 9 Django settings.
        """
        daily_limit = self.daily_request_limit
        monthly_req_limit: Optional[int] = None
        monthly_tok_limit = self.monthly_token_limit

        if user is None or not getattr(user, "is_authenticated", False):
            return daily_limit, monthly_req_limit, monthly_tok_limit

        if not (self._explicit_daily_limit and self._explicit_monthly_token_limit):
            try:
                from apps.billing.models import SubscriptionPlan
                from apps.billing.services.entitlement_service import EntitlementService

                if SubscriptionPlan.objects.exists():
                    entitlements = EntitlementService().get_effective_entitlements(user)
                    if entitlements.account_suspended:
                        raise AIUsageLimitError(
                            "Your account is currently suspended.",
                            code="account_suspended",
                            details={"plan_code": entitlements.effective_plan_code},
                        )
                    plan_daily = entitlements.limits.get("ai_daily_requests")
                    plan_monthly_req = entitlements.limits.get("ai_monthly_requests")
                    plan_monthly_tok = entitlements.limits.get("ai_monthly_tokens")
                    if not self._explicit_daily_limit and plan_daily is not None:
                        daily_limit = int(plan_daily)
                    if plan_monthly_req is not None:
                        monthly_req_limit = int(plan_monthly_req)
                    if not self._explicit_monthly_token_limit and plan_monthly_tok is not None:
                        monthly_tok_limit = int(plan_monthly_tok)
            except AIUsageLimitError:
                raise
            except Exception:
                # Never break Phase 9 AI usage tracking if billing tables are not migrated yet
                pass

        return daily_limit, monthly_req_limit, monthly_tok_limit

    def check_user_limits(self, user) -> None:
        """Enforce configurable per-user daily request, monthly request, and monthly token ceilings."""
        if user is None or not getattr(user, "is_authenticated", False):
            return

        daily_limit, monthly_req_limit, monthly_tok_limit = self._resolve_effective_limits(user)

        now = timezone.now()
        today = now.date()
        month_start = today.replace(day=1)

        if daily_limit > 0:
            today_requests = (
                AIUsage.objects.filter(user=user, usage_date=today)
                .aggregate(total=Sum("request_count"))
                .get("total")
                or 0
            )
            if today_requests >= daily_limit:
                raise AIUsageLimitError(
                    f"Daily AI request limit ({daily_limit}) has been reached for today.",
                    code=AIErrorCode.USAGE_LIMIT_EXCEEDED.value,
                    details={
                        "limit_type": "daily_requests",
                        "limit": daily_limit,
                        "used": today_requests,
                    },
                )

        if monthly_req_limit is not None and monthly_req_limit > 0:
            monthly_requests = (
                AIUsage.objects.filter(user=user, usage_date__gte=month_start)
                .aggregate(total=Sum("request_count"))
                .get("total")
                or 0
            )
            if monthly_requests >= monthly_req_limit:
                raise AIUsageLimitError(
                    f"Monthly AI request limit ({monthly_req_limit}) has been reached.",
                    code=AIErrorCode.USAGE_LIMIT_EXCEEDED.value,
                    details={
                        "limit_type": "monthly_requests",
                        "limit": monthly_req_limit,
                        "used": monthly_requests,
                    },
                )

        if monthly_tok_limit > 0:
            monthly_tokens = (
                AIUsage.objects.filter(user=user, usage_date__gte=month_start)
                .aggregate(total=Sum("total_tokens"))
                .get("total")
            )
            if monthly_tokens is not None and monthly_tokens >= monthly_tok_limit:
                raise AIUsageLimitError(
                    f"Monthly AI token limit ({monthly_tok_limit}) has been reached.",
                    code=AIErrorCode.USAGE_LIMIT_EXCEEDED.value,
                    details={
                        "limit_type": "monthly_tokens",
                        "limit": monthly_tok_limit,
                        "used": monthly_tokens,
                    },
                )

    @transaction.atomic
    def record_request(
        self,
        *,
        user,
        provider: str,
        model: str,
        feature: str,
        request_status: str,
        prompt_name: str = "",
        prompt_version: str = "",
        usage: Optional[AIUsageMetrics] = None,
        duration_ms: Optional[int] = None,
        error_code: str = "",
    ) -> AIRequest:
        """Persist one logical AIRequest and atomically update the user's daily AIUsage row."""
        now = timezone.now()
        usage_metrics = usage or AIUsageMetrics()

        ai_request = AIRequest.objects.create(
            user=user,
            provider=provider or AIProviderName.GEMINI.value,
            model=model,
            feature=feature or AIFeatureCategory.CORE_GENERATION.value,
            request_status=request_status,
            prompt_name=prompt_name[:120],
            prompt_version=prompt_version[:32],
            input_token_count=usage_metrics.input_tokens,
            output_token_count=usage_metrics.output_tokens,
            total_token_count=usage_metrics.total_tokens,
            request_duration_ms=duration_ms,
            error_code=(error_code or "")[:64],
            completed_at=now,
        )

        usage_date = now.date()
        is_success = request_status == AIRequestStatus.SUCCEEDED.value

        usage_row, created = AIUsage.objects.select_for_update().get_or_create(
            user=user,
            provider=ai_request.provider,
            model=ai_request.model,
            feature=ai_request.feature,
            usage_date=usage_date,
            defaults={
                "request_count": 1,
                "successful_request_count": 1 if is_success else 0,
                "failed_request_count": 0 if is_success else 1,
                "input_tokens": usage_metrics.input_tokens,
                "output_tokens": usage_metrics.output_tokens,
                "total_tokens": usage_metrics.total_tokens,
            },
        )

        if not created:
            usage_row.request_count += 1
            if is_success:
                usage_row.successful_request_count += 1
            else:
                usage_row.failed_request_count += 1
            usage_row.input_tokens = _add_nullable_int(
                usage_row.input_tokens, usage_metrics.input_tokens
            )
            usage_row.output_tokens = _add_nullable_int(
                usage_row.output_tokens, usage_metrics.output_tokens
            )
            usage_row.total_tokens = _add_nullable_int(
                usage_row.total_tokens, usage_metrics.total_tokens
            )
            usage_row.save(
                update_fields=[
                    "request_count",
                    "successful_request_count",
                    "failed_request_count",
                    "input_tokens",
                    "output_tokens",
                    "total_tokens",
                    "updated_at",
                ]
            )

        return ai_request

    def get_last_connection_test(self, user) -> Optional[Dict[str, Any]]:
        """Return metadata for the authenticated user's most recent connectivity check, if any."""
        if user is None or not getattr(user, "is_authenticated", False):
            return None

        latest = (
            AIRequest.objects.filter(
                user=user,
                feature=AIFeatureCategory.CONNECTIVITY_TEST.value,
            )
            .order_by("-created_at")
            .first()
        )
        if latest is None:
            return None

        return {
            "request_id": str(latest.id),
            "status": latest.request_status,
            "connected": latest.request_status == AIRequestStatus.SUCCEEDED.value,
            "provider": latest.provider,
            "model": latest.model,
            "duration_ms": latest.request_duration_ms,
            "input_tokens": latest.input_token_count,
            "output_tokens": latest.output_token_count,
            "total_tokens": latest.total_token_count,
            "error_code": latest.error_code or None,
            "checked_at": (latest.completed_at or latest.created_at).isoformat(),
        }

    def get_user_usage_summary(self, user) -> Dict[str, Any]:
        """Return strictly user-scoped aggregated AI usage totals and quota visibility."""
        now = timezone.now()
        today = now.date()
        month_start = today.replace(day=1)

        user_usage_qs = AIUsage.objects.filter(user=user)
        today_agg = user_usage_qs.filter(usage_date=today).aggregate(
            requests=Sum("request_count"),
            successful=Sum("successful_request_count"),
            failed=Sum("failed_request_count"),
            input_tokens=Sum("input_tokens"),
            output_tokens=Sum("output_tokens"),
            total_tokens=Sum("total_tokens"),
        )
        month_agg = user_usage_qs.filter(usage_date__gte=month_start).aggregate(
            requests=Sum("request_count"),
            successful=Sum("successful_request_count"),
            failed=Sum("failed_request_count"),
            input_tokens=Sum("input_tokens"),
            output_tokens=Sum("output_tokens"),
            total_tokens=Sum("total_tokens"),
        )
        all_time_agg = user_usage_qs.aggregate(
            requests=Sum("request_count"),
            successful=Sum("successful_request_count"),
            failed=Sum("failed_request_count"),
            input_tokens=Sum("input_tokens"),
            output_tokens=Sum("output_tokens"),
            total_tokens=Sum("total_tokens"),
        )

        by_feature_rows = (
            user_usage_qs.values("feature")
            .annotate(
                request_count=Sum("request_count"),
                successful_request_count=Sum("successful_request_count"),
                failed_request_count=Sum("failed_request_count"),
                total_tokens=Sum("total_tokens"),
            )
            .order_by("-request_count", "feature")
        )

        recent_status_counts = {
            row["request_status"]: row["count"]
            for row in AIRequest.objects.filter(user=user)
            .values("request_status")
            .annotate(count=Count("id"))
        }

        today_requests = int(today_agg["requests"] or 0)
        month_requests = int(month_agg["requests"] or 0)
        month_tokens = month_agg["total_tokens"]

        daily_limit, monthly_req_limit, monthly_tok_limit = self._resolve_effective_limits(user)

        remaining_daily = max(0, daily_limit - today_requests) if daily_limit > 0 else None
        remaining_monthly_requests = (
            max(0, monthly_req_limit - month_requests)
            if monthly_req_limit is not None and monthly_req_limit > 0
            else None
        )
        remaining_monthly_tokens = (
            max(0, monthly_tok_limit - (month_tokens or 0))
            if monthly_tok_limit > 0
            else None
        )

        return {
            "today": {
                "date": today.isoformat(),
                "requests": today_requests,
                "successful_requests": int(today_agg["successful"] or 0),
                "failed_requests": int(today_agg["failed"] or 0),
                "input_tokens": today_agg["input_tokens"],
                "output_tokens": today_agg["output_tokens"],
                "total_tokens": today_agg["total_tokens"],
            },
            "current_month": {
                "month": month_start.strftime("%Y-%m"),
                "requests": month_requests,
                "successful_requests": int(month_agg["successful"] or 0),
                "failed_requests": int(month_agg["failed"] or 0),
                "input_tokens": month_agg["input_tokens"],
                "output_tokens": month_agg["output_tokens"],
                "total_tokens": month_tokens,
            },
            "all_time": {
                "requests": int(all_time_agg["requests"] or 0),
                "successful_requests": int(all_time_agg["successful"] or 0),
                "failed_requests": int(all_time_agg["failed"] or 0),
                "input_tokens": all_time_agg["input_tokens"],
                "output_tokens": all_time_agg["output_tokens"],
                "total_tokens": all_time_agg["total_tokens"],
            },
            "limits": {
                "daily_request_limit": daily_limit,
                "daily_requests_used": today_requests,
                "daily_requests_remaining": remaining_daily,
                "monthly_request_limit": monthly_req_limit,
                "monthly_requests_used": month_requests,
                "monthly_requests_remaining": remaining_monthly_requests,
                "monthly_token_limit": monthly_tok_limit,
                "monthly_tokens_used": month_tokens,
                "monthly_tokens_remaining": remaining_monthly_tokens,
            },
            "by_feature": [
                {
                    "feature": row["feature"],
                    "request_count": int(row["request_count"] or 0),
                    "successful_request_count": int(row["successful_request_count"] or 0),
                    "failed_request_count": int(row["failed_request_count"] or 0),
                    "total_tokens": row["total_tokens"],
                }
                for row in by_feature_rows
            ],
            "status_breakdown": recent_status_counts,
            "last_connection_test": self.get_last_connection_test(user),
        }
