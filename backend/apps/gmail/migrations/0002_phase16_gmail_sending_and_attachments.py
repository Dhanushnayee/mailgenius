"""Additive migration adding Phase 16 EmailSendAttempt and GmailOutgoingAttachment models."""

import uuid

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("emails", "0003_phase16_draft_sent_status"),
        ("gmail", "0001_initial"),
        ("integrations", "0003_phase16_gmail_send_oauth_mode"),
    ]

    operations = [
        migrations.CreateModel(
            name="EmailSendAttempt",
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
                    "sender_email",
                    models.EmailField(max_length=254, verbose_name="verified Gmail sender address"),
                ),
                (
                    "idempotency_key",
                    models.CharField(max_length=128, verbose_name="client idempotency key"),
                ),
                (
                    "rfc_message_id",
                    models.CharField(
                        blank=True,
                        db_index=True,
                        default="",
                        max_length=255,
                        verbose_name="RFC 5322 Message-ID header",
                    ),
                ),
                (
                    "provider_message_id",
                    models.CharField(
                        blank=True,
                        db_index=True,
                        default="",
                        max_length=160,
                        verbose_name="Gmail message ID",
                    ),
                ),
                (
                    "provider_thread_id",
                    models.CharField(
                        blank=True,
                        db_index=True,
                        default="",
                        max_length=160,
                        verbose_name="Gmail thread ID",
                    ),
                ),
                ("provider_label_ids", models.JSONField(blank=True, default=list)),
                ("recipient_count", models.PositiveIntegerField(default=0)),
                ("to_recipients", models.JSONField(blank=True, default=list)),
                ("cc_recipients", models.JSONField(blank=True, default=list)),
                (
                    "bcc_recipients",
                    models.JSONField(
                        blank=True,
                        default=list,
                        help_text="Strictly visible only to the authenticated sending user; excluded from admin/logs.",
                        verbose_name="BCC recipients (sender-only)",
                    ),
                ),
                ("bcc_count", models.PositiveIntegerField(default=0)),
                (
                    "recipient_metadata",
                    models.JSONField(
                        blank=True,
                        default=dict,
                        help_text="Non-BCC recipient summary (`to`, `cc`, `bcc_count`). Never stores BCC addresses.",
                    ),
                ),
                ("subject_snapshot", models.CharField(blank=True, default="", max_length=255)),
                (
                    "body_preview_snippet",
                    models.CharField(
                        blank=True,
                        default="",
                        max_length=200,
                        verbose_name="short non-full preview snippet",
                    ),
                ),
                ("has_html_body", models.BooleanField(default=False)),
                ("has_attachments", models.BooleanField(default=False)),
                ("attachment_count", models.PositiveIntegerField(default=0)),
                ("attachment_metadata", models.JSONField(blank=True, default=list)),
                ("mime_size_bytes", models.PositiveIntegerField(default=0)),
                ("draft_version_snapshot", models.PositiveIntegerField(blank=True, null=True)),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("draft", "Draft"),
                            ("queued", "Queued"),
                            ("sending", "Sending"),
                            ("sent", "Accepted by Gmail"),
                            ("failed", "Send Failed"),
                            ("unknown", "Outcome Uncertain"),
                            ("pending_confirmation", "Pending Confirmation"),
                            ("cancelled", "Cancelled"),
                        ],
                        db_index=True,
                        default="queued",
                        max_length=24,
                    ),
                ),
                ("error_code", models.CharField(blank=True, default="", max_length=64)),
                ("safe_error_message", models.CharField(blank=True, default="", max_length=400)),
                ("reconciliation_attempts", models.PositiveIntegerField(default=0)),
                ("last_reconciled_at", models.DateTimeField(blank=True, null=True)),
                ("requested_at", models.DateTimeField(db_index=True)),
                ("started_at", models.DateTimeField(blank=True, null=True)),
                ("completed_at", models.DateTimeField(blank=True, null=True)),
                ("provider_accepted_at", models.DateTimeField(blank=True, db_index=True, null=True)),
                (
                    "application_draft",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="gmail_send_attempts",
                        to="emails.emaildraft",
                    ),
                ),
                (
                    "google_connection",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="gmail_send_attempts",
                        to="integrations.googleaccountconnection",
                    ),
                ),
                (
                    "retried_from_attempt",
                    models.ForeignKey(
                        blank=True,
                        help_text="Optional reference to a prior failed attempt when the user initiated a safe retry.",
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="retry_attempts",
                        to="gmail.emailsendattempt",
                    ),
                ),
                (
                    "synced_gmail_message",
                    models.ForeignKey(
                        blank=True,
                        help_text="Reconciled Phase 15 synchronized GmailMessage matched by provider_message_id.",
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="send_attempts",
                        to="gmail.gmailmessage",
                    ),
                ),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="gmail_send_attempts",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "verbose_name": "Email send attempt",
                "verbose_name_plural": "Email send attempts",
                "db_table": "gmail_email_send_attempt",
                "ordering": ["-requested_at", "-created_at"],
                "indexes": [
                    models.Index(
                        fields=["user", "-requested_at"], name="idx_gsend_user_requested"
                    ),
                    models.Index(
                        fields=["user", "status", "-requested_at"],
                        name="idx_gsend_user_status_req",
                    ),
                    models.Index(
                        fields=["user", "provider_message_id"], name="idx_gsend_user_prov_msg"
                    ),
                    models.Index(
                        fields=["google_connection", "provider_message_id"],
                        name="idx_gsend_conn_prov_msg",
                    ),
                    models.Index(
                        fields=["application_draft", "-requested_at"],
                        name="idx_gsend_draft_requested",
                    ),
                ],
                "constraints": [
                    models.UniqueConstraint(
                        fields=("user", "idempotency_key"),
                        name="uq_gmail_send_user_idem_key",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            status__in=[
                                "draft",
                                "queued",
                                "sending",
                                "sent",
                                "failed",
                                "unknown",
                                "pending_confirmation",
                                "cancelled",
                            ]
                        ),
                        name="ck_gmail_send_valid_status",
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name="GmailOutgoingAttachment",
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
                ("original_filename", models.CharField(max_length=255)),
                ("stored_filename", models.CharField(max_length=255, unique=True)),
                ("storage_key", models.CharField(max_length=500, unique=True)),
                ("content_type", models.CharField(max_length=150)),
                ("file_size", models.PositiveIntegerField()),
                ("sha256_digest", models.CharField(blank=True, default="", max_length=64)),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("uploaded", "Uploaded"),
                            ("attached", "Attached"),
                            ("sent", "Sent"),
                            ("expired", "Expired"),
                            ("deleted", "Deleted"),
                        ],
                        db_index=True,
                        default="uploaded",
                        max_length=20,
                    ),
                ),
                ("is_temporary", models.BooleanField(db_index=True, default=True)),
                ("expires_at", models.DateTimeField(blank=True, db_index=True, null=True)),
                ("uploaded_at", models.DateTimeField(auto_now_add=True)),
                (
                    "draft",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="gmail_outgoing_attachments",
                        to="emails.emaildraft",
                    ),
                ),
                (
                    "send_attempt",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="outgoing_attachments",
                        to="gmail.emailsendattempt",
                    ),
                ),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="gmail_outgoing_attachments",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "verbose_name": "Gmail outgoing attachment",
                "verbose_name_plural": "Gmail outgoing attachments",
                "db_table": "gmail_outgoing_attachment",
                "ordering": ["-uploaded_at"],
                "indexes": [
                    models.Index(
                        fields=["user", "status", "-uploaded_at"],
                        name="idx_gatt_user_status_upl",
                    ),
                    models.Index(
                        fields=["is_temporary", "expires_at"],
                        name="idx_gatt_temp_expires",
                    ),
                ],
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(file_size__gt=0),
                        name="ck_gatt_positive_size",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            status__in=["uploaded", "attached", "sent", "expired", "deleted"]
                        ),
                        name="ck_gatt_valid_status",
                    ),
                ],
            },
        ),
    ]
