"""REST API views for MailGenius AI engine status, connectivity testing, usage, and admin config."""

from django.utils.dateparse import parse_date
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.views import APIView

from apps.ai_engine.constants import (
    AIFeatureCategory,
    AIRequestStatus,
    EMAIL_CATEGORY_MAP,
    EmailCategoryGroup,
    Phase12Operation,
    WritingOperation,
)
from apps.ai_engine.models import (
    AIEmailGenerationRecord,
    AIEmailIntelligenceRecord,
    AIRequest,
    AIUsage,
    AIWritingImprovementRecord,
)
from apps.ai_engine.permissions import CanUseAIEngine, CanViewAIAdminConfig
from apps.ai_engine.serializers import (
    AIAdminConfigSerializer,
    AIConnectionTestResultSerializer,
    AIEmailGenerationRecordSerializer,
    AIEmailIntelligenceRecordSerializer,
    AIRequestSerializer,
    AIStatusSerializer,
    AIUsageSerializer,
    AIWritingImprovementRecordSerializer,
    EmailGenerationRequestSerializer,
    EmailGenerationResultSerializer,
    EmailRegenerationRequestSerializer,
    EmailSummarizationRequestSerializer,
    EmailSummarizationResultSerializer,
    EmailTranslationRequestSerializer,
    EmailTranslationResultSerializer,
    SmartReplyRequestSerializer,
    SmartReplyResultSerializer,
    SubjectGenerationRequestSerializer,
    SubjectGenerationResultSerializer,
    WritingExpandRequestSerializer,
    WritingGrammarRequestSerializer,
    WritingImproveRequestSerializer,
    WritingImprovementResultSerializer,
    WritingRewriteRequestSerializer,
    WritingShortenRequestSerializer,
    WritingToneRequestSerializer,
)
from apps.ai_engine.services.ai_service import AIService
from apps.ai_engine.services.email_generation_service import EmailGenerationService
from apps.ai_engine.services.email_subject_service import EmailSubjectService
from apps.ai_engine.services.email_summarization_service import EmailSummarizationService
from apps.ai_engine.services.email_translation_service import EmailTranslationService
from apps.ai_engine.services.exceptions import AIEngineError
from apps.ai_engine.services.smart_reply_service import SmartReplyService
from apps.ai_engine.services.writing_improvement_service import WritingImprovementService
from apps.ai_engine.throttles import (
    AIGenerateThrottle,
    AIStatusThrottle,
    AITestConnectionThrottle,
    AIUsageThrottle,
)
from core.pagination import StandardResultsSetPagination
from core.responses import error_response, success_response


def _build_ai_service() -> AIService:
    """Factory hook allowing clean dependency override in tests."""
    return AIService()


def _build_email_generation_service() -> EmailGenerationService:
    """Factory hook for Phase 10 EmailGenerationService reusing AIService."""
    return EmailGenerationService(ai_service=_build_ai_service())


def _build_writing_improvement_service() -> WritingImprovementService:
    """Factory hook for Phase 11 WritingImprovementService reusing AIService."""
    return WritingImprovementService(ai_service=_build_ai_service())


def _build_smart_reply_service() -> SmartReplyService:
    """Factory hook for Phase 12 SmartReplyService reusing AIService."""
    return SmartReplyService(ai_service=_build_ai_service())


def _build_summarization_service() -> EmailSummarizationService:
    """Factory hook for Phase 12 EmailSummarizationService reusing AIService."""
    return EmailSummarizationService(ai_service=_build_ai_service())


def _build_translation_service() -> EmailTranslationService:
    """Factory hook for Phase 12 EmailTranslationService reusing AIService."""
    return EmailTranslationService(ai_service=_build_ai_service())


def _build_subject_service() -> EmailSubjectService:
    """Factory hook for Phase 12 EmailSubjectService reusing AIService."""
    return EmailSubjectService(ai_service=_build_ai_service())


def _ai_error_response(exc: AIEngineError):
    headers = {}
    if exc.retry_after_seconds is not None:
        headers["Retry-After"] = str(int(round(exc.retry_after_seconds)))
    return error_response(
        message=exc.message,
        errors=exc.to_safe_dict(),
        status_code=exc.http_status,
        headers=headers or None,
    )


class AIStatusView(APIView):
    """GET /api/v1/ai/status/ — Return server-side AI readiness without calling Gemini."""

    permission_classes = (CanUseAIEngine,)
    throttle_classes = (AIStatusThrottle,)

    @extend_schema(
        tags=["AI Engine"],
        summary="Get AI engine readiness and model configuration status",
        responses={200: AIStatusSerializer},
    )
    def get(self, request):
        service = _build_ai_service()
        status_payload = service.get_status(user=request.user)
        return success_response(
            message="AI engine status retrieved successfully.",
            data=status_payload,
        )


class AITestConnectionView(APIView):
    """POST /api/v1/ai/test-connection/ — Run a real, rate-limited Gemini connectivity test."""

    permission_classes = (CanUseAIEngine,)
    throttle_classes = (AITestConnectionThrottle,)

    @extend_schema(
        tags=["AI Engine"],
        summary="Execute a real server-side Gemini API connectivity test",
        request=None,
        responses={200: AIConnectionTestResultSerializer},
    )
    def post(self, request):
        service = _build_ai_service()
        try:
            result = service.test_connection(user=request.user)
        except AIEngineError as exc:
            return _ai_error_response(exc)

        return success_response(
            message="Gemini API connectivity verified successfully.",
            data=result,
            status_code=status.HTTP_200_OK,
        )


class AIUsageListView(APIView):
    """GET /api/v1/ai/usage/ — Paginated caller-owned daily AI usage records."""

    permission_classes = (CanUseAIEngine,)
    throttle_classes = (AIUsageThrottle,)

    @extend_schema(
        tags=["AI Engine"],
        summary="List daily AI usage records for the authenticated user",
        responses={200: AIUsageSerializer(many=True)},
    )
    def get(self, request):
        queryset = AIUsage.objects.filter(user=request.user).order_by(
            "-usage_date", "-updated_at"
        )

        feature = (request.query_params.get("feature") or "").strip()
        if feature:
            valid_features = {item.value for item in AIFeatureCategory}
            if feature not in valid_features:
                return error_response(
                    message="Invalid feature filter value.",
                    errors={"feature": ["Unsupported AI feature filter."]},
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            queryset = queryset.filter(feature=feature)

        model = (request.query_params.get("model") or "").strip()
        if model:
            queryset = queryset.filter(model=model)

        date_from_raw = (request.query_params.get("date_from") or "").strip()
        if date_from_raw:
            parsed_from = parse_date(date_from_raw)
            if parsed_from is None:
                return error_response(
                    message="Invalid date_from parameter. Use YYYY-MM-DD format.",
                    errors={"date_from": ["Invalid ISO date format."]},
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            queryset = queryset.filter(usage_date__gte=parsed_from)

        date_to_raw = (request.query_params.get("date_to") or "").strip()
        if date_to_raw:
            parsed_to = parse_date(date_to_raw)
            if parsed_to is None:
                return error_response(
                    message="Invalid date_to parameter. Use YYYY-MM-DD format.",
                    errors={"date_to": ["Invalid ISO date format."]},
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            queryset = queryset.filter(usage_date__lte=parsed_to)

        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        serializer = AIUsageSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)


class AIUsageSummaryView(APIView):
    """GET /api/v1/ai/usage/summary/ — Caller-owned real AI usage totals and limits."""

    permission_classes = (CanUseAIEngine,)
    throttle_classes = (AIUsageThrottle,)

    @extend_schema(
        tags=["AI Engine"],
        summary="Get aggregated AI usage summary and configured limits for the authenticated user",
    )
    def get(self, request):
        service = _build_ai_service()
        summary = service.usage_tracker.get_user_usage_summary(request.user)
        return success_response(
            message="AI usage summary retrieved successfully.",
            data=summary,
        )


class AIRequestHistoryListView(APIView):
    """GET /api/v1/ai/requests/ — Paginated caller-owned logical AI request history."""

    permission_classes = (CanUseAIEngine,)
    throttle_classes = (AIUsageThrottle,)

    @extend_schema(
        tags=["AI Engine"],
        summary="List recent AI request metadata records owned by the authenticated user",
        responses={200: AIRequestSerializer(many=True)},
    )
    def get(self, request):
        queryset = AIRequest.objects.filter(user=request.user).order_by("-created_at")

        feature = (request.query_params.get("feature") or "").strip()
        if feature:
            valid_features = {item.value for item in AIFeatureCategory}
            if feature not in valid_features:
                return error_response(
                    message="Invalid feature filter value.",
                    errors={"feature": ["Unsupported AI feature filter."]},
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            queryset = queryset.filter(feature=feature)

        status_filter = (request.query_params.get("status") or "").strip()
        if status_filter:
            valid_statuses = {item.value for item in AIRequestStatus}
            if status_filter not in valid_statuses:
                return error_response(
                    message="Invalid status filter value.",
                    errors={"status": ["Unsupported AI request status filter."]},
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            queryset = queryset.filter(request_status=status_filter)

        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        serializer = AIRequestSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)


class AIAdminConfigView(APIView):
    """GET /api/v1/ai/admin/config/ — Admin-only safe AI configuration diagnostics (no secrets)."""

    permission_classes = (CanUseAIEngine, CanViewAIAdminConfig)
    throttle_classes = (AIStatusThrottle,)
    allowed_roles = ("admin",)

    @extend_schema(
        tags=["AI Engine"],
        summary="Get safe non-secret AI engine configuration (admin only)",
        responses={200: AIAdminConfigSerializer},
    )
    def get(self, request):
        service = _build_ai_service()
        config_payload = service.get_admin_config()
        return success_response(
            message="AI engine configuration retrieved successfully.",
            data=config_payload,
        )


class AIEmailGenerateView(APIView):
    """POST /api/v1/ai/email/generate/ — Generate 1–3 personalized email body variations."""

    permission_classes = (CanUseAIEngine,)
    throttle_classes = (AIGenerateThrottle,)

    @extend_schema(
        tags=["AI Email Generation"],
        summary="Generate a personalized email body via Gemini (1–3 variations)",
        request=EmailGenerationRequestSerializer,
        responses={200: EmailGenerationResultSerializer},
    )
    def post(self, request):
        serializer = EmailGenerationRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response(
                message="Please check the email generation details and try again.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        idempotency_key = (
            request.headers.get("Idempotency-Key")
            or serializer.validated_data.get("idempotency_key")
            or ""
        )
        service = _build_email_generation_service()
        try:
            result = service.generate_email(
                user=request.user,
                payload=serializer.validated_data,
                idempotency_key=idempotency_key,
            )
        except AIEngineError as exc:
            return _ai_error_response(exc)

        return success_response(
            message="Email content generated successfully.",
            data=result,
            status_code=status.HTTP_200_OK,
        )


class AIEmailRegenerateView(APIView):
    """POST /api/v1/ai/email/regenerate/ — Regenerate a fresh email body alternative."""

    permission_classes = (CanUseAIEngine,)
    throttle_classes = (AIGenerateThrottle,)

    @extend_schema(
        tags=["AI Email Generation"],
        summary="Regenerate an alternative personalized email body via Gemini",
        request=EmailRegenerationRequestSerializer,
        responses={200: EmailGenerationResultSerializer},
    )
    def post(self, request):
        serializer = EmailRegenerationRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response(
                message="Please check the regeneration details and try again.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        idempotency_key = (
            request.headers.get("Idempotency-Key")
            or serializer.validated_data.get("idempotency_key")
            or ""
        )
        service = _build_email_generation_service()
        try:
            result = service.regenerate_email(
                user=request.user,
                payload=serializer.validated_data,
                idempotency_key=idempotency_key,
            )
        except AIEngineError as exc:
            return _ai_error_response(exc)

        return success_response(
            message="Alternative email content generated successfully.",
            data=result,
            status_code=status.HTTP_200_OK,
        )


class AIEmailGenerationHistoryListView(APIView):
    """GET /api/v1/ai/email/generation-history/ — Paginated user-scoped generation history."""

    permission_classes = (CanUseAIEngine,)
    throttle_classes = (AIUsageThrottle,)

    @extend_schema(
        tags=["AI Email Generation"],
        summary="List AI email generation metadata history for the authenticated user",
        responses={200: AIEmailGenerationRecordSerializer(many=True)},
    )
    def get(self, request):
        queryset = (
            AIEmailGenerationRecord.objects.filter(user=request.user)
            .select_related("ai_request")
            .order_by("-created_at")
        )

        category = (request.query_params.get("category") or "").strip().lower()
        if category:
            if category not in EMAIL_CATEGORY_MAP:
                return error_response(
                    message="Invalid category filter value.",
                    errors={"category": ["Unsupported email generation category."]},
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            queryset = queryset.filter(category=category)

        category_group = (request.query_params.get("category_group") or "").strip().lower()
        if category_group:
            valid_groups = {item.value for item in EmailCategoryGroup}
            if category_group not in valid_groups:
                return error_response(
                    message="Invalid category_group filter value.",
                    errors={"category_group": ["Unsupported email category group."]},
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            queryset = queryset.filter(category_group=category_group)

        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        serializer = AIEmailGenerationRecordSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)


class AIEmailGenerationHistoryDetailView(APIView):
    """GET /api/v1/ai/email/generation-history/<uuid:record_id>/ — Owner-only generation metadata."""

    permission_classes = (CanUseAIEngine,)
    throttle_classes = (AIUsageThrottle,)

    @extend_schema(
        tags=["AI Email Generation"],
        summary="Get a single AI email generation metadata record owned by the authenticated user",
        responses={200: AIEmailGenerationRecordSerializer},
    )
    def get(self, request, record_id):
        record = (
            AIEmailGenerationRecord.objects.filter(id=record_id, user=request.user)
            .select_related("ai_request")
            .first()
        )
        if record is None:
            return error_response(
                message="Email generation history record not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        serializer = AIEmailGenerationRecordSerializer(record)
        return success_response(
            message="Email generation record retrieved successfully.",
            data=serializer.data,
        )


# ---------------------------------------------------------------------------
# Phase 11 — AI Email Writing Improvement Toolkit Views
# ---------------------------------------------------------------------------


class _BaseWritingToolView(APIView):
    """Shared execution flow for Phase 11 writing improvement POST endpoints."""

    permission_classes = (CanUseAIEngine,)
    throttle_classes = (AIGenerateThrottle,)
    serializer_class = None
    service_method_name = ""
    success_message = "Email improved successfully."

    def _run_operation(self, request):
        serializer = self.serializer_class(data=request.data)
        if not serializer.is_valid():
            return error_response(
                message="Please check the writing tool input and try again.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        idempotency_key = (
            request.headers.get("Idempotency-Key")
            or serializer.validated_data.get("idempotency_key")
            or ""
        )
        service = _build_writing_improvement_service()
        method = getattr(service, self.service_method_name)
        try:
            result = method(
                user=request.user,
                payload=serializer.validated_data,
                idempotency_key=idempotency_key,
            )
        except AIEngineError as exc:
            return _ai_error_response(exc)

        return success_response(
            message=self.success_message,
            data=result,
            status_code=status.HTTP_200_OK,
        )


class AIWritingRewriteView(_BaseWritingToolView):
    """POST /api/v1/ai/writing/rewrite/ — Rewrite an email for a chosen objective."""

    serializer_class = WritingRewriteRequestSerializer
    service_method_name = "rewrite_email"
    success_message = "Email rewritten successfully."

    @extend_schema(
        tags=["AI Writing Toolkit"],
        summary="Rewrite email content according to a chosen objective",
        request=WritingRewriteRequestSerializer,
        responses={200: WritingImprovementResultSerializer},
    )
    def post(self, request):
        return self._run_operation(request)


class AIWritingGrammarView(_BaseWritingToolView):
    """POST /api/v1/ai/writing/grammar/ — Correct grammar, spelling, and punctuation."""

    serializer_class = WritingGrammarRequestSerializer
    service_method_name = "correct_grammar"
    success_message = "Grammar check completed successfully."

    @extend_schema(
        tags=["AI Writing Toolkit"],
        summary="Correct email grammar, spelling, punctuation, and clarity",
        request=WritingGrammarRequestSerializer,
        responses={200: WritingImprovementResultSerializer},
    )
    def post(self, request):
        return self._run_operation(request)


class AIWritingToneView(_BaseWritingToolView):
    """POST /api/v1/ai/writing/tone/ — Adjust email tone and intensity across 18 presets."""

    serializer_class = WritingToneRequestSerializer
    service_method_name = "adjust_tone"
    success_message = "Email tone adjusted successfully."

    @extend_schema(
        tags=["AI Writing Toolkit"],
        summary="Adjust email tone across 18 presets and 3 intensity levels",
        request=WritingToneRequestSerializer,
        responses={200: WritingImprovementResultSerializer},
    )
    def post(self, request):
        return self._run_operation(request)


class AIWritingShortenView(_BaseWritingToolView):
    """POST /api/v1/ai/writing/shorten/ — Intelligently shorten an email preserving facts."""

    serializer_class = WritingShortenRequestSerializer
    service_method_name = "shorten_email"
    success_message = "Email shortened successfully."

    @extend_schema(
        tags=["AI Writing Toolkit"],
        summary="Shorten email content while preserving key facts and tone",
        request=WritingShortenRequestSerializer,
        responses={200: WritingImprovementResultSerializer},
    )
    def post(self, request):
        return self._run_operation(request)


class AIWritingExpandView(_BaseWritingToolView):
    """POST /api/v1/ai/writing/expand/ — Expand email content without inventing facts."""

    serializer_class = WritingExpandRequestSerializer
    service_method_name = "expand_email"
    success_message = "Email expanded successfully."

    @extend_schema(
        tags=["AI Writing Toolkit"],
        summary="Expand email content naturally without fabricating facts",
        request=WritingExpandRequestSerializer,
        responses={200: WritingImprovementResultSerializer},
    )
    def post(self, request):
        return self._run_operation(request)


class AIWritingImproveView(_BaseWritingToolView):
    """POST /api/v1/ai/writing/improve/ — Apply targeted writing quality improvements."""

    serializer_class = WritingImproveRequestSerializer
    service_method_name = "improve_writing"
    success_message = "Email writing improved successfully."

    @extend_schema(
        tags=["AI Writing Toolkit"],
        summary="Improve professionalism, clarity, readability, simplicity, or sentence structure",
        request=WritingImproveRequestSerializer,
        responses={200: WritingImprovementResultSerializer},
    )
    def post(self, request):
        return self._run_operation(request)


class AIWritingHistoryListView(APIView):
    """GET /api/v1/ai/writing/history/ — Paginated user-scoped writing improvement metadata."""

    permission_classes = (CanUseAIEngine,)
    throttle_classes = (AIUsageThrottle,)

    @extend_schema(
        tags=["AI Writing Toolkit"],
        summary="List privacy-minimized AI writing improvement history for the authenticated user",
        responses={200: AIWritingImprovementRecordSerializer(many=True)},
    )
    def get(self, request):
        queryset = (
            AIWritingImprovementRecord.objects.filter(user=request.user)
            .select_related("ai_request")
            .order_by("-created_at")
        )

        operation = (request.query_params.get("operation") or "").strip().lower()
        if operation:
            valid_ops = {item.value for item in WritingOperation}
            if operation not in valid_ops:
                return error_response(
                    message="Invalid operation filter value.",
                    errors={"operation": ["Unsupported writing improvement operation."]},
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            queryset = queryset.filter(operation=operation)

        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        serializer = AIWritingImprovementRecordSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)


class AIWritingHistoryDetailView(APIView):
    """GET /api/v1/ai/writing/history/<uuid:record_id>/ — Owner-only writing metadata."""

    permission_classes = (CanUseAIEngine,)
    throttle_classes = (AIUsageThrottle,)

    @extend_schema(
        tags=["AI Writing Toolkit"],
        summary="Get a single writing improvement metadata record owned by the authenticated user",
        responses={200: AIWritingImprovementRecordSerializer},
    )
    def get(self, request, record_id):
        record = (
            AIWritingImprovementRecord.objects.filter(id=record_id, user=request.user)
            .select_related("ai_request")
            .first()
        )
        if record is None:
            return error_response(
                message="Writing improvement history record not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        serializer = AIWritingImprovementRecordSerializer(record)
        return success_response(
            message="Writing improvement record retrieved successfully.",
            data=serializer.data,
        )


# ---------------------------------------------------------------------------
# Phase 12 — Smart Reply, Summarization, Translation & Subject Generator
# ---------------------------------------------------------------------------


class _BasePhase12ToolView(APIView):
    """Shared authenticated, throttled execution flow for Phase 12 POST endpoints."""

    permission_classes = (CanUseAIEngine,)
    throttle_classes = (AIGenerateThrottle,)
    serializer_class = None
    success_message = "AI request completed successfully."

    def _get_service_callable(self):
        raise NotImplementedError

    def _run_operation(self, request):
        serializer = self.serializer_class(data=request.data)
        if not serializer.is_valid():
            return error_response(
                message="Please check the input fields and try again.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        idempotency_key = (
            request.headers.get("Idempotency-Key")
            or serializer.validated_data.get("idempotency_key")
            or ""
        )
        service_call = self._get_service_callable()
        try:
            result = service_call(
                user=request.user,
                payload=serializer.validated_data,
                idempotency_key=idempotency_key,
            )
        except AIEngineError as exc:
            return _ai_error_response(exc)

        return success_response(
            message=self.success_message,
            data=result,
            status_code=status.HTTP_200_OK,
        )


class AISmartReplyGenerateView(_BasePhase12ToolView):
    """POST /api/v1/ai/smart-reply/generate/ — Generate 1–3 context-aware replies."""

    serializer_class = SmartReplyRequestSerializer
    success_message = "Smart replies generated successfully."

    def _get_service_callable(self):
        return _build_smart_reply_service().generate_replies

    @extend_schema(
        tags=["AI Email Intelligence"],
        summary="Generate 1–3 context-aware Smart Reply variations for an email",
        request=SmartReplyRequestSerializer,
        responses={200: SmartReplyResultSerializer},
    )
    def post(self, request):
        return self._run_operation(request)


class AIEmailSummarizeView(_BasePhase12ToolView):
    """POST /api/v1/ai/summarize/ — Generate structured email summary and action items."""

    serializer_class = EmailSummarizationRequestSerializer
    success_message = "Email summarized successfully."

    def _get_service_callable(self):
        return _build_summarization_service().summarize_email

    @extend_schema(
        tags=["AI Email Intelligence"],
        summary="Summarize an email into structured insights, dates, decisions, and action items",
        request=EmailSummarizationRequestSerializer,
        responses={200: EmailSummarizationResultSerializer},
    )
    def post(self, request):
        return self._run_operation(request)


class AIEmailTranslateView(_BasePhase12ToolView):
    """POST /api/v1/ai/translate/ — Translate an email preserving facts and formatting."""

    serializer_class = EmailTranslationRequestSerializer
    success_message = "Email translated successfully."

    def _get_service_callable(self):
        return _build_translation_service().translate_email

    @extend_schema(
        tags=["AI Email Intelligence"],
        summary="Translate email content into a selected language with auto-detection support",
        request=EmailTranslationRequestSerializer,
        responses={200: EmailTranslationResultSerializer},
    )
    def post(self, request):
        return self._run_operation(request)


class AISubjectGenerateView(_BasePhase12ToolView):
    """POST /api/v1/ai/subject/generate/ — Generate 3–5 relevant subject-line suggestions."""

    serializer_class = SubjectGenerationRequestSerializer
    success_message = "Subject suggestions generated successfully."

    def _get_service_callable(self):
        return _build_subject_service().generate_subjects

    @extend_schema(
        tags=["AI Email Intelligence"],
        summary="Generate 3–5 concise, content-grounded email subject suggestions",
        request=SubjectGenerationRequestSerializer,
        responses={200: SubjectGenerationResultSerializer},
    )
    def post(self, request):
        return self._run_operation(request)


class AIPhase12HistoryListView(APIView):
    """GET /api/v1/ai/phase12/history/ — Paginated user-scoped Phase 12 metadata history."""

    permission_classes = (CanUseAIEngine,)
    throttle_classes = (AIUsageThrottle,)

    @extend_schema(
        tags=["AI Email Intelligence"],
        summary="List privacy-minimized Phase 12 AI activity metadata for the authenticated user",
        responses={200: AIEmailIntelligenceRecordSerializer(many=True)},
    )
    def get(self, request):
        queryset = (
            AIEmailIntelligenceRecord.objects.filter(user=request.user)
            .select_related("ai_request")
            .order_by("-created_at")
        )

        operation = (request.query_params.get("operation") or "").strip().lower()
        if operation:
            valid_ops = {item.value for item in Phase12Operation}
            if operation not in valid_ops:
                return error_response(
                    message="Invalid operation filter value.",
                    errors={"operation": ["Unsupported Phase 12 operation."]},
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            queryset = queryset.filter(operation=operation)

        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        serializer = AIEmailIntelligenceRecordSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)


class AIPhase12HistoryDetailView(APIView):
    """GET /api/v1/ai/phase12/history/<uuid:record_id>/ — Owner-only Phase 12 record detail."""

    permission_classes = (CanUseAIEngine,)
    throttle_classes = (AIUsageThrottle,)

    @extend_schema(
        tags=["AI Email Intelligence"],
        summary="Retrieve a single Phase 12 AI metadata record owned by the authenticated user",
        responses={200: AIEmailIntelligenceRecordSerializer},
    )
    def get(self, request, record_id):
        record = (
            AIEmailIntelligenceRecord.objects.filter(id=record_id, user=request.user)
            .select_related("ai_request")
            .first()
        )
        if record is None:
            return error_response(
                message="AI email intelligence record not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        serializer = AIEmailIntelligenceRecordSerializer(record)
        return success_response(
            message="AI email intelligence record retrieved successfully.",
            data=serializer.data,
        )


