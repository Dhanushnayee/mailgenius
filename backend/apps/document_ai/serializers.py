"""DRF serializers for Phase 17 Resume AI, Document Intelligence, and Voice-to-Email.

Never exposes `private_storage_path` or raw filesystem paths in any response serializer.
"""

from rest_framework import serializers

from apps.document_ai.constants import (
    DOCUMENT_SUMMARY_STYLE_MAP,
    RESUME_IMPROVE_FOCUS_AREAS,
    VOICE_EMAIL_FORMALITIES,
    VOICE_EMAIL_LENGTHS,
    VOICE_EMAIL_TONES,
    VOICE_LANGUAGE_BY_CODE,
    VOICE_PURPOSE_MAP,
)
from apps.document_ai.models import (
    AIDocument,
    DocumentAIInteraction,
    ResumeAnalysis,
    ResumeDocument,
)


# ---------------------------------------------------------------------------
# Resume AI Serializers
# ---------------------------------------------------------------------------


class ResumeUploadRequestSerializer(serializers.Serializer):
    file = serializers.FileField()
    title = serializers.CharField(required=False, allow_blank=True, max_length=200, default="")
    parent_resume_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    retention_days = serializers.IntegerField(required=False, min_value=1, max_value=365, allow_null=True)


class ResumeUpdateRequestSerializer(serializers.Serializer):
    title = serializers.CharField(required=False, max_length=200)
    user_corrected_data = serializers.DictField(required=False)
    retention_days = serializers.IntegerField(required=False, min_value=1, max_value=365)


class ResumeParseRequestSerializer(serializers.Serializer):
    force_refresh = serializers.BooleanField(required=False, default=False)


class ResumeAnalyzeRequestSerializer(serializers.Serializer):
    target_role = serializers.CharField(required=False, allow_blank=True, max_length=160, default="")
    force_refresh = serializers.BooleanField(required=False, default=False)


class ResumeJobMatchRequestSerializer(serializers.Serializer):
    job_title = serializers.CharField(required=False, allow_blank=True, max_length=200, default="")
    job_description = serializers.CharField(min_length=30, max_length=15000)
    force_refresh = serializers.BooleanField(required=False, default=False)


class ResumeImproveRequestSerializer(serializers.Serializer):
    focus_area = serializers.ChoiceField(
        choices=sorted(RESUME_IMPROVE_FOCUS_AREAS),
        required=False,
        default="overall",
    )
    target_role = serializers.CharField(required=False, allow_blank=True, max_length=160, default="")
    job_description = serializers.CharField(required=False, allow_blank=True, max_length=10000, default="")
    additional_instructions = serializers.CharField(
        required=False, allow_blank=True, max_length=1200, default=""
    )


class ResumeAnalysisSerializer(serializers.ModelSerializer):
    is_estimate = serializers.SerializerMethodField()

    class Meta:
        model = ResumeAnalysis
        fields = [
            "id",
            "resume_document",
            "analysis_version",
            "analysis_type",
            "target_role",
            "is_estimate",
            "quality_score",
            "ats_estimated_score",
            "score_breakdown",
            "extracted_skills",
            "strengths",
            "missing_information",
            "weak_sections",
            "recommendations",
            "improved_content",
            "job_title",
            "job_description_hash",
            "job_description_excerpt",
            "match_details",
            "overall_assessment",
            "ats_disclaimer",
            "prompt_version",
            "model_used",
            "ai_request_id",
            "created_at",
        ]
        read_only_fields = fields

    def get_is_estimate(self, _obj):
        return True


class ResumeDocumentSummarySerializer(serializers.ModelSerializer):
    has_structured_profile = serializers.SerializerMethodField()
    has_user_corrections = serializers.SerializerMethodField()
    latest_quality_score = serializers.SerializerMethodField()
    latest_ats_estimated_score = serializers.SerializerMethodField()
    analysis_count = serializers.SerializerMethodField()

    class Meta:
        model = ResumeDocument
        fields = [
            "id",
            "title",
            "original_filename",
            "mime_type",
            "file_size",
            "file_checksum",
            "processing_status",
            "page_count",
            "extracted_text_length",
            "version_number",
            "parent_resume",
            "has_structured_profile",
            "has_user_corrections",
            "latest_quality_score",
            "latest_ats_estimated_score",
            "analysis_count",
            "extraction_warnings",
            "error_code",
            "safe_error_message",
            "retention_expires_at",
            "uploaded_at",
            "processed_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_has_structured_profile(self, obj):
        return bool(obj.structured_data)

    def get_has_user_corrections(self, obj):
        return bool(obj.user_corrected_data)

    def _get_latest_quality(self, obj):
        if hasattr(obj, "_prefetched_latest_quality"):
            return obj._prefetched_latest_quality
        return (
            obj.analyses.filter(analysis_type="quality_ats")
            .order_by("-analysis_version")
            .first()
        )

    def get_latest_quality_score(self, obj):
        latest = self._get_latest_quality(obj)
        return latest.quality_score if latest else None

    def get_latest_ats_estimated_score(self, obj):
        latest = self._get_latest_quality(obj)
        return latest.ats_estimated_score if latest else None

    def get_analysis_count(self, obj):
        if hasattr(obj, "annotated_analysis_count"):
            return int(obj.annotated_analysis_count)
        return obj.analyses.count()


class ResumeDocumentDetailSerializer(ResumeDocumentSummarySerializer):
    class Meta(ResumeDocumentSummarySerializer.Meta):
        fields = ResumeDocumentSummarySerializer.Meta.fields + [
            "extracted_text",
            "structured_data",
            "user_corrected_data",
            "uncertain_fields",
            "extraction_metadata",
        ]
        read_only_fields = fields


# ---------------------------------------------------------------------------
# Document Intelligence Serializers
# ---------------------------------------------------------------------------


class DocumentUploadRequestSerializer(serializers.Serializer):
    file = serializers.FileField()
    title = serializers.CharField(required=False, allow_blank=True, max_length=200, default="")
    retention_days = serializers.IntegerField(required=False, min_value=1, max_value=365, allow_null=True)


class DocumentUpdateRequestSerializer(serializers.Serializer):
    title = serializers.CharField(required=False, max_length=200)
    retention_days = serializers.IntegerField(required=False, min_value=1, max_value=365)


class DocumentSummarizeRequestSerializer(serializers.Serializer):
    style = serializers.ChoiceField(
        choices=list(DOCUMENT_SUMMARY_STYLE_MAP.keys()),
        required=False,
        default="short",
    )
    force_refresh = serializers.BooleanField(required=False, default=False)


class DocumentAskRequestSerializer(serializers.Serializer):
    question = serializers.CharField(min_length=3, max_length=1000)


class DocumentExtractRequestSerializer(serializers.Serializer):
    custom_fields = serializers.ListField(
        child=serializers.CharField(min_length=1, max_length=80),
        required=False,
        max_length=20,
        default=list,
    )
    force_refresh = serializers.BooleanField(required=False, default=False)


class DocumentCompareRequestSerializer(serializers.Serializer):
    document_a_id = serializers.UUIDField()
    document_b_id = serializers.UUIDField()
    force_refresh = serializers.BooleanField(required=False, default=False)


class AIDocumentSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = AIDocument
        fields = [
            "id",
            "title",
            "original_filename",
            "mime_type",
            "file_size",
            "checksum",
            "document_type",
            "processing_status",
            "page_count",
            "chunk_count",
            "extracted_text_length",
            "extraction_warnings",
            "extraction_metadata",
            "error_code",
            "safe_error_message",
            "retention_expires_at",
            "uploaded_at",
            "processed_at",
            "updated_at",
        ]
        read_only_fields = fields


class AIDocumentDetailSerializer(AIDocumentSummarySerializer):
    class Meta(AIDocumentSummarySerializer.Meta):
        fields = AIDocumentSummarySerializer.Meta.fields + [
            "extracted_text",
        ]
        read_only_fields = fields


class DocumentAIInteractionSerializer(serializers.ModelSerializer):
    class Meta:
        model = DocumentAIInteraction
        fields = [
            "id",
            "document",
            "secondary_document",
            "operation_type",
            "prompt_version",
            "model_used",
            "safe_request_metadata",
            "result_payload",
            "result_metadata",
            "ai_request_id",
            "created_at",
        ]
        read_only_fields = fields


# ---------------------------------------------------------------------------
# Voice-to-Email Serializers
# ---------------------------------------------------------------------------


class VoiceTranscribeRequestSerializer(serializers.Serializer):
    audio = serializers.FileField()
    language_code = serializers.ChoiceField(
        choices=list(VOICE_LANGUAGE_BY_CODE.keys()),
        required=False,
        default="en-US",
    )
    duration_seconds = serializers.FloatField(required=False, min_value=0.1, max_value=3600, allow_null=True)


class VoiceEmailGenerateRequestSerializer(serializers.Serializer):
    transcript = serializers.CharField(min_length=5, max_length=10000)
    purpose = serializers.ChoiceField(
        choices=list(VOICE_PURPOSE_MAP.keys()),
        required=False,
        default="professional",
    )
    tone = serializers.ChoiceField(
        choices=sorted(VOICE_EMAIL_TONES),
        required=False,
        default="professional",
    )
    formality = serializers.ChoiceField(
        choices=sorted(VOICE_EMAIL_FORMALITIES),
        required=False,
        default="balanced",
    )
    length = serializers.ChoiceField(
        choices=sorted(VOICE_EMAIL_LENGTHS),
        required=False,
        default="medium",
    )
    language_code = serializers.ChoiceField(
        choices=list(VOICE_LANGUAGE_BY_CODE.keys()),
        required=False,
        default="en-US",
    )
    recipient_context = serializers.CharField(required=False, allow_blank=True, max_length=600, default="")
    additional_instructions = serializers.CharField(
        required=False, allow_blank=True, max_length=1000, default=""
    )
    include_subject = serializers.BooleanField(required=False, default=True)
