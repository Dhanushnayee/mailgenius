"""DRF serializers for MailGenius AI engine status, connectivity, usage, and history endpoints."""

from rest_framework import serializers

from apps.ai_engine.constants import (
    CommunicationStyle,
    EMAIL_CATEGORY_CHOICES,
    EMAIL_GEN_MAX_CONTEXT_CHARS,
    EMAIL_GEN_MAX_INSTRUCTIONS_CHARS,
    EMAIL_GEN_MAX_KEY_POINTS,
    EMAIL_GEN_MAX_KEY_POINT_CHARS,
    EMAIL_GEN_MAX_PURPOSE_CHARS,
    EMAIL_GEN_MAX_SHORT_FIELD_CHARS,
    EMAIL_GEN_MAX_VARIATIONS,
    EMAIL_GEN_MIN_VARIATIONS,
    EXPAND_MODE_CHOICES,
    GRAMMAR_MODE_CHOICES,
    PHASE12_MAX_CONTEXT_CHARS,
    PHASE12_MAX_EMAIL_CHARS,
    PHASE12_MAX_INSTRUCTIONS_CHARS,
    PHASE12_MAX_PURPOSE_CHARS,
    PHASE12_MAX_SHORT_FIELD_CHARS,
    PHASE12_MIN_EMAIL_CHARS,
    REWRITE_OBJECTIVE_CHOICES,
    SHORTEN_MODE_CHOICES,
    SMART_REPLY_MAX_VARIATIONS,
    SMART_REPLY_MIN_VARIATIONS,
    SMART_REPLY_OBJECTIVE_CHOICES,
    SUBJECT_CATEGORY_CHOICES,
    SUBJECT_MAX_SUGGESTIONS,
    SUBJECT_MIN_SUGGESTIONS,
    SUMMARY_FORMAT_CHOICES,
    SUMMARY_LENGTH_CHOICES,
    TONE_INTENSITY_CHOICES,
    TONE_PRESET_CHOICES,
    TRANSLATION_MODE_CHOICES,
    WRITING_IMPROVE_ACTION_CHOICES,
    WRITING_MAX_INSTRUCTIONS_CHARS,
    WRITING_MAX_TEXT_CHARS,
    WRITING_MIN_TEXT_CHARS,
)
from apps.ai_engine.models import (
    AIEmailGenerationRecord,
    AIEmailIntelligenceRecord,
    AIRequest,
    AIUsage,
    AIWritingImprovementRecord,
)


class AIRequestSerializer(serializers.ModelSerializer):
    """Read-only serializer for user-owned logical AI request history records."""

    class Meta:
        model = AIRequest
        fields = (
            "id",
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
            "completed_at",
        )
        read_only_fields = fields


class AIUsageSerializer(serializers.ModelSerializer):
    """Read-only serializer for user-owned daily AI usage rollup records."""

    class Meta:
        model = AIUsage
        fields = (
            "id",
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
            "updated_at",
        )
        read_only_fields = fields


class AILimitsSerializer(serializers.Serializer):
    daily_request_limit = serializers.IntegerField()
    monthly_token_limit = serializers.IntegerField()


class AILastConnectionTestSerializer(serializers.Serializer):
    request_id = serializers.CharField()
    status = serializers.CharField()
    connected = serializers.BooleanField()
    provider = serializers.CharField()
    model = serializers.CharField()
    duration_ms = serializers.IntegerField(allow_null=True)
    input_tokens = serializers.IntegerField(allow_null=True)
    output_tokens = serializers.IntegerField(allow_null=True)
    total_tokens = serializers.IntegerField(allow_null=True)
    error_code = serializers.CharField(allow_null=True)
    checked_at = serializers.CharField()


class AIStatusSerializer(serializers.Serializer):
    provider = serializers.CharField()
    enabled = serializers.BooleanField()
    configured = serializers.BooleanField()
    status = serializers.CharField()
    model = serializers.CharField()
    sdk_available = serializers.BooleanField()
    configuration_issue = serializers.CharField(allow_null=True)
    timeout_seconds = serializers.IntegerField()
    max_retries = serializers.IntegerField()
    max_output_tokens = serializers.IntegerField()
    max_input_chars = serializers.IntegerField()
    limits = AILimitsSerializer()
    last_connection_test = AILastConnectionTestSerializer(allow_null=True)


class AIConnectionTestResultSerializer(serializers.Serializer):
    connected = serializers.BooleanField()
    provider = serializers.CharField()
    model = serializers.CharField()
    duration_ms = serializers.IntegerField()
    attempt_count = serializers.IntegerField()
    finish_reason = serializers.CharField(allow_null=True)
    usage = serializers.DictField()
    request_id = serializers.CharField(allow_null=True)
    response_status = serializers.CharField()


class AIAdminConfigSerializer(serializers.Serializer):
    provider = serializers.CharField()
    enabled = serializers.BooleanField()
    configured = serializers.BooleanField()
    status = serializers.CharField()
    api_key_configured = serializers.BooleanField()
    model = serializers.CharField()
    sdk_available = serializers.BooleanField()
    configuration_issue = serializers.CharField(allow_null=True)
    timeout_seconds = serializers.IntegerField()
    max_retries = serializers.IntegerField()
    retry_backoff_seconds = serializers.FloatField()
    max_output_tokens = serializers.IntegerField()
    temperature = serializers.FloatField(allow_null=True)
    max_input_chars = serializers.IntegerField()
    recommended_models = serializers.ListField(child=serializers.CharField())
    limits = AILimitsSerializer()
    registered_prompts = serializers.ListField(child=serializers.DictField())


class EmailGenerationRequestSerializer(serializers.Serializer):
    """Input serializer for POST /api/v1/ai/email/generate/."""

    category = serializers.ChoiceField(
        choices=EMAIL_CATEGORY_CHOICES,
        required=False,
        default="general",
    )
    communication_style = serializers.ChoiceField(
        choices=CommunicationStyle.choices(),
        required=False,
        default=CommunicationStyle.PROFESSIONAL.value,
    )
    variation_count = serializers.IntegerField(
        required=False,
        default=1,
        min_value=EMAIL_GEN_MIN_VARIATIONS,
        max_value=EMAIL_GEN_MAX_VARIATIONS,
    )
    purpose = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        max_length=EMAIL_GEN_MAX_PURPOSE_CHARS,
    )
    background_context = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        max_length=EMAIL_GEN_MAX_CONTEXT_CHARS,
    )
    key_points = serializers.ListField(
        child=serializers.CharField(
            allow_blank=True,
            max_length=EMAIL_GEN_MAX_KEY_POINT_CHARS,
        ),
        required=False,
        default=list,
        max_length=EMAIL_GEN_MAX_KEY_POINTS,
    )
    additional_instructions = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        max_length=EMAIL_GEN_MAX_INSTRUCTIONS_CHARS,
    )
    sender_name = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        max_length=EMAIL_GEN_MAX_SHORT_FIELD_CHARS,
    )
    sender_role = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        max_length=EMAIL_GEN_MAX_SHORT_FIELD_CHARS,
    )
    sender_organization = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        max_length=EMAIL_GEN_MAX_SHORT_FIELD_CHARS,
    )
    recipient_name = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        max_length=EMAIL_GEN_MAX_SHORT_FIELD_CHARS,
    )
    recipient_role = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        max_length=EMAIL_GEN_MAX_SHORT_FIELD_CHARS,
    )
    recipient_organization = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        max_length=EMAIL_GEN_MAX_SHORT_FIELD_CHARS,
    )
    relationship = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        max_length=EMAIL_GEN_MAX_SHORT_FIELD_CHARS,
    )
    draft_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    idempotency_key = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        max_length=128,
    )

    def validate(self, attrs):
        purpose = (attrs.get("purpose") or "").strip()
        context = (attrs.get("background_context") or "").strip()
        instructions = (attrs.get("additional_instructions") or "").strip()
        key_points = [
            point.strip()
            for point in (attrs.get("key_points") or [])
            if isinstance(point, str) and point.strip()
        ]
        attrs["key_points"] = key_points

        if not (purpose or context or instructions or key_points):
            raise serializers.ValidationError(
                {
                    "purpose": [
                        "Provide an email purpose, instruction, background context, or at least one key point."
                    ]
                }
            )
        return attrs


class EmailRegenerationRequestSerializer(EmailGenerationRequestSerializer):
    """Input serializer for POST /api/v1/ai/email/regenerate/."""

    parent_record_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    alternative_angle = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        max_length=240,
    )


class GeneratedVariationSerializer(serializers.Serializer):
    index = serializers.IntegerField()
    label = serializers.CharField()
    body_text = serializers.CharField()
    body_html = serializers.CharField()
    word_count = serializers.IntegerField()
    char_count = serializers.IntegerField()
    generation_notes = serializers.CharField(allow_blank=True)
    missing_information = serializers.ListField(child=serializers.CharField())
    used_personalization = serializers.ListField(child=serializers.CharField())


class EmailGenerationResultSerializer(serializers.Serializer):
    generation_id = serializers.CharField()
    ai_request_id = serializers.CharField(allow_null=True)
    draft_id = serializers.CharField(allow_null=True)
    parent_record_id = serializers.CharField(allow_null=True)
    is_regeneration = serializers.BooleanField()
    category = serializers.CharField()
    category_group = serializers.CharField()
    category_label = serializers.CharField()
    communication_style = serializers.CharField()
    provider = serializers.CharField()
    model = serializers.CharField()
    prompt_name = serializers.CharField()
    prompt_version = serializers.CharField()
    duration_ms = serializers.IntegerField()
    usage = serializers.DictField()
    idempotent_replay = serializers.BooleanField()
    variations = GeneratedVariationSerializer(many=True)


class AIEmailGenerationRecordSerializer(serializers.ModelSerializer):
    """Read-only serializer for user-owned Phase 10 AI email generation metadata records."""

    ai_request_id = serializers.UUIDField(read_only=True)
    draft_id = serializers.UUIDField(read_only=True)
    parent_record_id = serializers.UUIDField(read_only=True)
    input_token_count = serializers.SerializerMethodField()
    output_token_count = serializers.SerializerMethodField()
    total_token_count = serializers.SerializerMethodField()
    request_duration_ms = serializers.SerializerMethodField()

    class Meta:
        model = AIEmailGenerationRecord
        fields = (
            "id",
            "ai_request_id",
            "draft_id",
            "parent_record_id",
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
            "input_token_count",
            "output_token_count",
            "total_token_count",
            "request_duration_ms",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields

    def get_input_token_count(self, obj):
        return obj.ai_request.input_token_count if obj.ai_request else None

    def get_output_token_count(self, obj):
        return obj.ai_request.output_token_count if obj.ai_request else None

    def get_total_token_count(self, obj):
        return obj.ai_request.total_token_count if obj.ai_request else None

    def get_request_duration_ms(self, obj):
        return obj.ai_request.request_duration_ms if obj.ai_request else None


# ---------------------------------------------------------------------------
# Phase 11 — AI Email Writing Improvement Serializers
# ---------------------------------------------------------------------------


class BaseWritingImprovementRequestSerializer(serializers.Serializer):
    """Shared validated base inputs for all Phase 11 email writing operations."""

    email_text = serializers.CharField(
        required=True,
        allow_blank=False,
        min_length=WRITING_MIN_TEXT_CHARS,
        max_length=WRITING_MAX_TEXT_CHARS,
    )
    additional_instructions = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        max_length=WRITING_MAX_INSTRUCTIONS_CHARS,
    )
    draft_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    idempotency_key = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        max_length=128,
    )

    def validate_email_text(self, value):
        cleaned = (value or "").strip()
        if len(cleaned) < WRITING_MIN_TEXT_CHARS:
            raise serializers.ValidationError(
                f"Email content must be at least {WRITING_MIN_TEXT_CHARS} characters."
            )
        return cleaned


class WritingRewriteRequestSerializer(BaseWritingImprovementRequestSerializer):
    """Input serializer for POST /api/v1/ai/writing/rewrite/."""

    objective = serializers.ChoiceField(
        choices=REWRITE_OBJECTIVE_CHOICES,
        required=False,
        default="professional",
    )

    def validate(self, attrs):
        if attrs.get("objective") == "custom" and not (attrs.get("additional_instructions") or "").strip():
            raise serializers.ValidationError(
                {
                    "additional_instructions": [
                        "Please provide custom rewrite instructions when selecting Custom rewrite instructions."
                    ]
                }
            )
        return attrs


class WritingGrammarRequestSerializer(BaseWritingImprovementRequestSerializer):
    """Input serializer for POST /api/v1/ai/writing/grammar/."""

    mode = serializers.ChoiceField(
        choices=GRAMMAR_MODE_CHOICES,
        required=False,
        default="complete_proofreading",
    )


class WritingToneRequestSerializer(BaseWritingImprovementRequestSerializer):
    """Input serializer for POST /api/v1/ai/writing/tone/."""

    target_tone = serializers.ChoiceField(
        choices=TONE_PRESET_CHOICES,
        required=True,
    )
    tone_intensity = serializers.ChoiceField(
        choices=TONE_INTENSITY_CHOICES,
        required=False,
        default="balanced",
    )


class WritingShortenRequestSerializer(BaseWritingImprovementRequestSerializer):
    """Input serializer for POST /api/v1/ai/writing/shorten/."""

    mode = serializers.ChoiceField(
        choices=SHORTEN_MODE_CHOICES,
        required=False,
        default="shorter_25",
    )
    preserve_tone = serializers.ChoiceField(
        choices=[("", "Keep original tone"), *TONE_PRESET_CHOICES],
        required=False,
        allow_blank=True,
        default="",
    )


class WritingExpandRequestSerializer(BaseWritingImprovementRequestSerializer):
    """Input serializer for POST /api/v1/ai/writing/expand/."""

    mode = serializers.ChoiceField(
        choices=EXPAND_MODE_CHOICES,
        required=False,
        default="slightly_expand",
    )


class WritingImproveRequestSerializer(BaseWritingImprovementRequestSerializer):
    """Input serializer for POST /api/v1/ai/writing/improve/."""

    action = serializers.ChoiceField(
        choices=WRITING_IMPROVE_ACTION_CHOICES,
        required=True,
    )


class GrammarCorrectionItemSerializer(serializers.Serializer):
    original = serializers.CharField(allow_blank=True)
    corrected = serializers.CharField(allow_blank=True)
    reason = serializers.CharField(allow_blank=True)
    category = serializers.CharField(allow_blank=True)


class WritingImprovementResultSerializer(serializers.Serializer):
    """Unified structured response contract for all Phase 11 writing endpoints."""

    record_id = serializers.CharField()
    ai_request_id = serializers.CharField(allow_null=True)
    draft_id = serializers.CharField(allow_null=True)
    operation = serializers.CharField()
    original_text = serializers.CharField()
    improved_text = serializers.CharField()
    improved_html = serializers.CharField()
    original_word_count = serializers.IntegerField()
    original_char_count = serializers.IntegerField()
    improved_word_count = serializers.IntegerField()
    improved_char_count = serializers.IntegerField()
    selected_mode = serializers.CharField(allow_null=True)
    selected_tone = serializers.CharField(allow_null=True)
    tone_intensity = serializers.CharField(allow_null=True)
    correction_summary = serializers.CharField(allow_blank=True)
    corrections = GrammarCorrectionItemSerializer(many=True)
    changes_made = serializers.ListField(child=serializers.CharField())
    warnings = serializers.ListField(child=serializers.CharField())
    missing_information = serializers.ListField(child=serializers.CharField())
    provider = serializers.CharField()
    model = serializers.CharField()
    prompt_name = serializers.CharField()
    prompt_version = serializers.CharField()
    duration_ms = serializers.IntegerField()
    usage_metadata = serializers.DictField()
    idempotent_replay = serializers.BooleanField()


class AIWritingImprovementRecordSerializer(serializers.ModelSerializer):
    """Read-only serializer for user-owned privacy-minimized writing improvement history."""

    ai_request_id = serializers.UUIDField(read_only=True)
    draft_id = serializers.UUIDField(read_only=True)
    input_token_count = serializers.SerializerMethodField()
    output_token_count = serializers.SerializerMethodField()
    total_token_count = serializers.SerializerMethodField()
    request_duration_ms = serializers.SerializerMethodField()

    class Meta:
        model = AIWritingImprovementRecord
        fields = (
            "id",
            "ai_request_id",
            "draft_id",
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
            "input_token_count",
            "output_token_count",
            "total_token_count",
            "request_duration_ms",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields

    def get_input_token_count(self, obj):
        return obj.ai_request.input_token_count if obj.ai_request else None

    def get_output_token_count(self, obj):
        return obj.ai_request.output_token_count if obj.ai_request else None

    def get_total_token_count(self, obj):
        return obj.ai_request.total_token_count if obj.ai_request else None

    def get_request_duration_ms(self, obj):
        return obj.ai_request.request_duration_ms if obj.ai_request else None


# ---------------------------------------------------------------------------
# Phase 12 — Smart Reply, Summarization, Translation & Subject Generator
# ---------------------------------------------------------------------------


class SmartReplyRequestSerializer(serializers.Serializer):
    """Input serializer for POST /api/v1/ai/smart-reply/generate/."""

    email_content = serializers.CharField(
        min_length=PHASE12_MIN_EMAIL_CHARS,
        max_length=PHASE12_MAX_EMAIL_CHARS,
        trim_whitespace=True,
    )
    objective = serializers.ChoiceField(
        choices=SMART_REPLY_OBJECTIVE_CHOICES,
        required=False,
        default="neutral_response",
    )
    variation_count = serializers.IntegerField(
        min_value=SMART_REPLY_MIN_VARIATIONS,
        max_value=SMART_REPLY_MAX_VARIATIONS,
        required=False,
        default=2,
    )
    conversation_context = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        max_length=PHASE12_MAX_CONTEXT_CHARS,
    )
    additional_instructions = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        max_length=PHASE12_MAX_INSTRUCTIONS_CHARS,
    )
    sender_name = serializers.CharField(
        required=False, allow_blank=True, default="", max_length=PHASE12_MAX_SHORT_FIELD_CHARS
    )
    sender_role = serializers.CharField(
        required=False, allow_blank=True, default="", max_length=PHASE12_MAX_SHORT_FIELD_CHARS
    )
    sender_organization = serializers.CharField(
        required=False, allow_blank=True, default="", max_length=PHASE12_MAX_SHORT_FIELD_CHARS
    )
    recipient_name = serializers.CharField(
        required=False, allow_blank=True, default="", max_length=PHASE12_MAX_SHORT_FIELD_CHARS
    )
    recipient_role = serializers.CharField(
        required=False, allow_blank=True, default="", max_length=PHASE12_MAX_SHORT_FIELD_CHARS
    )
    recipient_organization = serializers.CharField(
        required=False, allow_blank=True, default="", max_length=PHASE12_MAX_SHORT_FIELD_CHARS
    )
    relationship = serializers.CharField(
        required=False, allow_blank=True, default="", max_length=PHASE12_MAX_SHORT_FIELD_CHARS
    )
    alternative_angle = serializers.CharField(
        required=False, allow_blank=True, default="", max_length=240
    )
    draft_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    idempotency_key = serializers.CharField(
        required=False, allow_blank=True, default="", max_length=128
    )

    def validate(self, attrs):
        if attrs.get("objective") == "custom" and not (attrs.get("additional_instructions") or "").strip():
            raise serializers.ValidationError(
                {
                    "additional_instructions": [
                        "Please provide additional instructions when selecting Custom Response."
                    ]
                }
            )
        return attrs


class SmartReplyVariationSerializer(serializers.Serializer):
    index = serializers.IntegerField()
    approach = serializers.CharField()
    body_text = serializers.CharField()
    body_html = serializers.CharField()
    notes = serializers.CharField(allow_blank=True)
    word_count = serializers.IntegerField()
    char_count = serializers.IntegerField()


class SmartReplyResultSerializer(serializers.Serializer):
    record_id = serializers.CharField()
    ai_request_id = serializers.CharField(allow_null=True)
    draft_id = serializers.CharField(allow_null=True)
    objective = serializers.CharField()
    replies = SmartReplyVariationSerializer(many=True)
    missing_information = serializers.ListField(child=serializers.CharField())
    used_personalization = serializers.ListField(child=serializers.CharField())
    provider = serializers.CharField()
    model = serializers.CharField()
    prompt_name = serializers.CharField()
    prompt_version = serializers.CharField()
    duration_ms = serializers.IntegerField()
    usage_metadata = serializers.DictField()
    idempotent_replay = serializers.BooleanField()


class EmailSummarizationRequestSerializer(serializers.Serializer):
    """Input serializer for POST /api/v1/ai/summarize/."""

    email_content = serializers.CharField(
        min_length=PHASE12_MIN_EMAIL_CHARS,
        max_length=PHASE12_MAX_EMAIL_CHARS,
        trim_whitespace=True,
    )
    conversation_context = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        max_length=PHASE12_MAX_CONTEXT_CHARS,
    )
    summary_format = serializers.ChoiceField(
        choices=SUMMARY_FORMAT_CHOICES,
        required=False,
        default="short",
    )
    summary_length = serializers.ChoiceField(
        choices=SUMMARY_LENGTH_CHOICES,
        required=False,
        default="short",
    )
    draft_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    idempotency_key = serializers.CharField(
        required=False, allow_blank=True, default="", max_length=128
    )


class SummaryActionItemSerializer(serializers.Serializer):
    description = serializers.CharField()
    owner = serializers.CharField(allow_null=True)
    due_date = serializers.CharField(allow_null=True)
    status = serializers.CharField(allow_null=True)


class EmailSummarizationResultSerializer(serializers.Serializer):
    record_id = serializers.CharField()
    ai_request_id = serializers.CharField(allow_null=True)
    draft_id = serializers.CharField(allow_null=True)
    summary_format = serializers.CharField()
    summary_length = serializers.CharField()
    summary = serializers.CharField()
    summary_html = serializers.CharField()
    key_points = serializers.ListField(child=serializers.CharField())
    important_dates = serializers.ListField(child=serializers.CharField())
    people = serializers.ListField(child=serializers.CharField())
    decisions = serializers.ListField(child=serializers.CharField())
    action_items = SummaryActionItemSerializer(many=True)
    pending_questions = serializers.ListField(child=serializers.CharField())
    warnings = serializers.ListField(child=serializers.CharField())
    original_word_count = serializers.IntegerField()
    summary_word_count = serializers.IntegerField()
    summary_char_count = serializers.IntegerField()
    provider = serializers.CharField()
    model = serializers.CharField()
    prompt_name = serializers.CharField()
    prompt_version = serializers.CharField()
    duration_ms = serializers.IntegerField()
    usage_metadata = serializers.DictField()
    idempotent_replay = serializers.BooleanField()


class EmailTranslationRequestSerializer(serializers.Serializer):
    """Input serializer for POST /api/v1/ai/translate/."""

    email_content = serializers.CharField(
        min_length=PHASE12_MIN_EMAIL_CHARS,
        max_length=PHASE12_MAX_EMAIL_CHARS,
        trim_whitespace=True,
    )
    source_language = serializers.CharField(
        required=False,
        allow_blank=True,
        default="auto",
        max_length=64,
    )
    target_language = serializers.CharField(
        required=True,
        max_length=64,
    )
    translation_mode = serializers.ChoiceField(
        choices=TRANSLATION_MODE_CHOICES,
        required=False,
        default="natural",
    )
    additional_instructions = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        max_length=PHASE12_MAX_INSTRUCTIONS_CHARS,
    )
    preserve_formatting = serializers.BooleanField(required=False, default=True)
    preserve_names_and_terms = serializers.BooleanField(required=False, default=True)
    preserve_links_and_numbers = serializers.BooleanField(required=False, default=True)
    draft_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    idempotency_key = serializers.CharField(
        required=False, allow_blank=True, default="", max_length=128
    )


class EmailTranslationResultSerializer(serializers.Serializer):
    record_id = serializers.CharField()
    ai_request_id = serializers.CharField(allow_null=True)
    draft_id = serializers.CharField(allow_null=True)
    source_language = serializers.CharField()
    source_language_code = serializers.CharField()
    auto_detected = serializers.BooleanField()
    target_language = serializers.CharField()
    target_language_code = serializers.CharField()
    target_language_rtl = serializers.BooleanField()
    translation_mode = serializers.CharField()
    original_text = serializers.CharField()
    translated_text = serializers.CharField()
    translated_html = serializers.CharField()
    original_word_count = serializers.IntegerField()
    original_char_count = serializers.IntegerField()
    translated_word_count = serializers.IntegerField()
    translated_char_count = serializers.IntegerField()
    warnings = serializers.ListField(child=serializers.CharField())
    provider = serializers.CharField()
    model = serializers.CharField()
    prompt_name = serializers.CharField()
    prompt_version = serializers.CharField()
    duration_ms = serializers.IntegerField()
    usage_metadata = serializers.DictField()
    idempotent_replay = serializers.BooleanField()


class SubjectGenerationRequestSerializer(serializers.Serializer):
    """Input serializer for POST /api/v1/ai/subject/generate/."""

    email_body = serializers.CharField(
        min_length=PHASE12_MIN_EMAIL_CHARS,
        max_length=PHASE12_MAX_EMAIL_CHARS,
        trim_whitespace=True,
    )
    email_purpose = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        max_length=PHASE12_MAX_PURPOSE_CHARS,
    )
    category = serializers.ChoiceField(
        choices=SUBJECT_CATEGORY_CHOICES,
        required=False,
        default="general",
    )
    suggestion_count = serializers.IntegerField(
        min_value=SUBJECT_MIN_SUGGESTIONS,
        max_value=SUBJECT_MAX_SUGGESTIONS,
        required=False,
        default=4,
    )
    additional_instructions = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        max_length=PHASE12_MAX_INSTRUCTIONS_CHARS,
    )
    sender_name = serializers.CharField(
        required=False, allow_blank=True, default="", max_length=PHASE12_MAX_SHORT_FIELD_CHARS
    )
    sender_role = serializers.CharField(
        required=False, allow_blank=True, default="", max_length=PHASE12_MAX_SHORT_FIELD_CHARS
    )
    sender_organization = serializers.CharField(
        required=False, allow_blank=True, default="", max_length=PHASE12_MAX_SHORT_FIELD_CHARS
    )
    recipient_name = serializers.CharField(
        required=False, allow_blank=True, default="", max_length=PHASE12_MAX_SHORT_FIELD_CHARS
    )
    recipient_role = serializers.CharField(
        required=False, allow_blank=True, default="", max_length=PHASE12_MAX_SHORT_FIELD_CHARS
    )
    recipient_organization = serializers.CharField(
        required=False, allow_blank=True, default="", max_length=PHASE12_MAX_SHORT_FIELD_CHARS
    )
    relationship = serializers.CharField(
        required=False, allow_blank=True, default="", max_length=PHASE12_MAX_SHORT_FIELD_CHARS
    )
    alternative_angle = serializers.CharField(
        required=False, allow_blank=True, default="", max_length=240
    )
    draft_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    idempotency_key = serializers.CharField(
        required=False, allow_blank=True, default="", max_length=128
    )


class SubjectSuggestionSerializer(serializers.Serializer):
    index = serializers.IntegerField()
    text = serializers.CharField()
    reason = serializers.CharField()
    char_count = serializers.IntegerField()
    mobile_friendly = serializers.BooleanField()


class SubjectGenerationResultSerializer(serializers.Serializer):
    record_id = serializers.CharField()
    ai_request_id = serializers.CharField(allow_null=True)
    draft_id = serializers.CharField(allow_null=True)
    category = serializers.CharField()
    subjects = SubjectSuggestionSerializer(many=True)
    provider = serializers.CharField()
    model = serializers.CharField()
    prompt_name = serializers.CharField()
    prompt_version = serializers.CharField()
    duration_ms = serializers.IntegerField()
    usage_metadata = serializers.DictField()
    idempotent_replay = serializers.BooleanField()


class AIEmailIntelligenceRecordSerializer(serializers.ModelSerializer):
    """Read-only serializer for privacy-minimized Phase 12 user history metadata."""

    ai_request_id = serializers.UUIDField(read_only=True)
    draft_id = serializers.UUIDField(read_only=True)
    input_token_count = serializers.SerializerMethodField()
    output_token_count = serializers.SerializerMethodField()
    total_token_count = serializers.SerializerMethodField()
    request_duration_ms = serializers.SerializerMethodField()

    class Meta:
        model = AIEmailIntelligenceRecord
        fields = (
            "id",
            "ai_request_id",
            "draft_id",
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
            "input_token_count",
            "output_token_count",
            "total_token_count",
            "request_duration_ms",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields

    def get_input_token_count(self, obj):
        return obj.ai_request.input_token_count if obj.ai_request else None

    def get_output_token_count(self, obj):
        return obj.ai_request.output_token_count if obj.ai_request else None

    def get_total_token_count(self, obj):
        return obj.ai_request.total_token_count if obj.ai_request else None

    def get_request_duration_ms(self, obj):
        return obj.ai_request.request_duration_ms if obj.ai_request else None


