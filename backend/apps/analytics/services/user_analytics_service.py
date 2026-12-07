"""User-isolated personal analytics aggregation service (Phase 19 Module A)."""

from __future__ import annotations

from collections import defaultdict
from zoneinfo import ZoneInfo

from django.db.models import Count, Sum
from django.utils import timezone

from apps.accounts.constants import AuditAction
from apps.accounts.services.audit_service import record_audit_event
from apps.ai_engine.constants import AIRequestStatus
from apps.ai_engine.models import AIEmailGenerationRecord, AIRequest, AIUsage
from apps.analytics.calculations import (
    ResolvedDateRange,
    build_daily_series_skeleton,
    build_metric_definitions,
    compute_rate,
    render_analytics_csv,
)
from apps.analytics.constants import (
    HONEST_AI_ANALYTICS_DISCLOSURE,
    HONEST_EMAIL_ANALYTICS_DISCLOSURE,
)
from apps.automation.constants import (
    AutomationExecutionStatus,
    FollowUpStatus,
    ScheduledEmailStatus,
)
from apps.automation.models import (
    AutomationExecution,
    EmailAutomation,
    FollowUp,
    ScheduledEmail,
)
from apps.billing.services.entitlement_service import EntitlementService
from apps.emails.models import EmailDraft
from apps.gmail.constants import EmailSendStatus
from apps.gmail.models import EmailSendAttempt


def _bucket_timestamps_by_local_date(timestamps, tz: ZoneInfo) -> dict[str, int]:
    counts: dict[str, int] = defaultdict(int)
    for ts in timestamps:
        if ts is None:
            continue
        local_dt = ts.astimezone(tz)
        counts[local_dt.date().isoformat()] += 1
    return counts


class UserAnalyticsService:
    """Strictly user-scoped analytics queries over verified Phases 9–18 persistence."""

    def __init__(self, entitlement_service: EntitlementService | None = None):
        self.entitlement_service = entitlement_service or EntitlementService()

    def get_email_analytics(self, user, date_range: ResolvedDateRange) -> dict:
        start_utc, end_utc = date_range.start_utc, date_range.end_utc
        tz = ZoneInfo(date_range.timezone_name)

        gen_qs = AIEmailGenerationRecord.objects.filter(
            user=user, created_at__gte=start_utc, created_at__lt=end_utc
        )
        drafts_qs = EmailDraft.objects.filter(
            user=user, created_at__gte=start_utc, created_at__lt=end_utc
        )
        send_qs = EmailSendAttempt.objects.filter(
            user=user, created_at__gte=start_utc, created_at__lt=end_utc
        )
        sched_qs = ScheduledEmail.objects.filter(
            user=user, created_at__gte=start_utc, created_at__lt=end_utc
        )

        send_counts = {
            row["status"]: row["count"]
            for row in send_qs.values("status").annotate(count=Count("id"))
        }
        sched_counts = {
            row["status"]: row["count"]
            for row in sched_qs.values("status").annotate(count=Count("id"))
        }

        emails_generated = gen_qs.count()
        drafts_created = drafts_qs.count()
        emails_sent_gmail = int(send_counts.get(EmailSendStatus.SENT, 0))
        failed_sends = int(send_counts.get(EmailSendStatus.FAILED, 0))
        unknown_sends = int(send_counts.get(EmailSendStatus.UNKNOWN, 0))

        scheduled_total = sum(sched_counts.values())
        scheduled_sent = int(sched_counts.get(ScheduledEmailStatus.SENT.value, 0))
        scheduled_failed = int(sched_counts.get(ScheduledEmailStatus.FAILED.value, 0))
        scheduled_cancelled = int(sched_counts.get(ScheduledEmailStatus.CANCELLED.value, 0))
        scheduled_pending = int(
            sched_counts.get(ScheduledEmailStatus.SCHEDULED.value, 0)
            + sched_counts.get(ScheduledEmailStatus.PROCESSING.value, 0)
        )

        # Time-series by local calendar date
        days = build_daily_series_skeleton(date_range)
        gen_by_day = _bucket_timestamps_by_local_date(
            gen_qs.values_list("created_at", flat=True), tz
        )
        sent_by_day = _bucket_timestamps_by_local_date(
            send_qs.filter(status=EmailSendStatus.SENT).values_list("created_at", flat=True), tz
        )
        failed_by_day = _bucket_timestamps_by_local_date(
            send_qs.filter(status=EmailSendStatus.FAILED).values_list("created_at", flat=True), tz
        )
        sched_by_day = _bucket_timestamps_by_local_date(
            sched_qs.values_list("created_at", flat=True), tz
        )

        daily_series = [
            {
                "date": day,
                "emails_generated": gen_by_day.get(day, 0),
                "emails_sent": sent_by_day.get(day, 0),
                "failed_sends": failed_by_day.get(day, 0),
                "scheduled_created": sched_by_day.get(day, 0),
            }
            for day in days
        ]

        return {
            "date_range": date_range.to_dict(),
            "totals": {
                "emails_generated": emails_generated,
                "emails_accepted_by_gmail": emails_sent_gmail,
                "drafts_created": drafts_created,
                "scheduled_emails": scheduled_total,
                "scheduled_pending": scheduled_pending,
                "scheduled_sent": scheduled_sent,
                "scheduled_failed": scheduled_failed,
                "cancelled_scheduled_emails": scheduled_cancelled,
                "failed_sending_attempts": failed_sends,
                "uncertain_sending_attempts": unknown_sends,
            },
            "rates": {
                "gmail_send_acceptance_rate": compute_rate(
                    emails_sent_gmail, emails_sent_gmail + failed_sends
                ),
                "scheduled_email_success_rate": compute_rate(
                    scheduled_sent, scheduled_sent + scheduled_failed
                ),
            },
            "status_breakdown": {
                "send_attempts": send_counts,
                "scheduled_emails": sched_counts,
            },
            "daily_series": daily_series,
            "disclosure": HONEST_EMAIL_ANALYTICS_DISCLOSURE,
        }

    def get_ai_usage_analytics(self, user, date_range: ResolvedDateRange) -> dict:
        start_utc, end_utc = date_range.start_utc, date_range.end_utc
        tz = ZoneInfo(date_range.timezone_name)

        req_qs = AIRequest.objects.filter(
            user=user, created_at__gte=start_utc, created_at__lt=end_utc
        )

        status_counts = {
            row["request_status"]: row["count"]
            for row in req_qs.values("request_status").annotate(count=Count("id"))
        }
        total_requests = sum(status_counts.values())
        successful_requests = int(status_counts.get(AIRequestStatus.SUCCEEDED.value, 0))
        failed_requests = max(0, total_requests - successful_requests)

        token_agg = req_qs.aggregate(
            input_tokens=Sum("input_token_count"),
            output_tokens=Sum("output_token_count"),
            total_tokens=Sum("total_token_count"),
        )

        by_feature_rows = (
            req_qs.values("feature")
            .annotate(
                request_count=Count("id"),
                total_tokens=Sum("total_token_count"),
            )
            .order_by("-request_count", "feature")
        )
        by_feature = []
        for row in by_feature_rows:
            feat = row["feature"]
            feat_success = req_qs.filter(
                feature=feat, request_status=AIRequestStatus.SUCCEEDED.value
            ).count()
            feat_total = int(row["request_count"] or 0)
            by_feature.append(
                {
                    "feature": feat,
                    "label": feat.replace("_", " ").title(),
                    "request_count": feat_total,
                    "successful_count": feat_success,
                    "failed_count": max(0, feat_total - feat_success),
                    "total_tokens": row["total_tokens"],  # None when provider didn't report tokens
                }
            )

        days = build_daily_series_skeleton(date_range)
        req_by_day = _bucket_timestamps_by_local_date(
            req_qs.values_list("created_at", flat=True), tz
        )
        succ_by_day = _bucket_timestamps_by_local_date(
            req_qs.filter(request_status=AIRequestStatus.SUCCEEDED.value).values_list(
                "created_at", flat=True
            ),
            tz,
        )
        daily_series = [
            {
                "date": day,
                "ai_requests": req_by_day.get(day, 0),
                "successful_requests": succ_by_day.get(day, 0),
                "failed_requests": max(0, req_by_day.get(day, 0) - succ_by_day.get(day, 0)),
            }
            for day in days
        ]

        # Live subscription quota snapshot (reusing Phase 9 AIUsage + Phase 19 EntitlementService)
        entitlements = self.entitlement_service.get_effective_entitlements(user)
        usage_snapshot = self.entitlement_service.get_current_usage_snapshot(user)
        daily_limit = entitlements.limits.get("ai_daily_requests")
        monthly_req_limit = entitlements.limits.get("ai_monthly_requests")
        monthly_tok_limit = entitlements.limits.get("ai_monthly_tokens")

        return {
            "date_range": date_range.to_dict(),
            "totals": {
                "ai_requests": total_requests,
                "successful_requests": successful_requests,
                "failed_requests": failed_requests,
                "input_tokens": token_agg["input_tokens"],
                "output_tokens": token_agg["output_tokens"],
                "total_tokens": token_agg["total_tokens"],
            },
            "rates": {
                "ai_request_success_rate": compute_rate(successful_requests, total_requests),
            },
            "by_feature": by_feature,
            "most_used_tools": by_feature[:5],
            "daily_series": daily_series,
            "quota": {
                "plan_code": entitlements.effective_plan_code,
                "plan_name": entitlements.effective_plan_name,
                "daily_requests_used": usage_snapshot["ai_daily_requests"],
                "daily_requests_limit": daily_limit,
                "daily_requests_remaining": (
                    max(0, int(daily_limit) - usage_snapshot["ai_daily_requests"])
                    if daily_limit is not None
                    else None
                ),
                "monthly_requests_used": usage_snapshot["ai_monthly_requests"],
                "monthly_requests_limit": monthly_req_limit,
                "monthly_requests_remaining": (
                    max(0, int(monthly_req_limit) - usage_snapshot["ai_monthly_requests"])
                    if monthly_req_limit is not None
                    else None
                ),
                "monthly_tokens_used": usage_snapshot["ai_monthly_tokens"],
                "monthly_tokens_limit": monthly_tok_limit,
                "monthly_tokens_remaining": (
                    max(0, int(monthly_tok_limit) - int(usage_snapshot["ai_monthly_tokens"] or 0))
                    if monthly_tok_limit is not None
                    else None
                ),
            },
            "disclosure": HONEST_AI_ANALYTICS_DISCLOSURE,
        }

    def get_automation_analytics(self, user, date_range: ResolvedDateRange) -> dict:
        start_utc, end_utc = date_range.start_utc, date_range.end_utc
        tz = ZoneInfo(date_range.timezone_name)

        exec_qs = AutomationExecution.objects.filter(
            user=user, started_at__gte=start_utc, started_at__lt=end_utc
        )
        exec_counts = {
            row["status"]: row["count"]
            for row in exec_qs.values("status").annotate(count=Count("id"))
        }
        total_executions = sum(exec_counts.values())
        succeeded = int(exec_counts.get(AutomationExecutionStatus.SUCCEEDED.value, 0))
        failed = int(exec_counts.get(AutomationExecutionStatus.FAILED.value, 0))
        skipped = int(exec_counts.get(AutomationExecutionStatus.SKIPPED.value, 0))
        blocked = int(
            exec_counts.get(AutomationExecutionStatus.BLOCKED_APPROVAL.value, 0)
            + exec_counts.get(AutomationExecutionStatus.BLOCKED_LOOP.value, 0)
            + exec_counts.get(AutomationExecutionStatus.BLOCKED_QUOTA.value, 0)
        )

        fup_qs = FollowUp.objects.filter(
            user=user, created_at__gte=start_utc, created_at__lt=end_utc
        )
        fup_counts = {
            row["status"]: row["count"]
            for row in fup_qs.values("status").annotate(count=Count("id"))
        }
        fup_created = sum(fup_counts.values())
        fup_completed = int(fup_counts.get(FollowUpStatus.COMPLETED.value, 0))
        fup_cancelled = int(fup_counts.get(FollowUpStatus.CANCELLED.value, 0))
        fup_eligible = max(0, fup_created - fup_cancelled)
        now = timezone.now()
        fup_overdue = FollowUp.objects.filter(
            user=user,
            status__in=[FollowUpStatus.OVERDUE.value, FollowUpStatus.DUE.value, FollowUpStatus.PENDING.value],
            remind_at_utc__lt=now,
        ).count()

        rules_qs = EmailAutomation.objects.filter(user=user)
        active_rules = rules_qs.filter(is_enabled=True, is_paused=False).count()
        total_rules = rules_qs.count()

        days = build_daily_series_skeleton(date_range)
        exec_by_day = _bucket_timestamps_by_local_date(
            exec_qs.values_list("started_at", flat=True), tz
        )
        daily_series = [
            {"date": day, "automation_executions": exec_by_day.get(day, 0)}
            for day in days
        ]

        return {
            "date_range": date_range.to_dict(),
            "followups": {
                "created": fup_created,
                "completed": fup_completed,
                "cancelled": fup_cancelled,
                "eligible": fup_eligible,
                "overdue_current": fup_overdue,
                "completion_rate": compute_rate(fup_completed, fup_eligible),
                "status_breakdown": fup_counts,
            },
            "automation": {
                "total_rules": total_rules,
                "active_rules": active_rules,
                "total_executions": total_executions,
                "succeeded": succeeded,
                "failed": failed,
                "skipped": skipped,
                "blocked": blocked,
                "success_rate": compute_rate(succeeded, succeeded + failed),
                "status_breakdown": exec_counts,
            },
            "daily_series": daily_series,
        }

    def get_productivity_analytics(self, user, date_range: ResolvedDateRange) -> dict:
        email_data = self.get_email_analytics(user, date_range)
        ai_data = self.get_ai_usage_analytics(user, date_range)
        auto_data = self.get_automation_analytics(user, date_range)

        return {
            "date_range": date_range.to_dict(),
            "insights": {
                "most_used_ai_tools": ai_data["most_used_tools"],
                "followup_completion_rate": auto_data["followups"]["completion_rate"],
                "scheduled_email_success_rate": email_data["rates"]["scheduled_email_success_rate"],
                "gmail_send_acceptance_rate": email_data["rates"]["gmail_send_acceptance_rate"],
                "ai_request_success_rate": ai_data["rates"]["ai_request_success_rate"],
                "automation_success_rate": auto_data["automation"]["success_rate"],
            },
            "definitions": build_metric_definitions(),
        }

    def get_overview(self, user, date_range: ResolvedDateRange) -> dict:
        email_data = self.get_email_analytics(user, date_range)
        ai_data = self.get_ai_usage_analytics(user, date_range)
        auto_data = self.get_automation_analytics(user, date_range)
        entitlements = self.entitlement_service.get_effective_entitlements(user)
        usage_snapshot = self.entitlement_service.get_current_usage_snapshot(user)

        # Merge daily series into one chart-ready timeline
        ai_by_day = {row["date"]: row for row in ai_data["daily_series"]}
        auto_by_day = {row["date"]: row for row in auto_data["daily_series"]}
        merged_daily = []
        for row in email_data["daily_series"]:
            day = row["date"]
            merged_daily.append(
                {
                    "date": day,
                    "emails_generated": row["emails_generated"],
                    "emails_sent": row["emails_sent"],
                    "failed_sends": row["failed_sends"],
                    "scheduled_created": row["scheduled_created"],
                    "ai_requests": ai_by_day.get(day, {}).get("ai_requests", 0),
                    "automation_executions": auto_by_day.get(day, {}).get("automation_executions", 0),
                }
            )

        return {
            "date_range": date_range.to_dict(),
            "email_productivity": email_data["totals"],
            "ai_usage": ai_data["totals"],
            "ai_by_feature": ai_data["by_feature"],
            "followups": auto_data["followups"],
            "automation": auto_data["automation"],
            "rates": {
                "gmail_send_acceptance_rate": email_data["rates"]["gmail_send_acceptance_rate"],
                "scheduled_email_success_rate": email_data["rates"]["scheduled_email_success_rate"],
                "ai_request_success_rate": ai_data["rates"]["ai_request_success_rate"],
                "followup_completion_rate": auto_data["followups"]["completion_rate"],
                "automation_success_rate": auto_data["automation"]["success_rate"],
            },
            "subscription_quota": {
                "plan_code": entitlements.effective_plan_code,
                "plan_name": entitlements.effective_plan_name,
                "subscription_status": entitlements.subscription_status,
                "limits": entitlements.limits,
                "usage": usage_snapshot,
            },
            "daily_series": merged_daily,
            "definitions": build_metric_definitions(),
            "disclosures": {
                "email": HONEST_EMAIL_ANALYTICS_DISCLOSURE,
                "ai": HONEST_AI_ANALYTICS_DISCLOSURE,
            },
        }

    def export_csv(self, user, date_range: ResolvedDateRange, *, request=None) -> str:
        overview = self.get_overview(user, date_range)
        ep = overview["email_productivity"]
        ai = overview["ai_usage"]
        fup = overview["followups"]
        auto = overview["automation"]
        rates = overview["rates"]

        summary_rows = [
            ("Email Productivity", "Emails Generated", ep["emails_generated"]),
            ("Email Productivity", "Emails Accepted by Gmail", ep["emails_accepted_by_gmail"]),
            ("Email Productivity", "Drafts Created", ep["drafts_created"]),
            ("Email Productivity", "Scheduled Emails", ep["scheduled_emails"]),
            ("Email Productivity", "Failed Sending Attempts", ep["failed_sending_attempts"]),
            ("Email Productivity", "Cancelled Scheduled Emails", ep["cancelled_scheduled_emails"]),
            ("Follow-ups", "Follow-ups Created", fup["created"]),
            ("Follow-ups", "Follow-ups Completed", fup["completed"]),
            ("Follow-ups", "Overdue Follow-ups (Current)", fup["overdue_current"]),
            ("Follow-ups", "Completion Rate (%)", rates["followup_completion_rate"]),
            ("Automation", "Active Automation Rules", auto["active_rules"]),
            ("Automation", "Automation Executions", auto["total_executions"]),
            ("Automation", "Automation Success Rate (%)", rates["automation_success_rate"]),
            ("AI Usage", "Total AI Requests", ai["ai_requests"]),
            ("AI Usage", "Successful AI Requests", ai["successful_requests"]),
            ("AI Usage", "Failed AI Requests", ai["failed_requests"]),
            ("AI Usage", "Total Reported Tokens", ai["total_tokens"] if ai["total_tokens"] is not None else "Not reported"),
            ("AI Usage", "AI Request Success Rate (%)", rates["ai_request_success_rate"]),
            ("Subscription", "Effective Plan", overview["subscription_quota"]["plan_name"]),
        ]

        ip_address = None
        user_agent = ""
        if request is not None:
            forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
            ip_address = forwarded.split(",")[0].strip() if forwarded else request.META.get("REMOTE_ADDR")
            user_agent = str(request.META.get("HTTP_USER_AGENT", "") or "")
        record_audit_event(
            user=user,
            action=AuditAction.ANALYTICS_EXPORTED.value,
            ip_address=ip_address,
            user_agent=user_agent,
            metadata={
                "preset": date_range.preset,
                "date_from": date_range.start_local_date.isoformat(),
                "date_to": date_range.end_local_date.isoformat(),
            },
        )
        return render_analytics_csv(
            date_range=date_range,
            summary_rows=summary_rows,
            daily_rows=overview["daily_series"],
        )
