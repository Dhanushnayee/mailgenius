"""Django admin registrations for Phase 18 with sensitive email content redacted."""

from django.contrib import admin

from apps.automation.models import (
    AutomationExecution,
    EmailAutomation,
    FollowUp,
    ScheduledEmail,
    ScheduledEmailAttempt,
    WorkspaceNotification,
)


@admin.register(ScheduledEmail)
class ScheduledEmailAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "user",
        "sender_email_snapshot",
        "status",
        "scheduled_for_utc",
        "timezone_name",
        "attempt_count",
        "updated_at",
    )
    list_filter = ("status", "timezone_name")
    search_fields = ("id", "sender_email_snapshot", "idempotency_key")
    readonly_fields = (
        "id",
        "user",
        "idempotency_key",
        "confirmed_at",
        "sent_at",
        "cancelled_at",
        "created_at",
        "updated_at",
    )
    # Never display raw message body or BCC recipients in Django admin
    exclude = ("body_html", "body_text", "bcc_emails")


@admin.register(ScheduledEmailAttempt)
class ScheduledEmailAttemptAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "scheduled_email",
        "attempt_number",
        "status",
        "error_category",
        "started_at",
        "completed_at",
    )
    list_filter = ("status", "error_category")
    readonly_fields = (
        "id",
        "scheduled_email",
        "attempt_number",
        "worker_id",
        "status",
        "send_attempt_id",
        "provider_message_id",
        "error_code",
        "error_category",
        "safe_message",
        "started_at",
        "completed_at",
    )


@admin.register(FollowUp)
class FollowUpAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "user",
        "source_type",
        "status",
        "priority",
        "remind_at_utc",
        "snooze_count",
    )
    list_filter = ("status", "priority", "source_type")
    search_fields = ("id", "subject")
    exclude = ("notes", "snippet_preview")


@admin.register(EmailAutomation)
class EmailAutomationAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "user",
        "name",
        "trigger_type",
        "action_type",
        "is_enabled",
        "is_paused",
        "explicit_send_authorized",
        "total_executions",
    )
    list_filter = ("trigger_type", "action_type", "is_enabled", "is_paused", "explicit_send_authorized")
    search_fields = ("id", "name", "template_key")
    # Exclude action_config to avoid exposing embedded recipient/body templates
    exclude = ("action_config",)


@admin.register(AutomationExecution)
class AutomationExecutionAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "automation",
        "user",
        "trigger_type",
        "action_type",
        "status",
        "started_at",
        "completed_at",
    )
    list_filter = ("status", "trigger_type", "action_type")
    readonly_fields = (
        "id",
        "automation",
        "user",
        "idempotency_key",
        "trigger_type",
        "trigger_event_id",
        "action_type",
        "status",
        "recursion_depth",
        "started_at",
        "completed_at",
        "result_summary",
        "related_object_type",
        "related_object_id",
        "failure_category",
        "safe_message",
    )


@admin.register(WorkspaceNotification)
class WorkspaceNotificationAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "category", "severity", "is_read", "created_at")
    list_filter = ("category", "severity", "is_read")
    readonly_fields = ("id", "user", "dedup_key", "created_at", "read_at")
