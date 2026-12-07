"""Admin registrations for Phase 17 models without exposing private storage paths or full document bodies."""

from django.contrib import admin

from apps.document_ai.models import (
    AIDocument,
    DocumentAIInteraction,
    DocumentChunk,
    ResumeAnalysis,
    ResumeDocument,
)


@admin.register(ResumeDocument)
class ResumeDocumentAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "user",
        "title",
        "original_filename",
        "file_size",
        "processing_status",
        "version_number",
        "uploaded_at",
    )
    list_filter = ("processing_status", "mime_type")
    search_fields = ("title", "original_filename", "user__email")
    readonly_fields = (
        "id",
        "file_checksum",
        "extracted_text_length",
        "uploaded_at",
        "processed_at",
        "updated_at",
    )
    exclude = ("private_storage_path", "extracted_text")


@admin.register(ResumeAnalysis)
class ResumeAnalysisAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "user",
        "resume_document",
        "analysis_version",
        "analysis_type",
        "quality_score",
        "ats_estimated_score",
        "model_used",
        "created_at",
    )
    list_filter = ("analysis_type", "model_used")
    readonly_fields = ("id", "cache_key", "ai_request_id", "created_at")


@admin.register(AIDocument)
class AIDocumentAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "user",
        "title",
        "document_type",
        "file_size",
        "page_count",
        "chunk_count",
        "processing_status",
        "uploaded_at",
    )
    list_filter = ("document_type", "processing_status")
    search_fields = ("title", "original_filename", "user__email")
    readonly_fields = (
        "id",
        "checksum",
        "extracted_text_length",
        "uploaded_at",
        "processed_at",
        "updated_at",
    )
    exclude = ("private_storage_path", "extracted_text")


@admin.register(DocumentChunk)
class DocumentChunkAdmin(admin.ModelAdmin):
    list_display = ("id", "document", "chunk_index", "page_number", "section_title", "token_estimate")
    readonly_fields = ("id", "created_at")
    exclude = ("content",)


@admin.register(DocumentAIInteraction)
class DocumentAIInteractionAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "document", "operation_type", "model_used", "prompt_version", "created_at")
    list_filter = ("operation_type", "model_used")
    readonly_fields = ("id", "cache_key", "ai_request_id", "created_at")
