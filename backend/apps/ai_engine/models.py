"""PostgreSQL models for AI request auditing, daily usage aggregation, and prompt registry."""

from django.conf import settings
from django.db import models

from apps.ai_engine.constants import (
    AIFeatureCategory,
    AIProviderName,
    AIRequestStatus,
    CommunicationStyle,
    EMAIL_CATEGORY_CHOICES,
    EmailCategoryGroup,
    Phase12Operation,
    WritingOperation,
)
from core.models import BaseModel


class AIRequest(BaseModel):
    """Metadata record for a single logical AI request owned by a user.

    Privacy & security guarantees:
    - Never stores API keys, Authorization headers, or raw provider credentials.
    - Does not store raw user prompts or raw email contents by default.
    - Token count fields are nullable so missing provider telemetry stays NULL (never fabricated 0).
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="ai_requests",
    )
    provider = models.CharField(
        max_length=32,
        choices=AIProviderName.choices(),
        default=AIProviderName.GEMINI.value,
        db_index=True,
    )
    model = models.CharField(max_length=120, db_index=True)
    feature = models.CharField(
        max_length=64,
        choices=AIFeatureCategory.choices(),
        default=AIFeatureCategory.CORE_GENERATION.value,
        db_index=True,
    )
    request_status = models.CharField(
        max_length=32,
        choices=AIRequestStatus.choices(),
        default=AIRequestStatus.PENDING.value,
        db_index=True,
    )
    prompt_name = models.CharField(max_length=120, blank=True, default="")
    prompt_version = models.CharField(max_length=32, blank=True, default="")
    input_token_count = models.PositiveIntegerField(null=True, blank=True)
    output_token_count = models.PositiveIntegerField(null=True, blank=True)
    total_token_count = models.PositiveIntegerField(null=True, blank=True)
    request_duration_ms = models.PositiveIntegerField(null=True, blank=True)
    error_code = models.CharField(max_length=64, blank=True, default="")
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "ai_engine_request"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "-created_at"], name="idx_ai_req_user_created"),
            models.Index(
                fields=["user", "feature", "-created_at"],
                name="idx_ai_req_user_feat_cr",
            ),
            models.Index(
                fields=["user", "request_status", "-created_at"],
                name="idx_ai_req_user_stat_cr",
            ),
            models.Index(
                fields=["provider", "model", "-created_at"],
                name="idx_ai_req_prov_mod_cr",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    request_status__in=[item.value for item in AIRequestStatus]
                ),
                name="ck_ai_request_valid_status",
            ),
        ]

    def __str__(self):
        return f"AIRequest({self.provider}/{self.model} {self.feature} {self.request_status})"


class AIUsage(BaseModel):
    """Daily aggregated AI request & token rollup per user, provider, model, and feature.

    Token totals remain NULL until at least one request for that bucket reports real
    provider token usage metadata, preventing fabricated zero-token reporting.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="ai_usage_records",
    )
    provider = models.CharField(
        max_length=32,
        choices=AIProviderName.choices(),
        default=AIProviderName.GEMINI.value,
    )
    model = models.CharField(max_length=120)
    feature = models.CharField(
        max_length=64,
        choices=AIFeatureCategory.choices(),
        default=AIFeatureCategory.CORE_GENERATION.value,
    )
    usage_date = models.DateField(db_index=True)
    request_count = models.PositiveIntegerField(default=0)
    successful_request_count = models.PositiveIntegerField(default=0)
    failed_request_count = models.PositiveIntegerField(default=0)
    input_tokens = models.PositiveBigIntegerField(null=True, blank=True)
    output_tokens = models.PositiveBigIntegerField(null=True, blank=True)
    total_tokens = models.PositiveBigIntegerField(null=True, blank=True)

    class Meta:
        db_table = "ai_engine_usage"
        ordering = ["-usage_date", "-updated_at"]
        indexes = [
            models.Index(fields=["user", "-usage_date"], name="idx_ai_usage_user_date"),
            models.Index(
                fields=["usage_date", "provider", "model"],
                name="idx_ai_usage_date_prov_mod",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "provider", "model", "feature", "usage_date"],
                name="uq_ai_usage_user_dim_date",
            ),
        ]

    def __str__(self):
        return f"AIUsage({self.usage_date} {self.feature} req={self.request_count})"


class AIPromptTemplate(BaseModel):
    """Optional database-backed versioned prompt template registry for future AI modules."""

    name = models.CharField(max_length=120)
    category = models.CharField(
        max_length=64,
        choices=AIFeatureCategory.choices(),
        default=AIFeatureCategory.CORE_GENERATION.value,
        db_index=True,
    )
    version = models.CharField(max_length=32, default="1.0.0")
    system_instruction = models.TextField(blank=True, default="")
    template_content = models.TextField()
    required_variables = models.JSONField(default=list, blank=True)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        db_table = "ai_engine_prompt_template"
        ordering = ["name", "-version"]
        indexes = [
            models.Index(
                fields=["category", "is_active"],
                name="idx_ai_prompt_cat_active",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["name", "version"],
                name="uq_ai_prompt_name_version",
            ),
        ]

    def __str__(self):
        return f"AIPromptTemplate({self.name} v{self.version})"


class AIEmailGenerationRecord(BaseModel):
    """Privacy-minimized user-scoped record of a Phase 10 AI email generation event.

    Security & privacy guarantees:
    - Strictly isolated per user (`user=request.user`).
    - Stores metadata (category, style, variation count, prompt version, model,
      list of personalization field names used) rather than full generated email bodies.
    - Links optionally to `emails.EmailDraft` with `SET_NULL` so deleting a draft
      never breaks or cascades-deletes generation history.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="ai_email_generations",
    )
    ai_request = models.ForeignKey(
        AIRequest,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="email_generations",
    )
    draft = models.ForeignKey(
        "emails.EmailDraft",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ai_email_generations",
    )
    parent_record = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="regenerations",
    )
    category = models.CharField(
        max_length=64,
        choices=EMAIL_CATEGORY_CHOICES,
        default="general",
        db_index=True,
    )
    category_group = models.CharField(
        max_length=32,
        choices=EmailCategoryGroup.choices(),
        default=EmailCategoryGroup.GENERAL.value,
        db_index=True,
    )
    communication_style = models.CharField(
        max_length=24,
        choices=CommunicationStyle.choices(),
        default=CommunicationStyle.PROFESSIONAL.value,
    )
    variation_count = models.PositiveSmallIntegerField(default=1)
    is_regeneration = models.BooleanField(default=False, db_index=True)
    prompt_name = models.CharField(max_length=120, blank=True, default="")
    prompt_version = models.CharField(max_length=32, blank=True, default="")
    model = models.CharField(max_length=120, blank=True, default="")
    purpose_summary = models.CharField(max_length=200, blank=True, default="")
    personalization_fields_used = models.JSONField(default=list, blank=True)
    missing_information_count = models.PositiveSmallIntegerField(default=0)
    idempotency_key = models.CharField(max_length=128, blank=True, default="", db_index=True)

    class Meta:
        db_table = "ai_engine_email_generation"
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["user", "-created_at"],
                name="idx_ai_egen_user_created",
            ),
            models.Index(
                fields=["user", "category", "-created_at"],
                name="idx_ai_egen_user_cat_cr",
            ),
            models.Index(
                fields=["user", "category_group", "-created_at"],
                name="idx_ai_egen_user_grp_cr",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(variation_count__gte=1, variation_count__lte=3),
                name="ck_ai_egen_variation_range",
            ),
            models.UniqueConstraint(
                fields=["user", "idempotency_key"],
                condition=~models.Q(idempotency_key=""),
                name="uq_ai_egen_user_idempotency",
            ),
        ]

    def __str__(self):
        return f"AIEmailGenerationRecord({self.category} {self.communication_style} x{self.variation_count})"


class AIWritingImprovementRecord(BaseModel):
    """Privacy-minimized user-scoped metadata record for Phase 11 writing improvements.

    Security & privacy guarantees:
    - Strictly isolated per user (`user=request.user`).
    - Persists operation metadata and counts ONLY — never stores full original or
      improved email bodies in PostgreSQL.
    - Links optionally to `emails.EmailDraft` with `SET_NULL` so deleting a draft
      never cascades or breaks user writing history.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="ai_writing_improvements",
    )
    ai_request = models.ForeignKey(
        AIRequest,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="writing_improvements",
    )
    draft = models.ForeignKey(
        "emails.EmailDraft",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ai_writing_improvements",
    )
    operation = models.CharField(
        max_length=48,
        choices=WritingOperation.choices(),
        db_index=True,
    )
    selected_mode = models.CharField(max_length=64, blank=True, default="")
    selected_tone = models.CharField(max_length=48, blank=True, default="")
    tone_intensity = models.CharField(max_length=24, blank=True, default="")
    original_word_count = models.PositiveIntegerField(default=0)
    improved_word_count = models.PositiveIntegerField(default=0)
    original_char_count = models.PositiveIntegerField(default=0)
    improved_char_count = models.PositiveIntegerField(default=0)
    changes_count = models.PositiveSmallIntegerField(default=0)
    warnings_count = models.PositiveSmallIntegerField(default=0)
    missing_information_count = models.PositiveSmallIntegerField(default=0)
    prompt_name = models.CharField(max_length=120, blank=True, default="")
    prompt_version = models.CharField(max_length=32, blank=True, default="")
    model = models.CharField(max_length=120, blank=True, default="")
    idempotency_key = models.CharField(max_length=128, blank=True, default="", db_index=True)

    class Meta:
        db_table = "ai_engine_writing_improvement"
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["user", "-created_at"],
                name="idx_ai_writ_user_created",
            ),
            models.Index(
                fields=["user", "operation", "-created_at"],
                name="idx_ai_writ_user_op_cr",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "idempotency_key"],
                condition=~models.Q(idempotency_key=""),
                name="uq_ai_writ_user_idempotency",
            ),
        ]

    def __str__(self):
        return f"AIWritingImprovementRecord({self.operation} {self.selected_mode or self.selected_tone})"


class AIEmailIntelligenceRecord(BaseModel):
    """Privacy-minimized user-scoped metadata record for Phase 12 AI intelligence features.

    Covers Smart Reply, Email Summarization, Email Translation, and Subject Generation.

    Security & privacy guarantees:
    - Strictly isolated per user (`user=request.user`).
    - Persists operation metadata, language/option choices, and counts ONLY — NEVER stores
      full source email content, generated replies, summaries, or translations.
    - Links optionally to `emails.EmailDraft` with `SET_NULL` so deleting a draft never
      cascades or breaks AI activity metadata.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="ai_intelligence_records",
    )
    ai_request = models.ForeignKey(
        AIRequest,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="intelligence_records",
    )
    draft = models.ForeignKey(
        "emails.EmailDraft",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ai_intelligence_records",
    )
    operation = models.CharField(
        max_length=48,
        choices=Phase12Operation.choices(),
        db_index=True,
    )
    subtype = models.CharField(max_length=64, blank=True, default="")
    secondary_option = models.CharField(max_length=64, blank=True, default="")
    source_language = models.CharField(max_length=48, blank=True, default="")
    target_language = models.CharField(max_length=48, blank=True, default="")
    result_count = models.PositiveSmallIntegerField(default=1)
    input_word_count = models.PositiveIntegerField(default=0)
    output_word_count = models.PositiveIntegerField(default=0)
    warnings_count = models.PositiveSmallIntegerField(default=0)
    missing_information_count = models.PositiveSmallIntegerField(default=0)
    personalization_fields_used = models.JSONField(default=list, blank=True)
    prompt_name = models.CharField(max_length=120, blank=True, default="")
    prompt_version = models.CharField(max_length=32, blank=True, default="")
    model = models.CharField(max_length=120, blank=True, default="")
    idempotency_key = models.CharField(max_length=128, blank=True, default="", db_index=True)

    class Meta:
        db_table = "ai_engine_intelligence_record"
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["user", "-created_at"],
                name="idx_ai_p12_user_created",
            ),
            models.Index(
                fields=["user", "operation", "-created_at"],
                name="idx_ai_p12_user_op_cr",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "idempotency_key"],
                condition=~models.Q(idempotency_key=""),
                name="uq_ai_p12_user_idempotency",
            ),
        ]

    def __str__(self):
        return f"AIEmailIntelligenceRecord({self.operation} {self.subtype or self.target_language})"


