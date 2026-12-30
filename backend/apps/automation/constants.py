"""Pure-Python constants, statuses, trigger capabilities, and starter templates for Phase 18.

Designed without Django ORM imports so pure-Python unit tests run standalone.
"""

from enum import StrEnum


class ScheduledEmailStatus(StrEnum):
    SCHEDULED = "scheduled"
    PROCESSING = "processing"
    SENT = "sent"
    FAILED = "failed"
    CANCELLED = "cancelled"
    NEEDS_REAUTHORIZATION = "needs_reauthorization"
    OUTCOME_UNKNOWN = "outcome_unknown"


SCHEDULED_EMAIL_STATUS_CHOICES = (
    (ScheduledEmailStatus.SCHEDULED.value, "Scheduled"),
    (ScheduledEmailStatus.PROCESSING.value, "Processing"),
    (ScheduledEmailStatus.SENT.value, "Accepted by Gmail"),
    (ScheduledEmailStatus.FAILED.value, "Failed"),
    (ScheduledEmailStatus.CANCELLED.value, "Cancelled"),
    (ScheduledEmailStatus.NEEDS_REAUTHORIZATION.value, "Needs Reauthorization"),
    (ScheduledEmailStatus.OUTCOME_UNKNOWN.value, "Outcome Uncertain"),
)

# Only these states allow editing or rescheduling by the user.
EDITABLE_SCHEDULED_STATUSES = frozenset(
    {
        ScheduledEmailStatus.SCHEDULED.value,
        ScheduledEmailStatus.FAILED.value,
        ScheduledEmailStatus.NEEDS_REAUTHORIZATION.value,
    }
)

# States that can be atomically cancelled via API (never processing / sent / outcome_unknown).
CANCELLABLE_SCHEDULED_STATUSES = frozenset(
    {
        ScheduledEmailStatus.SCHEDULED.value,
        ScheduledEmailStatus.FAILED.value,
        ScheduledEmailStatus.NEEDS_REAUTHORIZATION.value,
    }
)

TERMINAL_SCHEDULED_STATUSES = frozenset(
    {
        ScheduledEmailStatus.SENT.value,
        ScheduledEmailStatus.FAILED.value,
        ScheduledEmailStatus.CANCELLED.value,
        ScheduledEmailStatus.NEEDS_REAUTHORIZATION.value,
        ScheduledEmailStatus.OUTCOME_UNKNOWN.value,
    }
)

HONEST_SCHEDULED_STATUS_LABELS = {
    ScheduledEmailStatus.SCHEDULED.value: "Scheduled",
    ScheduledEmailStatus.PROCESSING.value: "Sending via Gmail",
    ScheduledEmailStatus.SENT.value: "Accepted by Gmail",
    ScheduledEmailStatus.FAILED.value: "Failed",
    ScheduledEmailStatus.CANCELLED.value: "Cancelled",
    ScheduledEmailStatus.NEEDS_REAUTHORIZATION.value: "Needs Reauthorization",
    ScheduledEmailStatus.OUTCOME_UNKNOWN.value: "Outcome Uncertain",
}

HONEST_SCHEDULE_DISCLOSURE = (
    "When the scheduled time arrives, MailGenius sends this email through your selected "
    "Gmail account. Status 'Accepted by Gmail' means Gmail API accepted the message for "
    "sending — inbox delivery, opens, and reads cannot be verified."
)


class ScheduledAttemptStatus(StrEnum):
    STARTED = "started"
    SENT = "sent"
    FAILED = "failed"
    RETRY_SCHEDULED = "retry_scheduled"
    NEEDS_REAUTHORIZATION = "needs_reauthorization"
    OUTCOME_UNKNOWN = "outcome_unknown"
    RECONCILED_SENT = "reconciled_sent"
    RECONCILED_NOT_FOUND = "reconciled_not_found"


SCHEDULED_ATTEMPT_STATUS_CHOICES = (
    (ScheduledAttemptStatus.STARTED.value, "Started"),
    (ScheduledAttemptStatus.SENT.value, "Accepted by Gmail"),
    (ScheduledAttemptStatus.FAILED.value, "Failed"),
    (ScheduledAttemptStatus.RETRY_SCHEDULED.value, "Retry scheduled"),
    (ScheduledAttemptStatus.NEEDS_REAUTHORIZATION.value, "Needs reauthorization"),
    (ScheduledAttemptStatus.OUTCOME_UNKNOWN.value, "Outcome uncertain"),
    (ScheduledAttemptStatus.RECONCILED_SENT.value, "Reconciled: accepted by Gmail"),
    (ScheduledAttemptStatus.RECONCILED_NOT_FOUND.value, "Reconciled: not found in Gmail Sent"),
)


class FollowUpSourceType(StrEnum):
    MAILGENIUS_SENT = "mailgenius_sent"
    GMAIL_IMPORTED_SENT = "gmail_imported_sent"
    GMAIL_RECEIVED = "gmail_received"
    MANUAL = "manual"


FOLLOWUP_SOURCE_CHOICES = (
    (FollowUpSourceType.MAILGENIUS_SENT.value, "Sent via MailGenius"),
    (FollowUpSourceType.GMAIL_IMPORTED_SENT.value, "Synced Gmail Sent Message"),
    (FollowUpSourceType.GMAIL_RECEIVED.value, "Synced Gmail Received Message"),
    (FollowUpSourceType.MANUAL.value, "Manual Reminder"),
)

FOLLOWUP_SOURCE_LABELS = dict(FOLLOWUP_SOURCE_CHOICES)


class FollowUpStatus(StrEnum):
    PENDING = "pending"
    DUE = "due"
    SNOOZED = "snoozed"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


FOLLOWUP_STATUS_CHOICES = (
    (FollowUpStatus.PENDING.value, "Pending"),
    (FollowUpStatus.DUE.value, "Due"),
    (FollowUpStatus.SNOOZED.value, "Snoozed"),
    (FollowUpStatus.COMPLETED.value, "Completed"),
    (FollowUpStatus.CANCELLED.value, "Cancelled"),
)

ACTIVE_FOLLOWUP_STATUSES = frozenset(
    {
        FollowUpStatus.PENDING.value,
        FollowUpStatus.DUE.value,
        FollowUpStatus.SNOOZED.value,
    }
)


class FollowUpPriority(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


FOLLOWUP_PRIORITY_CHOICES = (
    (FollowUpPriority.LOW.value, "Low"),
    (FollowUpPriority.MEDIUM.value, "Medium"),
    (FollowUpPriority.HIGH.value, "High"),
    (FollowUpPriority.URGENT.value, "Urgent"),
)


class FollowUpObjective(StrEnum):
    POLITE_REMINDER = "polite_reminder"
    PROFESSIONAL_FOLLOWUP = "professional_followup"
    MEETING_FOLLOWUP = "meeting_followup"
    PROPOSAL_FOLLOWUP = "proposal_followup"
    NO_RESPONSE = "no_response"
    THANK_YOU = "thank_you"
    CUSTOM = "custom"


FOLLOWUP_OBJECTIVE_METADATA = {
    FollowUpObjective.POLITE_REMINDER.value: {
        "label": "Polite Reminder",
        "guidance": "Gently bring the earlier email or task back to the recipient's attention without pressure.",
    },
    FollowUpObjective.PROFESSIONAL_FOLLOWUP.value: {
        "label": "Professional Follow-up",
        "guidance": "Check on current status and invite clear next steps in a crisp, courteous tone.",
    },
    FollowUpObjective.MEETING_FOLLOWUP.value: {
        "label": "Meeting Follow-up",
        "guidance": "Follow up after a discussion or invite confirmation on only the points supplied in context.",
    },
    FollowUpObjective.PROPOSAL_FOLLOWUP.value: {
        "label": "Proposal Follow-up",
        "guidance": "Ask whether the recipient has questions or feedback on the shared proposal without inventing pricing or terms.",
    },
    FollowUpObjective.NO_RESPONSE.value: {
        "label": "No Response Check-in",
        "guidance": "Follow up gracefully when no reply has been recorded yet, without assuming the email was opened or ignored.",
    },
    FollowUpObjective.THANK_YOU.value: {
        "label": "Thank You Follow-up",
        "guidance": "Express genuine appreciation grounded in the supplied context and note any logical next step.",
    },
    FollowUpObjective.CUSTOM.value: {
        "label": "Custom Follow-up",
        "guidance": "Follow the user's explicit notes and additional instructions strictly without fabricating unstated facts.",
    },
}

FOLLOWUP_ALLOWED_TONES = frozenset(
    {"professional", "friendly", "concise", "formal", "warm", "direct"}
)
FOLLOWUP_ALLOWED_LENGTHS = frozenset({"short", "medium", "detailed"})


class AutomationTriggerType(StrEnum):
    SCHEDULED_DATETIME = "scheduled_datetime"
    FOLLOWUP_DUE = "followup_due"
    SCHEDULED_EMAIL_TERMINAL_STATE = "scheduled_email_terminal_state"
    MANUAL_RUN = "manual_run"
    GMAIL_SYNC_COMPLETED = "gmail_sync_completed"


UNSUPPORTED_AUTOMATION_TRIGGERS = (
    {
        "type": "gmail_realtime_push",
        "label": "Instant Gmail Incoming Email (Webhook)",
        "available": False,
        "reason": (
            "Real-time Gmail Pub/Sub webhooks are not configured in this phase. "
            "Use 'Gmail Sync Completed' to react after an explicit or scheduled Phase 15 sync."
        ),
    },
)

AUTOMATION_TRIGGER_CAPABILITIES = (
    {
        "type": AutomationTriggerType.MANUAL_RUN.value,
        "label": "Manual Run",
        "available": True,
        "description": "Run this rule only when you click Run Now.",
    },
    {
        "type": AutomationTriggerType.SCHEDULED_DATETIME.value,
        "label": "Scheduled Date & Time",
        "available": True,
        "description": "Trigger once at a chosen date and time in your selected IANA timezone (processed by the durable worker).",
    },
    {
        "type": AutomationTriggerType.FOLLOWUP_DUE.value,
        "label": "Follow-up Reminder Becomes Due",
        "available": True,
        "description": "Trigger when a follow-up reminder reaches its scheduled reminder time.",
    },
    {
        "type": AutomationTriggerType.SCHEDULED_EMAIL_TERMINAL_STATE.value,
        "label": "Scheduled Email Reaches Final Status",
        "available": True,
        "description": "Trigger after a scheduled email is accepted by Gmail, fails, needs reauthorization, or has an uncertain outcome.",
    },
    {
        "type": AutomationTriggerType.GMAIL_SYNC_COMPLETED.value,
        "label": "Gmail Sync Completed",
        "available": True,
        "description": "Trigger after a Phase 15 Gmail inbox synchronization finishes.",
    },
    *UNSUPPORTED_AUTOMATION_TRIGGERS,
)

AUTOMATION_TRIGGER_CHOICES = (
    (AutomationTriggerType.SCHEDULED_DATETIME.value, "Scheduled date & time"),
    (AutomationTriggerType.FOLLOWUP_DUE.value, "Follow-up reminder due"),
    (
        AutomationTriggerType.SCHEDULED_EMAIL_TERMINAL_STATE.value,
        "Scheduled email terminal state",
    ),
    (AutomationTriggerType.MANUAL_RUN.value, "Manual run"),
    (AutomationTriggerType.GMAIL_SYNC_COMPLETED.value, "Gmail sync completed"),
)


class AutomationConditionField(StrEnum):
    SUBJECT_CONTAINS = "subject_contains"
    RECIPIENT_EQUALS = "recipient_equals"
    FOLLOWUP_STATUS_IN = "followup_status_in"
    SCHEDULED_EMAIL_STATUS_IN = "scheduled_email_status_in"
    PRIORITY_IN = "priority_in"
    SCHEDULE_MATCHES = "schedule_matches"


AUTOMATION_CONDITION_FIELDS = frozenset(item.value for item in AutomationConditionField)
AUTOMATION_CONDITION_LOGICS = frozenset({"AND", "OR"})


class AutomationActionType(StrEnum):
    CREATE_FOLLOWUP_REMINDER = "create_followup_reminder"
    SNOOZE_FOLLOWUP = "snooze_followup"
    CREATE_COMPOSE_DRAFT = "create_compose_draft"
    GENERATE_AI_FOLLOWUP_SUGGESTION = "generate_ai_followup_suggestion"
    SEND_IN_APP_NOTIFICATION = "send_in_app_notification"
    CREATE_SCHEDULED_EMAIL = "create_scheduled_email"


AUTOMATION_ACTION_CHOICES = (
    (AutomationActionType.CREATE_FOLLOWUP_REMINDER.value, "Create follow-up reminder"),
    (AutomationActionType.SNOOZE_FOLLOWUP.value, "Snooze follow-up reminder"),
    (AutomationActionType.CREATE_COMPOSE_DRAFT.value, "Create internal email draft"),
    (
        AutomationActionType.GENERATE_AI_FOLLOWUP_SUGGESTION.value,
        "Generate AI follow-up draft suggestion",
    ),
    (AutomationActionType.SEND_IN_APP_NOTIFICATION.value, "Send in-app notification"),
    (
        AutomationActionType.CREATE_SCHEDULED_EMAIL.value,
        "Queue scheduled email (requires explicit send approval)",
    ),
)

SEND_CAPABLE_ACTIONS = frozenset({AutomationActionType.CREATE_SCHEDULED_EMAIL.value})


class AutomationExecutionStatus(StrEnum):
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    SKIPPED = "skipped"
    BLOCKED_APPROVAL = "blocked_approval"
    BLOCKED_LOOP = "blocked_loop"
    BLOCKED_QUOTA = "blocked_quota"
    FAILED = "failed"


AUTOMATION_EXECUTION_STATUS_CHOICES = (
    (AutomationExecutionStatus.RUNNING.value, "Running"),
    (AutomationExecutionStatus.SUCCEEDED.value, "Succeeded"),
    (AutomationExecutionStatus.SKIPPED.value, "Skipped (conditions not met)"),
    (AutomationExecutionStatus.BLOCKED_APPROVAL.value, "Blocked (send approval required)"),
    (AutomationExecutionStatus.BLOCKED_LOOP.value, "Blocked (loop prevention)"),
    (AutomationExecutionStatus.BLOCKED_QUOTA.value, "Blocked (daily quota reached)"),
    (AutomationExecutionStatus.FAILED.value, "Failed"),
)


class ErrorCategory(StrEnum):
    TRANSIENT_RETRYABLE = "transient_retryable"
    REAUTHORIZATION_REQUIRED = "reauthorization_required"
    AMBIGUOUS_UNKNOWN = "ambiguous_unknown"
    PERMANENT_FAILURE = "permanent_failure"


class NotificationEventType(StrEnum):
    SCHEDULED_EMAIL_SENT = "scheduled_email_sent"
    SCHEDULED_EMAIL_FAILED = "scheduled_email_failed"
    SCHEDULED_EMAIL_REAUTH = "scheduled_email_reauth"
    SCHEDULED_EMAIL_UNCERTAIN = "scheduled_email_uncertain"
    FOLLOWUP_DUE = "followup_due"
    FOLLOWUP_OVERDUE = "followup_overdue"
    AUTOMATION_EXECUTED = "automation_executed"
    AUTOMATION_FAILED = "automation_failed"
    AUTOMATION_APPROVAL_REQUIRED = "automation_approval_required"
    AUTOMATION_CUSTOM_ALERT = "automation_custom_alert"


# 6 editable starter templates — NONE silently enable automatic sending.
AUTOMATION_STARTER_TEMPLATES = (
    {
        "key": "post_send_followup_3d",
        "name": "3-Day Post-Send Follow-up Reminder",
        "description": "When a scheduled email is accepted by Gmail, automatically create a follow-up reminder 3 days later (never sends email automatically).",
        "category": "follow_up",
        "requires_send_approval": False,
        "explicit_send_authorized": False,
        "trigger_type": AutomationTriggerType.SCHEDULED_EMAIL_TERMINAL_STATE.value,
        "trigger_config": {},
        "condition_logic": "AND",
        "conditions": [
            {
                "field": AutomationConditionField.SCHEDULED_EMAIL_STATUS_IN.value,
                "value": [ScheduledEmailStatus.SENT.value],
            }
        ],
        "action_type": AutomationActionType.CREATE_FOLLOWUP_REMINDER.value,
        "action_config": {
            "delay_hours": 72,
            "priority": FollowUpPriority.MEDIUM.value,
            "purpose": "Check for a reply to the scheduled email.",
            "notes": "Created automatically after Gmail accepted the scheduled email.",
        },
    },
    {
        "key": "failed_send_alert",
        "name": "Failed or Uncertain Scheduled Send Alert",
        "description": "Emit a high-priority in-app notification if any scheduled email fails, needs reauthorization, or has an uncertain outcome.",
        "category": "reliability",
        "requires_send_approval": False,
        "explicit_send_authorized": False,
        "trigger_type": AutomationTriggerType.SCHEDULED_EMAIL_TERMINAL_STATE.value,
        "trigger_config": {},
        "condition_logic": "AND",
        "conditions": [
            {
                "field": AutomationConditionField.SCHEDULED_EMAIL_STATUS_IN.value,
                "value": [
                    ScheduledEmailStatus.FAILED.value,
                    ScheduledEmailStatus.NEEDS_REAUTHORIZATION.value,
                    ScheduledEmailStatus.OUTCOME_UNKNOWN.value,
                ],
            }
        ],
        "action_type": AutomationActionType.SEND_IN_APP_NOTIFICATION.value,
        "action_config": {
            "title": "Scheduled email needs attention",
            "message": "One of your scheduled emails did not finish cleanly. Review its status before retrying.",
            "severity": "warning",
            "action_url": "/app/email/scheduled",
        },
    },
    {
        "key": "urgent_followup_ai_draft",
        "name": "Draft AI Follow-up When High-Priority Reminder Is Due",
        "description": "When a high or urgent follow-up becomes due, generate a truthful AI follow-up draft suggestion for your review.",
        "category": "ai_drafting",
        "requires_send_approval": False,
        "explicit_send_authorized": False,
        "trigger_type": AutomationTriggerType.FOLLOWUP_DUE.value,
        "trigger_config": {},
        "condition_logic": "AND",
        "conditions": [
            {
                "field": AutomationConditionField.PRIORITY_IN.value,
                "value": [FollowUpPriority.HIGH.value, FollowUpPriority.URGENT.value],
            }
        ],
        "action_type": AutomationActionType.GENERATE_AI_FOLLOWUP_SUGGESTION.value,
        "action_config": {
            "objective": FollowUpObjective.PROFESSIONAL_FOLLOWUP.value,
            "tone": "professional",
            "length": "short",
            "save_as_draft": True,
        },
    },
    {
        "key": "proposal_followup_draft",
        "name": "Proposal Subject Follow-up Draft Builder",
        "description": "When a follow-up whose subject includes 'proposal' becomes due, create an editable internal draft inside MailGenius Compose.",
        "category": "drafting",
        "requires_send_approval": False,
        "explicit_send_authorized": False,
        "trigger_type": AutomationTriggerType.FOLLOWUP_DUE.value,
        "trigger_config": {},
        "condition_logic": "AND",
        "conditions": [
            {
                "field": AutomationConditionField.SUBJECT_CONTAINS.value,
                "value": "proposal",
            }
        ],
        "action_type": AutomationActionType.CREATE_COMPOSE_DRAFT.value,
        "action_config": {
            "subject_prefix": "Follow-up: ",
            "body_text": "Hi,\n\nI wanted to check in on the proposal we shared and see if you have any questions or would like to review next steps.\n\nBest regards,",
        },
    },
    {
        "key": "post_sync_review_alert",
        "name": "Post-Sync Inbox Review Reminder",
        "description": "Notify you in-app once a Phase 15 Gmail sync completes so you can review threads and add follow-ups.",
        "category": "sync",
        "requires_send_approval": False,
        "explicit_send_authorized": False,
        "trigger_type": AutomationTriggerType.GMAIL_SYNC_COMPLETED.value,
        "trigger_config": {},
        "condition_logic": "AND",
        "conditions": [],
        "action_type": AutomationActionType.SEND_IN_APP_NOTIFICATION.value,
        "action_config": {
            "title": "Gmail sync finished",
            "message": "Your latest Gmail messages are synced. Review any threads that need follow-up reminders.",
            "severity": "info",
            "action_url": "/app/gmail/inbox",
        },
    },
    {
        "key": "approved_scheduled_checkin",
        "name": "Manual Reviewed Check-in (Requires Explicit Send Approval)",
        "description": "Template for queuing a pre-reviewed scheduled email on manual run. Starts PAUSED and unapproved until you fill in exact recipients, content, sender account, and explicitly authorize sending.",
        "category": "sending",
        "requires_send_approval": True,
        "explicit_send_authorized": False,
        "trigger_type": AutomationTriggerType.MANUAL_RUN.value,
        "trigger_config": {},
        "condition_logic": "AND",
        "conditions": [],
        "action_type": AutomationActionType.CREATE_SCHEDULED_EMAIL.value,
        "action_config": {
            "to_emails": [],
            "cc_emails": [],
            "bcc_emails": [],
            "subject": "",
            "body_text": "",
            "delay_minutes": 15,
        },
    },
)

COMMON_IANA_TIMEZONES = (
    "UTC",
    "Asia/Kolkata",
    "America/New_York",
    "America/Chicago",
    "America/Denver",
    "America/Los_Angeles",
    "Europe/London",
    "Europe/Berlin",
    "Europe/Paris",
    "Asia/Singapore",
    "Asia/Tokyo",
    "Asia/Dubai",
    "Australia/Sydney",
    "Pacific/Auckland",
)
