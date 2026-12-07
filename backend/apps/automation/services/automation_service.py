"""Controlled backend-driven email automation service (Module C).

Security & safety invariants:
- Strict allowlisted JSON schema validation (zero arbitrary code, SQL, or shell).
- Send-capable rules (`create_scheduled_email`) require explicit user send authorization
  bound to a SHA-256 snapshot hash (`approved_payload_hash`).
- ANY material edit to recipients, subject, body, sender account, trigger, delay, or
  conditions AUTOMATICALLY revokes approval and pauses the rule until re-approved.
- Self-triggering & recursion loop prevention (`origin_automation_id`, `recursion_depth`).
- Per-user daily execution quotas and idempotent `AutomationExecution` records.
- Safe user-facing diagnostics with tokens, emails, and private paths redacted.
"""

from __future__ import annotations

import logging
import uuid
from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.accounts.constants import AuditAction
from apps.accounts.services.audit_service import record_audit_event
from apps.automation.constants import (
    AUTOMATION_ACTION_CHOICES,
    AUTOMATION_STARTER_TEMPLATES,
    AUTOMATION_TRIGGER_CAPABILITIES,
    COMMON_IANA_TIMEZONES,
    SEND_CAPABLE_ACTIONS,
    AutomationActionType,
    AutomationExecutionStatus,
    AutomationTriggerType,
    NotificationEventType,
)
from apps.automation.datetime_utils import format_utc_in_timezone
from apps.automation.exceptions import (
    ApprovalRequiredError,
    QuotaExceededError,
    ResourceNotFoundError,
    RuleValidationError,
)
from apps.automation.models import AutomationExecution, EmailAutomation, FollowUp
from apps.automation.rule_engine import (
    compute_send_approval_hash,
    evaluate_conditions,
    sanitize_diagnostic_message,
    text_to_safe_html,
    validate_automation_rule,
)
from apps.automation.services.followup_service import FollowUpService
from apps.automation.services.notification_service import create_deduped_notification
from apps.automation.services.scheduling_service import ScheduledEmailService
from apps.emails.constants import DraftStatus
from apps.emails.models import EmailDraft
from apps.integrations.constants import GMAIL_SEND_SCOPE, ConnectionStatus
from apps.integrations.models import GoogleAccountConnection

logger = logging.getLogger("mailgenius.automation.rules")


class EmailAutomationService:
    """Service layer managing Phase 18 controlled email automation rules and executions."""

    def _max_active_rules(self, user=None) -> int:
        fallback = int(getattr(settings, "AUTOMATION_MAX_ACTIVE_PER_USER", 25))
        if user is None:
            return fallback
        try:
            from apps.billing.models import SubscriptionPlan
            from apps.billing.services.entitlement_service import EntitlementService

            if SubscriptionPlan.objects.exists():
                entitlements = EntitlementService().get_effective_entitlements(user)
                plan_cap = entitlements.limits.get("active_automations")
                if plan_cap is not None:
                    return int(plan_cap)
        except Exception:
            pass
        return fallback

    def _max_daily_executions(self) -> int:
        return int(getattr(settings, "AUTOMATION_MAX_EXECUTIONS_PER_DAY", 100))

    def _max_recursion_depth(self) -> int:
        return int(getattr(settings, "AUTOMATION_MAX_RECURSION_DEPTH", 1))

    def _compute_rule_hash(self, obj: EmailAutomation) -> str:
        cfg = obj.action_config if isinstance(obj.action_config, dict) else {}
        return compute_send_approval_hash(
            sender_connection_id=str(obj.sender_connection_id) if obj.sender_connection_id else "",
            to_emails=cfg.get("to_emails") or [],
            cc_emails=cfg.get("cc_emails") or [],
            bcc_emails=cfg.get("bcc_emails") or [],
            subject=cfg.get("subject") or "",
            body_html=cfg.get("body_html") or "",
            body_text=cfg.get("body_text") or "",
            trigger_type=obj.trigger_type,
            trigger_config=obj.trigger_config or {},
            conditions=obj.conditions or [],
            condition_logic=obj.condition_logic or "AND",
            delay_minutes=int(cfg.get("delay_minutes") or 15),
        )

    def _has_valid_send_approval(self, obj: EmailAutomation) -> bool:
        if obj.action_type not in SEND_CAPABLE_ACTIONS:
            return True
        if not obj.explicit_send_authorized or not obj.approved_payload_hash:
            return False
        if not obj.sender_connection_id:
            return False
        return self._compute_rule_hash(obj) == obj.approved_payload_hash

    def _require_owned_send_connection(self, user, connection_id) -> GoogleAccountConnection:
        conn = GoogleAccountConnection.objects.filter(
            id=connection_id,
            user=user,
            is_active=True,
            connection_status=ConnectionStatus.CONNECTED,
        ).first()
        if conn is None:
            raise RuleValidationError(
                "Select an active connected Gmail account for send-capable automations.",
                field_errors={"sender_connection_id": ["Active Gmail connection required."]},
            )
        scopes = conn.granted_scopes if isinstance(conn.granted_scopes, list) else str(conn.granted_scopes or "").split()
        if GMAIL_SEND_SCOPE not in scopes and not bool(getattr(conn, "has_gmail_send_scope", False)):
            raise RuleValidationError(
                "The selected Gmail account lacks 'gmail.send' permission. Reauthorize Gmail sending first.",
                field_errors={"sender_connection_id": ["Gmail send scope is required."]},
            )
        return conn

    def serialize_automation(self, obj: EmailAutomation) -> dict:
        requires_approval = obj.action_type in SEND_CAPABLE_ACTIONS
        approval_valid = self._has_valid_send_approval(obj)
        next_run_label = None
        if obj.next_run_at_utc:
            next_run_label = format_utc_in_timezone(obj.next_run_at_utc, obj.timezone_name)["local_label"]
        return {
            "id": str(obj.id),
            "name": obj.name,
            "description": obj.description,
            "template_key": obj.template_key,
            "is_enabled": bool(obj.is_enabled),
            "is_paused": bool(obj.is_paused),
            "status": (
                "needs_approval"
                if (requires_approval and not approval_valid)
                else ("paused" if (obj.is_paused or not obj.is_enabled) else "active")
            ),
            "trigger_type": obj.trigger_type,
            "trigger_config": obj.trigger_config or {},
            "condition_logic": obj.condition_logic,
            "conditions": obj.conditions or [],
            "action_type": obj.action_type,
            "action_config": obj.action_config or {},
            "timezone": obj.timezone_name,
            "sender_connection_id": str(obj.sender_connection_id) if obj.sender_connection_id else None,
            "sender_email": (
                obj.sender_connection.google_email
                if obj.sender_connection_id and obj.sender_connection
                else None
            ),
            "max_executions_per_day": obj.max_executions_per_day,
            "total_executions": obj.total_executions,
            "next_run_at_utc": obj.next_run_at_utc.isoformat() if obj.next_run_at_utc else None,
            "next_run_local_label": next_run_label,
            "last_run_at_utc": obj.last_run_at_utc.isoformat() if obj.last_run_at_utc else None,
            "requires_send_approval": requires_approval,
            "explicit_send_authorized": bool(obj.explicit_send_authorized and approval_valid),
            "approved_at": obj.approved_at.isoformat() if obj.approved_at else None,
            "approval_revoked_reason": obj.approval_revoked_reason,
            "created_at": obj.created_at.isoformat() if obj.created_at else None,
            "updated_at": obj.updated_at.isoformat() if obj.updated_at else None,
        }

    def serialize_execution(self, row: AutomationExecution) -> dict:
        return {
            "id": str(row.id),
            "automation_id": str(row.automation_id),
            "trigger_type": row.trigger_type,
            "trigger_event_id": row.trigger_event_id,
            "action_type": row.action_type,
            "status": row.status,
            "recursion_depth": row.recursion_depth,
            "started_at": row.started_at.isoformat() if row.started_at else None,
            "completed_at": row.completed_at.isoformat() if row.completed_at else None,
            "result_summary": row.result_summary or {},
            "related_object_type": row.related_object_type,
            "related_object_id": row.related_object_id,
            "failure_category": row.failure_category,
            "safe_message": row.safe_message,
        }

    def get_templates_and_capabilities(self) -> dict:
        return {
            "templates": list(AUTOMATION_STARTER_TEMPLATES),
            "triggers": list(AUTOMATION_TRIGGER_CAPABILITIES),
            "actions": [
                {
                    "type": code,
                    "label": label,
                    "requires_send_approval": code in SEND_CAPABLE_ACTIONS,
                }
                for code, label in AUTOMATION_ACTION_CHOICES
            ],
            "timezones": list(COMMON_IANA_TIMEZONES),
            "limits": {
                "max_active_per_user": self._max_active_rules(),
                "max_executions_per_day": self._max_daily_executions(),
                "max_recursion_depth": self._max_recursion_depth(),
            },
            "safety_note": (
                "Starter templates never enable automatic sending silently. Any rule that queues "
                "scheduled emails requires explicit user review and approval, and any material edit "
                "automatically invalidates prior approval."
            ),
        }

    def create_automation(
        self,
        *,
        user,
        data: dict,
        ip_address: str | None = None,
        user_agent: str = "",
    ) -> dict:
        from apps.billing.services.entitlement_service import EntitlementService

        EntitlementService().enforce_feature_if_plans_seeded(user, "automation")

        name = str(data.get("name") or "").strip()[:140]
        if not name:
            raise RuleValidationError(
                "Automation rule name is required.", field_errors={"name": ["Name is required."]}
            )

        active_count = EmailAutomation.objects.filter(
            user=user, is_enabled=True, is_paused=False
        ).count()
        wants_active = not bool(data.get("is_paused", False)) and bool(data.get("is_enabled", True))
        max_active = self._max_active_rules(user)
        if wants_active and active_count >= max_active:
            raise QuotaExceededError(
                f"Active automation limit ({max_active}) reached. Pause or delete an existing rule first."
            )

        validated = validate_automation_rule(
            trigger_type=str(data.get("trigger_type") or ""),
            trigger_config=data.get("trigger_config"),
            conditions=data.get("conditions"),
            condition_logic=str(data.get("condition_logic") or "AND"),
            action_type=str(data.get("action_type") or ""),
            action_config=data.get("action_config"),
            timezone_name=str(data.get("timezone") or "UTC"),
            now_utc=timezone.now(),
        )

        sender_conn = None
        if data.get("sender_connection_id"):
            sender_conn = self._require_owned_send_connection(user, data["sender_connection_id"])

        max_per_day = data.get("max_executions_per_day", 20)
        try:
            max_per_day = max(1, min(int(max_per_day), self._max_daily_executions()))
        except (TypeError, ValueError):
            max_per_day = 20

        is_send_capable = validated["action_type"] in SEND_CAPABLE_ACTIONS
        # Send-capable rules ALWAYS start unapproved & paused until explicitly authorized via review
        explicit_auth = False
        approved_hash = ""
        approved_at = None
        is_paused = bool(data.get("is_paused", False))
        if is_send_capable:
            is_paused = True

        obj = EmailAutomation.objects.create(
            user=user,
            name=name,
            description=str(data.get("description") or "").strip()[:400],
            template_key=str(data.get("template_key") or "").strip()[:64],
            is_enabled=bool(data.get("is_enabled", True)),
            is_paused=is_paused,
            trigger_type=validated["trigger_type"],
            trigger_config=validated["trigger_config"],
            condition_logic=validated["condition_logic"],
            conditions=validated["conditions"],
            action_type=validated["action_type"],
            action_config=validated["action_config"],
            timezone_name=validated["timezone_name"],
            sender_connection=sender_conn,
            max_executions_per_day=max_per_day,
            next_run_at_utc=validated["next_run_at_utc"],
            explicit_send_authorized=explicit_auth,
            approved_payload_hash=approved_hash,
            approved_at=approved_at,
        )

        record_audit_event(
            user=user,
            action=AuditAction.AUTOMATION_CREATED,
            ip_address=ip_address,
            user_agent=user_agent,
            metadata={
                "automation_id": str(obj.id),
                "trigger_type": obj.trigger_type,
                "action_type": obj.action_type,
                "requires_send_approval": is_send_capable,
            },
        )
        return self.serialize_automation(obj)

    def list_automations(self, *, user, status_filter: str | None = None, search: str | None = None) -> dict:
        qs = EmailAutomation.objects.select_related("sender_connection").filter(user=user)
        rows = [self.serialize_automation(r) for r in qs]
        counts = {
            "all": len(rows),
            "active": sum(1 for r in rows if r["status"] == "active"),
            "paused": sum(1 for r in rows if r["status"] == "paused"),
            "needs_approval": sum(1 for r in rows if r["status"] == "needs_approval"),
        }
        filtered = rows
        if status_filter and status_filter != "all":
            filtered = [r for r in filtered if r["status"] == status_filter]
        if search and search.strip():
            term = search.strip().lower()
            filtered = [
                r
                for r in filtered
                if term in r["name"].lower() or term in r["description"].lower()
            ]
        return {
            "items": filtered,
            "total": len(filtered),
            "counts": counts,
        }

    def get_automation(self, *, user, automation_id) -> dict:
        obj = (
            EmailAutomation.objects.select_related("sender_connection")
            .filter(id=automation_id, user=user)
            .first()
        )
        if obj is None:
            raise ResourceNotFoundError("Automation rule was not found.", code="automation_not_found")
        return self.serialize_automation(obj)

    def update_automation(
        self,
        *,
        user,
        automation_id,
        data: dict,
        ip_address: str | None = None,
        user_agent: str = "",
    ) -> dict:
        obj = (
            EmailAutomation.objects.select_related("sender_connection")
            .filter(id=automation_id, user=user)
            .first()
        )
        if obj is None:
            raise ResourceNotFoundError("Automation rule was not found.", code="automation_not_found")

        was_approved = bool(obj.explicit_send_authorized)
        previous_hash = obj.approved_payload_hash

        if "name" in data:
            name = str(data["name"] or "").strip()[:140]
            if not name:
                raise RuleValidationError("Automation rule name cannot be empty.")
            obj.name = name
        if "description" in data:
            obj.description = str(data["description"] or "").strip()[:400]
        if "max_executions_per_day" in data:
            try:
                obj.max_executions_per_day = max(
                    1, min(int(data["max_executions_per_day"]), self._max_daily_executions())
                )
            except (TypeError, ValueError) as exc:
                raise RuleValidationError("max_executions_per_day must be an integer.") from exc

        schedule_changed = any(
            k in data for k in ("trigger_type", "trigger_config", "timezone")
        )
        validated = validate_automation_rule(
            trigger_type=str(data.get("trigger_type", obj.trigger_type)),
            trigger_config=data.get("trigger_config", obj.trigger_config),
            conditions=data.get("conditions", obj.conditions),
            condition_logic=str(data.get("condition_logic", obj.condition_logic)),
            action_type=str(data.get("action_type", obj.action_type)),
            action_config=data.get("action_config", obj.action_config),
            timezone_name=str(data.get("timezone", obj.timezone_name)),
            now_utc=timezone.now(),
            require_future_schedule=schedule_changed
            and str(data.get("trigger_type", obj.trigger_type))
            == AutomationTriggerType.SCHEDULED_DATETIME.value,
        )

        obj.trigger_type = validated["trigger_type"]
        obj.trigger_config = validated["trigger_config"]
        obj.condition_logic = validated["condition_logic"]
        obj.conditions = validated["conditions"]
        obj.action_type = validated["action_type"]
        obj.action_config = validated["action_config"]
        obj.timezone_name = validated["timezone_name"]
        if schedule_changed:
            obj.next_run_at_utc = validated["next_run_at_utc"]

        if "sender_connection_id" in data:
            if data["sender_connection_id"]:
                obj.sender_connection = self._require_owned_send_connection(
                    user, data["sender_connection_id"]
                )
            else:
                obj.sender_connection = None

        approval_revoked = False
        if obj.action_type in SEND_CAPABLE_ACTIONS:
            new_hash = self._compute_rule_hash(obj)
            if was_approved and new_hash != previous_hash:
                obj.explicit_send_authorized = False
                obj.approved_payload_hash = ""
                obj.approved_at = None
                obj.is_paused = True
                obj.approval_revoked_reason = (
                    "Material sending details (recipients, subject, body, sender account, trigger, "
                    "delay, or conditions) changed. Review and re-approve sending before resuming."
                )
                approval_revoked = True
        else:
            obj.explicit_send_authorized = False
            obj.approved_payload_hash = ""
            obj.approved_at = None
            obj.approval_revoked_reason = ""

        obj.save()

        record_audit_event(
            user=user,
            action=AuditAction.AUTOMATION_APPROVAL_REVOKED
            if approval_revoked
            else AuditAction.AUTOMATION_UPDATED,
            ip_address=ip_address,
            user_agent=user_agent,
            metadata={
                "automation_id": str(obj.id),
                "approval_revoked": approval_revoked,
            },
        )
        if approval_revoked:
            create_deduped_notification(
                user=user,
                dedup_key=f"auto_revoked:{obj.id}:{obj.updated_at.isoformat()}",
                title="Automation send approval invalidated",
                message=f"Rule '{obj.name[:80]}' was paused after a material edit. Re-approve before sending.",
                category="automation",
                event_type=NotificationEventType.AUTOMATION_APPROVAL_REQUIRED.value,
                severity="warning",
                action_url="/app/automation",
                related_object_type="automation",
                related_object_id=str(obj.id),
            )
        return self.serialize_automation(obj)

    def approve_automation_sending(
        self,
        *,
        user,
        automation_id,
        confirmed: bool,
        sender_connection_id=None,
        ip_address: str | None = None,
        user_agent: str = "",
    ) -> dict:
        """Explicitly authorize a reviewed `create_scheduled_email` rule with SHA-256 snapshot hash."""
        obj = (
            EmailAutomation.objects.select_related("sender_connection")
            .filter(id=automation_id, user=user)
            .first()
        )
        if obj is None:
            raise ResourceNotFoundError("Automation rule was not found.", code="automation_not_found")
        if obj.action_type not in SEND_CAPABLE_ACTIONS:
            raise RuleValidationError("Only send-capable automation rules require send approval.")
        if not confirmed:
            raise ApprovalRequiredError(
                "You must explicitly confirm the reviewed recipients, subject, body, sender account, and trigger."
            )

        conn_id = sender_connection_id or obj.sender_connection_id
        if not conn_id:
            raise RuleValidationError(
                "Select a verified Gmail sender account before approving this rule.",
                field_errors={"sender_connection_id": ["Required before approving sending."]},
            )
        obj.sender_connection = self._require_owned_send_connection(user, conn_id)

        cfg = obj.action_config or {}
        if not (cfg.get("to_emails") or []):
            raise RuleValidationError("At least one recipient (To) is required before approving sending.")
        if not (cfg.get("subject") or "").strip():
            raise RuleValidationError("Subject line is required before approving sending.")
        if not ((cfg.get("body_text") or "").strip() or (cfg.get("body_html") or "").strip()):
            raise RuleValidationError("Email body is required before approving sending.")

        obj.approved_payload_hash = self._compute_rule_hash(obj)
        obj.explicit_send_authorized = True
        obj.approved_at = timezone.now()
        obj.approval_revoked_reason = ""
        obj.is_paused = False
        obj.is_enabled = True
        obj.save()

        record_audit_event(
            user=user,
            action=AuditAction.AUTOMATION_APPROVED,
            ip_address=ip_address,
            user_agent=user_agent,
            metadata={
                "automation_id": str(obj.id),
                "sender_connection_id": str(obj.sender_connection_id),
                "approved_hash_prefix": obj.approved_payload_hash[:12],
            },
        )
        return self.serialize_automation(obj)

    def pause_automation(
        self, *, user, automation_id, ip_address: str | None = None, user_agent: str = ""
    ) -> dict:
        obj = EmailAutomation.objects.filter(id=automation_id, user=user).first()
        if obj is None:
            raise ResourceNotFoundError("Automation rule was not found.", code="automation_not_found")
        obj.is_paused = True
        obj.save(update_fields=["is_paused", "updated_at"])
        record_audit_event(
            user=user,
            action=AuditAction.AUTOMATION_PAUSED,
            ip_address=ip_address,
            user_agent=user_agent,
            metadata={"automation_id": str(obj.id)},
        )
        return self.serialize_automation(obj)

    def resume_automation(
        self, *, user, automation_id, ip_address: str | None = None, user_agent: str = ""
    ) -> dict:
        obj = (
            EmailAutomation.objects.select_related("sender_connection")
            .filter(id=automation_id, user=user)
            .first()
        )
        if obj is None:
            raise ResourceNotFoundError("Automation rule was not found.", code="automation_not_found")
        if obj.action_type in SEND_CAPABLE_ACTIONS and not self._has_valid_send_approval(obj):
            raise ApprovalRequiredError(
                "This send-capable rule requires explicit review and approval before it can be resumed."
            )
        active_count = EmailAutomation.objects.filter(
            user=user, is_enabled=True, is_paused=False
        ).exclude(id=obj.id).count()
        max_active = self._max_active_rules(user)
        if active_count >= max_active:
            raise QuotaExceededError(
                f"Active automation limit ({max_active}) reached."
            )
        obj.is_paused = False
        obj.is_enabled = True
        obj.save(update_fields=["is_paused", "is_enabled", "updated_at"])
        record_audit_event(
            user=user,
            action=AuditAction.AUTOMATION_RESUMED,
            ip_address=ip_address,
            user_agent=user_agent,
            metadata={"automation_id": str(obj.id)},
        )
        return self.serialize_automation(obj)

    def delete_automation(
        self, *, user, automation_id, ip_address: str | None = None, user_agent: str = ""
    ) -> None:
        obj = EmailAutomation.objects.filter(id=automation_id, user=user).first()
        if obj is None:
            raise ResourceNotFoundError("Automation rule was not found.", code="automation_not_found")
        aid = str(obj.id)
        obj.delete()
        record_audit_event(
            user=user,
            action=AuditAction.AUTOMATION_DELETED,
            ip_address=ip_address,
            user_agent=user_agent,
            metadata={"automation_id": aid},
        )

    def list_executions(self, *, user, automation_id, limit: int = 50) -> dict:
        obj = EmailAutomation.objects.filter(id=automation_id, user=user).first()
        if obj is None:
            raise ResourceNotFoundError("Automation rule was not found.", code="automation_not_found")
        rows = list(obj.executions.all()[: max(1, min(limit, 100))])
        return {
            "automation_id": str(obj.id),
            "items": [self.serialize_execution(r) for r in rows],
            "total": obj.executions.count(),
        }

    def run_automation_manually(
        self,
        *,
        user,
        automation_id,
        event_context: dict | None = None,
        idempotency_key: str | None = None,
        ip_address: str | None = None,
        user_agent: str = "",
    ) -> dict:
        obj = (
            EmailAutomation.objects.select_related("sender_connection")
            .filter(id=automation_id, user=user)
            .first()
        )
        if obj is None:
            raise ResourceNotFoundError("Automation rule was not found.", code="automation_not_found")
        idem = (idempotency_key or f"manual-{uuid.uuid4().hex}")[:140]
        execution = self._execute_rule(
            obj=obj,
            trigger_type=AutomationTriggerType.MANUAL_RUN.value,
            event_id=idem,
            event_context=event_context or {},
            idempotency_key=idem,
            recursion_depth=0,
            origin_automation_id=None,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        return self.serialize_execution(execution)

    def dispatch_trigger_event(
        self,
        *,
        user,
        trigger_type: str,
        event_id: str,
        event_context: dict,
        recursion_depth: int = 0,
        origin_automation_id: uuid.UUID | None = None,
    ) -> list[dict]:
        """Evaluate and execute all matching active rules for `user` and `trigger_type`."""
        rules = list(
            EmailAutomation.objects.select_related("sender_connection").filter(
                user=user,
                trigger_type=trigger_type,
                is_enabled=True,
                is_paused=False,
            )
        )
        results = []
        for rule in rules:
            idem = f"{trigger_type}:{event_id}"[:140]
            exec_row = self._execute_rule(
                obj=rule,
                trigger_type=trigger_type,
                event_id=event_id,
                event_context=event_context,
                idempotency_key=idem,
                recursion_depth=recursion_depth,
                origin_automation_id=origin_automation_id,
            )
            results.append(self.serialize_execution(exec_row))
        return results

    def _execute_rule(
        self,
        *,
        obj: EmailAutomation,
        trigger_type: str,
        event_id: str,
        event_context: dict,
        idempotency_key: str,
        recursion_depth: int,
        origin_automation_id: uuid.UUID | None,
        ip_address: str | None = None,
        user_agent: str = "",
    ) -> AutomationExecution:
        existing = AutomationExecution.objects.filter(
            automation=obj, idempotency_key=idempotency_key
        ).first()
        if existing is not None:
            return existing

        try:
            exec_row = AutomationExecution.objects.create(
                automation=obj,
                user=obj.user,
                idempotency_key=idempotency_key,
                trigger_type=trigger_type,
                trigger_event_id=str(event_id or "")[:120],
                action_type=obj.action_type,
                status=AutomationExecutionStatus.RUNNING.value,
                recursion_depth=recursion_depth,
            )
        except IntegrityError:
            return AutomationExecution.objects.get(
                automation=obj, idempotency_key=idempotency_key
            )

        now = timezone.now()

        # 1. Loop prevention guard (block self-trigger and excessive chaining)
        if (
            (origin_automation_id and str(origin_automation_id) == str(obj.id))
            or recursion_depth > self._max_recursion_depth()
        ):
            exec_row.status = AutomationExecutionStatus.BLOCKED_LOOP.value
            exec_row.safe_message = (
                "Execution blocked by loop prevention to stop recursive automation chains."
            )
            exec_row.completed_at = now
            exec_row.save()
            return exec_row

        # 2. Per-rule and per-user daily quota guard
        since = now - timedelta(hours=24)
        user_daily = (
            AutomationExecution.objects.filter(user=obj.user, started_at__gte=since)
            .exclude(id=exec_row.id)
            .filter(status=AutomationExecutionStatus.SUCCEEDED.value)
            .count()
        )
        rule_daily = (
            AutomationExecution.objects.filter(automation=obj, started_at__gte=since)
            .exclude(id=exec_row.id)
            .filter(status=AutomationExecutionStatus.SUCCEEDED.value)
            .count()
        )
        if user_daily >= self._max_daily_executions() or rule_daily >= obj.max_executions_per_day:
            exec_row.status = AutomationExecutionStatus.BLOCKED_QUOTA.value
            exec_row.safe_message = "Daily execution quota reached for this automation or account."
            exec_row.completed_at = now
            exec_row.save()
            return exec_row

        # 3. Deterministic condition evaluation
        if (
            trigger_type == AutomationTriggerType.GMAIL_SYNC_COMPLETED.value
            and (obj.trigger_config or {}).get("only_when_new_messages")
            and int(event_context.get("new_messages_count") or 0) <= 0
        ):
            exec_row.status = AutomationExecutionStatus.SKIPPED.value
            exec_row.safe_message = "Skipped because no new messages were synced."
            exec_row.completed_at = now
            exec_row.save()
            return exec_row

        if not evaluate_conditions(
            obj.conditions or [],
            obj.condition_logic or "AND",
            event_context,
            timezone_name=obj.timezone_name,
            now_utc=now,
        ):
            exec_row.status = AutomationExecutionStatus.SKIPPED.value
            exec_row.safe_message = "Skipped because rule conditions did not match."
            exec_row.completed_at = now
            exec_row.save()
            return exec_row

        # 4. Strict explicit send-approval gate for send-capable actions
        if obj.action_type in SEND_CAPABLE_ACTIONS and not self._has_valid_send_approval(obj):
            exec_row.status = AutomationExecutionStatus.BLOCKED_APPROVAL.value
            exec_row.safe_message = (
                "Blocked because explicit user send approval is missing or invalidated by an edit."
            )
            exec_row.completed_at = now
            exec_row.save()
            return exec_row

        # 5. Execute allowlisted action safely
        try:
            summary, rel_type, rel_id, safe_msg = self._perform_action(
                obj=obj, event_context=event_context, now_utc=now
            )
        except Exception as exc:
            err_msg = sanitize_diagnostic_message(str(exc)) or "Automation action failed."
            exec_row.status = AutomationExecutionStatus.FAILED.value
            exec_row.failure_category = type(exc).__name__[:48]
            exec_row.safe_message = err_msg
            exec_row.completed_at = timezone.now()
            exec_row.save()
            record_audit_event(
                user=obj.user,
                action=AuditAction.AUTOMATION_FAILED,
                ip_address=ip_address,
                user_agent=user_agent,
                metadata={"automation_id": str(obj.id), "failure_category": exec_row.failure_category},
            )
            create_deduped_notification(
                user=obj.user,
                dedup_key=f"auto_fail:{exec_row.id}",
                title="Automation rule failed",
                message=f"Rule '{obj.name[:80]}' failed: {err_msg[:200]}",
                category="automation",
                event_type=NotificationEventType.AUTOMATION_FAILED.value,
                severity="error",
                action_url="/app/automation",
                related_object_type="automation",
                related_object_id=str(obj.id),
            )
            return exec_row

        exec_row.status = AutomationExecutionStatus.SUCCEEDED.value
        exec_row.result_summary = summary
        exec_row.related_object_type = rel_type
        exec_row.related_object_id = rel_id
        exec_row.safe_message = safe_msg[:300]
        exec_row.completed_at = timezone.now()
        exec_row.save()

        EmailAutomation.objects.filter(id=obj.id).update(
            total_executions=obj.total_executions + 1,
            last_run_at_utc=exec_row.completed_at,
        )
        record_audit_event(
            user=obj.user,
            action=AuditAction.AUTOMATION_EXECUTED,
            ip_address=ip_address,
            user_agent=user_agent,
            metadata={
                "automation_id": str(obj.id),
                "execution_id": str(exec_row.id),
                "action_type": obj.action_type,
                "related_object_type": rel_type,
            },
        )
        return exec_row

    def _perform_action(self, *, obj: EmailAutomation, event_context: dict, now_utc) -> tuple[dict, str, str, str]:
        cfg = obj.action_config or {}
        action = obj.action_type

        if action == AutomationActionType.SEND_IN_APP_NOTIFICATION.value:
            notif = create_deduped_notification(
                user=obj.user,
                dedup_key=f"auto_alert:{obj.id}:{now_utc.strftime('%Y%m%d%H%M%S')}:{uuid.uuid4().hex[:6]}",
                title=cfg.get("title") or f"Automation: {obj.name}",
                message=cfg.get("message") or "Automation rule triggered.",
                category="automation",
                event_type=NotificationEventType.AUTOMATION_CUSTOM_ALERT.value,
                severity=cfg.get("severity") or "info",
                action_url=cfg.get("action_url") or "/app/automation",
                related_object_type="automation",
                related_object_id=str(obj.id),
            )
            nid = str(notif.id) if notif else ""
            return {"notification_created": bool(notif)}, "notification", nid, "In-app notification recorded."

        if action == AutomationActionType.CREATE_FOLLOWUP_REMINDER.value:
            delay_hours = int(cfg.get("delay_hours") or 48)
            remind_at = (now_utc + timedelta(hours=delay_hours)).isoformat()
            recipient = cfg.get("recipient_email") or event_context.get("recipient_email") or ""
            subject = cfg.get("subject") or event_context.get("subject") or f"Follow-up ({obj.name})"
            created = FollowUpService().create_followup(
                user=obj.user,
                data={
                    "send_attempt_id": event_context.get("send_attempt_id"),
                    "recipient_email": recipient,
                    "subject": subject,
                    "remind_at": remind_at,
                    "timezone": obj.timezone_name,
                    "priority": cfg.get("priority") or "medium",
                    "purpose": cfg.get("purpose") or "Automated follow-up reminder",
                    "notes": cfg.get("notes") or "",
                },
                origin_automation_id=obj.id,
            )
            return (
                {"followup_id": created["id"], "remind_at_utc": created["remind_at_utc"]},
                "followup",
                created["id"],
                "Follow-up reminder created (no email sent).",
            )

        if action == AutomationActionType.SNOOZE_FOLLOWUP.value:
            fid = event_context.get("followup_id")
            if not fid:
                raise RuleValidationError("snooze_followup action requires a follow-up trigger context.")
            snoozed = FollowUpService().snooze_followup(
                user=obj.user,
                followup_id=fid,
                data={"snooze_hours": int(cfg.get("snooze_hours") or 24)},
            )
            return (
                {"followup_id": snoozed["id"], "snooze_count": snoozed["snooze_count"]},
                "followup",
                snoozed["id"],
                "Follow-up reminder snoozed; original reminder time preserved.",
            )

        if action == AutomationActionType.CREATE_COMPOSE_DRAFT.value:
            base_subject = cfg.get("subject") or event_context.get("subject") or "Follow-up"
            prefix = cfg.get("subject_prefix") or ""
            full_subject = base_subject if base_subject.lower().startswith(prefix.lower()) else f"{prefix}{base_subject}"
            to_list = cfg.get("to_emails") or (
                [event_context["recipient_email"]] if event_context.get("recipient_email") else []
            )
            body_text = cfg.get("body_text") or ""
            draft = EmailDraft.objects.create(
                user=obj.user,
                recipient_email=to_list[0] if to_list else "",
                subject=full_subject[:255],
                body_text=body_text,
                body_html=text_to_safe_html(body_text),
                status=DraftStatus.DRAFT,
            )
            return (
                {"draft_id": str(draft.id)},
                "email_draft",
                str(draft.id),
                "Internal draft created in Compose (not sent).",
            )

        if action == AutomationActionType.GENERATE_AI_FOLLOWUP_SUGGESTION.value:
            fid = event_context.get("followup_id")
            if not fid:
                # Try most recent active due follow-up if run manually without context
                latest = FollowUp.objects.filter(user=obj.user).order_by("-updated_at").first()
                if latest is None:
                    raise RuleValidationError(
                        "No follow-up reminder available to generate an AI draft suggestion."
                    )
                fid = str(latest.id)
            generated = FollowUpService().generate_followup_draft(
                user=obj.user,
                followup_id=fid,
                data={
                    "objective": cfg.get("objective") or "professional_followup",
                    "tone": cfg.get("tone") or "professional",
                    "length": cfg.get("length") or "short",
                    "additional_instructions": cfg.get("additional_instructions") or "",
                    "variation_count": 1,
                    "save_as_draft": bool(cfg.get("save_as_draft", True)),
                },
            )
            return (
                {
                    "followup_id": generated["followup_id"],
                    "saved_draft_id": generated.get("saved_draft_id"),
                    "auto_sent": False,
                },
                "email_draft" if generated.get("saved_draft_id") else "followup",
                str(generated.get("saved_draft_id") or generated["followup_id"]),
                "AI follow-up draft suggestion generated for review (never auto-sent).",
            )

        if action == AutomationActionType.CREATE_SCHEDULED_EMAIL.value:
            delay_minutes = max(2, int(cfg.get("delay_minutes") or 15))
            send_at = (now_utc + timedelta(minutes=delay_minutes)).isoformat()
            created = ScheduledEmailService().create_scheduled_email(
                user=obj.user,
                data={
                    "sender_connection_id": str(obj.sender_connection_id),
                    "to_emails": cfg.get("to_emails") or [],
                    "cc_emails": cfg.get("cc_emails") or [],
                    "bcc_emails": cfg.get("bcc_emails") or [],
                    "subject": cfg.get("subject") or "",
                    "body_text": cfg.get("body_text") or "",
                    "body_html": cfg.get("body_html") or text_to_safe_html(cfg.get("body_text") or ""),
                    "scheduled_for": send_at,
                    "timezone": obj.timezone_name,
                    "confirmed": True,
                },
                origin_automation_id=obj.id,
            )
            return (
                {
                    "scheduled_email_id": created["id"],
                    "scheduled_for_utc": created["scheduled_for_utc"],
                },
                "scheduled_email",
                created["id"],
                "Pre-approved scheduled email queued via Phase 18 scheduler.",
            )

        raise RuleValidationError(f"Unsupported automation action '{action}'.")

    def process_due_scheduled_automations(
        self,
        *,
        worker_id: str | None = None,
        batch_size: int = 25,
        now_utc=None,
    ) -> dict:
        """Atomically claim and run one-shot `scheduled_datetime` automation rules."""
        now = now_utc or timezone.now()
        wid = worker_id or f"auto-{uuid.uuid4().hex[:8]}"
        lease_until = now + timedelta(seconds=300)

        claimed: list[tuple[uuid.UUID, str]] = []
        with transaction.atomic():
            rows = list(
                EmailAutomation.objects.select_for_update(skip_locked=True)
                .filter(
                    trigger_type=AutomationTriggerType.SCHEDULED_DATETIME.value,
                    is_enabled=True,
                    is_paused=False,
                    next_run_at_utc__lte=now,
                )
                .order_by("next_run_at_utc")[:batch_size]
            )
            for row in rows:
                run_marker = row.next_run_at_utc.isoformat()
                row.claimed_by = wid[:120]
                row.claim_expires_at = lease_until
                row.next_run_at_utc = None
                row.save(update_fields=["claimed_by", "claim_expires_at", "next_run_at_utc", "updated_at"])
                claimed.append((row.id, run_marker))

        executed = 0
        for aid, run_marker in claimed:
            obj = (
                EmailAutomation.objects.select_related("sender_connection")
                .filter(id=aid)
                .first()
            )
            if obj is None:
                continue
            self._execute_rule(
                obj=obj,
                trigger_type=AutomationTriggerType.SCHEDULED_DATETIME.value,
                event_id=run_marker,
                event_context={"scheduled_trigger_utc": run_marker},
                idempotency_key=f"sched_dt:{run_marker}"[:140],
                recursion_depth=0,
                origin_automation_id=None,
            )
            EmailAutomation.objects.filter(id=aid).update(claimed_by="", claim_expires_at=None)
            executed += 1

        return {"worker_id": wid, "executed": executed}
