"""Database models for Phase 18: Scheduling, Follow-ups, Automation & Notifications."""

import uuid

from django.conf import settings
from django.db import models

from apps.automation.constants import (
    AUTOMATION_ACTION_CHOICES,
    AUTOMATION_EXECUTION_STATUS_CHOICES,
    AUTOMATION_TRIGGER_CHOICES,
    FOLLOWUP_PRIORITY_CHOICES,
    FOLLOWUP_SOURCE_CHOICES,
    FOLLOWUP_STATUS_CHOICES,
    SCHEDULED_ATTEMPT_STATUS_CHOICES,
    SCHEDULED_EMAIL_STATUS_CHOICES,
    AutomationExecutionStatus,
    FollowUpPriority,
    FollowUpSourceType,
    FollowUpStatus,
    ScheduledAttemptStatus,
    ScheduledEmailStatus,
)


class ScheduledEmail(models.Model):
    """Durable PostgreSQL-backed scheduled email queued for Phase 16 GmailSendService."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="scheduled_emails",
        db_index=True,
    )
    draft = models.ForeignKey(
        "emails.EmailDraft",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="scheduled_sends",
    )
    sender_connection = models.ForeignKey(
        "integrations.GoogleAccountConnection",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="scheduled_emails",
    )
    sender_email_snapshot = models.EmailField(max_length=254)
    to_emails = models.JSONField(default=list)
    cc_emails = models.JSONField(default=list, blank=True)
    bcc_emails = models.JSONField(default=list, blank=True)
    subject = models.CharField(max_length=255)
    body_html = models.TextField(blank=True, default="")
    body_text = models.TextField(blank=True, default="")
    attachment_ids = models.JSONField(default=list, blank=True)

    # Always stored in UTC; original IANA timezone preserved explicitly for display/editing
    scheduled_for_utc = models.DateTimeField(db_index=True)
    timezone_name = models.CharField(max_length=64, default="UTC")
    dst_fold = models.PositiveSmallIntegerField(default=0)
    local_scheduled_label = models.CharField(max_length=128, blank=True, default="")

    status = models.CharField(
        max_length=32,
        choices=SCHEDULED_EMAIL_STATUS_CHOICES,
        default=ScheduledEmailStatus.SCHEDULED.value,
        db_index=True,
    )
    # Stable logical idempotency key passed to Phase 16 GmailSendService on every attempt
    idempotency_key = models.CharField(max_length=80)
    latest_send_attempt = models.ForeignKey(
        "gmail.EmailSendAttempt",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="scheduled_email_records",
    )

    attempt_count = models.PositiveSmallIntegerField(default=0)
    max_attempts = models.PositiveSmallIntegerField(default=3)
    next_retry_at_utc = models.DateTimeField(null=True, blank=True, db_index=True)

    # Worker claim lease fields for atomic select_for_update(skip_locked=True)
    claimed_by = models.CharField(max_length=120, blank=True, default="")
    claimed_at = models.DateTimeField(null=True, blank=True)
    claim_expires_at = models.DateTimeField(null=True, blank=True, db_index=True)

    last_error_code = models.CharField(max_length=64, blank=True, default="")
    last_error_category = models.CharField(max_length=40, blank=True, default="")
    last_error_message = models.CharField(max_length=300, blank=True, default="")

    confirmed_at = models.DateTimeField()
    sent_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancel_reason = models.CharField(max_length=200, blank=True, default="")

    # Tracks originating automation rule to enforce loop prevention
    origin_automation_id = models.UUIDField(null=True, blank=True, db_index=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["scheduled_for_utc", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "idempotency_key"],
                name="uq_sched_email_user_idem",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    status__in=[choice[0] for choice in SCHEDULED_EMAIL_STATUS_CHOICES]
                ),
                name="ck_sched_email_valid_status",
            ),
            models.CheckConstraint(
                condition=models.Q(dst_fold__in=[0, 1]),
                name="ck_sched_email_valid_fold",
            ),
        ]
        indexes = [
            models.Index(
                fields=["status", "scheduled_for_utc"],
                name="ix_sched_status_due",
            ),
            models.Index(
                fields=["user", "status", "scheduled_for_utc"],
                name="ix_sched_user_status_due",
            ),
            models.Index(
                fields=["status", "claim_expires_at"],
                name="ix_sched_status_claim_exp",
            ),
        ]

    def __str__(self) -> str:
        return f"ScheduledEmail<{self.id}> [{self.status}] @ {self.scheduled_for_utc}"


class ScheduledEmailAttempt(models.Model):
    """Immutable audit log of each worker execution or reconciliation for a ScheduledEmail."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    scheduled_email = models.ForeignKey(
        ScheduledEmail,
        on_delete=models.CASCADE,
        related_name="attempts",
    )
    attempt_number = models.PositiveSmallIntegerField(default=1)
    worker_id = models.CharField(max_length=120, blank=True, default="")
    status = models.CharField(
        max_length=32,
        choices=SCHEDULED_ATTEMPT_STATUS_CHOICES,
        default=ScheduledAttemptStatus.STARTED.value,
    )
    send_attempt_id = models.UUIDField(null=True, blank=True)
    provider_message_id = models.CharField(max_length=160, blank=True, default="")
    error_code = models.CharField(max_length=64, blank=True, default="")
    error_category = models.CharField(max_length=40, blank=True, default="")
    safe_message = models.CharField(max_length=300, blank=True, default="")
    started_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-started_at", "-attempt_number"]
        indexes = [
            models.Index(
                fields=["scheduled_email", "started_at"],
                name="ix_sched_attempt_parent",
            ),
        ]

    def __str__(self) -> str:
        return f"ScheduledEmailAttempt<{self.scheduled_email_id} #{self.attempt_number} {self.status}>"


class FollowUp(models.Model):
    """Owner-scoped follow-up reminder linked to sent mail, synced Gmail message, or manual task."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="follow_ups",
        db_index=True,
    )
    source_type = models.CharField(
        max_length=32,
        choices=FOLLOWUP_SOURCE_CHOICES,
        default=FollowUpSourceType.MANUAL.value,
        db_index=True,
    )
    send_attempt = models.ForeignKey(
        "gmail.EmailSendAttempt",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="follow_ups",
    )
    gmail_message = models.ForeignKey(
        "gmail.GmailMessage",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="follow_ups",
    )
    gmail_thread_id = models.CharField(max_length=160, blank=True, default="")

    recipient_email = models.EmailField(max_length=254, blank=True, default="")
    recipient_name = models.CharField(max_length=160, blank=True, default="")
    subject = models.CharField(max_length=255)
    snippet_preview = models.CharField(max_length=320, blank=True, default="")

    remind_at_utc = models.DateTimeField(db_index=True)
    original_remind_at_utc = models.DateTimeField()
    timezone_name = models.CharField(max_length=64, default="UTC")
    dst_fold = models.PositiveSmallIntegerField(default=0)

    purpose = models.CharField(max_length=220, blank=True, default="")
    priority = models.CharField(
        max_length=16,
        choices=FOLLOWUP_PRIORITY_CHOICES,
        default=FollowUpPriority.MEDIUM.value,
        db_index=True,
    )
    notes = models.TextField(blank=True, default="")
    status = models.CharField(
        max_length=24,
        choices=FOLLOWUP_STATUS_CHOICES,
        default=FollowUpStatus.PENDING.value,
        db_index=True,
    )

    snooze_count = models.PositiveSmallIntegerField(default=0)
    last_snoozed_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    due_notified_at = models.DateTimeField(null=True, blank=True)
    overdue_notified_at = models.DateTimeField(null=True, blank=True)

    generated_draft = models.ForeignKey(
        "emails.EmailDraft",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="source_follow_ups",
    )
    scheduled_email = models.ForeignKey(
        ScheduledEmail,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="source_follow_ups",
    )
    origin_automation_id = models.UUIDField(null=True, blank=True, db_index=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["remind_at_utc", "-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(status__in=[c[0] for c in FOLLOWUP_STATUS_CHOICES]),
                name="ck_followup_valid_status",
            ),
            models.CheckConstraint(
                condition=models.Q(priority__in=[c[0] for c in FOLLOWUP_PRIORITY_CHOICES]),
                name="ck_followup_valid_priority",
            ),
            models.CheckConstraint(
                condition=models.Q(source_type__in=[c[0] for c in FOLLOWUP_SOURCE_CHOICES]),
                name="ck_followup_valid_source",
            ),
        ]
        indexes = [
            models.Index(fields=["user", "status", "remind_at_utc"], name="ix_fup_user_stat_due"),
            models.Index(fields=["status", "remind_at_utc"], name="ix_fup_stat_due"),
        ]

    def __str__(self) -> str:
        return f"FollowUp<{self.id}> [{self.status}] ({self.priority})"


class EmailAutomation(models.Model):
    """Controlled backend-driven automation rule with strict schema & send-approval gate."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="email_automations",
        db_index=True,
    )
    name = models.CharField(max_length=140)
    description = models.CharField(max_length=400, blank=True, default="")
    template_key = models.CharField(max_length=64, blank=True, default="")

    is_enabled = models.BooleanField(default=True, db_index=True)
    is_paused = models.BooleanField(default=False, db_index=True)

    trigger_type = models.CharField(
        max_length=48,
        choices=AUTOMATION_TRIGGER_CHOICES,
        db_index=True,
    )
    trigger_config = models.JSONField(default=dict, blank=True)
    condition_logic = models.CharField(max_length=4, default="AND")
    conditions = models.JSONField(default=list, blank=True)
    action_type = models.CharField(max_length=48, choices=AUTOMATION_ACTION_CHOICES)
    action_config = models.JSONField(default=dict, blank=True)
    timezone_name = models.CharField(max_length=64, default="UTC")

    sender_connection = models.ForeignKey(
        "integrations.GoogleAccountConnection",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="email_automations",
    )

    max_executions_per_day = models.PositiveSmallIntegerField(default=20)
    total_executions = models.PositiveIntegerField(default=0)
    next_run_at_utc = models.DateTimeField(null=True, blank=True, db_index=True)
    last_run_at_utc = models.DateTimeField(null=True, blank=True)

    # Mandatory explicit user send-approval snapshot for send-capable rules
    explicit_send_authorized = models.BooleanField(default=False)
    approved_payload_hash = models.CharField(max_length=64, blank=True, default="")
    approved_at = models.DateTimeField(null=True, blank=True)
    approval_revoked_reason = models.CharField(max_length=240, blank=True, default="")

    # Atomic claim fields for scheduled_datetime rules
    claimed_by = models.CharField(max_length=120, blank=True, default="")
    claim_expires_at = models.DateTimeField(null=True, blank=True, db_index=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at", "-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(trigger_type__in=[c[0] for c in AUTOMATION_TRIGGER_CHOICES]),
                name="ck_auto_valid_trigger",
            ),
            models.CheckConstraint(
                condition=models.Q(action_type__in=[c[0] for c in AUTOMATION_ACTION_CHOICES]),
                name="ck_auto_valid_action",
            ),
            models.CheckConstraint(
                condition=models.Q(condition_logic__in=["AND", "OR"]),
                name="ck_auto_valid_logic",
            ),
        ]
        indexes = [
            models.Index(
                fields=["user", "is_enabled", "is_paused", "trigger_type"],
                name="ix_auto_user_active_trig",
            ),
            models.Index(
                fields=["trigger_type", "is_enabled", "is_paused", "next_run_at_utc"],
                name="ix_auto_sched_due",
            ),
        ]

    def __str__(self) -> str:
        return f"EmailAutomation<{self.id}> {self.name} ({self.trigger_type} -> {self.action_type})"


class AutomationExecution(models.Model):
    """Idempotent execution history record for an EmailAutomation rule."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    automation = models.ForeignKey(
        EmailAutomation,
        on_delete=models.CASCADE,
        related_name="executions",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="automation_executions",
        db_index=True,
    )
    idempotency_key = models.CharField(max_length=140)
    trigger_type = models.CharField(max_length=48)
    trigger_event_id = models.CharField(max_length=120, blank=True, default="")
    action_type = models.CharField(max_length=48)
    status = models.CharField(
        max_length=24,
        choices=AUTOMATION_EXECUTION_STATUS_CHOICES,
        default=AutomationExecutionStatus.RUNNING.value,
        db_index=True,
    )
    recursion_depth = models.PositiveSmallIntegerField(default=0)
    started_at = models.DateTimeField(auto_now_add=True, db_index=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    result_summary = models.JSONField(default=dict, blank=True)
    related_object_type = models.CharField(max_length=48, blank=True, default="")
    related_object_id = models.CharField(max_length=64, blank=True, default="")
    failure_category = models.CharField(max_length=48, blank=True, default="")
    safe_message = models.CharField(max_length=300, blank=True, default="")

    class Meta:
        ordering = ["-started_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["automation", "idempotency_key"],
                name="uq_auto_exec_idem",
            ),
        ]
        indexes = [
            models.Index(fields=["user", "started_at"], name="ix_auto_exec_user_time"),
            models.Index(fields=["automation", "started_at"], name="ix_auto_exec_rule_time"),
        ]

    def __str__(self) -> str:
        return f"AutomationExecution<{self.id}> [{self.status}]"


class WorkspaceNotification(models.Model):
    """Deduplicated in-app notification reused by /api/v1/notifications/."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="workspace_notifications",
        db_index=True,
    )
    dedup_key = models.CharField(max_length=160)
    category = models.CharField(max_length=32, default="automation", db_index=True)
    event_type = models.CharField(max_length=64, blank=True, default="")
    severity = models.CharField(max_length=16, default="info")
    title = models.CharField(max_length=160)
    message = models.CharField(max_length=400)
    action_url = models.CharField(max_length=200, blank=True, default="")
    related_object_type = models.CharField(max_length=48, blank=True, default="")
    related_object_id = models.CharField(max_length=64, blank=True, default="")
    is_read = models.BooleanField(default=False, db_index=True)
    read_at = models.DateTimeField(null=True, blank=True)
    is_archived = models.BooleanField(default=False, db_index=True)
    archived_at = models.DateTimeField(null=True, blank=True)
    deleted_at = models.DateTimeField(null=True, blank=True, db_index=True)
    is_mandatory = models.BooleanField(default=False)
    email_delivery_status = models.CharField(
        max_length=24,
        default="not_requested",
        db_index=True,
        help_text="not_requested, pending_config, queued, sent, failed, or skipped",
    )
    email_attempt_count = models.PositiveSmallIntegerField(default=0)
    email_last_error_code = models.CharField(max_length=64, blank=True, default="")
    email_sent_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "dedup_key"],
                name="uq_ws_notif_user_dedup",
            ),
        ]
        indexes = [
            models.Index(fields=["user", "is_read", "created_at"], name="ix_ws_notif_user_unread"),
            models.Index(
                fields=["user", "is_archived", "deleted_at", "-created_at"],
                name="ix_ws_notif_user_arch_del",
            ),
        ]

    def __str__(self) -> str:
        return f"WorkspaceNotification<{self.id}> {self.title} (read={self.is_read})"
