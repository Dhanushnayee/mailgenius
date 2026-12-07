"""Follow-up reminder management & AI follow-up suggestion service (Module B).

Invariants:
- Preserves honest source distinction: `mailgenius_sent`, `gmail_imported_sent`,
  `gmail_received`, and `manual` (never assumes every synced Gmail message was sent by user!).
- A reminder is NOT permission to send an email.
- Snoozing always preserves `original_remind_at_utc` and increments `snooze_count`.
- AI follow-up generation reuses the single Phase 9 `AIService` (`followup_generate` 1.0.0)
  and NEVER automatically sends any email.
"""

from __future__ import annotations

import logging
import uuid
from datetime import timedelta

from django.conf import settings
from django.db.models import Q
from django.utils import timezone

from apps.accounts.constants import AuditAction
from apps.accounts.services.audit_service import record_audit_event
from apps.ai_engine.services.ai_service import AIService
from apps.automation.constants import (
    FOLLOWUP_ALLOWED_LENGTHS,
    FOLLOWUP_ALLOWED_TONES,
    FOLLOWUP_OBJECTIVE_METADATA,
    FOLLOWUP_PRIORITY_CHOICES,
    FOLLOWUP_SOURCE_LABELS,
    AutomationTriggerType,
    FollowUpObjective,
    FollowUpPriority,
    FollowUpSourceType,
    FollowUpStatus,
    NotificationEventType,
)
from apps.automation.datetime_utils import (
    classify_followup_bucket,
    format_utc_in_timezone,
    parse_and_validate_local_schedule,
)
from apps.automation.exceptions import (
    QuotaExceededError,
    ResourceNotFoundError,
    ScheduleStateError,
    ScheduleValidationError,
)
from apps.automation.models import FollowUp
from apps.automation.rule_engine import (
    normalize_email_list,
    normalize_followup_ai_response,
    text_to_safe_html,
)
from apps.automation.services.notification_service import create_deduped_notification
from apps.emails.constants import DraftStatus
from apps.emails.models import EmailDraft
from apps.gmail.models import EmailSendAttempt, GmailMessage

logger = logging.getLogger("mailgenius.automation.followups")

VALID_PRIORITIES = frozenset(c[0] for c in FOLLOWUP_PRIORITY_CHOICES)


def _extract_first_recipient(recipient_metadata) -> tuple[str, str]:
    """Safely extract `(email, name)` from Phase 15/16 JSON recipient metadata."""
    if not isinstance(recipient_metadata, list):
        return "", ""
    for item in recipient_metadata:
        if isinstance(item, str) and "@" in item:
            return item.strip().lower(), ""
        if isinstance(item, dict):
            email = str(item.get("email") or item.get("address") or "").strip().lower()
            name = str(item.get("name") or "").strip()[:160]
            if email:
                return email, name
    return "", ""


class FollowUpService:
    """Service layer for Phase 18 follow-up reminders and AI follow-up suggestions."""

    def __init__(self, *, ai_service: AIService | None = None):
        self._ai_service = ai_service

    @property
    def ai_service(self) -> AIService:
        if self._ai_service is None:
            self._ai_service = AIService()
        return self._ai_service

    def _serialize_followup(self, obj: FollowUp, *, now_utc=None) -> dict:
        now = now_utc or timezone.now()
        remind_info = format_utc_in_timezone(obj.remind_at_utc, obj.timezone_name)
        orig_info = format_utc_in_timezone(obj.original_remind_at_utc, obj.timezone_name)
        bucket = classify_followup_bucket(
            obj.remind_at_utc, obj.status, obj.timezone_name, now_utc=now
        )
        return {
            "id": str(obj.id),
            "source_type": obj.source_type,
            "source_label": FOLLOWUP_SOURCE_LABELS.get(obj.source_type, obj.source_type),
            "send_attempt_id": str(obj.send_attempt_id) if obj.send_attempt_id else None,
            "gmail_message_id": str(obj.gmail_message_id) if obj.gmail_message_id else None,
            "gmail_thread_id": obj.gmail_thread_id,
            "recipient_email": obj.recipient_email,
            "recipient_name": obj.recipient_name,
            "subject": obj.subject,
            "snippet_preview": obj.snippet_preview,
            "remind_at_utc": obj.remind_at_utc.isoformat(),
            "original_remind_at_utc": obj.original_remind_at_utc.isoformat(),
            "timezone": obj.timezone_name,
            "dst_fold": obj.dst_fold,
            "local_date": remind_info["local_date"],
            "local_time": remind_info["local_time"],
            "local_label": remind_info["local_label"],
            "original_local_label": orig_info["local_label"],
            "purpose": obj.purpose,
            "priority": obj.priority,
            "notes": obj.notes,
            "status": obj.status,
            "bucket": bucket,
            "snooze_count": obj.snooze_count,
            "last_snoozed_at": obj.last_snoozed_at.isoformat() if obj.last_snoozed_at else None,
            "completed_at": obj.completed_at.isoformat() if obj.completed_at else None,
            "cancelled_at": obj.cancelled_at.isoformat() if obj.cancelled_at else None,
            "generated_draft_id": str(obj.generated_draft_id) if obj.generated_draft_id else None,
            "scheduled_email_id": str(obj.scheduled_email_id) if obj.scheduled_email_id else None,
            "origin_automation_id": str(obj.origin_automation_id)
            if obj.origin_automation_id
            else None,
            "reminder_only_note": "Reminders never automatically send emails. Review and confirm before sending or scheduling.",
            "created_at": obj.created_at.isoformat() if obj.created_at else None,
            "updated_at": obj.updated_at.isoformat() if obj.updated_at else None,
        }

    def create_followup(
        self,
        *,
        user,
        data: dict,
        ip_address: str | None = None,
        user_agent: str = "",
        origin_automation_id: uuid.UUID | None = None,
    ) -> dict:
        from apps.automation.constants import ACTIVE_FOLLOWUP_STATUSES
        from apps.billing.services.entitlement_service import EntitlementService

        entitlement_svc = EntitlementService()
        entitlement_svc.enforce_feature_if_plans_seeded(user, "follow_ups")
        active_followup_count = FollowUp.objects.filter(
            user=user, status__in=list(ACTIVE_FOLLOWUP_STATUSES)
        ).count()
        entitlement_svc.enforce_limit_if_plans_seeded(
            user,
            limit_key="active_followups",
            current_usage=active_followup_count,
            increment=1,
        )

        source_type = FollowUpSourceType.MANUAL.value
        send_attempt = None
        gmail_message = None
        gmail_thread_id = str(data.get("gmail_thread_id") or "").strip()[:160]
        recipient_email = ""
        recipient_name = str(data.get("recipient_name") or "").strip()[:160]
        subject = str(data.get("subject") or "").strip()[:255]
        snippet_preview = str(data.get("snippet_preview") or "").strip()[:320]

        if data.get("send_attempt_id"):
            send_attempt = EmailSendAttempt.objects.filter(
                id=data["send_attempt_id"], user=user
            ).first()
            if send_attempt is None:
                raise ResourceNotFoundError(
                    "Referenced sent email attempt was not found.", code="send_attempt_not_found"
                )
            source_type = FollowUpSourceType.MAILGENIUS_SENT.value
            rec_email, rec_name = _extract_first_recipient(send_attempt.to_recipients)
            recipient_email = rec_email
            if not recipient_name:
                recipient_name = rec_name
            if not subject:
                subject = str(getattr(send_attempt, "subject_snapshot", "") or getattr(send_attempt, "subject", "") or "Follow-up")[:255]
            if not gmail_thread_id:
                gmail_thread_id = str(send_attempt.provider_thread_id or "")[:160]

        elif data.get("gmail_message_id"):
            gmail_message = GmailMessage.objects.filter(
                id=data["gmail_message_id"], user=user, is_deleted=False
            ).first()
            if gmail_message is None:
                raise ResourceNotFoundError(
                    "Referenced synced Gmail message was not found.", code="gmail_message_not_found"
                )
            labels = {str(lbl).upper() for lbl in (gmail_message.label_ids or [])}
            # Honest source distinction: NEVER assume every Gmail message was sent by user!
            if "SENT" in labels:
                source_type = FollowUpSourceType.GMAIL_IMPORTED_SENT.value
                rec_email, rec_name = _extract_first_recipient(gmail_message.recipient_metadata)
                recipient_email = rec_email
                if not recipient_name:
                    recipient_name = rec_name
            else:
                source_type = FollowUpSourceType.GMAIL_RECEIVED.value
                recipient_email = (gmail_message.sender_email or "").strip().lower()
                if not recipient_name:
                    recipient_name = (gmail_message.sender_name or "").strip()[:160]
            if not subject:
                subject = (gmail_message.subject or "(No subject)")[:255]
            if not snippet_preview:
                snippet_preview = (gmail_message.snippet or "")[:320]
            if not gmail_thread_id:
                gmail_thread_id = (gmail_message.gmail_thread_id or "")[:160]

        if data.get("recipient_email"):
            recipient_email = normalize_email_list(
                [data["recipient_email"]], field_name="recipient_email", required=True
            )[0]

        if not subject:
            raise ScheduleValidationError(
                "A subject or reminder title is required.",
                field_errors={"subject": ["Subject is required."]},
            )

        priority = str(data.get("priority") or FollowUpPriority.MEDIUM.value).strip().lower()
        if priority not in VALID_PRIORITIES:
            raise ScheduleValidationError(
                f"Invalid priority '{priority}'.",
                field_errors={"priority": ["Choose low, medium, high, or urgent."]},
            )

        tz_name = data.get("timezone") or "UTC"
        resolved = parse_and_validate_local_schedule(
            local_date=data.get("local_date"),
            local_time=data.get("local_time"),
            scheduled_for=data.get("remind_at") or data.get("scheduled_for"),
            timezone_name=tz_name,
            dst_fold=data.get("dst_fold"),
            now_utc=timezone.now(),
            min_lead_seconds=30,
            max_horizon_days=int(getattr(settings, "SCHEDULER_MAX_HORIZON_DAYS", 365)),
            field_name="remind_at",
        )

        followup = FollowUp.objects.create(
            user=user,
            source_type=source_type,
            send_attempt=send_attempt,
            gmail_message=gmail_message,
            gmail_thread_id=gmail_thread_id,
            recipient_email=recipient_email,
            recipient_name=recipient_name,
            subject=subject,
            snippet_preview=snippet_preview,
            remind_at_utc=resolved.utc_datetime,
            original_remind_at_utc=resolved.utc_datetime,
            timezone_name=resolved.timezone_name,
            dst_fold=resolved.dst_fold,
            purpose=str(data.get("purpose") or "").strip()[:220],
            priority=priority,
            notes=str(data.get("notes") or "").strip()[:2000],
            status=FollowUpStatus.PENDING.value,
            origin_automation_id=origin_automation_id,
        )

        record_audit_event(
            user=user,
            action=AuditAction.FOLLOWUP_CREATED,
            ip_address=ip_address,
            user_agent=user_agent,
            metadata={
                "followup_id": str(followup.id),
                "source_type": source_type,
                "priority": priority,
                "remind_at_utc": followup.remind_at_utc.isoformat(),
            },
        )
        return self._serialize_followup(followup)

    def list_followups(
        self,
        *,
        user,
        section: str | None = None,
        status_filter: str | None = None,
        priority_filter: str | None = None,
        search: str | None = None,
        limit: int = 100,
    ) -> dict:
        now = timezone.now()
        all_rows = list(FollowUp.objects.filter(user=user).order_by("remind_at_utc", "-created_at"))
        counts = {
            "today": 0,
            "upcoming": 0,
            "overdue": 0,
            "completed": 0,
            "snoozed": 0,
            "cancelled": 0,
            "all": len(all_rows),
        }

        serialized_all: list[dict] = []
        for row in all_rows:
            item = self._serialize_followup(row, now_utc=now)
            bucket = item["bucket"]
            if bucket in counts:
                counts[bucket] += 1
            serialized_all.append(item)

        filtered = serialized_all
        if section and section != "all":
            filtered = [item for item in filtered if item["bucket"] == section]
        if status_filter and status_filter != "all":
            filtered = [item for item in filtered if item["status"] == status_filter]
        if priority_filter and priority_filter != "all":
            filtered = [item for item in filtered if item["priority"] == priority_filter]
        if search and search.strip():
            term = search.strip().lower()
            filtered = [
                item
                for item in filtered
                if term in (item["subject"] or "").lower()
                or term in (item["recipient_email"] or "").lower()
                or term in (item["recipient_name"] or "").lower()
                or term in (item["purpose"] or "").lower()
            ]

        return {
            "items": filtered[: max(1, min(limit, 200))],
            "total": len(filtered),
            "counts": counts,
            "objectives": [
                {"value": key, **meta} for key, meta in FOLLOWUP_OBJECTIVE_METADATA.items()
            ],
        }

    def get_followup(self, *, user, followup_id) -> dict:
        obj = FollowUp.objects.filter(id=followup_id, user=user).first()
        if obj is None:
            raise ResourceNotFoundError("Follow-up reminder was not found.", code="followup_not_found")
        return self._serialize_followup(obj)

    def update_followup(
        self,
        *,
        user,
        followup_id,
        data: dict,
        ip_address: str | None = None,
        user_agent: str = "",
    ) -> dict:
        obj = FollowUp.objects.filter(id=followup_id, user=user).first()
        if obj is None:
            raise ResourceNotFoundError("Follow-up reminder was not found.", code="followup_not_found")
        if obj.status in (FollowUpStatus.COMPLETED.value, FollowUpStatus.CANCELLED.value):
            raise ScheduleStateError(
                f"Cannot edit a follow-up reminder that is already '{obj.status}'."
            )

        if "subject" in data:
            subj = str(data["subject"] or "").strip()[:255]
            if not subj:
                raise ScheduleValidationError(
                    "Subject cannot be empty.", field_errors={"subject": ["Required."]}
                )
            obj.subject = subj
        if "recipient_email" in data:
            raw_email = str(data["recipient_email"] or "").strip()
            obj.recipient_email = (
                normalize_email_list([raw_email], field_name="recipient_email", required=True)[0]
                if raw_email
                else ""
            )
        if "recipient_name" in data:
            obj.recipient_name = str(data["recipient_name"] or "").strip()[:160]
        if "purpose" in data:
            obj.purpose = str(data["purpose"] or "").strip()[:220]
        if "notes" in data:
            obj.notes = str(data["notes"] or "").strip()[:2000]
        if "priority" in data:
            prio = str(data["priority"] or "").strip().lower()
            if prio not in VALID_PRIORITIES:
                raise ScheduleValidationError("Invalid priority level.")
            obj.priority = prio
        if "scheduled_email_id" in data and data["scheduled_email_id"]:
            from apps.automation.models import ScheduledEmail

            sched = ScheduledEmail.objects.filter(
                id=data["scheduled_email_id"], user=user
            ).first()
            if sched is None:
                raise ResourceNotFoundError("Scheduled email not found.")
            obj.scheduled_email = sched

        if any(k in data for k in ("local_date", "local_time", "remind_at", "scheduled_for", "timezone")):
            resolved = parse_and_validate_local_schedule(
                local_date=data.get("local_date"),
                local_time=data.get("local_time"),
                scheduled_for=data.get("remind_at")
                or data.get("scheduled_for")
                or (
                    obj.remind_at_utc.isoformat()
                    if not (data.get("local_date") and data.get("local_time"))
                    else None
                ),
                timezone_name=data.get("timezone") or obj.timezone_name,
                dst_fold=data.get("dst_fold"),
                now_utc=timezone.now(),
                min_lead_seconds=30,
                max_horizon_days=int(getattr(settings, "SCHEDULER_MAX_HORIZON_DAYS", 365)),
                field_name="remind_at",
            )
            obj.remind_at_utc = resolved.utc_datetime
            obj.timezone_name = resolved.timezone_name
            obj.dst_fold = resolved.dst_fold
            obj.due_notified_at = None
            obj.overdue_notified_at = None
            if obj.status == FollowUpStatus.DUE.value:
                obj.status = FollowUpStatus.PENDING.value

        obj.save()
        record_audit_event(
            user=user,
            action=AuditAction.FOLLOWUP_UPDATED,
            ip_address=ip_address,
            user_agent=user_agent,
            metadata={"followup_id": str(obj.id)},
        )
        return self._serialize_followup(obj)

    def complete_followup(
        self,
        *,
        user,
        followup_id,
        ip_address: str | None = None,
        user_agent: str = "",
    ) -> dict:
        obj = FollowUp.objects.filter(id=followup_id, user=user).first()
        if obj is None:
            raise ResourceNotFoundError("Follow-up reminder was not found.", code="followup_not_found")
        if obj.status == FollowUpStatus.CANCELLED.value:
            raise ScheduleStateError("Cancelled follow-up reminders cannot be marked completed.")
        obj.status = FollowUpStatus.COMPLETED.value
        obj.completed_at = timezone.now()
        obj.save(update_fields=["status", "completed_at", "updated_at"])
        record_audit_event(
            user=user,
            action=AuditAction.FOLLOWUP_COMPLETED,
            ip_address=ip_address,
            user_agent=user_agent,
            metadata={"followup_id": str(obj.id)},
        )
        return self._serialize_followup(obj)

    def snooze_followup(
        self,
        *,
        user,
        followup_id,
        data: dict,
        ip_address: str | None = None,
        user_agent: str = "",
    ) -> dict:
        """Snooze a reminder while strictly preserving `original_remind_at_utc`."""
        obj = FollowUp.objects.filter(id=followup_id, user=user).first()
        if obj is None:
            raise ResourceNotFoundError("Follow-up reminder was not found.", code="followup_not_found")
        if obj.status in (FollowUpStatus.COMPLETED.value, FollowUpStatus.CANCELLED.value):
            raise ScheduleStateError(
                f"Cannot snooze a follow-up reminder that is already '{obj.status}'."
            )

        now = timezone.now()
        if data.get("snooze_hours") is not None:
            try:
                hours = int(data["snooze_hours"])
            except (TypeError, ValueError) as exc:
                raise ScheduleValidationError("snooze_hours must be an integer.") from exc
            if not (1 <= hours <= 24 * 60):
                raise ScheduleValidationError("snooze_hours must be between 1 and 1440.")
            new_utc = now + timedelta(hours=hours)
            new_tz = data.get("timezone") or obj.timezone_name
            new_fold = 0
        else:
            resolved = parse_and_validate_local_schedule(
                local_date=data.get("local_date"),
                local_time=data.get("local_time"),
                scheduled_for=data.get("remind_at") or data.get("scheduled_for"),
                timezone_name=data.get("timezone") or obj.timezone_name,
                dst_fold=data.get("dst_fold"),
                now_utc=now,
                min_lead_seconds=30,
                max_horizon_days=int(getattr(settings, "SCHEDULER_MAX_HORIZON_DAYS", 365)),
                field_name="remind_at",
            )
            new_utc = resolved.utc_datetime
            new_tz = resolved.timezone_name
            new_fold = resolved.dst_fold

        obj.remind_at_utc = new_utc
        obj.timezone_name = new_tz
        obj.dst_fold = new_fold
        obj.status = FollowUpStatus.SNOOZED.value
        obj.snooze_count += 1
        obj.last_snoozed_at = now
        obj.due_notified_at = None
        obj.overdue_notified_at = None
        # original_remind_at_utc intentionally untouched!
        obj.save(
            update_fields=[
                "remind_at_utc",
                "timezone_name",
                "dst_fold",
                "status",
                "snooze_count",
                "last_snoozed_at",
                "due_notified_at",
                "overdue_notified_at",
                "updated_at",
            ]
        )
        record_audit_event(
            user=user,
            action=AuditAction.FOLLOWUP_SNOOZED,
            ip_address=ip_address,
            user_agent=user_agent,
            metadata={
                "followup_id": str(obj.id),
                "snooze_count": obj.snooze_count,
                "new_remind_at_utc": obj.remind_at_utc.isoformat(),
                "original_remind_at_utc": obj.original_remind_at_utc.isoformat(),
            },
        )
        return self._serialize_followup(obj)

    def cancel_followup(
        self,
        *,
        user,
        followup_id,
        ip_address: str | None = None,
        user_agent: str = "",
    ) -> dict:
        obj = FollowUp.objects.filter(id=followup_id, user=user).first()
        if obj is None:
            raise ResourceNotFoundError("Follow-up reminder was not found.", code="followup_not_found")
        obj.status = FollowUpStatus.CANCELLED.value
        obj.cancelled_at = timezone.now()
        obj.save(update_fields=["status", "cancelled_at", "updated_at"])
        record_audit_event(
            user=user,
            action=AuditAction.FOLLOWUP_CANCELLED,
            ip_address=ip_address,
            user_agent=user_agent,
            metadata={"followup_id": str(obj.id)},
        )
        return self._serialize_followup(obj)

    def _check_daily_ai_followup_quota(self, user) -> None:
        from apps.accounts.models import AccountAuditLog

        limit = int(getattr(settings, "AUTOMATION_MAX_AI_FOLLOWUPS_PER_DAY", 30))
        since = timezone.now() - timedelta(hours=24)
        used = AccountAuditLog.objects.filter(
            user_id_snapshot=user.id,
            action=AuditAction.FOLLOWUP_DRAFT_GENERATED,
            created_at__gte=since,
        ).count()
        if used >= limit:
            raise QuotaExceededError(
                f"Daily AI follow-up suggestion limit ({limit}) reached. Try again later."
            )

    def generate_followup_draft(
        self,
        *,
        user,
        followup_id,
        data: dict,
        ip_address: str | None = None,
        user_agent: str = "",
    ) -> dict:
        """Generate 1–3 truthful AI follow-up draft variations via Phase 9 AIService.

        NEVER automatically sends any email. Optionally saves variation #1 as a local EmailDraft.
        """
        obj = (
            FollowUp.objects.select_related("gmail_message", "send_attempt")
            .filter(id=followup_id, user=user)
            .first()
        )
        if obj is None:
            raise ResourceNotFoundError("Follow-up reminder was not found.", code="followup_not_found")

        self._check_daily_ai_followup_quota(user)

        objective = str(
            data.get("objective") or FollowUpObjective.PROFESSIONAL_FOLLOWUP.value
        ).strip().lower()
        if objective not in FOLLOWUP_OBJECTIVE_METADATA:
            raise ScheduleValidationError(
                f"Unsupported follow-up objective '{objective}'.",
                field_errors={"objective": ["Choose a supported follow-up objective."]},
            )
        tone = str(data.get("tone") or "professional").strip().lower()
        if tone not in FOLLOWUP_ALLOWED_TONES:
            raise ScheduleValidationError("Unsupported tone.")
        length = str(data.get("length") or "short").strip().lower()
        if length not in FOLLOWUP_ALLOWED_LENGTHS:
            raise ScheduleValidationError("Unsupported target length.")
        try:
            variation_count = int(data.get("variation_count", 2))
        except (TypeError, ValueError):
            variation_count = 2
        variation_count = max(1, min(variation_count, 3))

        original_context_parts = []
        if obj.snippet_preview:
            original_context_parts.append(f"Snippet: {obj.snippet_preview[:320]}")
        if obj.gmail_message and obj.gmail_message.body_text:
            original_context_parts.append(
                f"Synced message excerpt: {obj.gmail_message.body_text[:1500]}"
            )
        original_context = "\n".join(original_context_parts) or "No original message body supplied."

        recipient_label = (
            f"{obj.recipient_name} <{obj.recipient_email}>"
            if obj.recipient_name and obj.recipient_email
            else (obj.recipient_email or obj.recipient_name or "Recipient not specified")
        )

        meta = FOLLOWUP_OBJECTIVE_METADATA[objective]
        ai_result = self.ai_service.execute_prompt(
            user=user,
            prompt_name="followup_generate",
            version="1.0.0",
            variables={
                "variation_count": str(variation_count),
                "objective_label": meta["label"],
                "objective_guidance": meta["guidance"],
                "tone": tone,
                "length": length,
                "source_type_label": FOLLOWUP_SOURCE_LABELS.get(obj.source_type, obj.source_type),
                "recipient_label": recipient_label,
                "original_subject": obj.subject,
                "purpose": obj.purpose or "General follow-up",
                "original_context": original_context,
                "followup_notes": (obj.notes or "")[:1000],
                "additional_instructions": str(data.get("additional_instructions") or "").strip()[:500],
            },
        )

        parsed = ai_result.parsed_json if isinstance(ai_result.parsed_json, dict) else {}
        normalized = normalize_followup_ai_response(
            parsed,
            original_subject=obj.subject,
            objective=objective,
        )

        saved_draft_id = None
        if bool(data.get("save_as_draft", False)):
            first = normalized["variations"][0]
            draft = EmailDraft.objects.create(
                user=user,
                recipient_email=obj.recipient_email or "",
                subject=first["subject"][:255],
                body_html=first["body_html"] or text_to_safe_html(first["body_text"]),
                body_text=first["body_text"],
                status=DraftStatus.DRAFT,
            )
            obj.generated_draft = draft
            obj.save(update_fields=["generated_draft", "updated_at"])
            saved_draft_id = str(draft.id)

        record_audit_event(
            user=user,
            action=AuditAction.FOLLOWUP_DRAFT_GENERATED,
            ip_address=ip_address,
            user_agent=user_agent,
            metadata={
                "followup_id": str(obj.id),
                "objective": objective,
                "variation_count": len(normalized["variations"]),
                "saved_draft_id": saved_draft_id,
                "model": getattr(ai_result, "model", ""),
            },
        )

        return {
            "followup_id": str(obj.id),
            "recipient_email": obj.recipient_email,
            "recipient_name": obj.recipient_name,
            "saved_draft_id": saved_draft_id,
            "model": getattr(ai_result, "model", ""),
            "prompt_version": "1.0.0",
            **normalized,
        }

    def scan_due_followups(self, *, now_utc=None, batch_size: int = 50) -> dict:
        """Transition due `pending`/`snoozed` reminders to `due`, notify once, and dispatch rules."""
        now = now_utc or timezone.now()
        due_rows = list(
            FollowUp.objects.select_related("user")
            .filter(
                status__in=[FollowUpStatus.PENDING.value, FollowUpStatus.SNOOZED.value],
                remind_at_utc__lte=now,
            )
            .order_by("remind_at_utc")[:batch_size]
        )
        transitioned = 0
        for row in due_rows:
            row.status = FollowUpStatus.DUE.value
            row.due_notified_at = now
            row.save(update_fields=["status", "due_notified_at", "updated_at"])
            transitioned += 1

            create_deduped_notification(
                user=row.user,
                dedup_key=f"fup_due:{row.id}:{row.snooze_count}",
                title="Follow-up reminder due",
                message=f"Time to follow up on '{row.subject[:90]}'. Reminders do not auto-send emails.",
                category="automation",
                event_type=NotificationEventType.FOLLOWUP_DUE.value,
                severity="warning" if row.priority in ("high", "urgent") else "info",
                action_url="/app/follow-ups",
                related_object_type="followup",
                related_object_id=str(row.id),
                preference_field="follow_up_reminders",
            )

            try:
                from apps.automation.services.automation_service import EmailAutomationService

                EmailAutomationService().dispatch_trigger_event(
                    user=row.user,
                    trigger_type=AutomationTriggerType.FOLLOWUP_DUE.value,
                    event_id=f"fup:{row.id}:due:{row.snooze_count}",
                    event_context={
                        "followup_id": str(row.id),
                        "followup_status": row.status,
                        "subject": row.subject,
                        "recipient_email": row.recipient_email,
                        "recipients": [row.recipient_email] if row.recipient_email else [],
                        "priority": row.priority,
                        "purpose": row.purpose,
                    },
                    recursion_depth=1 if row.origin_automation_id else 0,
                    origin_automation_id=row.origin_automation_id,
                )
            except Exception as exc:
                logger.warning(
                    "Automation dispatch for due follow-up %s failed safely: %s",
                    row.id,
                    type(exc).__name__,
                )

        # Also emit a single overdue alert for items still due > 24h past remind_at_utc
        overdue_cutoff = now - timedelta(hours=24)
        overdue_rows = list(
            FollowUp.objects.select_related("user")
            .filter(
                status=FollowUpStatus.DUE.value,
                remind_at_utc__lte=overdue_cutoff,
                overdue_notified_at__isnull=True,
            )
            .order_by("remind_at_utc")[:batch_size]
        )
        overdue_notified = 0
        for row in overdue_rows:
            row.overdue_notified_at = now
            row.save(update_fields=["overdue_notified_at", "updated_at"])
            create_deduped_notification(
                user=row.user,
                dedup_key=f"fup_overdue:{row.id}:{row.snooze_count}",
                title="Overdue follow-up reminder",
                message=f"Follow-up '{row.subject[:90]}' is more than 24 hours past due.",
                category="automation",
                event_type=NotificationEventType.FOLLOWUP_OVERDUE.value,
                severity="warning",
                action_url="/app/follow-ups",
                related_object_type="followup",
                related_object_id=str(row.id),
                preference_field="follow_up_reminders",
            )
            overdue_notified += 1

        return {
            "transitioned_to_due": transitioned,
            "overdue_notified": overdue_notified,
        }
