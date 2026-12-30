"""PostgreSQL models for Phase 17: Resume AI and Document Intelligence.

Raw voice audio is intentionally NOT persisted in the database by default.
"""

import uuid

from django.conf import settings
from django.db import models

from apps.document_ai.constants import (
    ATS_ESTIMATE_DISCLAIMER,
    DocumentOperationType,
    DocumentType,
    ProcessingStatus,
    ResumeAnalysisType,
)


class ResumeDocument(models.Model):
    """Private owner-scoped uploaded resume file and extracted text/profile."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="resume_documents",
        db_index=True,
    )
    title = models.CharField(max_length=200)
    original_filename = models.CharField(max_length=255)
    private_storage_path = models.CharField(max_length=512)
    mime_type = models.CharField(max_length=128)
    file_size = models.PositiveBigIntegerField()
    file_checksum = models.CharField(max_length=64, db_index=True)
    processing_status = models.CharField(
        max_length=32,
        choices=ProcessingStatus.choices(),
        default=ProcessingStatus.PENDING.value,
        db_index=True,
    )
    page_count = models.PositiveIntegerField(default=0)
    extracted_text = models.TextField(blank=True, default="")
    extracted_text_length = models.PositiveIntegerField(default=0)
    structured_data = models.JSONField(default=dict, blank=True)
    user_corrected_data = models.JSONField(default=dict, blank=True)
    uncertain_fields = models.JSONField(default=list, blank=True)
    extraction_warnings = models.JSONField(default=list, blank=True)
    extraction_metadata = models.JSONField(default=dict, blank=True)
    error_code = models.CharField(max_length=64, blank=True, default="")
    safe_error_message = models.CharField(max_length=500, blank=True, default="")
    parent_resume = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="child_versions",
    )
    version_number = models.PositiveIntegerField(default=1)
    retention_expires_at = models.DateTimeField(null=True, blank=True, db_index=True)
    uploaded_at = models.DateTimeField(auto_now_add=True, db_index=True)
    processed_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "document_ai_resume_documents"
        ordering = ["-uploaded_at"]
        indexes = [
            models.Index(fields=["user", "-uploaded_at"], name="idx_resume_user_uploaded"),
            models.Index(fields=["user", "file_checksum"], name="idx_resume_user_checksum"),
            models.Index(fields=["user", "processing_status"], name="idx_resume_user_status"),
        ]

    def __str__(self):
        return f"ResumeDocument({self.id}, user={self.user_id}, v{self.version_number})"


class ResumeAnalysis(models.Model):
    """Non-destructive versioned AI analysis, JD match, or improvement snapshot for a resume."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="resume_analyses",
        db_index=True,
    )
    resume_document = models.ForeignKey(
        ResumeDocument,
        on_delete=models.CASCADE,
        related_name="analyses",
        db_index=True,
    )
    analysis_version = models.PositiveIntegerField(default=1)
    analysis_type = models.CharField(
        max_length=32,
        choices=ResumeAnalysisType.choices(),
        default=ResumeAnalysisType.QUALITY_ATS.value,
        db_index=True,
    )
    target_role = models.CharField(max_length=160, blank=True, default="")
    structured_resume_data = models.JSONField(default=dict, blank=True)
    quality_score = models.PositiveSmallIntegerField(null=True, blank=True)
    ats_estimated_score = models.PositiveSmallIntegerField(null=True, blank=True)
    score_breakdown = models.JSONField(default=dict, blank=True)
    extracted_skills = models.JSONField(default=list, blank=True)
    strengths = models.JSONField(default=list, blank=True)
    missing_information = models.JSONField(default=list, blank=True)
    weak_sections = models.JSONField(default=list, blank=True)
    recommendations = models.JSONField(default=list, blank=True)
    improved_content = models.JSONField(default=dict, blank=True)
    job_title = models.CharField(max_length=200, blank=True, default="")
    job_description_hash = models.CharField(max_length=64, blank=True, default="", db_index=True)
    job_description_excerpt = models.CharField(max_length=400, blank=True, default="")
    match_details = models.JSONField(default=dict, blank=True)
    overall_assessment = models.TextField(blank=True, default="")
    ats_disclaimer = models.TextField(default=ATS_ESTIMATE_DISCLAIMER)
    cache_key = models.CharField(max_length=64, blank=True, default="", db_index=True)
    prompt_version = models.CharField(max_length=32, blank=True, default="1.0.0")
    model_used = models.CharField(max_length=100, blank=True, default="")
    ai_request_id = models.CharField(max_length=64, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "document_ai_resume_analyses"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["resume_document", "analysis_version"],
                name="uniq_resume_analysis_version",
            ),
        ]
        indexes = [
            models.Index(
                fields=["resume_document", "-analysis_version"],
                name="idx_resume_analysis_ver",
            ),
            models.Index(
                fields=["user", "cache_key"],
                name="idx_resume_analysis_cache",
            ),
        ]

    def __str__(self):
        return f"ResumeAnalysis({self.resume_document_id}, v{self.analysis_version}, {self.analysis_type})"


class AIDocument(models.Model):
    """Private owner-scoped general document for Document Intelligence workflows."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="ai_documents",
        db_index=True,
    )
    title = models.CharField(max_length=200)
    original_filename = models.CharField(max_length=255)
    private_storage_path = models.CharField(max_length=512)
    mime_type = models.CharField(max_length=128)
    file_size = models.PositiveBigIntegerField()
    checksum = models.CharField(max_length=64, db_index=True)
    document_type = models.CharField(
        max_length=16,
        choices=DocumentType.choices(),
        db_index=True,
    )
    processing_status = models.CharField(
        max_length=32,
        choices=ProcessingStatus.choices(),
        default=ProcessingStatus.PENDING.value,
        db_index=True,
    )
    page_count = models.PositiveIntegerField(default=0)
    chunk_count = models.PositiveIntegerField(default=0)
    extracted_text = models.TextField(blank=True, default="")
    extracted_text_length = models.PositiveIntegerField(default=0)
    extraction_warnings = models.JSONField(default=list, blank=True)
    extraction_metadata = models.JSONField(default=dict, blank=True)
    error_code = models.CharField(max_length=64, blank=True, default="")
    safe_error_message = models.CharField(max_length=500, blank=True, default="")
    retention_expires_at = models.DateTimeField(null=True, blank=True, db_index=True)
    uploaded_at = models.DateTimeField(auto_now_add=True, db_index=True)
    processed_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "document_ai_documents"
        ordering = ["-uploaded_at"]
        indexes = [
            models.Index(fields=["user", "-uploaded_at"], name="idx_aidoc_user_uploaded"),
            models.Index(fields=["user", "document_type"], name="idx_aidoc_user_type"),
            models.Index(fields=["user", "processing_status"], name="idx_aidoc_user_status"),
            models.Index(fields=["user", "checksum"], name="idx_aidoc_user_checksum"),
        ]

    def __str__(self):
        return f"AIDocument({self.id}, {self.document_type}, {self.processing_status})"


class DocumentChunk(models.Model):
    """Overlapping text chunk supporting grounded retrieval and citations."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document = models.ForeignKey(
        AIDocument,
        on_delete=models.CASCADE,
        related_name="chunks",
        db_index=True,
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="document_chunks",
        db_index=True,
    )
    chunk_index = models.PositiveIntegerField()
    content = models.TextField()
    page_number = models.PositiveIntegerField(null=True, blank=True)
    section_title = models.CharField(max_length=160, blank=True, default="")
    char_start = models.PositiveIntegerField(default=0)
    char_end = models.PositiveIntegerField(default=0)
    token_estimate = models.PositiveIntegerField(default=0)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "document_ai_chunks"
        ordering = ["chunk_index"]
        constraints = [
            models.UniqueConstraint(
                fields=["document", "chunk_index"],
                name="uniq_document_chunk_index",
            ),
        ]
        indexes = [
            models.Index(fields=["document", "chunk_index"], name="idx_docchunk_doc_idx"),
            models.Index(fields=["user", "document"], name="idx_docchunk_user_doc"),
        ]

    def __str__(self):
        return f"DocumentChunk(doc={self.document_id}, idx={self.chunk_index})"


class DocumentAIInteraction(models.Model):
    """Owner-scoped cached result and audit record for Document AI operations."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="document_ai_interactions",
        db_index=True,
    )
    document = models.ForeignKey(
        AIDocument,
        on_delete=models.CASCADE,
        related_name="interactions",
        db_index=True,
    )
    secondary_document = models.ForeignKey(
        AIDocument,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="secondary_comparisons",
    )
    operation_type = models.CharField(
        max_length=32,
        choices=DocumentOperationType.choices(),
        db_index=True,
    )
    prompt_version = models.CharField(max_length=32, blank=True, default="1.0.0")
    model_used = models.CharField(max_length=100, blank=True, default="")
    cache_key = models.CharField(max_length=64, blank=True, default="", db_index=True)
    safe_request_metadata = models.JSONField(default=dict, blank=True)
    result_payload = models.JSONField(default=dict, blank=True)
    result_metadata = models.JSONField(default=dict, blank=True)
    ai_request_id = models.CharField(max_length=64, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "document_ai_interactions"
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["document", "operation_type", "-created_at"],
                name="idx_docinter_doc_op",
            ),
            models.Index(fields=["user", "cache_key"], name="idx_docinter_user_cache"),
        ]

    def __str__(self):
        return f"DocumentAIInteraction({self.document_id}, {self.operation_type})"
