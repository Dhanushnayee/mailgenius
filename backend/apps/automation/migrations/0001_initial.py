"""Initial additive migration for Phase 18 scheduling, follow-ups, automation, and notifications."""

import uuid

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        ("accounts", "0009_phase18_automation_audit_actions"),
        ("emails", "0003_phase16_draft_sent_status"),
        ("gmail", "0002_phase16_gmail_sending_and_attachments"),
        ("integrations", "0003_phase16_gmail_send_oauth_mode"),
    ]

    operations = [
        migrations.CreateModel(
            name="ScheduledEmail",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("sender_email_snapshot", models.EmailField(max_length=254)),
                ("to_emails", models.JSONField(default=list)),
                ("cc_emails", models.JSONField(blank=True, default=list)),
                ("bcc_emails", models.JSONField(blank=True, default=list)),
                ("subject", models.CharField(max_length=255)),
                ("body_html", models.TextField(blank=True, default="")),
                ("body_text", models.TextField(blank=True, default="")),
                ("attachment_ids", models.JSONField(blank=True, default=list)),
                ("scheduled_for_utc", models.DateTimeField(db_index=True)),
                ("timezone_name", models.CharField(default="UTC", max_length=64)),
                ("dst_fold", models.PositiveSmallIntegerField(default=0)),
                ("local_scheduled_label", models.CharField(blank=True, default="", max_length=128)),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("scheduled", "Scheduled"),
                            ("processing", "Processing"),
                            ("sent", "Accepted by Gmail"),
                            ("failed", "Failed"),
                            ("cancelled", "Cancelled"),
                            ("needs_reauthorization", "Needs Reauthorization"),
                            ("outcome_unknown", "Outcome Uncertain"),
                        ],
                        db_index=True,
                        default="scheduled",
                        max_length=32,
                    ),
                ),
                ("idempotency_key", models.CharField(max_length=80)),
                ("attempt_count", models.PositiveSmallIntegerField(default=0)),
                ("max_attempts", models.PositiveSmallIntegerField(default=3)),
                ("next_retry_at_utc", models.DateTimeField(blank=True, db_index=True, null=True)),
                ("claimed_by", models.CharField(blank=True, default="", max_length=120)),
                ("claimed_at", models.DateTimeField(blank=True, null=True)),
                ("claim_expires_at", models.DateTimeField(blank=True, db_index=True, null=True)),
                ("last_error_code", models.CharField(blank=True, default="", max_length=64)),
                ("last_error_category", models.CharField(blank=True, default="", max_length=40)),
                ("last_error_message", models.CharField(blank=True, default="", max_length=300)),
                ("confirmed_at", models.DateTimeField()),
                ("sent_at", models.DateTimeField(blank=True, null=True)),
                ("cancelled_at", models.DateTimeField(blank=True, null=True)),
                ("cancel_reason", models.CharField(blank=True, default="", max_length=200)),
                ("origin_automation_id", models.UUIDField(blank=True, db_index=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "draft",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="scheduled_sends",
                        to="emails.emaildraft",
                    ),
                ),
                (
                    "latest_send_attempt",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="scheduled_email_records",
                        to="gmail.emailsendattempt",
                    ),
                ),
                (
                    "sender_connection",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="scheduled_emails",
                        to="integrations.googleaccountconnection",
                    ),
                ),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="scheduled_emails",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "ordering": ["scheduled_for_utc", "-created_at"],
            },
        ),
        migrations.CreateModel(
            name="ScheduledEmailAttempt",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("attempt_number", models.PositiveSmallIntegerField(default=1)),
                ("worker_id", models.CharField(blank=True, default="", max_length=120)),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("started", "Started"),
                            ("sent", "Accepted by Gmail"),
                            ("failed", "Failed"),
                            ("retry_scheduled", "Retry scheduled"),
                            ("needs_reauthorization", "Needs reauthorization"),
                            ("outcome_unknown", "Outcome uncertain"),
                            ("reconciled_sent", "Reconciled: accepted by Gmail"),
                            ("reconciled_not_found", "Reconciled: not found in Gmail Sent"),
                        ],
                        default="started",
                        max_length=32,
                    ),
                ),
                ("send_attempt_id", models.UUIDField(blank=True, null=True)),
                ("provider_message_id", models.CharField(blank=True, default="", max_length=160)),
                ("error_code", models.CharField(blank=True, default="", max_length=64)),
                ("error_category", models.CharField(blank=True, default="", max_length=40)),
                ("safe_message", models.CharField(blank=True, default="", max_length=300)),
                ("started_at", models.DateTimeField(auto_now_add=True)),
                ("completed_at", models.DateTimeField(blank=True, null=True)),
                (
                    "scheduled_email",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="attempts",
                        to="automation.scheduledemail",
                    ),
                ),
            ],
            options={
                "ordering": ["-started_at", "-attempt_number"],
            },
        ),
        migrations.CreateModel(
            name="FollowUp",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                (
                    "source_type",
                    models.CharField(
                        choices=[
                            ("mailgenius_sent", "Sent via MailGenius"),
                            ("gmail_imported_sent", "Synced Gmail Sent Message"),
                            ("gmail_received", "Synced Gmail Received Message"),
                            ("manual", "Manual Reminder"),
                        ],
                        db_index=True,
                        default="manual",
                        max_length=32,
                    ),
                ),
                ("gmail_thread_id", models.CharField(blank=True, default="", max_length=160)),
                ("recipient_email", models.EmailField(blank=True, default="", max_length=254)),
                ("recipient_name", models.CharField(blank=True, default="", max_length=160)),
                ("subject", models.CharField(max_length=255)),
                ("snippet_preview", models.CharField(blank=True, default="", max_length=320)),
                ("remind_at_utc", models.DateTimeField(db_index=True)),
                ("original_remind_at_utc", models.DateTimeField()),
                ("timezone_name", models.CharField(default="UTC", max_length=64)),
                ("dst_fold", models.PositiveSmallIntegerField(default=0)),
                ("purpose", models.CharField(blank=True, default="", max_length=220)),
                (
                    "priority",
                    models.CharField(
                        choices=[
                            ("low", "Low"),
                            ("medium", "Medium"),
                            ("high", "High"),
                            ("urgent", "Urgent"),
                        ],
                        db_index=True,
                        default="medium",
                        max_length=16,
                    ),
                ),
                ("notes", models.TextField(blank=True, default="")),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("pending", "Pending"),
                            ("due", "Due"),
                            ("snoozed", "Snoozed"),
                            ("completed", "Completed"),
                            ("cancelled", "Cancelled"),
                        ],
                        db_index=True,
                        default="pending",
                        max_length=24,
                    ),
                ),
                ("snooze_count", models.PositiveSmallIntegerField(default=0)),
                ("last_snoozed_at", models.DateTimeField(blank=True, null=True)),
                ("completed_at", models.DateTimeField(blank=True, null=True)),
                ("cancelled_at", models.DateTimeField(blank=True, null=True)),
                ("due_notified_at", models.DateTimeField(blank=True, null=True)),
                ("overdue_notified_at", models.DateTimeField(blank=True, null=True)),
                ("origin_automation_id", models.UUIDField(blank=True, db_index=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "generated_draft",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="source_follow_ups",
                        to="emails.emaildraft",
                    ),
                ),
                (
                    "gmail_message",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="follow_ups",
                        to="gmail.gmailmessage",
                    ),
                ),
                (
                    "scheduled_email",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="source_follow_ups",
                        to="automation.scheduledemail",
                    ),
                ),
                (
                    "send_attempt",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="follow_ups",
                        to="gmail.emailsendattempt",
                    ),
                ),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="follow_ups",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "ordering": ["remind_at_utc", "-created_at"],
            },
        ),
        migrations.CreateModel(
            name="EmailAutomation",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("name", models.CharField(max_length=140)),
                ("description", models.CharField(blank=True, default="", max_length=400)),
                ("template_key", models.CharField(blank=True, default="", max_length=64)),
                ("is_enabled", models.BooleanField(db_index=True, default=True)),
                ("is_paused", models.BooleanField(db_index=True, default=False)),
                (
                    "trigger_type",
                    models.CharField(
                        choices=[
                            ("scheduled_datetime", "Scheduled date & time"),
                            ("followup_due", "Follow-up reminder due"),
                            (
                                "scheduled_email_terminal_state",
                                "Scheduled email terminal state",
                            ),
                            ("manual_run", "Manual run"),
                            ("gmail_sync_completed", "Gmail sync completed"),
                        ],
                        db_index=True,
                        max_length=48,
                    ),
                ),
                ("trigger_config", models.JSONField(blank=True, default=dict)),
                ("condition_logic", models.CharField(default="AND", max_length=4)),
                ("conditions", models.JSONField(blank=True, default=list)),
                (
                    "action_type",
                    models.CharField(
                        choices=[
                            ("create_followup_reminder", "Create follow-up reminder"),
                            ("snooze_followup", "Snooze follow-up reminder"),
                            ("create_compose_draft", "Create internal email draft"),
                            (
                                "generate_ai_followup_suggestion",
                                "Generate AI follow-up draft suggestion",
                            ),
                            ("send_in_app_notification", "Send in-app notification"),
                            (
                                "create_scheduled_email",
                                "Queue scheduled email (requires explicit send approval)",
                            ),
                        ],
                        max_length=48,
                    ),
                ),
                ("action_config", models.JSONField(blank=True, default=dict)),
                ("timezone_name", models.CharField(default="UTC", max_length=64)),
                ("max_executions_per_day", models.PositiveSmallIntegerField(default=20)),
                ("total_executions", models.PositiveIntegerField(default=0)),
                ("next_run_at_utc", models.DateTimeField(blank=True, db_index=True, null=True)),
                ("last_run_at_utc", models.DateTimeField(blank=True, null=True)),
                ("explicit_send_authorized", models.BooleanField(default=False)),
                ("approved_payload_hash", models.CharField(blank=True, default="", max_length=64)),
                ("approved_at", models.DateTimeField(blank=True, null=True)),
                (
                    "approval_revoked_reason",
                    models.CharField(blank=True, default="", max_length=240),
                ),
                ("claimed_by", models.CharField(blank=True, default="", max_length=120)),
                ("claim_expires_at", models.DateTimeField(blank=True, db_index=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "sender_connection",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="email_automations",
                        to="integrations.googleaccountconnection",
                    ),
                ),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="email_automations",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "ordering": ["-updated_at", "-created_at"],
            },
        ),
        migrations.CreateModel(
            name="AutomationExecution",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("idempotency_key", models.CharField(max_length=140)),
                ("trigger_type", models.CharField(max_length=48)),
                ("trigger_event_id", models.CharField(blank=True, default="", max_length=120)),
                ("action_type", models.CharField(max_length=48)),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("running", "Running"),
                            ("succeeded", "Succeeded"),
                            ("skipped", "Skipped (conditions not met)"),
                            ("blocked_approval", "Blocked (send approval required)"),
                            ("blocked_loop", "Blocked (loop prevention)"),
                            ("blocked_quota", "Blocked (daily quota reached)"),
                            ("failed", "Failed"),
                        ],
                        db_index=True,
                        default="running",
                        max_length=24,
                    ),
                ),
                ("recursion_depth", models.PositiveSmallIntegerField(default=0)),
                ("started_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("completed_at", models.DateTimeField(blank=True, null=True)),
                ("result_summary", models.JSONField(blank=True, default=dict)),
                ("related_object_type", models.CharField(blank=True, default="", max_length=48)),
                ("related_object_id", models.CharField(blank=True, default="", max_length=64)),
                ("failure_category", models.CharField(blank=True, default="", max_length=48)),
                ("safe_message", models.CharField(blank=True, default="", max_length=300)),
                (
                    "automation",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="executions",
                        to="automation.emailautomation",
                    ),
                ),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="automation_executions",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "ordering": ["-started_at"],
            },
        ),
        migrations.CreateModel(
            name="WorkspaceNotification",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("dedup_key", models.CharField(max_length=160)),
                ("category", models.CharField(db_index=True, default="automation", max_length=32)),
                ("event_type", models.CharField(blank=True, default="", max_length=64)),
                ("severity", models.CharField(default="info", max_length=16)),
                ("title", models.CharField(max_length=160)),
                ("message", models.CharField(max_length=400)),
                ("action_url", models.CharField(blank=True, default="", max_length=200)),
                ("related_object_type", models.CharField(blank=True, default="", max_length=48)),
                ("related_object_id", models.CharField(blank=True, default="", max_length=64)),
                ("is_read", models.BooleanField(db_index=True, default=False)),
                ("read_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="workspace_notifications",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "ordering": ["-created_at"],
            },
        ),
        migrations.AddConstraint(
            model_name="scheduledemail",
            constraint=models.UniqueConstraint(
                fields=("user", "idempotency_key"), name="uq_sched_email_user_idem"
            ),
        ),
        migrations.AddConstraint(
            model_name="scheduledemail",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    status__in=[
                        "scheduled",
                        "processing",
                        "sent",
                        "failed",
                        "cancelled",
                        "needs_reauthorization",
                        "outcome_unknown",
                    ]
                ),
                name="ck_sched_email_valid_status",
            ),
        ),
        migrations.AddConstraint(
            model_name="scheduledemail",
            constraint=models.CheckConstraint(
                condition=models.Q(dst_fold__in=[0, 1]), name="ck_sched_email_valid_fold"
            ),
        ),
        migrations.AddIndex(
            model_name="scheduledemail",
            index=models.Index(
                fields=["status", "scheduled_for_utc"], name="ix_sched_status_due"
            ),
        ),
        migrations.AddIndex(
            model_name="scheduledemail",
            index=models.Index(
                fields=["user", "status", "scheduled_for_utc"], name="ix_sched_user_status_due"
            ),
        ),
        migrations.AddIndex(
            model_name="scheduledemail",
            index=models.Index(
                fields=["status", "claim_expires_at"], name="ix_sched_status_claim_exp"
            ),
        ),
        migrations.AddIndex(
            model_name="scheduledemailattempt",
            index=models.Index(
                fields=["scheduled_email", "started_at"], name="ix_sched_attempt_parent"
            ),
        ),
        migrations.AddConstraint(
            model_name="followup",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    status__in=["pending", "due", "snoozed", "completed", "cancelled"]
                ),
                name="ck_followup_valid_status",
            ),
        ),
        migrations.AddConstraint(
            model_name="followup",
            constraint=models.CheckConstraint(
                condition=models.Q(priority__in=["low", "medium", "high", "urgent"]),
                name="ck_followup_valid_priority",
            ),
        ),
        migrations.AddConstraint(
            model_name="followup",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    source_type__in=[
                        "mailgenius_sent",
                        "gmail_imported_sent",
                        "gmail_received",
                        "manual",
                    ]
                ),
                name="ck_followup_valid_source",
            ),
        ),
        migrations.AddIndex(
            model_name="followup",
            index=models.Index(
                fields=["user", "status", "remind_at_utc"], name="ix_fup_user_stat_due"
            ),
        ),
        migrations.AddIndex(
            model_name="followup",
            index=models.Index(fields=["status", "remind_at_utc"], name="ix_fup_stat_due"),
        ),
        migrations.AddConstraint(
            model_name="emailautomation",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    trigger_type__in=[
                        "scheduled_datetime",
                        "followup_due",
                        "scheduled_email_terminal_state",
                        "manual_run",
                        "gmail_sync_completed",
                    ]
                ),
                name="ck_auto_valid_trigger",
            ),
        ),
        migrations.AddConstraint(
            model_name="emailautomation",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    action_type__in=[
                        "create_followup_reminder",
                        "snooze_followup",
                        "create_compose_draft",
                        "generate_ai_followup_suggestion",
                        "send_in_app_notification",
                        "create_scheduled_email",
                    ]
                ),
                name="ck_auto_valid_action",
            ),
        ),
        migrations.AddConstraint(
            model_name="emailautomation",
            constraint=models.CheckConstraint(
                condition=models.Q(condition_logic__in=["AND", "OR"]),
                name="ck_auto_valid_logic",
            ),
        ),
        migrations.AddIndex(
            model_name="emailautomation",
            index=models.Index(
                fields=["user", "is_enabled", "is_paused", "trigger_type"],
                name="ix_auto_user_active_trig",
            ),
        ),
        migrations.AddIndex(
            model_name="emailautomation",
            index=models.Index(
                fields=["trigger_type", "is_enabled", "is_paused", "next_run_at_utc"],
                name="ix_auto_sched_due",
            ),
        ),
        migrations.AddConstraint(
            model_name="automationexecution",
            constraint=models.UniqueConstraint(
                fields=("automation", "idempotency_key"), name="uq_auto_exec_idem"
            ),
        ),
        migrations.AddIndex(
            model_name="automationexecution",
            index=models.Index(fields=["user", "started_at"], name="ix_auto_exec_user_time"),
        ),
        migrations.AddIndex(
            model_name="automationexecution",
            index=models.Index(
                fields=["automation", "started_at"], name="ix_auto_exec_rule_time"
            ),
        ),
        migrations.AddConstraint(
            model_name="workspacenotification",
            constraint=models.UniqueConstraint(
                fields=("user", "dedup_key"), name="uq_ws_notif_user_dedup"
            ),
        ),
        migrations.AddIndex(
            model_name="workspacenotification",
            index=models.Index(
                fields=["user", "is_read", "created_at"], name="ix_ws_notif_user_unread"
            ),
        ),
    ]
