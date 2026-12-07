"""Safe Django Admin registrations for Phase 15 Gmail models.

Never renders raw email body content or sensitive provider credentials in list views.
"""

from django.contrib import admin

from apps.gmail.models import (
    EmailSendAttempt,
    GmailDraftMapping,
    GmailLabel,
    GmailMessage,
    GmailOutgoingAttachment,
    GmailSyncRun,
    GmailSyncState,
    GmailThread,
)


@admin.register(GmailLabel)
class GmailLabelAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "user",
        "gmail_label_id",
        "name",
        "label_type",
        "messages_total",
        "messages_unread",
        "is_deleted",
        "last_synced_at",
    )
    list_filter = ("label_type", "is_deleted")
    search_fields = ("gmail_label_id", "name", "user__email")
    readonly_fields = ("created_at", "updated_at", "last_synced_at")


@admin.register(GmailThread)
class GmailThreadAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "user",
        "gmail_thread_id",
        "subject",
        "message_count",
        "unread_count",
        "has_attachments",
        "is_deleted",
        "latest_message_at",
    )
    list_filter = ("has_attachments", "is_starred", "is_deleted")
    search_fields = ("gmail_thread_id", "subject", "user__email")
    readonly_fields = ("created_at", "updated_at", "last_synced_at")


@admin.register(GmailMessage)
class GmailMessageAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "user",
        "gmail_message_id",
        "gmail_thread_id",
        "sender_email",
        "subject",
        "is_unread",
        "is_starred",
        "has_attachments",
        "is_deleted",
        "received_at",
    )
    list_filter = ("is_unread", "is_starred", "is_important", "has_attachments", "is_deleted")
    search_fields = ("gmail_message_id", "gmail_thread_id", "sender_email", "subject", "user__email")
    exclude = ("body_text", "body_html")
    readonly_fields = ("created_at", "updated_at", "last_synced_at")


@admin.register(GmailSyncState)
class GmailSyncStateAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "user",
        "gmail_email_address",
        "sync_status",
        "initial_sync_completed",
        "automatic_sync_enabled",
        "synced_messages_count",
        "is_locked",
        "last_sync_completed_at",
    )
    list_filter = ("sync_status", "initial_sync_completed", "automatic_sync_enabled", "is_locked")
    search_fields = ("gmail_email_address", "user__email")
    readonly_fields = ("created_at", "updated_at", "last_sync_started_at", "last_sync_completed_at")


@admin.register(GmailSyncRun)
class GmailSyncRunAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "user",
        "run_type",
        "status",
        "triggered_by",
        "messages_upserted",
        "threads_upserted",
        "drafts_synced",
        "failed_items_count",
        "started_at",
        "completed_at",
    )
    list_filter = ("run_type", "status", "triggered_by")
    search_fields = ("user__email", "error_code")
    readonly_fields = ("created_at", "updated_at", "started_at", "completed_at")


@admin.register(GmailDraftMapping)
class GmailDraftMappingAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "user",
        "gmail_draft_id",
        "subject",
        "sync_status",
        "is_read_only",
        "provider_updated_at",
        "last_synced_at",
    )
    list_filter = ("sync_status", "is_read_only")
    search_fields = ("gmail_draft_id", "subject", "user__email")
    exclude = ("body_text", "body_html")
    readonly_fields = ("created_at", "updated_at", "last_synced_at")


@admin.register(EmailSendAttempt)
class EmailSendAttemptAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "user",
        "sender_email",
        "status",
        "recipient_count",
        "attachment_count",
        "mime_size_bytes",
        "provider_message_id",
        "requested_at",
        "provider_accepted_at",
    )
    list_filter = ("status", "has_attachments", "has_html_body")
    search_fields = ("user__email", "sender_email", "provider_message_id", "rfc_message_id", "error_code")
    exclude = ("bcc_recipients", "body_preview_snippet")
    readonly_fields = (
        "idempotency_key",
        "rfc_message_id",
        "provider_message_id",
        "provider_thread_id",
        "requested_at",
        "started_at",
        "completed_at",
        "provider_accepted_at",
        "last_reconciled_at",
        "created_at",
        "updated_at",
    )


@admin.register(GmailOutgoingAttachment)
class GmailOutgoingAttachmentAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "user",
        "original_filename",
        "content_type",
        "file_size",
        "status",
        "is_temporary",
        "expires_at",
        "uploaded_at",
    )
    list_filter = ("status", "is_temporary", "content_type")
    search_fields = ("user__email", "original_filename", "stored_filename")
    readonly_fields = ("stored_filename", "storage_key", "sha256_digest", "uploaded_at", "created_at", "updated_at")

