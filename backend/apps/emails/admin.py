"""Django Admin configuration for EmailDraft, Attachments, Templates, and Draft Versions."""

from django.contrib import admin

from apps.emails.models import (
    EmailAttachment,
    EmailDraft,
    EmailDraftVersion,
    EmailTemplate,
    EmailTemplateVariable,
)


class EmailAttachmentInline(admin.TabularInline):
    model = EmailAttachment
    extra = 0
    readonly_fields = (
        "id",
        "original_filename",
        "stored_filename",
        "content_type",
        "file_size",
        "uploaded_at",
    )
    can_delete = True


class EmailTemplateVariableInline(admin.TabularInline):
    model = EmailTemplateVariable
    extra = 0
    fields = ("variable_name", "display_label", "required", "default_value", "sort_order")


@admin.register(EmailDraft)
class EmailDraftAdmin(admin.ModelAdmin):
    list_display = (
        "subject_preview",
        "user",
        "status",
        "source_type",
        "word_count",
        "is_starred",
        "deleted_at",
        "updated_at",
    )
    list_filter = ("status", "source_type", "is_starred", "deleted_at", "created_at", "updated_at")
    search_fields = ("subject", "from_email", "user__email", "body_text")
    readonly_fields = (
        "id",
        "word_count",
        "character_count",
        "version",
        "created_at",
        "updated_at",
    )
    inlines = [EmailAttachmentInline]

    @admin.display(description="Subject")
    def subject_preview(self, obj):
        return obj.subject or "(No subject)"


@admin.register(EmailAttachment)
class EmailAttachmentAdmin(admin.ModelAdmin):
    list_display = ("original_filename", "user", "draft", "content_type", "file_size", "uploaded_at")
    list_filter = ("content_type", "uploaded_at")
    search_fields = ("original_filename", "user__email")
    readonly_fields = (
        "id",
        "stored_filename",
        "storage_key",
        "file_size",
        "uploaded_at",
        "created_at",
        "updated_at",
    )


@admin.register(EmailTemplate)
class EmailTemplateAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "user",
        "category",
        "category_group",
        "is_favorite",
        "is_archived",
        "usage_count",
        "updated_at",
    )
    list_filter = ("category_group", "category", "is_favorite", "is_archived", "updated_at")
    search_fields = ("name", "description", "subject", "body_text", "user__email")
    readonly_fields = ("id", "usage_count", "word_count", "character_count", "created_at", "updated_at")
    inlines = [EmailTemplateVariableInline]


@admin.register(EmailDraftVersion)
class EmailDraftVersionAdmin(admin.ModelAdmin):
    list_display = (
        "draft",
        "version_number",
        "change_source",
        "word_count",
        "created_by",
        "created_at",
    )
    list_filter = ("change_source", "created_at")
    search_fields = ("subject_snapshot", "change_description", "created_by__email")
    readonly_fields = (
        "id",
        "version_number",
        "word_count",
        "character_count",
        "created_at",
        "updated_at",
    )

