"""Pure-Python deterministic automation rule validator, evaluator, and safety helpers.

SECURITY: Never evaluates arbitrary Python/JS expressions, regex backtracking payloads,
raw SQL, or shell commands. Only explicit allowlisted triggers, condition fields, and
actions are accepted.
"""

from __future__ import annotations

import hashlib
import html
import json
import re
from datetime import datetime, timezone as dt_timezone
from zoneinfo import ZoneInfo

from apps.automation.constants import (
    AUTOMATION_ACTION_CHOICES,
    AUTOMATION_CONDITION_FIELDS,
    AUTOMATION_CONDITION_LOGICS,
    AUTOMATION_TRIGGER_CHOICES,
    FOLLOWUP_ALLOWED_LENGTHS,
    FOLLOWUP_ALLOWED_TONES,
    FOLLOWUP_OBJECTIVE_METADATA,
    FOLLOWUP_PRIORITY_CHOICES,
    FOLLOWUP_STATUS_CHOICES,
    SCHEDULED_EMAIL_STATUS_CHOICES,
    AutomationActionType,
    AutomationConditionField,
    AutomationTriggerType,
    ErrorCategory,
)
from apps.automation.datetime_utils import (
    parse_and_validate_local_schedule,
    validate_iana_timezone,
)
from apps.automation.exceptions import RuleValidationError

VALID_TRIGGER_TYPES = frozenset(choice[0] for choice in AUTOMATION_TRIGGER_CHOICES)
VALID_ACTION_TYPES = frozenset(choice[0] for choice in AUTOMATION_ACTION_CHOICES)
VALID_FOLLOWUP_STATUSES = frozenset(choice[0] for choice in FOLLOWUP_STATUS_CHOICES)
VALID_SCHEDULED_STATUSES = frozenset(choice[0] for choice in SCHEDULED_EMAIL_STATUS_CHOICES)
VALID_PRIORITIES = frozenset(choice[0] for choice in FOLLOWUP_PRIORITY_CHOICES)
VALID_SEVERITIES = frozenset({"info", "success", "warning", "error"})

MAX_CONDITIONS_PER_RULE = 10
MAX_EMAILS_IN_RULE = 25
MAX_SUBJECT_LEN = 240
MAX_BODY_LEN = 20000

_BASIC_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]{1,64}@[A-Za-z0-9.\-]{1,253}\.[A-Za-z]{2,24}$")
_FORBIDDEN_CONFIG_KEYS = frozenset(
    {
        "code",
        "script",
        "eval",
        "exec",
        "python",
        "javascript",
        "sql",
        "query",
        "command",
        "shell",
        "webhook_script",
        "__proto__",
        "constructor",
        "prototype",
    }
)

_TOKEN_RE = re.compile(
    r"(?i)(Bearer\s+[A-Za-z0-9\-._~+/]+=*|AIza[0-9A-Za-z\-_]{16,}|"
    r"(?:access_token|refresh_token|api_key|secret|password)\s*[:=]\s*[^\s,;]+)"
)
_EMAIL_IN_DIAG_RE = re.compile(r"\b[A-Za-z0-9._%+\-]{1,64}@[A-Za-z0-9.\-]{1,253}\.[A-Za-z]{2,24}\b")
_UNIX_PATH_RE = re.compile(r"(?:/[A-Za-z0-9._\-]+){3,}")


def _assert_no_forbidden_keys(mapping: dict, *, context: str) -> None:
    for key in mapping:
        if not isinstance(key, str):
            raise RuleValidationError(f"{context} keys must be strings.")
        if key.lower() in _FORBIDDEN_CONFIG_KEYS:
            raise RuleValidationError(
                f"Arbitrary code or unsafe key '{key}' is not permitted in {context}.",
                code="forbidden_rule_key",
            )


def normalize_email_list(raw_emails, *, field_name: str, required: bool = False) -> list[str]:
    """Validate and deduplicate a list of recipient email addresses."""
    if raw_emails is None:
        raw_emails = []
    if not isinstance(raw_emails, list):
        raise RuleValidationError(
            f"{field_name} must be a list of email addresses.",
            field_errors={field_name: ["Expected a list of email addresses."]},
        )
    if len(raw_emails) > MAX_EMAILS_IN_RULE:
        raise RuleValidationError(
            f"{field_name} cannot exceed {MAX_EMAILS_IN_RULE} recipients in an automation rule.",
            field_errors={field_name: [f"Maximum {MAX_EMAILS_IN_RULE} recipients allowed."]},
        )
    cleaned: list[str] = []
    seen: set[str] = set()
    for item in raw_emails:
        if not isinstance(item, str):
            raise RuleValidationError(
                f"Every entry in {field_name} must be an email string.",
                field_errors={field_name: ["Invalid email entry."]},
            )
        addr = item.strip().lower()
        if not addr:
            continue
        if any(ch in addr for ch in ("\r", "\n", "\x00")) or not _BASIC_EMAIL_RE.match(addr):
            raise RuleValidationError(
                f"Invalid email address '{addr}' in {field_name}.",
                field_errors={field_name: [f"Invalid email address: {addr}."]},
            )
        if addr not in seen:
            seen.add(addr)
            cleaned.append(addr)
    if required and not cleaned:
        raise RuleValidationError(
            f"At least one valid recipient is required in {field_name}.",
            field_errors={field_name: ["At least one recipient is required."]},
        )
    return cleaned


def validate_trigger_config(
    trigger_type: str,
    trigger_config: dict | None,
    timezone_name: str,
    *,
    now_utc: datetime | None = None,
    require_future_schedule: bool = True,
) -> tuple[dict, datetime | None]:
    """Validate trigger type and schema; returns normalized config + optional next_run_at_utc."""
    if trigger_type == "gmail_realtime_push":
        raise RuleValidationError(
            "Real-time Gmail incoming email webhooks are not configured in this phase. "
            "Use 'gmail_sync_completed' instead.",
            code="unsupported_trigger",
            field_errors={"trigger_type": ["Real-time Gmail push trigger is not available."]},
        )
    if trigger_type not in VALID_TRIGGER_TYPES:
        raise RuleValidationError(
            f"Unsupported trigger type '{trigger_type}'.",
            field_errors={"trigger_type": [f"Unknown trigger type '{trigger_type}'."]},
        )

    cfg = trigger_config if trigger_config is not None else {}
    if not isinstance(cfg, dict):
        raise RuleValidationError(
            "trigger_config must be a JSON object.",
            field_errors={"trigger_config": ["Expected an object."]},
        )
    _assert_no_forbidden_keys(cfg, context="trigger_config")

    if trigger_type == AutomationTriggerType.SCHEDULED_DATETIME.value:
        allowed_keys = {"local_date", "local_time", "scheduled_for", "dst_fold"}
        unknown = set(cfg.keys()) - allowed_keys
        if unknown:
            raise RuleValidationError(
                f"Unknown keys in trigger_config: {', '.join(sorted(unknown))}.",
                field_errors={"trigger_config": ["Contains unsupported fields."]},
            )
        dst_fold = cfg.get("dst_fold")
        if dst_fold is not None and dst_fold not in (0, 1):
            raise RuleValidationError(
                "dst_fold must be 0 or 1 when provided.",
                field_errors={"dst_fold": ["Must be 0 or 1."]},
            )
        if require_future_schedule:
            resolved = parse_and_validate_local_schedule(
                local_date=cfg.get("local_date"),
                local_time=cfg.get("local_time"),
                scheduled_for=cfg.get("scheduled_for"),
                timezone_name=timezone_name,
                dst_fold=dst_fold,
                now_utc=now_utc,
                field_name="trigger_config",
            )
            normalized = {
                "scheduled_for": resolved.utc_datetime.isoformat(),
                "local_label": resolved.local_label,
                "dst_fold": resolved.dst_fold,
            }
            if cfg.get("local_date"):
                normalized["local_date"] = str(cfg["local_date"]).strip()
            if cfg.get("local_time"):
                normalized["local_time"] = str(cfg["local_time"]).strip()
            return normalized, resolved.utc_datetime
        return dict(cfg), None

    if cfg:
        allowed_empty = set()
        if trigger_type == AutomationTriggerType.GMAIL_SYNC_COMPLETED.value:
            allowed_empty = {"only_when_new_messages"}
        unknown = set(cfg.keys()) - allowed_empty
        if unknown:
            raise RuleValidationError(
                f"Unsupported trigger_config keys for '{trigger_type}': {', '.join(sorted(unknown))}.",
                field_errors={"trigger_config": ["Contains unsupported fields."]},
            )
        if "only_when_new_messages" in cfg and not isinstance(cfg["only_when_new_messages"], bool):
            raise RuleValidationError(
                "only_when_new_messages must be a boolean.",
                field_errors={"trigger_config": ["only_when_new_messages must be true or false."]},
            )
    return dict(cfg), None


def validate_conditions(conditions: list | None, condition_logic: str = "AND") -> tuple[str, list[dict]]:
    """Validate structured allowlisted conditions with zero arbitrary expressions."""
    logic = (condition_logic or "AND").strip().upper()
    if logic not in AUTOMATION_CONDITION_LOGICS:
        raise RuleValidationError(
            "condition_logic must be 'AND' or 'OR'.",
            field_errors={"condition_logic": ["Must be 'AND' or 'OR'."]},
        )

    if conditions is None:
        return logic, []
    if not isinstance(conditions, list):
        raise RuleValidationError(
            "conditions must be a list of structured condition objects.",
            field_errors={"conditions": ["Expected a list."]},
        )
    if len(conditions) > MAX_CONDITIONS_PER_RULE:
        raise RuleValidationError(
            f"A rule can contain at most {MAX_CONDITIONS_PER_RULE} conditions.",
            field_errors={"conditions": [f"Maximum {MAX_CONDITIONS_PER_RULE} conditions allowed."]},
        )

    normalized: list[dict] = []
    for idx, cond in enumerate(conditions):
        if not isinstance(cond, dict):
            raise RuleValidationError(f"Condition #{idx + 1} must be an object.")
        _assert_no_forbidden_keys(cond, context=f"condition #{idx + 1}")
        unknown = set(cond.keys()) - {"field", "value", "negate"}
        if unknown:
            raise RuleValidationError(
                f"Condition #{idx + 1} has unsupported keys: {', '.join(sorted(unknown))}."
            )
        field = cond.get("field")
        if field not in AUTOMATION_CONDITION_FIELDS:
            raise RuleValidationError(f"Condition #{idx + 1} has unsupported field '{field}'.")
        negate = bool(cond.get("negate", False))
        value = cond.get("value")

        if field == AutomationConditionField.SUBJECT_CONTAINS.value:
            if not isinstance(value, str) or not value.strip() or len(value.strip()) > 120:
                raise RuleValidationError(
                    f"Condition #{idx + 1} (subject_contains) requires a non-empty string (max 120 chars)."
                )
            normalized.append({"field": field, "value": value.strip(), "negate": negate})
        elif field == AutomationConditionField.RECIPIENT_EQUALS.value:
            emails = normalize_email_list([value] if isinstance(value, str) else value, field_name="recipient_equals", required=True)
            normalized.append({"field": field, "value": emails[0], "negate": negate})
        elif field == AutomationConditionField.FOLLOWUP_STATUS_IN.value:
            if not isinstance(value, list) or not value or not all(v in VALID_FOLLOWUP_STATUSES for v in value):
                raise RuleValidationError(
                    f"Condition #{idx + 1} (followup_status_in) requires valid follow-up statuses."
                )
            normalized.append({"field": field, "value": sorted(set(value)), "negate": negate})
        elif field == AutomationConditionField.SCHEDULED_EMAIL_STATUS_IN.value:
            if not isinstance(value, list) or not value or not all(v in VALID_SCHEDULED_STATUSES for v in value):
                raise RuleValidationError(
                    f"Condition #{idx + 1} (scheduled_email_status_in) requires valid scheduled email statuses."
                )
            normalized.append({"field": field, "value": sorted(set(value)), "negate": negate})
        elif field == AutomationConditionField.PRIORITY_IN.value:
            if not isinstance(value, list) or not value or not all(v in VALID_PRIORITIES for v in value):
                raise RuleValidationError(
                    f"Condition #{idx + 1} (priority_in) requires valid priority levels."
                )
            normalized.append({"field": field, "value": sorted(set(value)), "negate": negate})
        elif field == AutomationConditionField.SCHEDULE_MATCHES.value:
            if not isinstance(value, dict):
                raise RuleValidationError(
                    f"Condition #{idx + 1} (schedule_matches) requires an object with weekdays/hours."
                )
            _assert_no_forbidden_keys(value, context=f"condition #{idx + 1}.value")
            unknown_sched = set(value.keys()) - {"weekdays", "start_hour", "end_hour"}
            if unknown_sched:
                raise RuleValidationError(
                    f"Condition #{idx + 1} schedule_matches has unsupported keys: {', '.join(sorted(unknown_sched))}."
                )
            weekdays = value.get("weekdays", [0, 1, 2, 3, 4])
            if (
                not isinstance(weekdays, list)
                or not weekdays
                or not all(isinstance(d, int) and 0 <= d <= 6 for d in weekdays)
            ):
                raise RuleValidationError("schedule_matches.weekdays must contain integers 0 (Mon) through 6 (Sun).")
            start_hour = value.get("start_hour", 0)
            end_hour = value.get("end_hour", 23)
            if (
                not isinstance(start_hour, int)
                or not isinstance(end_hour, int)
                or not (0 <= start_hour <= 23 and 0 <= end_hour <= 23 and start_hour <= end_hour)
            ):
                raise RuleValidationError("schedule_matches hours must be integers 0..23 with start_hour <= end_hour.")
            normalized.append(
                {
                    "field": field,
                    "value": {
                        "weekdays": sorted(set(weekdays)),
                        "start_hour": start_hour,
                        "end_hour": end_hour,
                    },
                    "negate": negate,
                }
            )

    return logic, normalized


def validate_action_config(action_type: str, action_config: dict | None) -> dict:
    """Validate structured allowlisted automation action payload."""
    if action_type not in VALID_ACTION_TYPES:
        raise RuleValidationError(
            f"Unsupported action type '{action_type}'.",
            field_errors={"action_type": [f"Unknown action type '{action_type}'."]},
        )
    cfg = action_config if action_config is not None else {}
    if not isinstance(cfg, dict):
        raise RuleValidationError(
            "action_config must be a JSON object.",
            field_errors={"action_config": ["Expected an object."]},
        )
    _assert_no_forbidden_keys(cfg, context="action_config")

    if action_type == AutomationActionType.CREATE_FOLLOWUP_REMINDER.value:
        allowed = {"delay_hours", "priority", "purpose", "notes", "recipient_email", "subject"}
        unknown = set(cfg.keys()) - allowed
        if unknown:
            raise RuleValidationError(f"Unsupported action_config keys: {', '.join(sorted(unknown))}.")
        delay_hours = cfg.get("delay_hours", 48)
        if not isinstance(delay_hours, int) or not (1 <= delay_hours <= 24 * 180):
            raise RuleValidationError("delay_hours must be an integer between 1 and 4320.")
        priority = str(cfg.get("priority", "medium")).strip().lower()
        if priority not in VALID_PRIORITIES:
            raise RuleValidationError(f"Invalid priority '{priority}'.")
        purpose = str(cfg.get("purpose", "Follow up on email")).strip()[:200]
        notes = str(cfg.get("notes", "")).strip()[:1000]
        result = {
            "delay_hours": delay_hours,
            "priority": priority,
            "purpose": purpose or "Follow up on email",
            "notes": notes,
        }
        if cfg.get("recipient_email"):
            result["recipient_email"] = normalize_email_list(
                [cfg["recipient_email"]], field_name="recipient_email", required=True
            )[0]
        if cfg.get("subject"):
            result["subject"] = str(cfg["subject"]).strip()[:MAX_SUBJECT_LEN]
        return result

    if action_type == AutomationActionType.SNOOZE_FOLLOWUP.value:
        allowed = {"snooze_hours"}
        unknown = set(cfg.keys()) - allowed
        if unknown:
            raise RuleValidationError(f"Unsupported action_config keys: {', '.join(sorted(unknown))}.")
        snooze_hours = cfg.get("snooze_hours", 24)
        if not isinstance(snooze_hours, int) or not (1 <= snooze_hours <= 24 * 60):
            raise RuleValidationError("snooze_hours must be an integer between 1 and 1440.")
        return {"snooze_hours": snooze_hours}

    if action_type == AutomationActionType.CREATE_COMPOSE_DRAFT.value:
        allowed = {"to_emails", "subject_prefix", "subject", "body_text"}
        unknown = set(cfg.keys()) - allowed
        if unknown:
            raise RuleValidationError(f"Unsupported action_config keys: {', '.join(sorted(unknown))}.")
        body_text = str(cfg.get("body_text", "")).strip()
        if len(body_text) > MAX_BODY_LEN:
            raise RuleValidationError(f"body_text cannot exceed {MAX_BODY_LEN} characters.")
        return {
            "to_emails": normalize_email_list(cfg.get("to_emails", []), field_name="to_emails"),
            "subject_prefix": str(cfg.get("subject_prefix", "Follow-up: "))[:60],
            "subject": str(cfg.get("subject", "")).strip()[:MAX_SUBJECT_LEN],
            "body_text": body_text,
        }

    if action_type == AutomationActionType.GENERATE_AI_FOLLOWUP_SUGGESTION.value:
        allowed = {"objective", "tone", "length", "additional_instructions", "save_as_draft"}
        unknown = set(cfg.keys()) - allowed
        if unknown:
            raise RuleValidationError(f"Unsupported action_config keys: {', '.join(sorted(unknown))}.")
        objective = str(cfg.get("objective", "professional_followup")).strip().lower()
        if objective not in FOLLOWUP_OBJECTIVE_METADATA:
            raise RuleValidationError(f"Unsupported follow-up objective '{objective}'.")
        tone = str(cfg.get("tone", "professional")).strip().lower()
        if tone not in FOLLOWUP_ALLOWED_TONES:
            raise RuleValidationError(f"Unsupported tone '{tone}'.")
        length = str(cfg.get("length", "short")).strip().lower()
        if length not in FOLLOWUP_ALLOWED_LENGTHS:
            raise RuleValidationError(f"Unsupported length '{length}'.")
        return {
            "objective": objective,
            "tone": tone,
            "length": length,
            "additional_instructions": str(cfg.get("additional_instructions", "")).strip()[:500],
            "save_as_draft": bool(cfg.get("save_as_draft", True)),
        }

    if action_type == AutomationActionType.SEND_IN_APP_NOTIFICATION.value:
        allowed = {"title", "message", "severity", "action_url"}
        unknown = set(cfg.keys()) - allowed
        if unknown:
            raise RuleValidationError(f"Unsupported action_config keys: {', '.join(sorted(unknown))}.")
        title = str(cfg.get("title", "Automation alert")).strip()[:140]
        message = str(cfg.get("message", "")).strip()[:400]
        if not title or not message:
            raise RuleValidationError("In-app notification action requires both title and message.")
        severity = str(cfg.get("severity", "info")).strip().lower()
        if severity not in VALID_SEVERITIES:
            raise RuleValidationError(f"Invalid notification severity '{severity}'.")
        action_url = str(cfg.get("action_url", "/app/automation")).strip()[:200]
        if action_url and not action_url.startswith("/app/"):
            raise RuleValidationError("action_url must be a relative in-app route starting with '/app/'.")
        return {
            "title": title,
            "message": message,
            "severity": severity,
            "action_url": action_url or "/app/automation",
        }

    # AutomationActionType.CREATE_SCHEDULED_EMAIL
    allowed = {"to_emails", "cc_emails", "bcc_emails", "subject", "body_text", "body_html", "delay_minutes"}
    unknown = set(cfg.keys()) - allowed
    if unknown:
        raise RuleValidationError(f"Unsupported action_config keys: {', '.join(sorted(unknown))}.")
    to_emails = normalize_email_list(cfg.get("to_emails", []), field_name="to_emails")
    cc_emails = normalize_email_list(cfg.get("cc_emails", []), field_name="cc_emails")
    bcc_emails = normalize_email_list(cfg.get("bcc_emails", []), field_name="bcc_emails")
    subject = str(cfg.get("subject", "")).strip()[:MAX_SUBJECT_LEN]
    body_text = str(cfg.get("body_text", "")).strip()
    body_html = str(cfg.get("body_html", "")).strip()
    if len(body_text) > MAX_BODY_LEN or len(body_html) > MAX_BODY_LEN * 2:
        raise RuleValidationError("Scheduled email body exceeds maximum allowed length.")
    delay_minutes = cfg.get("delay_minutes", 15)
    if not isinstance(delay_minutes, int) or not (2 <= delay_minutes <= 60 * 24 * 30):
        raise RuleValidationError("delay_minutes must be an integer between 2 and 43200.")
    return {
        "to_emails": to_emails,
        "cc_emails": cc_emails,
        "bcc_emails": bcc_emails,
        "subject": subject,
        "body_text": body_text,
        "body_html": body_html,
        "delay_minutes": delay_minutes,
    }


def validate_automation_rule(
    *,
    trigger_type: str,
    trigger_config: dict | None,
    conditions: list | None,
    condition_logic: str,
    action_type: str,
    action_config: dict | None,
    timezone_name: str,
    now_utc: datetime | None = None,
    require_future_schedule: bool = True,
) -> dict:
    """Validate and normalize a complete automation rule definition."""
    cleaned_tz, _ = validate_iana_timezone(timezone_name)
    norm_trigger_cfg, next_run_at_utc = validate_trigger_config(
        trigger_type,
        trigger_config,
        cleaned_tz,
        now_utc=now_utc,
        require_future_schedule=require_future_schedule,
    )
    norm_logic, norm_conditions = validate_conditions(conditions, condition_logic)
    norm_action_cfg = validate_action_config(action_type, action_config)
    return {
        "timezone_name": cleaned_tz,
        "trigger_type": trigger_type,
        "trigger_config": norm_trigger_cfg,
        "condition_logic": norm_logic,
        "conditions": norm_conditions,
        "action_type": action_type,
        "action_config": norm_action_cfg,
        "next_run_at_utc": next_run_at_utc,
    }


def compute_send_approval_hash(
    *,
    sender_connection_id: str | None,
    to_emails: list[str],
    cc_emails: list[str],
    bcc_emails: list[str],
    subject: str,
    body_html: str,
    body_text: str,
    trigger_type: str,
    trigger_config: dict,
    conditions: list[dict],
    condition_logic: str,
    delay_minutes: int,
) -> str:
    """Compute a deterministic SHA-256 fingerprint of every material sending attribute.

    Any change to recipients, subject, body, sender account, trigger, delay, or conditions
    changes the hash and automatically invalidates prior explicit send authorization.
    """
    payload = {
        "sender_connection_id": str(sender_connection_id or ""),
        "to_emails": sorted(e.strip().lower() for e in (to_emails or [])),
        "cc_emails": sorted(e.strip().lower() for e in (cc_emails or [])),
        "bcc_emails": sorted(e.strip().lower() for e in (bcc_emails or [])),
        "subject": (subject or "").strip(),
        "body_html": (body_html or "").strip(),
        "body_text": (body_text or "").strip(),
        "trigger_type": trigger_type,
        "trigger_config": trigger_config or {},
        "conditions": conditions or [],
        "condition_logic": (condition_logic or "AND").upper(),
        "delay_minutes": int(delay_minutes),
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def evaluate_conditions(
    conditions: list[dict],
    condition_logic: str,
    event_context: dict,
    *,
    timezone_name: str = "UTC",
    now_utc: datetime | None = None,
) -> bool:
    """Deterministically evaluate allowlisted conditions against an event context dict."""
    if not conditions:
        return True

    results: list[bool] = []
    subject = str(event_context.get("subject") or "").lower()
    raw_recipients = event_context.get("recipients") or []
    if isinstance(raw_recipients, str):
        raw_recipients = [raw_recipients]
    recipient_single = event_context.get("recipient_email")
    if recipient_single:
        raw_recipients = [*raw_recipients, recipient_single]
    recipients_lower = {str(r).strip().lower() for r in raw_recipients if r}

    followup_status = str(event_context.get("followup_status") or "").lower()
    scheduled_status = str(event_context.get("scheduled_email_status") or "").lower()
    priority = str(event_context.get("priority") or "").lower()

    for cond in conditions:
        field = cond.get("field")
        value = cond.get("value")
        negate = bool(cond.get("negate", False))
        matched = False

        if field == AutomationConditionField.SUBJECT_CONTAINS.value:
            matched = str(value or "").lower() in subject
        elif field == AutomationConditionField.RECIPIENT_EQUALS.value:
            matched = str(value or "").strip().lower() in recipients_lower
        elif field == AutomationConditionField.FOLLOWUP_STATUS_IN.value:
            matched = followup_status in {str(v).lower() for v in (value or [])}
        elif field == AutomationConditionField.SCHEDULED_EMAIL_STATUS_IN.value:
            matched = scheduled_status in {str(v).lower() for v in (value or [])}
        elif field == AutomationConditionField.PRIORITY_IN.value:
            matched = priority in {str(v).lower() for v in (value or [])}
        elif field == AutomationConditionField.SCHEDULE_MATCHES.value:
            ref = (now_utc or datetime.now(tz=dt_timezone.utc)).astimezone(dt_timezone.utc)
            try:
                zone = ZoneInfo(timezone_name)
            except Exception:
                zone = dt_timezone.utc
            local_now = ref.astimezone(zone)
            weekdays = value.get("weekdays", [])
            start_hour = int(value.get("start_hour", 0))
            end_hour = int(value.get("end_hour", 23))
            matched = local_now.weekday() in weekdays and start_hour <= local_now.hour <= end_hour

        results.append((not matched) if negate else matched)

    if (condition_logic or "AND").upper() == "OR":
        return any(results)
    return all(results)


def classify_send_error(error_code: str | None, http_status: int | None = None) -> str:
    """Classify a Phase 16 GmailSendService failure into a safe retry/recovery category.

    CRITICAL: Ambiguous timeout/connection errors are NEVER auto-retried as fresh sends!
    """
    code = (error_code or "").strip().lower()

    if code in {
        "gmail_send_uncertain",
        "gmail_send_outcome_uncertain",
        "send_outcome_unknown",
        "timeout",
        "read_timeout",
        "connection_dropped",
        "gmail_api_timeout",
        "unknown",
    }:
        return ErrorCategory.AMBIGUOUS_UNKNOWN.value

    if code in {
        "gmail_send_scope_missing",
        "gmail_send_scope_required",
        "gmail_scope_required",
        "gmail_connection_required",
        "gmail_reauthorization_required",
        "google_not_connected",
        "google_token_revoked",
        "google_reauth_required",
        "oauth_token_expired",
        "token_refresh_failed",
        "sender_connection_disconnected",
        "sender_connection_mismatch",
        "insufficient_scope",
    } or http_status in (401, 403):
        return ErrorCategory.REAUTHORIZATION_REQUIRED.value

    if code in {
        "rate_limited",
        "gmail_rate_limited",
        "gmail_quota_exceeded",
        "gmail_provider_unavailable",
        "service_unavailable",
        "temporary_error",
        "backend_error",
    } or http_status in (429, 500, 502, 503, 504):
        return ErrorCategory.TRANSIENT_RETRYABLE.value

    return ErrorCategory.PERMANENT_FAILURE.value


def build_scheduled_idempotency_key(scheduled_email_id: str) -> str:
    """Build a deterministic logical idempotency key for a ScheduledEmail UUID.

    Always reuse this exact key on retries of the same logical scheduled email so
    Phase 16 GmailSendService never sends duplicate messages.
    """
    raw = str(scheduled_email_id).replace("-", "").strip().lower()
    return f"sched-{raw}"


def text_to_safe_html(plain_text: str) -> str:
    """Convert plain-text paragraphs to HTML with strict escaping (zero raw HTML injection)."""
    text = (plain_text or "").strip()
    if not text:
        return ""
    paragraphs = [p.strip() for p in re.split(r"\r?\n\s*\r?\n", text) if p.strip()]
    rendered = []
    for para in paragraphs:
        escaped = html.escape(para, quote=True).replace("\n", "<br>")
        rendered.append(f"<p>{escaped}</p>")
    return "\n".join(rendered)


def normalize_followup_ai_response(
    raw_data: dict,
    *,
    original_subject: str,
    objective: str,
) -> dict:
    """Normalize Gemini JSON output for `followup_generate` safely.

    Always enforces `auto_sent=False`, escapes generated `body_html`, strips stray
    'Subject:' prefixes, and preserves `missing_context_notes`.
    """
    if not isinstance(raw_data, dict):
        raise RuleValidationError("AI follow-up response was not a valid JSON object.")

    raw_variations = raw_data.get("variations")
    if not isinstance(raw_variations, list) or not raw_variations:
        raise RuleValidationError("AI follow-up response did not include any variations.")

    fallback_subject = (original_subject or "").strip()
    if fallback_subject and not fallback_subject.lower().startswith("re:"):
        fallback_subject = f"Follow-up: {fallback_subject}"
    elif not fallback_subject:
        fallback_subject = "Quick follow-up"

    variations: list[dict] = []
    for idx, item in enumerate(raw_variations[:3]):
        if not isinstance(item, dict):
            continue
        subj = str(item.get("subject") or fallback_subject).strip()
        if subj.lower().startswith("subject:"):
            subj = subj[8:].strip()
        subj = subj[:180] or fallback_subject

        body_text = str(item.get("body_text") or "").strip()
        if body_text.lower().startswith("subject:"):
            lines = body_text.splitlines()
            body_text = "\n".join(lines[1:]).strip()
        if not body_text:
            continue

        notes_raw = item.get("missing_context_notes") or []
        notes = [str(n).strip()[:240] for n in notes_raw if str(n).strip()][:8]

        variations.append(
            {
                "index": idx + 1,
                "subject": subj,
                "body_text": body_text[:8000],
                "body_html": text_to_safe_html(body_text[:8000]),
                "objective_fit": str(item.get("objective_fit") or "").strip()[:300],
                "missing_context_notes": notes,
                "auto_sent": False,
            }
        )

    if not variations:
        raise RuleValidationError("AI follow-up response contained no usable draft text.")

    return {
        "objective": objective,
        "variations": variations,
        "auto_sent": False,
        "disclaimer": (
            "AI-generated follow-up suggestion for review only. "
            "Verify all details before saving, sending, or scheduling — MailGenius never auto-sends AI drafts."
        ),
    }


def sanitize_diagnostic_message(raw_message: str | None, *, max_len: int = 280) -> str:
    """Strip tokens, API keys, email addresses, private file paths, and newlines from logs/UI diagnostics."""
    if not raw_message:
        return ""
    text = str(raw_message).splitlines()[0].strip()
    text = _TOKEN_RE.sub("[REDACTED]", text)
    text = _EMAIL_IN_DIAG_RE.sub("[email]", text)
    text = _UNIX_PATH_RE.sub("[path]", text)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > max_len:
        return text[: max_len - 3].rstrip() + "..."
    return text
