"""DRF serializers for Phase 15 Read-Only Gmail Inbox, Threads, Drafts & Sync endpoints.

Validates all inputs strictly and exposes ONLY safe, sanitized read-only metadata.
Never serializes OAuth tokens, client secrets, or raw Gmail API payloads.
"""

from rest_framework import serializers

from apps.gmail.helpers import (
    DEFAULT_MAX_MESSAGES,
    DEFAULT_WINDOW_DAYS,
    MAX_MESSAGES_HARD_LIMIT,
    MAX_WINDOW_DAYS,
    MIN_MAX_MESSAGES,
    MIN_WINDOW_DAYS,
)


class GmailSyncStartRequestSerializer(serializers.Serializer):
    """Input validator for POST /api/v1/gmail/sync/start/."""

    scope_preset = serializers.ChoiceField(
        choices=["inbox_only", "inbox_and_starred", "selected_labels"],
        required=False,
        default="inbox_only",
        help_text="Selective synchronization preset.",
    )
    selected_label_ids = serializers.ListField(
        child=serializers.CharField(max_length=128),
        required=False,
        default=list,
        max_length=20,
        help_text="Gmail label IDs when scope_preset is 'selected_labels'.",
    )
    recent_days = serializers.IntegerField(
        required=False,
        default=DEFAULT_WINDOW_DAYS,
        min_value=MIN_WINDOW_DAYS,
        max_value=MAX_WINDOW_DAYS,
        help_text="Recent email window in days.",
    )
    max_messages = serializers.IntegerField(
        required=False,
        default=DEFAULT_MAX_MESSAGES,
        min_value=MIN_MAX_MESSAGES,
        max_value=MAX_MESSAGES_HARD_LIMIT,
        help_text="Maximum number of initial messages to synchronize.",
    )
    include_drafts = serializers.BooleanField(
        required=False,
        default=True,
        help_text="Include read-only Gmail drafts during synchronization.",
    )
    include_spam_trash = serializers.BooleanField(
        required=False,
        default=False,
        help_text="Include Spam and Trash messages during synchronization.",
    )


class GmailAddressSerializer(serializers.Serializer):
    name = serializers.CharField(read_only=True, allow_blank=True)
    email = serializers.CharField(read_only=True, allow_blank=True)


class GmailAttachmentMetadataSerializer(serializers.Serializer):
    filename = serializers.CharField(read_only=True)
    mime_type = serializers.CharField(read_only=True)
    size_bytes = serializers.IntegerField(read_only=True)
    is_inline = serializers.BooleanField(read_only=True)


class GmailLabelItemSerializer(serializers.Serializer):
    id = serializers.UUIDField(read_only=True)
    gmail_label_id = serializers.CharField(read_only=True)
    name = serializers.CharField(read_only=True)
    label_type = serializers.CharField(read_only=True)
    folder_group = serializers.CharField(read_only=True)
    message_list_visibility = serializers.CharField(read_only=True, allow_blank=True)
    label_list_visibility = serializers.CharField(read_only=True, allow_blank=True)
    color_background = serializers.CharField(read_only=True, allow_blank=True)
    color_text = serializers.CharField(read_only=True, allow_blank=True)
    messages_total = serializers.IntegerField(read_only=True)
    messages_unread = serializers.IntegerField(read_only=True)
    threads_total = serializers.IntegerField(read_only=True)
    threads_unread = serializers.IntegerField(read_only=True)
    last_synced_at = serializers.DateTimeField(read_only=True, allow_null=True)


class GmailMessageSummarySerializer(serializers.Serializer):
    id = serializers.UUIDField(read_only=True)
    gmail_message_id = serializers.CharField(read_only=True)
    gmail_thread_id = serializers.CharField(read_only=True)
    thread_uuid = serializers.UUIDField(read_only=True, allow_null=True)
    thread_message_count = serializers.IntegerField(read_only=True)
    subject = serializers.CharField(read_only=True)
    sender_name = serializers.CharField(read_only=True)
    sender_email = serializers.CharField(read_only=True, allow_blank=True)
    recipient_metadata = GmailAddressSerializer(many=True, read_only=True)
    cc_metadata = GmailAddressSerializer(many=True, read_only=True)
    snippet = serializers.CharField(read_only=True, allow_blank=True)
    received_at = serializers.DateTimeField(read_only=True, allow_null=True)
    sent_at = serializers.DateTimeField(read_only=True, allow_null=True)
    internal_date_ms = serializers.IntegerField(read_only=True)
    label_ids = serializers.ListField(child=serializers.CharField(), read_only=True)
    is_unread = serializers.BooleanField(read_only=True)
    is_starred = serializers.BooleanField(read_only=True)
    is_important = serializers.BooleanField(read_only=True)
    is_draft = serializers.BooleanField(read_only=True)
    has_attachments = serializers.BooleanField(read_only=True)
    attachment_count = serializers.IntegerField(read_only=True)
    last_synced_at = serializers.DateTimeField(read_only=True, allow_null=True)


class GmailMessageDetailSerializer(GmailMessageSummarySerializer):
    bcc_metadata = GmailAddressSerializer(many=True, read_only=True)
    attachment_metadata = GmailAttachmentMetadataSerializer(many=True, read_only=True)
    blocked_remote_images_count = serializers.IntegerField(read_only=True)
    has_html_body = serializers.BooleanField(read_only=True)
    has_plain_body = serializers.BooleanField(read_only=True)
    body_text = serializers.CharField(read_only=True, allow_blank=True)
    body_html = serializers.CharField(read_only=True, allow_blank=True)
    is_read_only = serializers.BooleanField(read_only=True)


class GmailSyncStatusSerializer(serializers.Serializer):
    gmail_sync_enabled = serializers.BooleanField(read_only=True)
    google_connected = serializers.BooleanField(read_only=True)
    gmail_authorized = serializers.BooleanField(read_only=True)
    requires_reauthorization = serializers.BooleanField(read_only=True)
    ui_state = serializers.CharField(read_only=True)
    sync_status = serializers.CharField(read_only=True)
    google_email = serializers.EmailField(read_only=True, allow_null=True)
    gmail_email_address = serializers.EmailField(read_only=True, allow_null=True)
    initial_sync_completed = serializers.BooleanField(read_only=True)
    automatic_sync_enabled = serializers.BooleanField(read_only=True)
    is_syncing = serializers.BooleanField(read_only=True)
    progress_percent = serializers.IntegerField(read_only=True, allow_null=True)
    counts = serializers.DictField(read_only=True)
    last_sync_started_at = serializers.DateTimeField(read_only=True, allow_null=True)
    last_sync_completed_at = serializers.DateTimeField(read_only=True, allow_null=True)
    last_incremental_sync_at = serializers.DateTimeField(read_only=True, allow_null=True)
    last_error_code = serializers.CharField(read_only=True, allow_null=True)
    last_error_message = serializers.CharField(read_only=True, allow_null=True)
    consecutive_failures = serializers.IntegerField(read_only=True)
    read_only_mode = serializers.BooleanField(read_only=True)
