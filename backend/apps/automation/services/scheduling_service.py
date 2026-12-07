"""Durable PostgreSQL-backed email scheduling service reusing Phase 16 GmailSendService.

Reliability & security invariants:
- Stores all schedules in UTC while preserving the user's explicit IANA timezone.
- Rejects past times, spring-forward DST gaps, and unresolved fall-back DST folds.
- Binds strictly to the exact verified GoogleAccountConnection selected at confirmation;
  never silently switches sender accounts or spoofs From headers.
- Claims due rows with `select_for_update(skip_locked=True)` + `claim_expires_at` lease.
- NEVER holds a database transaction open during Gmail API HTTP calls.
- Reuses a single deterministic `idempotency_key` (`sched-<uuid>`) per logical scheduled email.
- Never auto-retries ambiguous timeout errors as fresh sends (`outcome_unknown` + read-only reconcile).
- Uses honest language: `sent` = "Accepted by Gmail" (never "Delivered"/"Opened"/"Read").
"""

from __future__ import annotations

import logging
import uuid
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.accounts.constants import AuditAction
from apps.accounts.services.audit_service import record_audit_event
from apps.automation.constants import (
    CANCELLABLE_SCHEDULED_STATUSES,
    EDITABLE_SCHEDULED_STATUSES,
    HONEST_SCHEDULE_DISCLOSURE,
    HONEST_SCHEDULED_STATUS_LABELS,
    AutomationTriggerType,
    ErrorCategory,
    NotificationEventType,
    ScheduledAttemptStatus,
    ScheduledEmailStatus,
)
from apps.automation.datetime_utils import (
    format_utc_in_timezone,
    parse_and_validate_local_schedule,
)
from apps.automation.exceptions import (
    QuotaExceededError,
    ResourceNotFoundError,
    ScheduleConflictError,
    SchedulerDisabledError,
    ScheduleStateError,
    ScheduleValidationError,
)
from apps.automation.models import ScheduledEmail, ScheduledEmailAttempt
from apps.automation.rule_engine import (
    build_scheduled_idempotency_key,
    classify_send_error,
    normalize_email_list,
    sanitize_diagnostic_message,
    text_to_safe_html,
)
from apps.automation.services.notification_service import create_deduped_notification
from apps.emails.models import EmailDraft
from apps.gmail.constants import EmailSendStatus, OutgoingAttachmentStatus
from apps.gmail.exceptions import GmailIntegrationError
from apps.gmail.models import EmailSendAttempt, GmailOutgoingAttachment
from apps.gmail.services.send_service import GmailSendService
from apps.integrations.constants import GMAIL_SEND_SCOPE, ConnectionStatus
from apps.integrations.models import GoogleAccountConnection

logger = logging.getLogger("mailgenius.automation.scheduling")

# Backoff delays (in seconds) for strictly transient retryable failures (429 / 5xx)
_RETRY_BACKOFF_SECONDS = (120, 600, 1800)


class ScheduledEmailService:
    """Application service managing Phase 18 scheduled email lifecycle and worker execution."""

    def __init__(self, *, send_service: GmailSendService | None = None):
        self._send_service = send_service

    @property
    def send_service(self) -> GmailSendService:
        if self._send_service is None:
            self._send_service = GmailSendService()
        return self._send_service

    def _ensure_enabled(self) -> None:
        if not bool(getattr(settings, "SCHEDULER_ENABLED", True)):
            raise SchedulerDisabledError("Email scheduling is currently disabled by configuration.")

    def _get_min_lead(self) -> int:
        return int(getattr(settings, "SCHEDULER_MIN_LEAD_SECONDS", 60))

    def _get_max_horizon_days(self) -> int:
        return int(getattr(settings, "SCHEDULER_MAX_HORIZON_DAYS", 365))

    def _get_max_pending_per_user(self, user=None) -> int:
        fallback = int(getattr(settings, "SCHEDULER_MAX_PENDING_PER_USER", 100))
        if user is None:
            return fallback
        try:
            from apps.billing.models import SubscriptionPlan
            from apps.billing.services.entitlement_service import EntitlementService

            if SubscriptionPlan.objects.exists():
                entitlements = EntitlementService().get_effective_entitlements(user)
                plan_cap = entitlements.limits.get("active_scheduled_emails")
                if plan_cap is not None:
                    return int(plan_cap)
        except Exception:
            pass
        return fallback

    def _get_claim_ttl_seconds(self) -> int:
        return int(getattr(settings, "SCHEDULER_CLAIM_TTL_SECONDS", 300))

    def _get_default_max_attempts(self) -> int:
        return max(1, min(int(getattr(settings, "SCHEDULER_MAX_RETRY_ATTEMPTS", 3)), 5))

    def _connection_has_send_scope(self, conn: GoogleAccountConnection) -> bool:
        scopes = conn.granted_scopes if isinstance(conn.granted_scopes, list) else []
        if isinstance(conn.granted_scopes, str):
            scopes = conn.granted_scopes.split()
        return GMAIL_SEND_SCOPE in scopes or bool(getattr(conn, "has_gmail_send_scope", False))

    def _require_verified_connection(
        self,
        user,
        *,
        connection_id=None,
        expected_email: str | None = None,
    ) -> GoogleAccountConnection:
        qs = GoogleAccountConnection.objects.filter(
            user=user,
            is_active=True,
            connection_status=ConnectionStatus.CONNECTED,
        )
        if connection_id:
            conn = qs.filter(id=connection_id).first()
            if conn is None:
                raise ScheduleValidationError(
                    "The selected Gmail account is not connected or active. Reconnect it before scheduling.",
                    code="sender_connection_disconnected",
                    field_errors={"sender_connection_id": ["Selected Gmail account is unavailable."]},
                )
        else:
            conn = qs.order_by("-updated_at").first()
            if conn is None:
                raise ScheduleValidationError(
                    "Connect and authorize a Gmail account with send permission before scheduling an email.",
                    code="google_not_connected",
                    field_errors={"sender_connection_id": ["No connected Gmail account found."]},
                )

        if not self._connection_has_send_scope(conn):
            raise ScheduleValidationError(
                "Your connected Gmail account does not have 'gmail.send' authorization yet. Reauthorize Gmail sending first.",
                code="gmail_send_scope_missing",
                field_errors={"sender_connection_id": ["Gmail send permission is required."]},
            )

        verified_email = (conn.google_email or "").strip().lower()
        if expected_email and expected_email.strip().lower() != verified_email:
            raise ScheduleValidationError(
                f"Sender address must match your connected Gmail account ({verified_email}).",
                code="sender_mismatch",
                field_errors={"from_email": [f"Must match connected Gmail account ({verified_email})."]},
            )
        return conn

    def _validate_attachments(self, user, raw_ids) -> list[str]:
        if raw_ids is None:
            return []
        if not isinstance(raw_ids, list):
            raise ScheduleValidationError(
                "attachment_ids must be a list of attachment UUIDs.",
                field_errors={"attachment_ids": ["Expected a list."]},
            )
        max_count = int(getattr(settings, "GMAIL_SEND_MAX_ATTACHMENTS", 10))
        if len(raw_ids) > max_count:
            raise ScheduleValidationError(
                f"You can attach at most {max_count} files to a scheduled email.",
                field_errors={"attachment_ids": [f"Maximum {max_count} attachments allowed."]},
            )
        normalized: list[str] = []
        seen: set[str] = set()
        for item in raw_ids:
            try:
                parsed = str(uuid.UUID(str(item)))
            except (ValueError, TypeError) as exc:
                raise ScheduleValidationError(
                    "Invalid attachment identifier.",
                    field_errors={"attachment_ids": ["Contains an invalid attachment UUID."]},
                ) from exc
            if parsed not in seen:
                seen.add(parsed)
                normalized.append(parsed)
        if normalized:
            owned_count = GmailOutgoingAttachment.objects.filter(
                user=user,
                id__in=normalized,
                status__in=(
                    OutgoingAttachmentStatus.UPLOADED,
                    OutgoingAttachmentStatus.ATTACHED,
                ),
            ).count()
            if owned_count != len(normalized):
                raise ScheduleValidationError(
                    "One or more selected attachments were not found or are no longer available.",
                    code="attachment_not_found",
                    field_errors={"attachment_ids": ["Re-upload any missing attachments."]},
                )
        return normalized

    def _validate_recipients_and_content(self, data: dict) -> dict:
        to_emails = normalize_email_list(data.get("to_emails"), field_name="to_emails", required=True)
        cc_emails = normalize_email_list(data.get("cc_emails", []), field_name="cc_emails")
        bcc_emails = normalize_email_list(data.get("bcc_emails", []), field_name="bcc_emails")
        total_recipients = len(to_emails) + len(cc_emails) + len(bcc_emails)
        max_recipients = int(getattr(settings, "GMAIL_SEND_MAX_RECIPIENTS", 100))
        if total_recipients > max_recipients:
            raise ScheduleValidationError(
                f"Total recipients ({total_recipients}) exceed the maximum of {max_recipients}.",
                field_errors={"to_emails": [f"Maximum {max_recipients} total recipients allowed."]},
            )
        subject = str(data.get("subject") or "").strip()
        if not subject:
            raise ScheduleValidationError(
                "A subject line is required before scheduling an email.",
                field_errors={"subject": ["Subject is required."]},
            )
        if len(subject) > 255:
            raise ScheduleValidationError(
                "Subject line cannot exceed 255 characters.",
                field_errors={"subject": ["Maximum 255 characters."]},
            )
        body_html = str(data.get("body_html") or "").strip()
        body_text = str(data.get("body_text") or "").strip()
        if not body_html and not body_text:
            raise ScheduleValidationError(
                "Email body cannot be empty when scheduling.",
                field_errors={"body_html": ["Write an email body before scheduling."]},
            )
        if not body_html and body_text:
            body_html = text_to_safe_html(body_text)
        return {
            "to_emails": to_emails,
            "cc_emails": cc_emails,
            "bcc_emails": bcc_emails,
            "subject": subject,
            "body_html": body_html,
            "body_text": body_text,
        }

    def serialize_scheduled_email(
        self,
        obj: ScheduledEmail,
        *,
        include_body: bool = False,
        include_attempts: bool = False,
    ) -> dict:
        time_info = format_utc_in_timezone(obj.scheduled_for_utc, obj.timezone_name)
        payload = {
            "id": str(obj.id),
            "draft_id": str(obj.draft_id) if obj.draft_id else None,
            "sender_connection_id": str(obj.sender_connection_id) if obj.sender_connection_id else None,
            "sender_email": obj.sender_email_snapshot,
            "to_emails": list(obj.to_emails or []),
            "cc_emails": list(obj.cc_emails or []),
            "bcc_emails": list(obj.bcc_emails or []),
            "bcc_count": len(obj.bcc_emails or []),
            "recipient_count": len(obj.to_emails or [])
            + len(obj.cc_emails or [])
            + len(obj.bcc_emails or []),
            "subject": obj.subject,
            "attachment_ids": list(obj.attachment_ids or []),
            "attachment_count": len(obj.attachment_ids or []),
            "scheduled_for_utc": obj.scheduled_for_utc.isoformat(),
            "timezone": obj.timezone_name,
            "dst_fold": obj.dst_fold,
            "local_date": time_info["local_date"],
            "local_time": time_info["local_time"],
            "local_label": time_info["local_label"],
            "utc_offset_label": time_info["utc_offset_label"],
            "status": obj.status,
            "status_label": HONEST_SCHEDULED_STATUS_LABELS.get(obj.status, obj.status),
            "can_edit": obj.status in EDITABLE_SCHEDULED_STATUSES,
            "can_reschedule": obj.status in EDITABLE_SCHEDULED_STATUSES,
            "can_cancel": obj.status in CANCELLABLE_SCHEDULED_STATUSES,
            "can_reconcile": obj.status == ScheduledEmailStatus.OUTCOME_UNKNOWN.value
            and bool(obj.latest_send_attempt_id),
            "attempt_count": obj.attempt_count,
            "max_attempts": obj.max_attempts,
            "next_retry_at_utc": obj.next_retry_at_utc.isoformat() if obj.next_retry_at_utc else None,
            "latest_send_attempt_id": str(obj.latest_send_attempt_id)
            if obj.latest_send_attempt_id
            else None,
            "last_error_code": obj.last_error_code,
            "last_error_category": obj.last_error_category,
            "last_error_message": obj.last_error_message,
            "confirmed_at": obj.confirmed_at.isoformat() if obj.confirmed_at else None,
            "sent_at": obj.sent_at.isoformat() if obj.sent_at else None,
            "cancelled_at": obj.cancelled_at.isoformat() if obj.cancelled_at else None,
            "cancel_reason": obj.cancel_reason,
            "origin_automation_id": str(obj.origin_automation_id)
            if obj.origin_automation_id
            else None,
            "delivery_disclosure": HONEST_SCHEDULE_DISCLOSURE,
            "created_at": obj.created_at.isoformat() if obj.created_at else None,
            "updated_at": obj.updated_at.isoformat() if obj.updated_at else None,
        }
        if include_body:
            payload["body_html"] = obj.body_html
            payload["body_text"] = obj.body_text
        if include_attempts:
            payload["attempts"] = [
                self.serialize_attempt(a) for a in obj.attempts.all()[:25]
            ]
        return payload

    def serialize_attempt(self, attempt: ScheduledEmailAttempt) -> dict:
        return {
            "id": str(attempt.id),
            "attempt_number": attempt.attempt_number,
            "status": attempt.status,
            "send_attempt_id": str(attempt.send_attempt_id) if attempt.send_attempt_id else None,
            "provider_message_id": attempt.provider_message_id,
            "error_code": attempt.error_code,
            "error_category": attempt.error_category,
            "safe_message": attempt.safe_message,
            "started_at": attempt.started_at.isoformat() if attempt.started_at else None,
            "completed_at": attempt.completed_at.isoformat() if attempt.completed_at else None,
        }

    def create_scheduled_email(
        self,
        *,
        user,
        data: dict,
        ip_address: str | None = None,
        user_agent: str = "",
        origin_automation_id: uuid.UUID | None = None,
    ) -> dict:
        """Create and persist a confirmed scheduled email for future background sending."""
        self._ensure_enabled()

        from apps.billing.services.entitlement_service import EntitlementService

        EntitlementService().enforce_feature_if_plans_seeded(user, "email_scheduling")

        if not bool(data.get("confirmed", False)):
            raise ScheduleValidationError(
                "Explicit user confirmation is required before scheduling an email.",
                code="confirmation_required",
                field_errors={"confirmed": ["Confirm the recipient, content, and send time."]},
            )

        pending_count = ScheduledEmail.objects.filter(
            user=user,
            status__in=[
                ScheduledEmailStatus.SCHEDULED.value,
                ScheduledEmailStatus.PROCESSING.value,
            ],
        ).count()
        max_pending = self._get_max_pending_per_user(user)
        if pending_count >= max_pending:
            raise QuotaExceededError(
                f"You already have {pending_count} pending scheduled emails (limit: {max_pending}). "
                "Cancel or wait for existing emails to send before scheduling more."
            )

        content = self._validate_recipients_and_content(data)
        attachment_ids = self._validate_attachments(user, data.get("attachment_ids"))
        connection = self._require_verified_connection(
            user,
            connection_id=data.get("sender_connection_id"),
            expected_email=data.get("from_email"),
        )

        tz_name = data.get("timezone") or "UTC"
        resolved = parse_and_validate_local_schedule(
            local_date=data.get("local_date"),
            local_time=data.get("local_time"),
            scheduled_for=data.get("scheduled_for"),
            timezone_name=tz_name,
            dst_fold=data.get("dst_fold"),
            now_utc=timezone.now(),
            min_lead_seconds=self._get_min_lead(),
            max_horizon_days=self._get_max_horizon_days(),
        )

        draft = None
        if data.get("draft_id"):
            draft = EmailDraft.objects.filter(id=data["draft_id"], user=user).first()
            if draft is None:
                raise ResourceNotFoundError(
                    "Referenced email draft was not found.",
                    code="draft_not_found",
                )

        new_id = uuid.uuid4()
        scheduled = ScheduledEmail.objects.create(
            id=new_id,
            user=user,
            draft=draft,
            sender_connection=connection,
            sender_email_snapshot=(connection.google_email or "").strip().lower(),
            to_emails=content["to_emails"],
            cc_emails=content["cc_emails"],
            bcc_emails=content["bcc_emails"],
            subject=content["subject"],
            body_html=content["body_html"],
            body_text=content["body_text"],
            attachment_ids=attachment_ids,
            scheduled_for_utc=resolved.utc_datetime,
            timezone_name=resolved.timezone_name,
            dst_fold=resolved.dst_fold,
            local_scheduled_label=resolved.local_label[:128],
            status=ScheduledEmailStatus.SCHEDULED.value,
            idempotency_key=build_scheduled_idempotency_key(str(new_id)),
            max_attempts=self._get_default_max_attempts(),
            confirmed_at=timezone.now(),
            origin_automation_id=origin_automation_id,
        )

        record_audit_event(
            user=user,
            action=AuditAction.SCHEDULED_EMAIL_CREATED,
            ip_address=ip_address,
            user_agent=user_agent,
            metadata={
                "scheduled_email_id": str(scheduled.id),
                "draft_id": str(draft.id) if draft else None,
                "scheduled_for_utc": scheduled.scheduled_for_utc.isoformat(),
                "timezone": scheduled.timezone_name,
                "recipient_count": len(content["to_emails"])
                + len(content["cc_emails"])
                + len(content["bcc_emails"]),
                "attachment_count": len(attachment_ids),
                "origin_automation_id": str(origin_automation_id) if origin_automation_id else None,
            },
        )
        return self.serialize_scheduled_email(scheduled, include_body=True, include_attempts=True)

    def list_scheduled_emails(
        self,
        *,
        user,
        status_filter: str | None = None,
        search: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
        limit: int = 50,
    ) -> dict:
        qs = ScheduledEmail.objects.filter(user=user)
        counts_raw = list(qs.values_list("status", flat=True))
        status_counts = {s.value: 0 for s in ScheduledEmailStatus}
        for st in counts_raw:
            if st in status_counts:
                status_counts[st] += 1

        if status_filter and status_filter != "all":
            qs = qs.filter(status=status_filter)
        if search and search.strip():
            term = search.strip()
            qs = qs.filter(
                Q(subject__icontains=term)
                | Q(sender_email_snapshot__icontains=term)
            )
        if date_from:
            qs = qs.filter(scheduled_for_utc__date__gte=date_from)
        if date_to:
            qs = qs.filter(scheduled_for_utc__date__lte=date_to)

        rows = list(qs.order_by("scheduled_for_utc", "-created_at")[: max(1, min(limit, 200))])
        return {
            "items": [self.serialize_scheduled_email(row) for row in rows],
            "total": qs.count(),
            "status_counts": status_counts,
            "delivery_disclosure": HONEST_SCHEDULE_DISCLOSURE,
        }

    def list_upcoming(self, *, user, limit: int = 20) -> dict:
        now = timezone.now()
        qs = ScheduledEmail.objects.filter(
            user=user,
            status=ScheduledEmailStatus.SCHEDULED.value,
            scheduled_for_utc__gte=now,
        ).order_by("scheduled_for_utc")
        rows = list(qs[: max(1, min(limit, 100))])
        return {
            "items": [self.serialize_scheduled_email(row) for row in rows],
            "total": qs.count(),
        }

    def get_scheduled_email(self, *, user, scheduled_id) -> dict:
        obj = (
            ScheduledEmail.objects.prefetch_related("attempts")
            .filter(id=scheduled_id, user=user)
            .first()
        )
        if obj is None:
            raise ResourceNotFoundError(
                "Scheduled email was not found.", code="scheduled_email_not_found"
            )
        return self.serialize_scheduled_email(obj, include_body=True, include_attempts=True)

    def get_history(self, *, user, scheduled_id) -> dict:
        obj = ScheduledEmail.objects.filter(id=scheduled_id, user=user).first()
        if obj is None:
            raise ResourceNotFoundError(
                "Scheduled email was not found.", code="scheduled_email_not_found"
            )
        attempts = list(obj.attempts.all()[:50])
        return {
            "scheduled_email_id": str(obj.id),
            "status": obj.status,
            "status_label": HONEST_SCHEDULED_STATUS_LABELS.get(obj.status, obj.status),
            "attempt_count": obj.attempt_count,
            "max_attempts": obj.max_attempts,
            "attempts": [self.serialize_attempt(a) for a in attempts],
        }

    def update_scheduled_email(
        self,
        *,
        user,
        scheduled_id,
        data: dict,
        ip_address: str | None = None,
        user_agent: str = "",
    ) -> dict:
        """Edit an owned scheduled email only while in an editable state (atomic row lock)."""
        with transaction.atomic():
            obj = (
                ScheduledEmail.objects.select_for_update()
                .filter(id=scheduled_id, user=user)
                .first()
            )
            if obj is None:
                raise ResourceNotFoundError(
                    "Scheduled email was not found.", code="scheduled_email_not_found"
                )
            if obj.status not in EDITABLE_SCHEDULED_STATUSES:
                raise ScheduleStateError(
                    f"Cannot edit a scheduled email while its status is '{HONEST_SCHEDULED_STATUS_LABELS.get(obj.status, obj.status)}'.",
                    code="scheduled_email_not_editable",
                )

            merged = {
                "to_emails": data.get("to_emails", obj.to_emails),
                "cc_emails": data.get("cc_emails", obj.cc_emails),
                "bcc_emails": data.get("bcc_emails", obj.bcc_emails),
                "subject": data.get("subject", obj.subject),
                "body_html": data.get("body_html", obj.body_html),
                "body_text": data.get("body_text", obj.body_text),
            }
            content = self._validate_recipients_and_content(merged)
            if "attachment_ids" in data:
                obj.attachment_ids = self._validate_attachments(user, data["attachment_ids"])

            if "sender_connection_id" in data and data["sender_connection_id"]:
                conn = self._require_verified_connection(
                    user, connection_id=data["sender_connection_id"]
                )
                obj.sender_connection = conn
                obj.sender_email_snapshot = (conn.google_email or "").strip().lower()

            if any(k in data for k in ("local_date", "local_time", "scheduled_for", "timezone")):
                resolved = parse_and_validate_local_schedule(
                    local_date=data.get("local_date"),
                    local_time=data.get("local_time"),
                    scheduled_for=data.get("scheduled_for")
                    or (
                        obj.scheduled_for_utc.isoformat()
                        if not (data.get("local_date") and data.get("local_time"))
                        else None
                    ),
                    timezone_name=data.get("timezone") or obj.timezone_name,
                    dst_fold=data.get("dst_fold"),
                    now_utc=timezone.now(),
                    min_lead_seconds=self._get_min_lead(),
                    max_horizon_days=self._get_max_horizon_days(),
                )
                obj.scheduled_for_utc = resolved.utc_datetime
                obj.timezone_name = resolved.timezone_name
                obj.dst_fold = resolved.dst_fold
                obj.local_scheduled_label = resolved.local_label[:128]

            obj.to_emails = content["to_emails"]
            obj.cc_emails = content["cc_emails"]
            obj.bcc_emails = content["bcc_emails"]
            obj.subject = content["subject"]
            obj.body_html = content["body_html"]
            obj.body_text = content["body_text"]

            # If recovering from failed or needs_reauthorization and user explicitly re-queues
            if data.get("requeue") and obj.status in (
                ScheduledEmailStatus.FAILED.value,
                ScheduledEmailStatus.NEEDS_REAUTHORIZATION.value,
            ):
                self._require_verified_connection(user, connection_id=obj.sender_connection_id)
                if obj.scheduled_for_utc <= timezone.now():
                    raise ScheduleValidationError(
                        "Pick a new future date and time before re-queuing this scheduled email."
                    )
                obj.status = ScheduledEmailStatus.SCHEDULED.value
                obj.next_retry_at_utc = None
                obj.last_error_code = ""
                obj.last_error_category = ""
                obj.last_error_message = ""

            obj.save()

        record_audit_event(
            user=user,
            action=AuditAction.SCHEDULED_EMAIL_UPDATED,
            ip_address=ip_address,
            user_agent=user_agent,
            metadata={"scheduled_email_id": str(obj.id), "status": obj.status},
        )
        return self.serialize_scheduled_email(obj, include_body=True, include_attempts=True)

    def reschedule_email(
        self,
        *,
        user,
        scheduled_id,
        data: dict,
        ip_address: str | None = None,
        user_agent: str = "",
    ) -> dict:
        """Atomically reschedule a scheduled/failed/needs_reauthorization email to a new future time."""
        with transaction.atomic():
            obj = (
                ScheduledEmail.objects.select_for_update()
                .filter(id=scheduled_id, user=user)
                .first()
            )
            if obj is None:
                raise ResourceNotFoundError(
                    "Scheduled email was not found.", code="scheduled_email_not_found"
                )
            if obj.status not in EDITABLE_SCHEDULED_STATUSES:
                raise ScheduleStateError(
                    f"Cannot reschedule an email with status '{HONEST_SCHEDULED_STATUS_LABELS.get(obj.status, obj.status)}'.",
                    code="scheduled_email_not_reschedulable",
                )

            resolved = parse_and_validate_local_schedule(
                local_date=data.get("local_date"),
                local_time=data.get("local_time"),
                scheduled_for=data.get("scheduled_for"),
                timezone_name=data.get("timezone") or obj.timezone_name,
                dst_fold=data.get("dst_fold"),
                now_utc=timezone.now(),
                min_lead_seconds=self._get_min_lead(),
                max_horizon_days=self._get_max_horizon_days(),
            )

            # Verify bound connection if recovering from reauth state
            if obj.status == ScheduledEmailStatus.NEEDS_REAUTHORIZATION.value:
                self._require_verified_connection(
                    user,
                    connection_id=obj.sender_connection_id,
                    expected_email=obj.sender_email_snapshot,
                )

            previous_utc = obj.scheduled_for_utc.isoformat()
            obj.scheduled_for_utc = resolved.utc_datetime
            obj.timezone_name = resolved.timezone_name
            obj.dst_fold = resolved.dst_fold
            obj.local_scheduled_label = resolved.local_label[:128]
            obj.status = ScheduledEmailStatus.SCHEDULED.value
            obj.next_retry_at_utc = None
            obj.last_error_code = ""
            obj.last_error_category = ""
            obj.last_error_message = ""
            obj.save(
                update_fields=[
                    "scheduled_for_utc",
                    "timezone_name",
                    "dst_fold",
                    "local_scheduled_label",
                    "status",
                    "next_retry_at_utc",
                    "last_error_code",
                    "last_error_category",
                    "last_error_message",
                    "updated_at",
                ]
            )

        record_audit_event(
            user=user,
            action=AuditAction.SCHEDULED_EMAIL_RESCHEDULED,
            ip_address=ip_address,
            user_agent=user_agent,
            metadata={
                "scheduled_email_id": str(obj.id),
                "previous_utc": previous_utc,
                "new_utc": obj.scheduled_for_utc.isoformat(),
                "timezone": obj.timezone_name,
            },
        )
        return self.serialize_scheduled_email(obj, include_body=True, include_attempts=True)

    def cancel_scheduled_email(
        self,
        *,
        user,
        scheduled_id,
        reason: str = "",
        ip_address: str | None = None,
        user_agent: str = "",
    ) -> dict:
        """Atomically cancel a pending scheduled email.

        Returns an honest 409 Conflict if the worker has already claimed it (`processing`),
        sent it (`sent`), or if the Gmail send outcome is uncertain (`outcome_unknown`).
        """
        with transaction.atomic():
            obj = (
                ScheduledEmail.objects.select_for_update()
                .filter(id=scheduled_id, user=user)
                .first()
            )
            if obj is None:
                raise ResourceNotFoundError(
                    "Scheduled email was not found.", code="scheduled_email_not_found"
                )
            if obj.status == ScheduledEmailStatus.PROCESSING.value:
                raise ScheduleConflictError(
                    "This email is already being sent by the background worker and can no longer be cancelled.",
                    code="already_processing",
                )
            if obj.status == ScheduledEmailStatus.SENT.value:
                raise ScheduleConflictError(
                    "This email was already accepted by Gmail and cannot be cancelled.",
                    code="already_sent",
                )
            if obj.status == ScheduledEmailStatus.OUTCOME_UNKNOWN.value:
                raise ScheduleConflictError(
                    "Gmail may have already received this email. Use 'Check Status (Reconcile)' instead of cancelling.",
                    code="outcome_uncertain",
                )
            if obj.status == ScheduledEmailStatus.CANCELLED.value:
                return self.serialize_scheduled_email(obj, include_body=True, include_attempts=True)

            obj.status = ScheduledEmailStatus.CANCELLED.value
            obj.cancelled_at = timezone.now()
            obj.cancel_reason = str(reason or "").strip()[:200]
            obj.claimed_by = ""
            obj.claim_expires_at = None
            obj.next_retry_at_utc = None
            obj.save(
                update_fields=[
                    "status",
                    "cancelled_at",
                    "cancel_reason",
                    "claimed_by",
                    "claim_expires_at",
                    "next_retry_at_utc",
                    "updated_at",
                ]
            )

        record_audit_event(
            user=user,
            action=AuditAction.SCHEDULED_EMAIL_CANCELLED,
            ip_address=ip_address,
            user_agent=user_agent,
            metadata={"scheduled_email_id": str(obj.id)},
        )
        return self.serialize_scheduled_email(obj, include_body=True, include_attempts=True)

    def reconcile_scheduled_email(
        self,
        *,
        user,
        scheduled_id,
        ip_address: str | None = None,
        user_agent: str = "",
    ) -> dict:
        """Read-only reconciliation for `outcome_unknown` scheduled sends via Phase 16."""
        obj = ScheduledEmail.objects.filter(id=scheduled_id, user=user).first()
        if obj is None:
            raise ResourceNotFoundError(
                "Scheduled email was not found.", code="scheduled_email_not_found"
            )
        if not obj.latest_send_attempt_id:
            raise ScheduleStateError(
                "No underlying Gmail send attempt is linked to this scheduled email yet.",
                code="no_send_attempt",
            )

        reconciled = self.send_service.reconcile_send_attempt(
            user=user,
            attempt_id=obj.latest_send_attempt_id,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        attempt_status = reconciled.get("status")
        now = timezone.now()

        if attempt_status == EmailSendStatus.SENT:
            obj.status = ScheduledEmailStatus.SENT.value
            obj.sent_at = obj.sent_at or now
            obj.last_error_code = ""
            obj.last_error_category = ""
            obj.last_error_message = ""
            obj.save(
                update_fields=[
                    "status",
                    "sent_at",
                    "last_error_code",
                    "last_error_category",
                    "last_error_message",
                    "updated_at",
                ]
            )
            ScheduledEmailAttempt.objects.create(
                scheduled_email=obj,
                attempt_number=obj.attempt_count,
                worker_id="reconcile",
                status=ScheduledAttemptStatus.RECONCILED_SENT.value,
                send_attempt_id=obj.latest_send_attempt_id,
                provider_message_id=str(reconciled.get("provider_message_id") or "")[:160],
                safe_message="Reconciled via Gmail Sent lookup: accepted by Gmail.",
                completed_at=now,
            )
            create_deduped_notification(
                user=user,
                dedup_key=f"sched_sent:{obj.id}",
                title="Scheduled email confirmed by Gmail",
                message=f"Gmail accepted your scheduled email '{obj.subject[:80]}' (confirmed during status check).",
                category="email",
                event_type=NotificationEventType.SCHEDULED_EMAIL_SENT.value,
                severity="success",
                action_url="/app/email/scheduled",
                related_object_type="scheduled_email",
                related_object_id=str(obj.id),
                preference_field="scheduled_email_reminders",
            )
        else:
            ScheduledEmailAttempt.objects.create(
                scheduled_email=obj,
                attempt_number=obj.attempt_count,
                worker_id="reconcile",
                status=ScheduledAttemptStatus.RECONCILED_NOT_FOUND.value,
                send_attempt_id=obj.latest_send_attempt_id,
                safe_message="Read-only check did not yet locate the message in Gmail Sent. Not resent automatically.",
                completed_at=now,
            )

        return {
            "scheduled_email": self.serialize_scheduled_email(
                obj, include_body=True, include_attempts=True
            ),
            "reconciliation": reconciled,
        }

    # ------------------------------------------------------------------
    # Durable Background Worker Methods
    # ------------------------------------------------------------------

    def recover_stale_claims(self, *, now_utc=None) -> int:
        """Mark expired `processing` leases as `outcome_unknown` if a send attempt exists,
        or release back to `scheduled` if the worker crashed before issuing any send attempt.
        """
        now = now_utc or timezone.now()
        recovered = 0
        with transaction.atomic():
            stale_rows = list(
                ScheduledEmail.objects.select_for_update(skip_locked=True).filter(
                    status=ScheduledEmailStatus.PROCESSING.value,
                    claim_expires_at__lte=now,
                )
            )
            for row in stale_rows:
                existing_send = EmailSendAttempt.objects.filter(
                    user=row.user,
                    idempotency_key=row.idempotency_key,
                ).first()
                if existing_send is not None:
                    row.latest_send_attempt = existing_send
                    if existing_send.status == EmailSendStatus.SENT:
                        row.status = ScheduledEmailStatus.SENT.value
                        row.sent_at = existing_send.sent_at or now
                        row.last_error_message = ""
                    else:
                        row.status = ScheduledEmailStatus.OUTCOME_UNKNOWN.value
                        row.last_error_code = "stale_worker_claim"
                        row.last_error_category = ErrorCategory.AMBIGUOUS_UNKNOWN.value
                        row.last_error_message = (
                            "Background worker lease expired after send began. "
                            "Run read-only status reconciliation before taking further action."
                        )
                else:
                    row.status = ScheduledEmailStatus.SCHEDULED.value
                    row.last_error_code = "stale_claim_released"
                    row.last_error_message = "Worker lease expired before sending started; re-queued safely."
                row.claimed_by = ""
                row.claimed_at = None
                row.claim_expires_at = None
                row.save(
                    update_fields=[
                        "status",
                        "latest_send_attempt",
                        "sent_at",
                        "last_error_code",
                        "last_error_category",
                        "last_error_message",
                        "claimed_by",
                        "claimed_at",
                        "claim_expires_at",
                        "updated_at",
                    ]
                )
                recovered += 1
        return recovered

    def claim_due_scheduled_emails(
        self,
        *,
        worker_id: str,
        batch_size: int | None = None,
        now_utc=None,
    ) -> list[uuid.UUID]:
        """Atomically claim due `scheduled` rows using `select_for_update(skip_locked=True)`."""
        if not bool(getattr(settings, "SCHEDULER_ENABLED", True)):
            return []
        now = now_utc or timezone.now()
        limit = batch_size or int(getattr(settings, "SCHEDULER_BATCH_SIZE", 25))
        lease_until = now + timedelta(seconds=self._get_claim_ttl_seconds())

        claimed_ids: list[uuid.UUID] = []
        with transaction.atomic():
            due_qs = (
                ScheduledEmail.objects.select_for_update(skip_locked=True)
                .filter(status=ScheduledEmailStatus.SCHEDULED.value)
                .filter(
                    Q(next_retry_at_utc__isnull=True, scheduled_for_utc__lte=now)
                    | Q(next_retry_at_utc__isnull=False, next_retry_at_utc__lte=now)
                )
                .order_by("scheduled_for_utc")[:limit]
            )
            for row in due_qs:
                row.status = ScheduledEmailStatus.PROCESSING.value
                row.claimed_by = worker_id[:120]
                row.claimed_at = now
                row.claim_expires_at = lease_until
                row.attempt_count += 1
                row.save(
                    update_fields=[
                        "status",
                        "claimed_by",
                        "claimed_at",
                        "claim_expires_at",
                        "attempt_count",
                        "updated_at",
                    ]
                )
                claimed_ids.append(row.id)
        return claimed_ids

    def process_claimed_scheduled_email(self, scheduled_id, *, worker_id: str) -> dict:
        """Execute a single previously claimed ScheduledEmail OUTSIDE any open DB transaction."""
        obj = (
            ScheduledEmail.objects.select_related("user", "sender_connection")
            .filter(id=scheduled_id)
            .first()
        )
        if obj is None:
            return {"status": "missing"}
        if obj.status != ScheduledEmailStatus.PROCESSING.value or obj.claimed_by != worker_id[:120]:
            return {"status": "skipped_not_owner", "current_status": obj.status}

        attempt_log = ScheduledEmailAttempt.objects.create(
            scheduled_email=obj,
            attempt_number=obj.attempt_count,
            worker_id=worker_id[:120],
            status=ScheduledAttemptStatus.STARTED.value,
        )

        # 1. Verify the exact bound sender connection (NEVER silently switch accounts)
        conn = obj.sender_connection
        conn_valid = (
            conn is not None
            and conn.user_id == obj.user_id
            and conn.is_active
            and conn.connection_status == ConnectionStatus.CONNECTED
            and self._connection_has_send_scope(conn)
            and (conn.google_email or "").strip().lower() == obj.sender_email_snapshot.lower()
        )
        if not conn_valid:
            msg = (
                "The Gmail account selected when scheduling this email is disconnected, "
                "changed, or missing send permission. Reauthorize the original account to resend."
            )
            return self._finalize_outcome(
                obj=obj,
                attempt_log=attempt_log,
                new_status=ScheduledEmailStatus.NEEDS_REAUTHORIZATION.value,
                attempt_status=ScheduledAttemptStatus.NEEDS_REAUTHORIZATION.value,
                error_code="sender_connection_disconnected",
                error_category=ErrorCategory.REAUTHORIZATION_REQUIRED.value,
                safe_message=msg,
                audit_action=AuditAction.SCHEDULED_EMAIL_REAUTH_REQUIRED,
                notif_event=NotificationEventType.SCHEDULED_EMAIL_REAUTH.value,
                notif_title="Gmail reauthorization needed for scheduled email",
                notif_severity="warning",
            )

        # 2. Invoke Phase 16 GmailSendService OUTSIDE any DB transaction using stable idempotency_key
        send_payload = {
            "idempotency_key": obj.idempotency_key,
            "from_email": obj.sender_email_snapshot,
            "to_recipients": list(obj.to_emails or []),
            "cc_recipients": list(obj.cc_emails or []),
            "bcc_recipients": list(obj.bcc_emails or []),
            "subject": obj.subject,
            "body_html": obj.body_html,
            "body_text": obj.body_text,
            "attachment_ids": list(obj.attachment_ids or []),
            "draft_id": str(obj.draft_id) if obj.draft_id else None,
            "confirmed": True,
        }

        try:
            result = self.send_service.send_message(
                user=obj.user,
                data=send_payload,
                ip_address=None,
                user_agent=f"MailGeniusAutomationWorker/{worker_id[:40]}",
            )
        except GmailIntegrationError as exc:
            err_code = getattr(exc, "code", "gmail_send_error")
            http_status = getattr(exc, "status_code", None)
            category = classify_send_error(err_code, http_status=http_status)
            safe_msg = sanitize_diagnostic_message(getattr(exc, "message", str(exc)))
            return self._handle_send_failure(
                obj=obj,
                attempt_log=attempt_log,
                error_code=err_code,
                category=category,
                safe_message=safe_msg,
            )
        except Exception as exc:
            # Unexpected timeout / transport failure -> classify conservatively as outcome_unknown
            safe_msg = sanitize_diagnostic_message(
                "Unexpected error while communicating with Gmail. Use status reconciliation before resending."
            )
            logger.warning(
                "ScheduledEmail %s encountered unexpected transport failure (%s)",
                obj.id,
                type(exc).__name__,
            )
            return self._handle_send_failure(
                obj=obj,
                attempt_log=attempt_log,
                error_code="send_outcome_unknown",
                category=ErrorCategory.AMBIGUOUS_UNKNOWN.value,
                safe_message=safe_msg,
            )

        # Link latest EmailSendAttempt if present
        linked_attempt = None
        if result.get("id"):
            linked_attempt = EmailSendAttempt.objects.filter(
                id=result["id"], user=obj.user
            ).first()
            if linked_attempt is not None:
                obj.latest_send_attempt = linked_attempt

        result_status = str(result.get("status") or "").lower()
        provider_msg_id = str(result.get("provider_message_id") or "")[:160]

        if result_status == EmailSendStatus.SENT:
            return self._finalize_outcome(
                obj=obj,
                attempt_log=attempt_log,
                new_status=ScheduledEmailStatus.SENT.value,
                attempt_status=ScheduledAttemptStatus.SENT.value,
                provider_message_id=provider_msg_id,
                safe_message="Accepted by Gmail API for sending.",
                audit_action=AuditAction.SCHEDULED_EMAIL_SENT,
                notif_event=NotificationEventType.SCHEDULED_EMAIL_SENT.value,
                notif_title="Scheduled email accepted by Gmail",
                notif_severity="success",
            )

        if result_status == EmailSendStatus.UNKNOWN:
            return self._finalize_outcome(
                obj=obj,
                attempt_log=attempt_log,
                new_status=ScheduledEmailStatus.OUTCOME_UNKNOWN.value,
                attempt_status=ScheduledAttemptStatus.OUTCOME_UNKNOWN.value,
                error_code=str(result.get("error_code") or "gmail_send_uncertain"),
                error_category=ErrorCategory.AMBIGUOUS_UNKNOWN.value,
                safe_message=(
                    "Gmail response was ambiguous (timeout or connection reset). "
                    "Not retried automatically to prevent duplicate emails. Run status check."
                ),
                audit_action=AuditAction.SCHEDULED_EMAIL_UNCERTAIN,
                notif_event=NotificationEventType.SCHEDULED_EMAIL_UNCERTAIN.value,
                notif_title="Scheduled email status is uncertain",
                notif_severity="warning",
            )

        err_code = str(result.get("error_code") or "gmail_send_failed")
        category = classify_send_error(err_code)
        safe_msg = sanitize_diagnostic_message(
            result.get("error_message") or "Gmail rejected or could not send the scheduled email."
        )
        return self._handle_send_failure(
            obj=obj,
            attempt_log=attempt_log,
            error_code=err_code,
            category=category,
            safe_message=safe_msg,
        )

    def _handle_send_failure(
        self,
        *,
        obj: ScheduledEmail,
        attempt_log: ScheduledEmailAttempt,
        error_code: str,
        category: str,
        safe_message: str,
    ) -> dict:
        if category == ErrorCategory.AMBIGUOUS_UNKNOWN.value:
            return self._finalize_outcome(
                obj=obj,
                attempt_log=attempt_log,
                new_status=ScheduledEmailStatus.OUTCOME_UNKNOWN.value,
                attempt_status=ScheduledAttemptStatus.OUTCOME_UNKNOWN.value,
                error_code=error_code,
                error_category=category,
                safe_message=safe_message
                or "Gmail send outcome is uncertain. Not auto-retried; reconcile before resending.",
                audit_action=AuditAction.SCHEDULED_EMAIL_UNCERTAIN,
                notif_event=NotificationEventType.SCHEDULED_EMAIL_UNCERTAIN.value,
                notif_title="Scheduled email status is uncertain",
                notif_severity="warning",
            )

        if category == ErrorCategory.REAUTHORIZATION_REQUIRED.value:
            return self._finalize_outcome(
                obj=obj,
                attempt_log=attempt_log,
                new_status=ScheduledEmailStatus.NEEDS_REAUTHORIZATION.value,
                attempt_status=ScheduledAttemptStatus.NEEDS_REAUTHORIZATION.value,
                error_code=error_code,
                error_category=category,
                safe_message=safe_message
                or "Reconnect or reauthorize your Gmail account to send this email.",
                audit_action=AuditAction.SCHEDULED_EMAIL_REAUTH_REQUIRED,
                notif_event=NotificationEventType.SCHEDULED_EMAIL_REAUTH.value,
                notif_title="Gmail reauthorization needed for scheduled email",
                notif_severity="warning",
            )

        # Transient retryable failure: schedule backoff using the EXACT same idempotency_key
        if (
            category == ErrorCategory.TRANSIENT_RETRYABLE.value
            and obj.attempt_count < obj.max_attempts
        ):
            now = timezone.now()
            backoff_idx = min(obj.attempt_count - 1, len(_RETRY_BACKOFF_SECONDS) - 1)
            retry_at = now + timedelta(seconds=_RETRY_BACKOFF_SECONDS[backoff_idx])
            obj.status = ScheduledEmailStatus.SCHEDULED.value
            obj.next_retry_at_utc = retry_at
            obj.claimed_by = ""
            obj.claimed_at = None
            obj.claim_expires_at = None
            obj.last_error_code = error_code[:64]
            obj.last_error_category = category[:40]
            obj.last_error_message = safe_message[:300]
            obj.save(
                update_fields=[
                    "status",
                    "next_retry_at_utc",
                    "claimed_by",
                    "claimed_at",
                    "claim_expires_at",
                    "last_error_code",
                    "last_error_category",
                    "last_error_message",
                    "latest_send_attempt",
                    "updated_at",
                ]
            )
            attempt_log.status = ScheduledAttemptStatus.RETRY_SCHEDULED.value
            attempt_log.error_code = error_code[:64]
            attempt_log.error_category = category[:40]
            attempt_log.safe_message = (
                f"Transient error; retry scheduled for {retry_at.isoformat()}."
            )[:300]
            attempt_log.completed_at = now
            attempt_log.save()
            return {"status": "retry_scheduled", "next_retry_at_utc": retry_at.isoformat()}

        return self._finalize_outcome(
            obj=obj,
            attempt_log=attempt_log,
            new_status=ScheduledEmailStatus.FAILED.value,
            attempt_status=ScheduledAttemptStatus.FAILED.value,
            error_code=error_code,
            error_category=category,
            safe_message=safe_message or "Scheduled email failed to send.",
            audit_action=AuditAction.SCHEDULED_EMAIL_FAILED,
            notif_event=NotificationEventType.SCHEDULED_EMAIL_FAILED.value,
            notif_title="Scheduled email failed",
            notif_severity="error",
        )

    def _finalize_outcome(
        self,
        *,
        obj: ScheduledEmail,
        attempt_log: ScheduledEmailAttempt,
        new_status: str,
        attempt_status: str,
        safe_message: str,
        audit_action: str,
        notif_event: str,
        notif_title: str,
        notif_severity: str,
        provider_message_id: str = "",
        error_code: str = "",
        error_category: str = "",
    ) -> dict:
        now = timezone.now()
        obj.status = new_status
        obj.claimed_by = ""
        obj.claimed_at = None
        obj.claim_expires_at = None
        obj.next_retry_at_utc = None
        if new_status == ScheduledEmailStatus.SENT.value:
            obj.sent_at = now
            obj.last_error_code = ""
            obj.last_error_category = ""
            obj.last_error_message = ""
        else:
            obj.last_error_code = error_code[:64]
            obj.last_error_category = error_category[:40]
            obj.last_error_message = safe_message[:300]
        obj.save(
            update_fields=[
                "status",
                "sent_at",
                "claimed_by",
                "claimed_at",
                "claim_expires_at",
                "next_retry_at_utc",
                "last_error_code",
                "last_error_category",
                "last_error_message",
                "latest_send_attempt",
                "updated_at",
            ]
        )

        attempt_log.status = attempt_status
        attempt_log.send_attempt_id = obj.latest_send_attempt_id
        attempt_log.provider_message_id = provider_message_id[:160]
        attempt_log.error_code = error_code[:64]
        attempt_log.error_category = error_category[:40]
        attempt_log.safe_message = safe_message[:300]
        attempt_log.completed_at = now
        attempt_log.save()

        record_audit_event(
            user=obj.user,
            action=audit_action,
            metadata={
                "scheduled_email_id": str(obj.id),
                "status": new_status,
                "attempt_count": obj.attempt_count,
                "error_code": error_code[:64] if error_code else None,
            },
        )

        if new_status == ScheduledEmailStatus.SENT.value:
            notif_msg = f"Gmail accepted your scheduled email '{obj.subject[:80]}' for sending."
        else:
            notif_msg = f"Scheduled email '{obj.subject[:80]}': {safe_message[:220]}"

        create_deduped_notification(
            user=obj.user,
            dedup_key=f"sched_{new_status}:{obj.id}:{obj.attempt_count}",
            title=notif_title,
            message=notif_msg,
            category="email",
            event_type=notif_event,
            severity=notif_severity,
            action_url="/app/email/scheduled",
            related_object_type="scheduled_email",
            related_object_id=str(obj.id),
            preference_field="scheduled_email_reminders",
        )

        # Dispatch controlled automation rules listening for scheduled_email_terminal_state
        try:
            from apps.automation.services.automation_service import EmailAutomationService

            EmailAutomationService().dispatch_trigger_event(
                user=obj.user,
                trigger_type=AutomationTriggerType.SCHEDULED_EMAIL_TERMINAL_STATE.value,
                event_id=f"sched:{obj.id}:{new_status}",
                event_context={
                    "scheduled_email_id": str(obj.id),
                    "scheduled_email_status": new_status,
                    "subject": obj.subject,
                    "recipients": list(obj.to_emails or []),
                    "recipient_email": (obj.to_emails[0] if obj.to_emails else ""),
                    "send_attempt_id": str(obj.latest_send_attempt_id)
                    if obj.latest_send_attempt_id
                    else None,
                },
                recursion_depth=1 if obj.origin_automation_id else 0,
                origin_automation_id=obj.origin_automation_id,
            )
        except Exception as exc:
            logger.warning(
                "Automation dispatch after scheduled email %s failed safely: %s",
                obj.id,
                type(exc).__name__,
            )

        return {"status": new_status, "scheduled_email_id": str(obj.id)}

    def run_due_batch(self, *, worker_id: str | None = None, batch_size: int | None = None) -> dict:
        """Recover stale claims, claim due scheduled emails, and process each independently."""
        wid = worker_id or f"worker-{uuid.uuid4().hex[:8]}"
        recovered = self.recover_stale_claims()
        claimed_ids = self.claim_due_scheduled_emails(worker_id=wid, batch_size=batch_size)
        outcomes: dict[str, int] = {}
        for sid in claimed_ids:
            res = self.process_claimed_scheduled_email(sid, worker_id=wid)
            key = res.get("status", "unknown")
            outcomes[key] = outcomes.get(key, 0) + 1
        return {
            "worker_id": wid,
            "recovered_stale": recovered,
            "claimed_count": len(claimed_ids),
            "outcomes": outcomes,
        }
