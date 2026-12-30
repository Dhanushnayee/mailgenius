"""PostgreSQL models for Phase 15 Read-Only Gmail Inbox, Threads, Drafts & Synchronization.

Security & separation guarantees:
- Every record is explicitly scoped to both `user` and `google_connection`.
- Never stores OAuth access tokens, refresh tokens, client secrets, or raw Gmail API payloads.
- `body_html` stores strictly server-sanitized HTML with remote images stripped.
- `GmailDraftMapping` keeps read-only synced Gmail drafts strictly isolated from internal
  editable `apps.emails.EmailDraft` records (only an optional nullable FK reference).
"""

from django.conf import settings
from django.db import models

from apps.gmail.constants import (
    EmailSendStatus,
    GmailDraftSyncStatus,
    GmailLabelType,
    GmailSyncRunStatus,
    GmailSyncRunType,
    GmailSyncStatus,
    OutgoingAttachmentStatus,
)
from core.models import BaseModel


class GmailLabel(BaseModel):
    """Synchronized Gmail system or user-defined label."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="gmail_labels",
    )
    google_connection = models.ForeignKey(
        "integrations.GoogleAccountConnection",
        on_delete=models.CASCADE,
        related_name="gmail_labels",
    )
    gmail_label_id = models.CharField("Gmail label ID", max_length=160, db_index=True)
    name = models.CharField("display name", max_length=160)
    label_type = models.CharField(
        "label type",
        max_length=16,
        choices=GmailLabelType.choices,
        default=GmailLabelType.USER,
        db_index=True,
    )
    message_list_visibility = models.CharField(max_length=32, blank=True, default="")
    label_list_visibility = models.CharField(max_length=32, blank=True, default="")
    color_background = models.CharField(max_length=32, blank=True, default="")
    color_text = models.CharField(max_length=32, blank=True, default="")
    messages_total = models.PositiveIntegerField(default=0)
    messages_unread = models.PositiveIntegerField(default=0)
    threads_total = models.PositiveIntegerField(default=0)
    threads_unread = models.PositiveIntegerField(default=0)
    is_deleted = models.BooleanField(default=False, db_index=True)
    last_synced_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "gmail_label"
        verbose_name = "Gmail label"
        verbose_name_plural = "Gmail labels"
        ordering = ["label_type", "name"]
        constraints = [
            models.UniqueConstraint(
                fields=["google_connection", "gmail_label_id"],
                name="uq_gmail_label_conn_label_id",
            ),
            models.CheckConstraint(
                condition=models.Q(label_type__in=GmailLabelType.values),
                name="ck_gmail_label_valid_type",
            ),
        ]
        indexes = [
            models.Index(
                fields=["user", "google_connection", "is_deleted"],
                name="idx_glabel_user_conn_del",
            ),
            models.Index(
                fields=["user", "label_type", "name"],
                name="idx_glabel_user_type_name",
            ),
        ]

    def __str__(self):
        return f"GmailLabel(user={self.user_id}, id={self.gmail_label_id}, name={self.name})"


class GmailThread(BaseModel):
    """Synchronized Gmail conversation thread metadata."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="gmail_threads",
    )
    google_connection = models.ForeignKey(
        "integrations.GoogleAccountConnection",
        on_delete=models.CASCADE,
        related_name="gmail_threads",
    )
    gmail_thread_id = models.CharField("Gmail thread ID", max_length=160, db_index=True)
    subject = models.CharField(max_length=255, blank=True, default="")
    snippet = models.TextField(blank=True, default="")
    participants = models.JSONField(default=list, blank=True)
    message_count = models.PositiveIntegerField(default=0)
    unread_count = models.PositiveIntegerField(default=0)
    has_attachments = models.BooleanField(default=False, db_index=True)
    is_starred = models.BooleanField(default=False, db_index=True)
    is_important = models.BooleanField(default=False, db_index=True)
    label_ids = models.JSONField(default=list, blank=True)
    latest_message_at = models.DateTimeField(null=True, blank=True, db_index=True)
    history_id = models.CharField(max_length=64, blank=True, default="")
    is_deleted = models.BooleanField(default=False, db_index=True)
    last_synced_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "gmail_thread"
        verbose_name = "Gmail thread"
        verbose_name_plural = "Gmail threads"
        ordering = ["-latest_message_at", "-updated_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["google_connection", "gmail_thread_id"],
                name="uq_gmail_thread_conn_thread_id",
            ),
        ]
        indexes = [
            models.Index(
                fields=["user", "is_deleted", "-latest_message_at"],
                name="idx_gthread_user_del_latest",
            ),
            models.Index(
                fields=["user", "google_connection", "-latest_message_at"],
                name="idx_gthread_user_conn_latest",
            ),
        ]

    @property
    def is_unread(self):
        return self.unread_count > 0

    def __str__(self):
        return f"GmailThread(user={self.user_id}, thread={self.gmail_thread_id}, count={self.message_count})"


class GmailMessage(BaseModel):
    """Synchronized read-only Gmail message with sanitized display content."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="gmail_messages",
    )
    google_connection = models.ForeignKey(
        "integrations.GoogleAccountConnection",
        on_delete=models.CASCADE,
        related_name="gmail_messages",
    )
    thread = models.ForeignKey(
        GmailThread,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="messages",
    )
    gmail_message_id = models.CharField("Gmail message ID", max_length=160, db_index=True)
    gmail_thread_id = models.CharField("Gmail thread ID", max_length=160, db_index=True)
    subject = models.CharField(max_length=255, blank=True, default="")
    sender_name = models.CharField(max_length=160, blank=True, default="")
    sender_email = models.CharField(max_length=254, blank=True, default="", db_index=True)
    recipient_metadata = models.JSONField(default=list, blank=True)
    cc_metadata = models.JSONField(default=list, blank=True)
    bcc_metadata = models.JSONField(default=list, blank=True)
    snippet = models.TextField(blank=True, default="")
    body_text = models.TextField(blank=True, default="")
    body_html = models.TextField(
        blank=True,
        default="",
        help_text="Server-sanitized HTML with scripts, forms, and remote images removed.",
    )
    blocked_remote_images_count = models.PositiveIntegerField(default=0)
    sent_at = models.DateTimeField(null=True, blank=True, db_index=True)
    internal_date_ms = models.BigIntegerField(default=0, db_index=True)
    received_at = models.DateTimeField(null=True, blank=True, db_index=True)
    label_ids = models.JSONField(default=list, blank=True)
    is_unread = models.BooleanField(default=False, db_index=True)
    is_starred = models.BooleanField(default=False, db_index=True)
    is_important = models.BooleanField(default=False, db_index=True)
    is_draft = models.BooleanField(default=False, db_index=True)
    has_attachments = models.BooleanField(default=False, db_index=True)
    attachment_metadata = models.JSONField(default=list, blank=True)
    provider_payload_metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text="Small non-sensitive metadata (size_estimate, history_id, rfc_message_id). Never raw MIME.",
    )
    is_deleted = models.BooleanField(default=False, db_index=True)
    last_synced_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "gmail_message"
        verbose_name = "Gmail message"
        verbose_name_plural = "Gmail messages"
        ordering = ["-received_at", "-internal_date_ms", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["google_connection", "gmail_message_id"],
                name="uq_gmail_msg_conn_msg_id",
            ),
        ]
        indexes = [
            models.Index(
                fields=["user", "is_deleted", "-received_at"],
                name="idx_gmsg_user_del_recv",
            ),
            models.Index(
                fields=["user", "google_connection", "gmail_thread_id", "internal_date_ms"],
                name="idx_gmsg_user_conn_thr_dt",
            ),
            models.Index(
                fields=["user", "is_unread", "-received_at"],
                name="idx_gmsg_user_unread_recv",
            ),
            models.Index(
                fields=["user", "is_starred", "-received_at"],
                name="idx_gmsg_user_star_recv",
            ),
            models.Index(
                fields=["user", "has_attachments", "-received_at"],
                name="idx_gmsg_user_att_recv",
            ),
        ]

    def __str__(self):
        return f"GmailMessage(user={self.user_id}, id={self.gmail_message_id})"


class GmailSyncState(BaseModel):
    """Per-connection Gmail synchronization state, checkpoint history ID, and concurrency lock."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="gmail_sync_states",
    )
    google_connection = models.OneToOneField(
        "integrations.GoogleAccountConnection",
        on_delete=models.CASCADE,
        related_name="gmail_sync_state",
    )
    gmail_email_address = models.EmailField(max_length=254, blank=True, default="")
    profile_messages_total = models.PositiveIntegerField(default=0)
    profile_threads_total = models.PositiveIntegerField(default=0)
    last_history_id = models.CharField(max_length=64, blank=True, default="")
    sync_status = models.CharField(
        max_length=32,
        choices=GmailSyncStatus.choices,
        default=GmailSyncStatus.NOT_STARTED,
        db_index=True,
    )
    initial_sync_completed = models.BooleanField(default=False)
    automatic_sync_enabled = models.BooleanField(default=True)
    sync_config = models.JSONField(default=dict, blank=True)
    synced_messages_count = models.PositiveIntegerField(default=0)
    synced_threads_count = models.PositiveIntegerField(default=0)
    synced_labels_count = models.PositiveIntegerField(default=0)
    synced_drafts_count = models.PositiveIntegerField(default=0)
    progress_percent = models.PositiveSmallIntegerField(default=0)
    last_sync_started_at = models.DateTimeField(null=True, blank=True)
    last_sync_completed_at = models.DateTimeField(null=True, blank=True)
    last_incremental_sync_at = models.DateTimeField(null=True, blank=True)
    last_error_code = models.CharField(max_length=64, blank=True, default="")
    last_error_message = models.CharField(max_length=255, blank=True, default="")
    consecutive_failures = models.PositiveSmallIntegerField(default=0)
    is_locked = models.BooleanField(default=False, db_index=True)
    lock_acquired_at = models.DateTimeField(null=True, blank=True)
    locked_by = models.CharField(max_length=64, blank=True, default="")

    class Meta:
        db_table = "gmail_sync_state"
        verbose_name = "Gmail sync state"
        verbose_name_plural = "Gmail sync states"
        ordering = ["-updated_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(sync_status__in=GmailSyncStatus.values),
                name="ck_gmail_sync_state_valid_status",
            ),
            models.CheckConstraint(
                condition=models.Q(progress_percent__gte=0, progress_percent__lte=100),
                name="ck_gmail_sync_state_progress_range",
            ),
        ]
        indexes = [
            models.Index(
                fields=["user", "sync_status"],
                name="idx_gsync_user_status",
            ),
            models.Index(
                fields=["is_locked", "lock_acquired_at"],
                name="idx_gsync_lock_acquired",
            ),
        ]

    def __str__(self):
        return f"GmailSyncState(user={self.user_id}, status={self.sync_status}, locked={self.is_locked})"


class GmailSyncRun(BaseModel):
    """Historical audit log of individual Gmail synchronization runs."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="gmail_sync_runs",
    )
    google_connection = models.ForeignKey(
        "integrations.GoogleAccountConnection",
        on_delete=models.CASCADE,
        related_name="gmail_sync_runs",
    )
    sync_state = models.ForeignKey(
        GmailSyncState,
        on_delete=models.CASCADE,
        related_name="runs",
    )
    run_type = models.CharField(
        max_length=24,
        choices=GmailSyncRunType.choices,
        default=GmailSyncRunType.INITIAL,
        db_index=True,
    )
    status = models.CharField(
        max_length=24,
        choices=GmailSyncRunStatus.choices,
        default=GmailSyncRunStatus.RUNNING,
        db_index=True,
    )
    triggered_by = models.CharField(max_length=32, default="user")
    sync_config_snapshot = models.JSONField(default=dict, blank=True)
    messages_fetched = models.PositiveIntegerField(default=0)
    messages_upserted = models.PositiveIntegerField(default=0)
    messages_deleted = models.PositiveIntegerField(default=0)
    threads_upserted = models.PositiveIntegerField(default=0)
    labels_synced = models.PositiveIntegerField(default=0)
    drafts_synced = models.PositiveIntegerField(default=0)
    failed_items_count = models.PositiveIntegerField(default=0)
    start_history_id = models.CharField(max_length=64, blank=True, default="")
    end_history_id = models.CharField(max_length=64, blank=True, default="")
    started_at = models.DateTimeField(db_index=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    error_code = models.CharField(max_length=64, blank=True, default="")
    error_message = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        db_table = "gmail_sync_run"
        verbose_name = "Gmail sync run"
        verbose_name_plural = "Gmail sync runs"
        ordering = ["-started_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(run_type__in=GmailSyncRunType.values),
                name="ck_gmail_sync_run_valid_type",
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=GmailSyncRunStatus.values),
                name="ck_gmail_sync_run_valid_status",
            ),
        ]
        indexes = [
            models.Index(
                fields=["user", "-started_at"],
                name="idx_gsyncrun_user_started",
            ),
            models.Index(
                fields=["sync_state", "-started_at"],
                name="idx_gsyncrun_state_started",
            ),
        ]

    def __str__(self):
        return f"GmailSyncRun(user={self.user_id}, type={self.run_type}, status={self.status})"


class GmailDraftMapping(BaseModel):
    """Read-only synchronized Gmail draft isolated from internal MailGenius EmailDraft records."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="gmail_draft_mappings",
    )
    google_connection = models.ForeignKey(
        "integrations.GoogleAccountConnection",
        on_delete=models.CASCADE,
        related_name="gmail_draft_mappings",
    )
    gmail_draft_id = models.CharField("Gmail draft ID", max_length=160, db_index=True)
    gmail_message_id = models.CharField(max_length=160, blank=True, default="", db_index=True)
    gmail_thread_id = models.CharField(max_length=160, blank=True, default="", db_index=True)
    application_draft = models.ForeignKey(
        "emails.EmailDraft",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="gmail_draft_mappings",
        help_text="Optional future link to an internal MailGenius draft; never overwrites internal drafts.",
    )
    subject = models.CharField(max_length=255, blank=True, default="")
    recipient_metadata = models.JSONField(default=list, blank=True)
    cc_metadata = models.JSONField(default=list, blank=True)
    bcc_metadata = models.JSONField(default=list, blank=True)
    snippet = models.TextField(blank=True, default="")
    body_text = models.TextField(blank=True, default="")
    body_html = models.TextField(blank=True, default="")
    blocked_remote_images_count = models.PositiveIntegerField(default=0)
    has_attachments = models.BooleanField(default=False)
    attachment_metadata = models.JSONField(default=list, blank=True)
    label_ids = models.JSONField(default=list, blank=True)
    provider_updated_at = models.DateTimeField(null=True, blank=True, db_index=True)
    sync_status = models.CharField(
        max_length=24,
        choices=GmailDraftSyncStatus.choices,
        default=GmailDraftSyncStatus.SYNCED,
        db_index=True,
    )
    is_read_only = models.BooleanField(default=True)
    last_synced_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "gmail_draft_mapping"
        verbose_name = "Gmail draft"
        verbose_name_plural = "Gmail drafts"
        ordering = ["-provider_updated_at", "-updated_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["google_connection", "gmail_draft_id"],
                name="uq_gmail_draft_conn_draft_id",
            ),
            models.CheckConstraint(
                condition=models.Q(sync_status__in=GmailDraftSyncStatus.values),
                name="ck_gmail_draft_valid_status",
            ),
        ]
        indexes = [
            models.Index(
                fields=["user", "sync_status", "-provider_updated_at"],
                name="idx_gdraft_user_status_upd",
            ),
            models.Index(
                fields=["user", "google_connection", "-provider_updated_at"],
                name="idx_gdraft_user_conn_upd",
            ),
        ]

    def __str__(self):
        return f"GmailDraftMapping(user={self.user_id}, draft={self.gmail_draft_id}, status={self.sync_status})"


class EmailSendAttempt(BaseModel):
    """Audit-safe, idempotent record of every real Gmail sending attempt.

    Security & reliability invariants:
    - Enforces `UniqueConstraint(fields=["user", "idempotency_key"])` to guarantee
      application-level idempotency and block duplicate sends on retries/double-clicks.
    - Never stores OAuth tokens, raw MIME payloads, attachment binary bytes, or full email bodies.
    - Segregates `bcc_recipients` strictly for the authenticated sender owner; `recipient_metadata`
      excludes BCC so BCC addresses can never leak to non-owner contexts or logs.
    - Uses honest Gmail acceptance states (`sent` = Accepted by Gmail, `unknown` = Outcome Uncertain).
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="gmail_send_attempts",
    )
    application_draft = models.ForeignKey(
        "emails.EmailDraft",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="gmail_send_attempts",
    )
    google_connection = models.ForeignKey(
        "integrations.GoogleAccountConnection",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="gmail_send_attempts",
    )
    synced_gmail_message = models.ForeignKey(
        GmailMessage,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="send_attempts",
        help_text="Reconciled Phase 15 synchronized GmailMessage matched by provider_message_id.",
    )
    retried_from_attempt = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="retry_attempts",
        help_text="Optional reference to a prior failed attempt when the user initiated a safe retry.",
    )
    sender_email = models.EmailField("verified Gmail sender address", max_length=254)
    idempotency_key = models.CharField("client idempotency key", max_length=128)
    rfc_message_id = models.CharField(
        "RFC 5322 Message-ID header",
        max_length=255,
        blank=True,
        default="",
        db_index=True,
    )
    provider_message_id = models.CharField(
        "Gmail message ID",
        max_length=160,
        blank=True,
        default="",
        db_index=True,
    )
    provider_thread_id = models.CharField(
        "Gmail thread ID",
        max_length=160,
        blank=True,
        default="",
        db_index=True,
    )
    provider_label_ids = models.JSONField(default=list, blank=True)
    recipient_count = models.PositiveIntegerField(default=0)
    to_recipients = models.JSONField(default=list, blank=True)
    cc_recipients = models.JSONField(default=list, blank=True)
    bcc_recipients = models.JSONField(
        "BCC recipients (sender-only)",
        default=list,
        blank=True,
        help_text="Strictly visible only to the authenticated sending user; excluded from admin/logs.",
    )
    bcc_count = models.PositiveIntegerField(default=0)
    recipient_metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text="Non-BCC recipient summary (`to`, `cc`, `bcc_count`). Never stores BCC addresses.",
    )
    subject_snapshot = models.CharField(max_length=255, blank=True, default="")
    body_preview_snippet = models.CharField(
        "short non-full preview snippet",
        max_length=200,
        blank=True,
        default="",
    )
    has_html_body = models.BooleanField(default=False)
    has_attachments = models.BooleanField(default=False)
    attachment_count = models.PositiveIntegerField(default=0)
    attachment_metadata = models.JSONField(default=list, blank=True)
    mime_size_bytes = models.PositiveIntegerField(default=0)
    draft_version_snapshot = models.PositiveIntegerField(null=True, blank=True)
    status = models.CharField(
        max_length=24,
        choices=EmailSendStatus.choices,
        default=EmailSendStatus.QUEUED,
        db_index=True,
    )
    error_code = models.CharField(max_length=64, blank=True, default="")
    safe_error_message = models.CharField(max_length=400, blank=True, default="")
    reconciliation_attempts = models.PositiveIntegerField(default=0)
    last_reconciled_at = models.DateTimeField(null=True, blank=True)
    requested_at = models.DateTimeField(db_index=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    provider_accepted_at = models.DateTimeField(null=True, blank=True, db_index=True)

    class Meta:
        db_table = "gmail_email_send_attempt"
        verbose_name = "Email send attempt"
        verbose_name_plural = "Email send attempts"
        ordering = ["-requested_at", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "idempotency_key"],
                name="uq_gmail_send_user_idem_key",
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=EmailSendStatus.values),
                name="ck_gmail_send_valid_status",
            ),
        ]
        indexes = [
            models.Index(
                fields=["user", "-requested_at"],
                name="idx_gsend_user_requested",
            ),
            models.Index(
                fields=["user", "status", "-requested_at"],
                name="idx_gsend_user_status_req",
            ),
            models.Index(
                fields=["user", "provider_message_id"],
                name="idx_gsend_user_prov_msg",
            ),
            models.Index(
                fields=["google_connection", "provider_message_id"],
                name="idx_gsend_conn_prov_msg",
            ),
            models.Index(
                fields=["application_draft", "-requested_at"],
                name="idx_gsend_draft_requested",
            ),
        ]

    def __str__(self):
        return f"EmailSendAttempt(id={self.id}, user={self.user_id}, status={self.status})"


class GmailOutgoingAttachment(BaseModel):
    """Private, user-scoped outgoing email attachment stored outside public web roots."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="gmail_outgoing_attachments",
    )
    draft = models.ForeignKey(
        "emails.EmailDraft",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="gmail_outgoing_attachments",
    )
    send_attempt = models.ForeignKey(
        EmailSendAttempt,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="outgoing_attachments",
    )
    original_filename = models.CharField(max_length=255)
    stored_filename = models.CharField(max_length=255, unique=True)
    storage_key = models.CharField(max_length=500, unique=True)
    content_type = models.CharField(max_length=150)
    file_size = models.PositiveIntegerField()
    sha256_digest = models.CharField(max_length=64, blank=True, default="")
    status = models.CharField(
        max_length=20,
        choices=OutgoingAttachmentStatus.choices,
        default=OutgoingAttachmentStatus.UPLOADED,
        db_index=True,
    )
    is_temporary = models.BooleanField(default=True, db_index=True)
    expires_at = models.DateTimeField(null=True, blank=True, db_index=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "gmail_outgoing_attachment"
        verbose_name = "Gmail outgoing attachment"
        verbose_name_plural = "Gmail outgoing attachments"
        ordering = ["-uploaded_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(file_size__gt=0),
                name="ck_gatt_positive_size",
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=OutgoingAttachmentStatus.values),
                name="ck_gatt_valid_status",
            ),
        ]
        indexes = [
            models.Index(
                fields=["user", "status", "-uploaded_at"],
                name="idx_gatt_user_status_upl",
            ),
            models.Index(
                fields=["is_temporary", "expires_at"],
                name="idx_gatt_temp_expires",
            ),
        ]

    def __str__(self):
        return (
            f"GmailOutgoingAttachment(id={self.id}, user={self.user_id}, "
            f"size={self.file_size}, status={self.status})"
        )

