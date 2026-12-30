"""Initial Phase 15 migration creating read-only Gmail inbox, thread, label, draft, and sync tables."""

import uuid

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("emails", "0002_phase13_templates_versions_history"),
        ("integrations", "0002_phase15_gmail_incremental_mode"),
    ]

    operations = [
        migrations.CreateModel(
            name="GmailLabel",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "gmail_label_id",
                    models.CharField(
                        db_index=True, max_length=160, verbose_name="Gmail label ID"
                    ),
                ),
                ("name", models.CharField(max_length=160, verbose_name="display name")),
                (
                    "label_type",
                    models.CharField(
                        choices=[("system", "System"), ("user", "User")],
                        db_index=True,
                        default="user",
                        max_length=16,
                        verbose_name="label type",
                    ),
                ),
                ("message_list_visibility", models.CharField(blank=True, default="", max_length=32)),
                ("label_list_visibility", models.CharField(blank=True, default="", max_length=32)),
                ("color_background", models.CharField(blank=True, default="", max_length=32)),
                ("color_text", models.CharField(blank=True, default="", max_length=32)),
                ("messages_total", models.PositiveIntegerField(default=0)),
                ("messages_unread", models.PositiveIntegerField(default=0)),
                ("threads_total", models.PositiveIntegerField(default=0)),
                ("threads_unread", models.PositiveIntegerField(default=0)),
                ("is_deleted", models.BooleanField(db_index=True, default=False)),
                ("last_synced_at", models.DateTimeField(blank=True, null=True)),
                (
                    "google_connection",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="gmail_labels",
                        to="integrations.googleaccountconnection",
                    ),
                ),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="gmail_labels",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "verbose_name": "Gmail label",
                "verbose_name_plural": "Gmail labels",
                "db_table": "gmail_label",
                "ordering": ["label_type", "name"],
            },
        ),
        migrations.CreateModel(
            name="GmailThread",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "gmail_thread_id",
                    models.CharField(
                        db_index=True, max_length=160, verbose_name="Gmail thread ID"
                    ),
                ),
                ("subject", models.CharField(blank=True, default="", max_length=255)),
                ("snippet", models.TextField(blank=True, default="")),
                ("participants", models.JSONField(blank=True, default=list)),
                ("message_count", models.PositiveIntegerField(default=0)),
                ("unread_count", models.PositiveIntegerField(default=0)),
                ("has_attachments", models.BooleanField(db_index=True, default=False)),
                ("is_starred", models.BooleanField(db_index=True, default=False)),
                ("is_important", models.BooleanField(db_index=True, default=False)),
                ("label_ids", models.JSONField(blank=True, default=list)),
                (
                    "latest_message_at",
                    models.DateTimeField(blank=True, db_index=True, null=True),
                ),
                ("history_id", models.CharField(blank=True, default="", max_length=64)),
                ("is_deleted", models.BooleanField(db_index=True, default=False)),
                ("last_synced_at", models.DateTimeField(blank=True, null=True)),
                (
                    "google_connection",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="gmail_threads",
                        to="integrations.googleaccountconnection",
                    ),
                ),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="gmail_threads",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "verbose_name": "Gmail thread",
                "verbose_name_plural": "Gmail threads",
                "db_table": "gmail_thread",
                "ordering": ["-latest_message_at", "-updated_at"],
            },
        ),
        migrations.CreateModel(
            name="GmailMessage",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "gmail_message_id",
                    models.CharField(
                        db_index=True, max_length=160, verbose_name="Gmail message ID"
                    ),
                ),
                (
                    "gmail_thread_id",
                    models.CharField(
                        db_index=True, max_length=160, verbose_name="Gmail thread ID"
                    ),
                ),
                ("subject", models.CharField(blank=True, default="", max_length=255)),
                ("sender_name", models.CharField(blank=True, default="", max_length=160)),
                (
                    "sender_email",
                    models.CharField(blank=True, db_index=True, default="", max_length=254),
                ),
                ("recipient_metadata", models.JSONField(blank=True, default=list)),
                ("cc_metadata", models.JSONField(blank=True, default=list)),
                ("bcc_metadata", models.JSONField(blank=True, default=list)),
                ("snippet", models.TextField(blank=True, default="")),
                ("body_text", models.TextField(blank=True, default="")),
                (
                    "body_html",
                    models.TextField(
                        blank=True,
                        default="",
                        help_text="Server-sanitized HTML with scripts, forms, and remote images removed.",
                    ),
                ),
                ("blocked_remote_images_count", models.PositiveIntegerField(default=0)),
                ("sent_at", models.DateTimeField(blank=True, db_index=True, null=True)),
                ("internal_date_ms", models.BigIntegerField(db_index=True, default=0)),
                ("received_at", models.DateTimeField(blank=True, db_index=True, null=True)),
                ("label_ids", models.JSONField(blank=True, default=list)),
                ("is_unread", models.BooleanField(db_index=True, default=False)),
                ("is_starred", models.BooleanField(db_index=True, default=False)),
                ("is_important", models.BooleanField(db_index=True, default=False)),
                ("is_draft", models.BooleanField(db_index=True, default=False)),
                ("has_attachments", models.BooleanField(db_index=True, default=False)),
                ("attachment_metadata", models.JSONField(blank=True, default=list)),
                (
                    "provider_payload_metadata",
                    models.JSONField(
                        blank=True,
                        default=dict,
                        help_text="Small non-sensitive metadata (size_estimate, history_id, rfc_message_id). Never raw MIME.",
                    ),
                ),
                ("is_deleted", models.BooleanField(db_index=True, default=False)),
                ("last_synced_at", models.DateTimeField(blank=True, null=True)),
                (
                    "google_connection",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="gmail_messages",
                        to="integrations.googleaccountconnection",
                    ),
                ),
                (
                    "thread",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="messages",
                        to="gmail.gmailthread",
                    ),
                ),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="gmail_messages",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "verbose_name": "Gmail message",
                "verbose_name_plural": "Gmail messages",
                "db_table": "gmail_message",
                "ordering": ["-received_at", "-internal_date_ms", "-created_at"],
            },
        ),
        migrations.CreateModel(
            name="GmailSyncState",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "gmail_email_address",
                    models.EmailField(blank=True, default="", max_length=254),
                ),
                ("profile_messages_total", models.PositiveIntegerField(default=0)),
                ("profile_threads_total", models.PositiveIntegerField(default=0)),
                ("last_history_id", models.CharField(blank=True, default="", max_length=64)),
                (
                    "sync_status",
                    models.CharField(
                        choices=[
                            ("not_started", "Not Synchronized"),
                            ("queued", "Queued"),
                            ("running", "Running"),
                            ("completed", "Completed"),
                            ("paused", "Paused"),
                            ("failed", "Failed"),
                            ("reauthorization_required", "Reauthorization Required"),
                            ("disconnected", "Disconnected"),
                        ],
                        db_index=True,
                        default="not_started",
                        max_length=32,
                    ),
                ),
                ("initial_sync_completed", models.BooleanField(default=False)),
                ("automatic_sync_enabled", models.BooleanField(default=True)),
                ("sync_config", models.JSONField(blank=True, default=dict)),
                ("synced_messages_count", models.PositiveIntegerField(default=0)),
                ("synced_threads_count", models.PositiveIntegerField(default=0)),
                ("synced_labels_count", models.PositiveIntegerField(default=0)),
                ("synced_drafts_count", models.PositiveIntegerField(default=0)),
                ("progress_percent", models.PositiveSmallIntegerField(default=0)),
                ("last_sync_started_at", models.DateTimeField(blank=True, null=True)),
                ("last_sync_completed_at", models.DateTimeField(blank=True, null=True)),
                ("last_incremental_sync_at", models.DateTimeField(blank=True, null=True)),
                ("last_error_code", models.CharField(blank=True, default="", max_length=64)),
                ("last_error_message", models.CharField(blank=True, default="", max_length=255)),
                ("consecutive_failures", models.PositiveSmallIntegerField(default=0)),
                ("is_locked", models.BooleanField(db_index=True, default=False)),
                ("lock_acquired_at", models.DateTimeField(blank=True, null=True)),
                ("locked_by", models.CharField(blank=True, default="", max_length=64)),
                (
                    "google_connection",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="gmail_sync_state",
                        to="integrations.googleaccountconnection",
                    ),
                ),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="gmail_sync_states",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "verbose_name": "Gmail sync state",
                "verbose_name_plural": "Gmail sync states",
                "db_table": "gmail_sync_state",
                "ordering": ["-updated_at"],
            },
        ),
        migrations.CreateModel(
            name="GmailSyncRun",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "run_type",
                    models.CharField(
                        choices=[
                            ("initial", "Initial Sync"),
                            ("incremental", "Incremental Sync"),
                            ("labels", "Labels Sync"),
                            ("drafts", "Drafts Sync"),
                            ("recovery", "Recovery Sync"),
                        ],
                        db_index=True,
                        default="initial",
                        max_length=24,
                    ),
                ),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("running", "Running"),
                            ("completed", "Completed"),
                            ("failed", "Failed"),
                            ("cancelled", "Cancelled"),
                        ],
                        db_index=True,
                        default="running",
                        max_length=24,
                    ),
                ),
                ("triggered_by", models.CharField(default="user", max_length=32)),
                ("sync_config_snapshot", models.JSONField(blank=True, default=dict)),
                ("messages_fetched", models.PositiveIntegerField(default=0)),
                ("messages_upserted", models.PositiveIntegerField(default=0)),
                ("messages_deleted", models.PositiveIntegerField(default=0)),
                ("threads_upserted", models.PositiveIntegerField(default=0)),
                ("labels_synced", models.PositiveIntegerField(default=0)),
                ("drafts_synced", models.PositiveIntegerField(default=0)),
                ("failed_items_count", models.PositiveIntegerField(default=0)),
                ("start_history_id", models.CharField(blank=True, default="", max_length=64)),
                ("end_history_id", models.CharField(blank=True, default="", max_length=64)),
                ("started_at", models.DateTimeField(db_index=True)),
                ("completed_at", models.DateTimeField(blank=True, null=True)),
                ("error_code", models.CharField(blank=True, default="", max_length=64)),
                ("error_message", models.CharField(blank=True, default="", max_length=255)),
                (
                    "google_connection",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="gmail_sync_runs",
                        to="integrations.googleaccountconnection",
                    ),
                ),
                (
                    "sync_state",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="runs",
                        to="gmail.gmailsyncstate",
                    ),
                ),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="gmail_sync_runs",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "verbose_name": "Gmail sync run",
                "verbose_name_plural": "Gmail sync runs",
                "db_table": "gmail_sync_run",
                "ordering": ["-started_at"],
            },
        ),
        migrations.CreateModel(
            name="GmailDraftMapping",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "gmail_draft_id",
                    models.CharField(
                        db_index=True, max_length=160, verbose_name="Gmail draft ID"
                    ),
                ),
                (
                    "gmail_message_id",
                    models.CharField(blank=True, db_index=True, default="", max_length=160),
                ),
                (
                    "gmail_thread_id",
                    models.CharField(blank=True, db_index=True, default="", max_length=160),
                ),
                ("subject", models.CharField(blank=True, default="", max_length=255)),
                ("recipient_metadata", models.JSONField(blank=True, default=list)),
                ("cc_metadata", models.JSONField(blank=True, default=list)),
                ("bcc_metadata", models.JSONField(blank=True, default=list)),
                ("snippet", models.TextField(blank=True, default="")),
                ("body_text", models.TextField(blank=True, default="")),
                ("body_html", models.TextField(blank=True, default="")),
                ("blocked_remote_images_count", models.PositiveIntegerField(default=0)),
                ("has_attachments", models.BooleanField(default=False)),
                ("attachment_metadata", models.JSONField(blank=True, default=list)),
                ("label_ids", models.JSONField(blank=True, default=list)),
                (
                    "provider_updated_at",
                    models.DateTimeField(blank=True, db_index=True, null=True),
                ),
                (
                    "sync_status",
                    models.CharField(
                        choices=[
                            ("synced", "Synced"),
                            ("updated", "Updated"),
                            ("deleted_on_provider", "Deleted in Gmail"),
                        ],
                        db_index=True,
                        default="synced",
                        max_length=24,
                    ),
                ),
                ("is_read_only", models.BooleanField(default=True)),
                ("last_synced_at", models.DateTimeField(blank=True, null=True)),
                (
                    "application_draft",
                    models.ForeignKey(
                        blank=True,
                        help_text="Optional future link to an internal MailGenius draft; never overwrites internal drafts.",
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="gmail_draft_mappings",
                        to="emails.emaildraft",
                    ),
                ),
                (
                    "google_connection",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="gmail_draft_mappings",
                        to="integrations.googleaccountconnection",
                    ),
                ),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="gmail_draft_mappings",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "verbose_name": "Gmail draft",
                "verbose_name_plural": "Gmail drafts",
                "db_table": "gmail_draft_mapping",
                "ordering": ["-provider_updated_at", "-updated_at"],
            },
        ),
        migrations.AddConstraint(
            model_name="gmaillabel",
            constraint=models.UniqueConstraint(
                fields=("google_connection", "gmail_label_id"),
                name="uq_gmail_label_conn_label_id",
            ),
        ),
        migrations.AddConstraint(
            model_name="gmaillabel",
            constraint=models.CheckConstraint(
                condition=models.Q(("label_type__in", ["system", "user"])),
                name="ck_gmail_label_valid_type",
            ),
        ),
        migrations.AddIndex(
            model_name="gmaillabel",
            index=models.Index(
                fields=["user", "google_connection", "is_deleted"],
                name="idx_glabel_user_conn_del",
            ),
        ),
        migrations.AddIndex(
            model_name="gmaillabel",
            index=models.Index(
                fields=["user", "label_type", "name"],
                name="idx_glabel_user_type_name",
            ),
        ),
        migrations.AddConstraint(
            model_name="gmailthread",
            constraint=models.UniqueConstraint(
                fields=("google_connection", "gmail_thread_id"),
                name="uq_gmail_thread_conn_thread_id",
            ),
        ),
        migrations.AddIndex(
            model_name="gmailthread",
            index=models.Index(
                fields=["user", "is_deleted", "-latest_message_at"],
                name="idx_gthread_user_del_latest",
            ),
        ),
        migrations.AddIndex(
            model_name="gmailthread",
            index=models.Index(
                fields=["user", "google_connection", "-latest_message_at"],
                name="idx_gthread_user_conn_latest",
            ),
        ),
        migrations.AddConstraint(
            model_name="gmailmessage",
            constraint=models.UniqueConstraint(
                fields=("google_connection", "gmail_message_id"),
                name="uq_gmail_msg_conn_msg_id",
            ),
        ),
        migrations.AddIndex(
            model_name="gmailmessage",
            index=models.Index(
                fields=["user", "is_deleted", "-received_at"],
                name="idx_gmsg_user_del_recv",
            ),
        ),
        migrations.AddIndex(
            model_name="gmailmessage",
            index=models.Index(
                fields=["user", "google_connection", "gmail_thread_id", "internal_date_ms"],
                name="idx_gmsg_user_conn_thr_dt",
            ),
        ),
        migrations.AddIndex(
            model_name="gmailmessage",
            index=models.Index(
                fields=["user", "is_unread", "-received_at"],
                name="idx_gmsg_user_unread_recv",
            ),
        ),
        migrations.AddIndex(
            model_name="gmailmessage",
            index=models.Index(
                fields=["user", "is_starred", "-received_at"],
                name="idx_gmsg_user_star_recv",
            ),
        ),
        migrations.AddIndex(
            model_name="gmailmessage",
            index=models.Index(
                fields=["user", "has_attachments", "-received_at"],
                name="idx_gmsg_user_att_recv",
            ),
        ),
        migrations.AddConstraint(
            model_name="gmailsyncstate",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    (
                        "sync_status__in",
                        [
                            "not_started",
                            "queued",
                            "running",
                            "completed",
                            "paused",
                            "failed",
                            "reauthorization_required",
                            "disconnected",
                        ],
                    )
                ),
                name="ck_gmail_sync_state_valid_status",
            ),
        ),
        migrations.AddConstraint(
            model_name="gmailsyncstate",
            constraint=models.CheckConstraint(
                condition=models.Q(("progress_percent__gte", 0), ("progress_percent__lte", 100)),
                name="ck_gmail_sync_state_progress_range",
            ),
        ),
        migrations.AddIndex(
            model_name="gmailsyncstate",
            index=models.Index(
                fields=["user", "sync_status"],
                name="idx_gsync_user_status",
            ),
        ),
        migrations.AddIndex(
            model_name="gmailsyncstate",
            index=models.Index(
                fields=["is_locked", "lock_acquired_at"],
                name="idx_gsync_lock_acquired",
            ),
        ),
        migrations.AddConstraint(
            model_name="gmailsyncrun",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    ("run_type__in", ["initial", "incremental", "labels", "drafts", "recovery"])
                ),
                name="ck_gmail_sync_run_valid_type",
            ),
        ),
        migrations.AddConstraint(
            model_name="gmailsyncrun",
            constraint=models.CheckConstraint(
                condition=models.Q(("status__in", ["running", "completed", "failed", "cancelled"])),
                name="ck_gmail_sync_run_valid_status",
            ),
        ),
        migrations.AddIndex(
            model_name="gmailsyncrun",
            index=models.Index(
                fields=["user", "-started_at"],
                name="idx_gsyncrun_user_started",
            ),
        ),
        migrations.AddIndex(
            model_name="gmailsyncrun",
            index=models.Index(
                fields=["sync_state", "-started_at"],
                name="idx_gsyncrun_state_started",
            ),
        ),
        migrations.AddConstraint(
            model_name="gmaildraftmapping",
            constraint=models.UniqueConstraint(
                fields=("google_connection", "gmail_draft_id"),
                name="uq_gmail_draft_conn_draft_id",
            ),
        ),
        migrations.AddConstraint(
            model_name="gmaildraftmapping",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    ("sync_status__in", ["synced", "updated", "deleted_on_provider"])
                ),
                name="ck_gmail_draft_valid_status",
            ),
        ),
        migrations.AddIndex(
            model_name="gmaildraftmapping",
            index=models.Index(
                fields=["user", "sync_status", "-provider_updated_at"],
                name="idx_gdraft_user_status_upd",
            ),
        ),
        migrations.AddIndex(
            model_name="gmaildraftmapping",
            index=models.Index(
                fields=["user", "google_connection", "-provider_updated_at"],
                name="idx_gdraft_user_conn_upd",
            ),
        ),
    ]
