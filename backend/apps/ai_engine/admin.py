"""Django admin registrations for AI engine request logs, usage, and prompt templates."""

from django.contrib import admin

from apps.ai_engine.models import (
    AIEmailGenerationRecord,
    AIEmailIntelligenceRecord,
    AIPromptTemplate,
    AIRequest,
    AIUsage,
    AIWritingImprovementRecord,
)


@admin.register(AIRequest)
class AIRequestAdmin(admin.ModelAdmin):
    """Read-only audit view for logical AI request metadata."""

    list_display = (
        "created_at",
        "user",
        "provider",
        "model",
        "feature",
        "request_status",
        "total_token_count",
        "request_duration_ms",
        "error_code",
    )
    list_filter = ("provider", "model", "feature", "request_status")
    search_fields = ("user__email", "model", "prompt_name", "error_code")
    readonly_fields = (
        "id",
        "user",
        "provider",
        "model",
        "feature",
        "request_status",
        "prompt_name",
        "prompt_version",
        "input_token_count",
        "output_token_count",
        "total_token_count",
        "request_duration_ms",
        "error_code",
        "created_at",
        "updated_at",
        "completed_at",
    )
    ordering = ("-created_at",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(AIUsage)
class AIUsageAdmin(admin.ModelAdmin):
    """Read-only view for daily per-user AI usage aggregations."""

    list_display = (
        "usage_date",
        "user",
        "provider",
        "model",
        "feature",
        "request_count",
        "successful_request_count",
        "failed_request_count",
        "total_tokens",
    )
    list_filter = ("provider", "model", "feature", "usage_date")
    search_fields = ("user__email", "model", "feature")
    readonly_fields = (
        "id",
        "user",
        "provider",
        "model",
        "feature",
        "usage_date",
        "request_count",
        "successful_request_count",
        "failed_request_count",
        "input_tokens",
        "output_tokens",
        "total_tokens",
        "created_at",
        "updated_at",
    )
    ordering = ("-usage_date",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(AIPromptTemplate)
class AIPromptTemplateAdmin(admin.ModelAdmin):
    """Admin management for optional database-stored prompt templates."""

    list_display = ("name", "version", "category", "is_active", "updated_at")
    list_filter = ("category", "is_active")
    search_fields = ("name", "version")
    readonly_fields = ("id", "created_at", "updated_at")
    ordering = ("name", "-version")


@admin.register(AIEmailGenerationRecord)
class AIEmailGenerationRecordAdmin(admin.ModelAdmin):
    """Read-only audit view for privacy-minimized AI email generation records."""

    list_display = (
        "created_at",
        "user",
        "category",
        "category_group",
        "communication_style",
        "variation_count",
        "is_regeneration",
        "model",
        "prompt_version",
    )
    list_filter = (
        "category_group",
        "category",
        "communication_style",
        "is_regeneration",
        "model",
    )
    search_fields = ("user__email", "category", "purpose_summary", "prompt_name")
    readonly_fields = (
        "id",
        "user",
        "ai_request",
        "draft",
        "parent_record",
        "category",
        "category_group",
        "communication_style",
        "variation_count",
        "is_regeneration",
        "prompt_name",
        "prompt_version",
        "model",
        "purpose_summary",
        "personalization_fields_used",
        "missing_information_count",
        "idempotency_key",
        "created_at",
        "updated_at",
    )
    ordering = ("-created_at",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(AIWritingImprovementRecord)
class AIWritingImprovementRecordAdmin(admin.ModelAdmin):
    """Read-only audit view for privacy-minimized Phase 11 writing improvement records."""

    list_display = (
        "created_at",
        "user",
        "operation",
        "selected_mode",
        "selected_tone",
        "tone_intensity",
        "original_word_count",
        "improved_word_count",
        "changes_count",
        "model",
        "prompt_version",
    )
    list_filter = ("operation", "selected_mode", "selected_tone", "tone_intensity", "model")
    search_fields = ("user__email", "operation", "selected_mode", "selected_tone", "prompt_name")
    readonly_fields = (
        "id",
        "user",
        "ai_request",
        "draft",
        "operation",
        "selected_mode",
        "selected_tone",
        "tone_intensity",
        "original_word_count",
        "improved_word_count",
        "original_char_count",
        "improved_char_count",
        "changes_count",
        "warnings_count",
        "missing_information_count",
        "prompt_name",
        "prompt_version",
        "model",
        "idempotency_key",
        "created_at",
        "updated_at",
    )
    ordering = ("-created_at",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(AIEmailIntelligenceRecord)
class AIEmailIntelligenceRecordAdmin(admin.ModelAdmin):
    """Read-only audit view for privacy-minimized Phase 12 AI intelligence records."""

    list_display = (
        "created_at",
        "user",
        "operation",
        "subtype",
        "secondary_option",
        "source_language",
        "target_language",
        "result_count",
        "model",
        "prompt_version",
    )
    list_filter = ("operation", "subtype", "source_language", "target_language", "model")
    search_fields = ("user__email", "operation", "subtype", "prompt_name")
    readonly_fields = (
        "id",
        "user",
        "ai_request",
        "draft",
        "operation",
        "subtype",
        "secondary_option",
        "source_language",
        "target_language",
        "result_count",
        "input_word_count",
        "output_word_count",
        "warnings_count",
        "missing_information_count",
        "personalization_fields_used",
        "prompt_name",
        "prompt_version",
        "model",
        "idempotency_key",
        "created_at",
        "updated_at",
    )
    ordering = ("-created_at",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


