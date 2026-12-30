"""Versioned REST API views for Phase 17: Resume AI, Document Intelligence & Voice-to-Email."""

from datetime import date

from django.db.models import Count
from django.http import HttpResponse
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.negotiation import DefaultContentNegotiation
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.views import APIView

from apps.ai_engine.permissions import CanUseAIEngine
from apps.ai_engine.services.exceptions import AIEngineError
from apps.document_ai.constants import ATS_ESTIMATE_DISCLAIMER, DOCUMENT_SUMMARY_STYLES
from apps.document_ai.exceptions import DocumentAIError
from apps.document_ai.models import AIDocument, DocumentAIInteraction, ResumeDocument
from apps.document_ai.serializers import (
    AIDocumentDetailSerializer,
    AIDocumentSummarySerializer,
    DocumentAIInteractionSerializer,
    DocumentAskRequestSerializer,
    DocumentCompareRequestSerializer,
    DocumentExtractRequestSerializer,
    DocumentSummarizeRequestSerializer,
    DocumentUpdateRequestSerializer,
    DocumentUploadRequestSerializer,
    ResumeAnalysisSerializer,
    ResumeAnalyzeRequestSerializer,
    ResumeDocumentDetailSerializer,
    ResumeDocumentSummarySerializer,
    ResumeImproveRequestSerializer,
    ResumeJobMatchRequestSerializer,
    ResumeParseRequestSerializer,
    ResumeUpdateRequestSerializer,
    ResumeUploadRequestSerializer,
    VoiceEmailGenerateRequestSerializer,
    VoiceTranscribeRequestSerializer,
)
from apps.document_ai.services.document_extraction_service import DocumentExtractionService
from apps.document_ai.services.document_intelligence_service import (
    DocumentComparisonService,
    DocumentQuestionService,
    DocumentStructuredExtractionService,
    DocumentSummaryService,
)
from apps.document_ai.services.resume_analysis_service import ResumeAnalysisService
from apps.document_ai.services.resume_parser_service import ResumeParserService
from apps.document_ai.services.voice_service import (
    VoiceEmailDraftService,
    VoiceTranscriptionService,
)
from apps.document_ai.throttles import (
    DocumentAIThrottle,
    DocumentUploadThrottle,
    ResumeAIThrottle,
    ResumeUploadThrottle,
    VoiceAIThrottle,
)
from core.responses import error_response, success_response


def _extract_request_meta(request) -> dict:
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    ip_address = forwarded.split(",")[0].strip() if forwarded else request.META.get("REMOTE_ADDR")
    return {
        "ip_address": ip_address or None,
        "user_agent": (request.META.get("HTTP_USER_AGENT", "") or "")[:512],
    }


def _handle_domain_error(exc: Exception):
    if isinstance(exc, DocumentAIError):
        return error_response(
            message=exc.message,
            errors={"code": exc.code, "details": exc.details},
            status_code=exc.http_status,
        )
    if isinstance(exc, AIEngineError):
        return error_response(
            message=exc.message,
            errors={"code": exc.code, "retryable": exc.retryable},
            status_code=exc.http_status,
        )
    raise exc


def _parse_iso_date(raw: str):
    if not raw:
        return None
    try:
        return date.fromisoformat(raw.strip())
    except ValueError:
        return None


# ---------------------------------------------------------------------------
# Module A — Resume AI Views
# ---------------------------------------------------------------------------


class ResumeUploadView(APIView):
    permission_classes = [CanUseAIEngine]
    parser_classes = [MultiPartParser, FormParser]
    throttle_classes = [ResumeUploadThrottle]

    @extend_schema(tags=["Resume AI"], summary="Upload and extract a resume (PDF, DOCX, TXT)")
    def post(self, request):
        serializer = ResumeUploadRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response("Invalid resume upload request.", errors=serializer.errors)
        data = serializer.validated_data
        try:
            outcome = ResumeParserService().upload_resume(
                user=request.user,
                uploaded_file=data["file"],
                title=data.get("title", ""),
                parent_resume_id=data.get("parent_resume_id"),
                retention_days=data.get("retention_days"),
                request_meta=_extract_request_meta(request),
            )
        except (DocumentAIError, AIEngineError) as exc:
            return _handle_domain_error(exc)

        return success_response(
            data={
                "resume": ResumeDocumentDetailSerializer(outcome["resume"]).data,
                "duplicate_warning": outcome["duplicate_warning"],
            },
            message="Resume uploaded and processed.",
            status_code=status.HTTP_201_CREATED,
        )


class ResumeListView(APIView):
    permission_classes = [CanUseAIEngine]

    @extend_schema(tags=["Resume AI"], summary="List authenticated user's uploaded resumes")
    def get(self, request):
        qs = (
            ResumeDocument.objects.filter(user=request.user)
            .annotate(annotated_analysis_count=Count("analyses"))
            .order_by("-uploaded_at")
        )
        items = list(qs[:100])
        return success_response(
            data={
                "count": len(items),
                "resumes": ResumeDocumentSummarySerializer(items, many=True).data,
                "ats_disclaimer": ATS_ESTIMATE_DISCLAIMER,
            },
            message="Resumes retrieved successfully.",
        )


class ResumeDetailView(APIView):
    permission_classes = [CanUseAIEngine]
    parser_classes = [JSONParser]

    @extend_schema(tags=["Resume AI"], summary="Get details and extracted content for one resume")
    def get(self, request, resume_id):
        try:
            resume = ResumeParserService().get_owned_resume(user=request.user, resume_id=resume_id)
        except DocumentAIError as exc:
            return _handle_domain_error(exc)

        recent_analyses = list(resume.analyses.order_by("-analysis_version")[:10])
        return success_response(
            data={
                "resume": ResumeDocumentDetailSerializer(resume).data,
                "recent_analyses": ResumeAnalysisSerializer(recent_analyses, many=True).data,
                "ats_disclaimer": ATS_ESTIMATE_DISCLAIMER,
            },
            message="Resume details retrieved successfully.",
        )

    @extend_schema(tags=["Resume AI"], summary="Rename a resume or save user-edited profile corrections")
    def patch(self, request, resume_id):
        serializer = ResumeUpdateRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response("Invalid resume update payload.", errors=serializer.errors)
        data = serializer.validated_data
        try:
            resume = ResumeParserService().update_resume(
                user=request.user,
                resume_id=resume_id,
                title=data.get("title"),
                user_corrected_data=data.get("user_corrected_data"),
                retention_days=data.get("retention_days"),
                request_meta=_extract_request_meta(request),
            )
        except DocumentAIError as exc:
            return _handle_domain_error(exc)
        return success_response(
            data={"resume": ResumeDocumentDetailSerializer(resume).data},
            message="Resume updated successfully.",
        )

    @extend_schema(tags=["Resume AI"], summary="Delete a resume, its analyses, and private stored file")
    def delete(self, request, resume_id):
        try:
            ResumeParserService().delete_resume(
                user=request.user,
                resume_id=resume_id,
                request_meta=_extract_request_meta(request),
            )
        except DocumentAIError as exc:
            return _handle_domain_error(exc)
        return success_response(data={"deleted": True}, message="Resume deleted permanently.")


class ResumeParseView(APIView):
    permission_classes = [CanUseAIEngine]
    throttle_classes = [ResumeAIThrottle]

    @extend_schema(tags=["Resume AI"], summary="Run structured factual profile parsing via Gemini AI")
    def post(self, request, resume_id):
        serializer = ResumeParseRequestSerializer(data=request.data or {})
        if not serializer.is_valid():
            return error_response("Invalid parse request.", errors=serializer.errors)
        try:
            outcome = ResumeParserService().parse_structured_profile(
                user=request.user,
                resume_id=resume_id,
                force_refresh=serializer.validated_data["force_refresh"],
                request_meta=_extract_request_meta(request),
            )
        except (DocumentAIError, AIEngineError) as exc:
            return _handle_domain_error(exc)
        return success_response(
            data={
                "resume": ResumeDocumentDetailSerializer(outcome["resume"]).data,
                "structured_data": outcome["structured_data"],
                "cached": outcome["cached"],
                "model_used": outcome["model_used"],
                "prompt_version": outcome["prompt_version"],
            },
            message="Resume structured profile parsed.",
        )


class ResumeAnalyzeView(APIView):
    permission_classes = [CanUseAIEngine]
    throttle_classes = [ResumeAIThrottle]

    @extend_schema(tags=["Resume AI"], summary="Run quality and application-estimated ATS analysis")
    def post(self, request, resume_id):
        serializer = ResumeAnalyzeRequestSerializer(data=request.data or {})
        if not serializer.is_valid():
            return error_response("Invalid analysis request.", errors=serializer.errors)
        data = serializer.validated_data
        try:
            outcome = ResumeAnalysisService().analyze_resume(
                user=request.user,
                resume_id=resume_id,
                target_role=data.get("target_role", ""),
                force_refresh=data.get("force_refresh", False),
                request_meta=_extract_request_meta(request),
            )
        except (DocumentAIError, AIEngineError) as exc:
            return _handle_domain_error(exc)
        return success_response(
            data={
                "analysis": ResumeAnalysisSerializer(outcome["analysis"]).data,
                "cached": outcome["cached"],
            },
            message="Resume analysis completed.",
        )


class ResumeJobMatchView(APIView):
    permission_classes = [CanUseAIEngine]
    throttle_classes = [ResumeAIThrottle]

    @extend_schema(tags=["Resume AI"], summary="Match resume honestly against a supplied job description")
    def post(self, request, resume_id):
        serializer = ResumeJobMatchRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response("Invalid job match request.", errors=serializer.errors)
        data = serializer.validated_data
        try:
            outcome = ResumeAnalysisService().match_job_description(
                user=request.user,
                resume_id=resume_id,
                job_title=data.get("job_title", ""),
                job_description=data["job_description"],
                force_refresh=data.get("force_refresh", False),
                request_meta=_extract_request_meta(request),
            )
        except (DocumentAIError, AIEngineError) as exc:
            return _handle_domain_error(exc)
        return success_response(
            data={
                "analysis": ResumeAnalysisSerializer(outcome["analysis"]).data,
                "cached": outcome["cached"],
            },
            message="Job description match analysis completed.",
        )


class ResumeImproveView(APIView):
    permission_classes = [CanUseAIEngine]
    throttle_classes = [ResumeAIThrottle]

    @extend_schema(tags=["Resume AI"], summary="Generate non-destructive resume improvement suggestions")
    def post(self, request, resume_id):
        serializer = ResumeImproveRequestSerializer(data=request.data or {})
        if not serializer.is_valid():
            return error_response("Invalid improvement request.", errors=serializer.errors)
        data = serializer.validated_data
        try:
            outcome = ResumeAnalysisService().generate_improvements(
                user=request.user,
                resume_id=resume_id,
                focus_area=data.get("focus_area", "overall"),
                target_role=data.get("target_role", ""),
                job_description=data.get("job_description", ""),
                additional_instructions=data.get("additional_instructions", ""),
                request_meta=_extract_request_meta(request),
            )
        except (DocumentAIError, AIEngineError) as exc:
            return _handle_domain_error(exc)
        return success_response(
            data={
                "analysis": ResumeAnalysisSerializer(outcome["analysis"]).data,
                "improvements": outcome["improvements"],
            },
            message="Resume improvement suggestions generated.",
        )


class ResumeHistoryView(APIView):
    permission_classes = [CanUseAIEngine]

    @extend_schema(tags=["Resume AI"], summary="List non-destructive analysis version history for a resume")
    def get(self, request, resume_id):
        analysis_type = (request.query_params.get("analysis_type") or "").strip() or None
        try:
            items = ResumeAnalysisService().list_history(
                user=request.user,
                resume_id=resume_id,
                analysis_type=analysis_type,
            )
        except DocumentAIError as exc:
            return _handle_domain_error(exc)
        return success_response(
            data={
                "count": len(items),
                "history": ResumeAnalysisSerializer(items, many=True).data,
            },
            message="Resume analysis history retrieved.",
        )


class ResumeCompareView(APIView):
    permission_classes = [CanUseAIEngine]

    @extend_schema(tags=["Resume AI"], summary="Compare two resume documents or two analysis versions")
    def get(self, request, resume_id):
        other_resume_id = (request.query_params.get("other_resume_id") or "").strip() or None
        version_a_id = (request.query_params.get("version_a_id") or "").strip() or None
        version_b_id = (request.query_params.get("version_b_id") or "").strip() or None
        try:
            comparison = ResumeAnalysisService().compare_resumes(
                user=request.user,
                resume_id=resume_id,
                other_resume_id=other_resume_id,
                version_a_id=version_a_id,
                version_b_id=version_b_id,
            )
        except DocumentAIError as exc:
            return _handle_domain_error(exc)
        return success_response(data={"comparison": comparison}, message="Resume comparison generated.")


class _ExportFormatContentNegotiation(DefaultContentNegotiation):
    """Allow ?format=markdown|json on ResumeExportView without DRF URL_FORMAT_OVERRIDE 404."""

    def filter_renderers(self, renderers, format):
        matched = [renderer for renderer in renderers if renderer.format == format]
        if matched:
            return matched
        json_renderers = [renderer for renderer in renderers if renderer.format == "json"]
        return json_renderers or renderers


class ResumeExportView(APIView):
    permission_classes = [CanUseAIEngine]
    content_negotiation_class = _ExportFormatContentNegotiation

    @extend_schema(tags=["Resume AI"], summary="Export a structured resume analysis report (JSON or Markdown)")
    def get(self, request, resume_id):
        export_format = (request.query_params.get("format") or "markdown").strip().lower()
        analysis_id = (request.query_params.get("analysis_id") or "").strip() or None
        download = (request.query_params.get("download") or "").lower() in ("1", "true", "yes")
        try:
            exported = ResumeAnalysisService().export_report(
                user=request.user,
                resume_id=resume_id,
                analysis_id=analysis_id,
                export_format=export_format,
            )
        except DocumentAIError as exc:
            return _handle_domain_error(exc)

        if download and exported["format"] == "markdown":
            resp = HttpResponse(exported["content"], content_type="text/markdown; charset=utf-8")
            resp["Content-Disposition"] = f'attachment; filename="{exported["filename"]}"'
            resp["X-Content-Type-Options"] = "nosniff"
            return resp

        return success_response(data=exported, message="Resume report exported.")


# ---------------------------------------------------------------------------
# Module B — Document Intelligence Views
# ---------------------------------------------------------------------------


class DocumentUploadView(APIView):
    permission_classes = [CanUseAIEngine]
    parser_classes = [MultiPartParser, FormParser]
    throttle_classes = [DocumentUploadThrottle]

    @extend_schema(tags=["Document AI"], summary="Upload and extract a document (PDF, DOCX, TXT, CSV, XLSX)")
    def post(self, request):
        serializer = DocumentUploadRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response("Invalid document upload request.", errors=serializer.errors)
        data = serializer.validated_data
        try:
            outcome = DocumentExtractionService().upload_document(
                user=request.user,
                uploaded_file=data["file"],
                title=data.get("title", ""),
                retention_days=data.get("retention_days"),
                request_meta=_extract_request_meta(request),
            )
        except (DocumentAIError, AIEngineError) as exc:
            return _handle_domain_error(exc)

        return success_response(
            data={
                "document": AIDocumentDetailSerializer(outcome["document"]).data,
                "duplicate_warning": outcome["duplicate_warning"],
            },
            message="Document uploaded and processed.",
            status_code=status.HTTP_201_CREATED,
        )


class DocumentListView(APIView):
    permission_classes = [CanUseAIEngine]

    @extend_schema(tags=["Document AI"], summary="List authenticated user's uploaded documents")
    def get(self, request):
        page = request.query_params.get("page", 1)
        page_size = request.query_params.get("page_size", 20)
        doc_type = request.query_params.get("document_type", "")
        status_filter = request.query_params.get("status", "")
        result = DocumentExtractionService().search_documents(
            user=request.user,
            document_type=doc_type,
            status_filter=status_filter,
            page=int(page) if str(page).isdigit() else 1,
            page_size=int(page_size) if str(page_size).isdigit() else 20,
        )
        return success_response(
            data={
                "count": result["count"],
                "page": result["page"],
                "page_size": result["page_size"],
                "has_next": result["has_next"],
                "documents": [
                    AIDocumentSummarySerializer(item["document"]).data for item in result["results"]
                ],
                "summary_styles": [{"id": s["id"], "label": s["label"]} for s in DOCUMENT_SUMMARY_STYLES],
            },
            message="Documents retrieved successfully.",
        )


class DocumentSearchView(APIView):
    permission_classes = [CanUseAIEngine]

    @extend_schema(tags=["Document AI"], summary="Server-side search across user's uploaded documents")
    def get(self, request):
        query = request.query_params.get("q", "")
        doc_type = request.query_params.get("document_type", "")
        status_filter = request.query_params.get("status", "")
        date_from = _parse_iso_date(request.query_params.get("date_from", ""))
        date_to = _parse_iso_date(request.query_params.get("date_to", ""))
        page = request.query_params.get("page", 1)
        page_size = request.query_params.get("page_size", 20)

        result = DocumentExtractionService().search_documents(
            user=request.user,
            query=query,
            document_type=doc_type,
            status_filter=status_filter,
            date_from=date_from,
            date_to=date_to,
            page=int(page) if str(page).isdigit() else 1,
            page_size=int(page_size) if str(page_size).isdigit() else 20,
        )
        return success_response(
            data={
                "count": result["count"],
                "page": result["page"],
                "page_size": result["page_size"],
                "has_next": result["has_next"],
                "query": query.strip(),
                "results": [
                    {
                        **AIDocumentSummarySerializer(item["document"]).data,
                        "snippet": item["snippet"],
                    }
                    for item in result["results"]
                ],
            },
            message="Document search completed.",
        )


class DocumentDetailView(APIView):
    permission_classes = [CanUseAIEngine]

    @extend_schema(tags=["Document AI"], summary="Get document details, extracted text, and recent interactions")
    def get(self, request, document_id):
        try:
            doc = DocumentExtractionService().get_owned_document(
                user=request.user, document_id=document_id
            )
        except DocumentAIError as exc:
            return _handle_domain_error(exc)

        interactions = list(
            DocumentAIInteraction.objects.filter(user=request.user, document=doc).order_by("-created_at")[:25]
        )
        return success_response(
            data={
                "document": AIDocumentDetailSerializer(doc).data,
                "interactions": DocumentAIInteractionSerializer(interactions, many=True).data,
            },
            message="Document details retrieved.",
        )

    @extend_schema(tags=["Document AI"], summary="Update document title or retention window")
    def patch(self, request, document_id):
        serializer = DocumentUpdateRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response("Invalid document update payload.", errors=serializer.errors)
        data = serializer.validated_data
        try:
            doc = DocumentExtractionService().update_document(
                user=request.user,
                document_id=document_id,
                title=data.get("title"),
                retention_days=data.get("retention_days"),
                request_meta=_extract_request_meta(request),
            )
        except DocumentAIError as exc:
            return _handle_domain_error(exc)
        return success_response(
            data={"document": AIDocumentDetailSerializer(doc).data},
            message="Document updated successfully.",
        )

    @extend_schema(tags=["Document AI"], summary="Delete document, chunks, interactions, and private file")
    def delete(self, request, document_id):
        try:
            DocumentExtractionService().delete_document(
                user=request.user,
                document_id=document_id,
                request_meta=_extract_request_meta(request),
            )
        except DocumentAIError as exc:
            return _handle_domain_error(exc)
        return success_response(data={"deleted": True}, message="Document deleted permanently.")


class DocumentStatusView(APIView):
    permission_classes = [CanUseAIEngine]

    @extend_schema(tags=["Document AI"], summary="Get processing and extraction status for a document")
    def get(self, request, document_id):
        try:
            doc = DocumentExtractionService().get_owned_document(
                user=request.user, document_id=document_id
            )
        except DocumentAIError as exc:
            return _handle_domain_error(exc)
        return success_response(
            data={
                "id": str(doc.id),
                "processing_status": doc.processing_status,
                "page_count": doc.page_count,
                "chunk_count": doc.chunk_count,
                "extracted_text_length": doc.extracted_text_length,
                "ocr_required": doc.processing_status == "ocr_required",
                "extraction_warnings": doc.extraction_warnings,
                "error_code": doc.error_code,
                "safe_error_message": doc.safe_error_message,
                "processed_at": doc.processed_at.isoformat() if doc.processed_at else None,
            },
            message="Document status retrieved.",
        )


class DocumentSummarizeView(APIView):
    permission_classes = [CanUseAIEngine]
    throttle_classes = [DocumentAIThrottle]

    @extend_schema(tags=["Document AI"], summary="Summarize a processed document in one of 6 styles")
    def post(self, request, document_id):
        serializer = DocumentSummarizeRequestSerializer(data=request.data or {})
        if not serializer.is_valid():
            return error_response("Invalid summarization request.", errors=serializer.errors)
        data = serializer.validated_data
        try:
            outcome = DocumentSummaryService().summarize(
                user=request.user,
                document_id=document_id,
                style=data["style"],
                force_refresh=data["force_refresh"],
                request_meta=_extract_request_meta(request),
            )
        except (DocumentAIError, AIEngineError) as exc:
            return _handle_domain_error(exc)
        return success_response(
            data={
                "summary": outcome["result"],
                "interaction": DocumentAIInteractionSerializer(outcome["interaction"]).data,
                "cached": outcome["cached"],
            },
            message="Document summarized successfully.",
        )


class DocumentAskView(APIView):
    permission_classes = [CanUseAIEngine]
    throttle_classes = [DocumentAIThrottle]

    @extend_schema(tags=["Document AI"], summary="Ask a grounded question scoped strictly to one document")
    def post(self, request, document_id):
        serializer = DocumentAskRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response("Invalid question payload.", errors=serializer.errors)
        try:
            outcome = DocumentQuestionService().ask_question(
                user=request.user,
                document_id=document_id,
                question=serializer.validated_data["question"],
                request_meta=_extract_request_meta(request),
            )
        except (DocumentAIError, AIEngineError) as exc:
            return _handle_domain_error(exc)
        return success_response(
            data={
                "answer": outcome["result"],
                "interaction": DocumentAIInteractionSerializer(outcome["interaction"]).data,
            },
            message="Document question answered.",
        )


class DocumentExtractView(APIView):
    permission_classes = [CanUseAIEngine]
    throttle_classes = [DocumentAIThrottle]

    @extend_schema(tags=["Document AI"], summary="Extract structured fields and custom entities from a document")
    def post(self, request, document_id):
        serializer = DocumentExtractRequestSerializer(data=request.data or {})
        if not serializer.is_valid():
            return error_response("Invalid extraction request.", errors=serializer.errors)
        data = serializer.validated_data
        try:
            outcome = DocumentStructuredExtractionService().extract_structured(
                user=request.user,
                document_id=document_id,
                custom_fields=data.get("custom_fields", []),
                force_refresh=data.get("force_refresh", False),
                request_meta=_extract_request_meta(request),
            )
        except (DocumentAIError, AIEngineError) as exc:
            return _handle_domain_error(exc)
        return success_response(
            data={
                "extraction": outcome["result"],
                "interaction": DocumentAIInteractionSerializer(outcome["interaction"]).data,
                "cached": outcome["cached"],
            },
            message="Structured data extracted.",
        )


class DocumentCompareView(APIView):
    permission_classes = [CanUseAIEngine]
    throttle_classes = [DocumentAIThrottle]

    @extend_schema(tags=["Document AI"], summary="Compare two user-owned documents textually (non-legal)")
    def post(self, request):
        serializer = DocumentCompareRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response("Invalid comparison request.", errors=serializer.errors)
        data = serializer.validated_data
        try:
            outcome = DocumentComparisonService().compare_documents(
                user=request.user,
                document_a_id=data["document_a_id"],
                document_b_id=data["document_b_id"],
                force_refresh=data.get("force_refresh", False),
                request_meta=_extract_request_meta(request),
            )
        except (DocumentAIError, AIEngineError) as exc:
            return _handle_domain_error(exc)
        return success_response(
            data={
                "comparison": outcome["result"],
                "interaction": DocumentAIInteractionSerializer(outcome["interaction"]).data,
                "cached": outcome["cached"],
            },
            message="Documents compared successfully.",
        )


# ---------------------------------------------------------------------------
# Module C — Voice-to-Email Views
# ---------------------------------------------------------------------------


class VoiceLanguagesView(APIView):
    permission_classes = [CanUseAIEngine]

    @extend_schema(tags=["Voice-to-Email"], summary="List supported speech languages, options, and server capability")
    def get(self, request):
        payload = VoiceTranscriptionService().get_capabilities_and_languages()
        return success_response(data=payload, message="Voice capabilities retrieved.")


class VoiceTranscribeView(APIView):
    permission_classes = [CanUseAIEngine]
    parser_classes = [MultiPartParser, FormParser]
    throttle_classes = [VoiceAIThrottle]

    @extend_schema(tags=["Voice-to-Email"], summary="Optional server-side audio transcription via Gemini (no audio stored)")
    def post(self, request):
        serializer = VoiceTranscribeRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response("Invalid audio transcription request.", errors=serializer.errors)
        data = serializer.validated_data
        try:
            outcome = VoiceTranscriptionService().transcribe_audio_upload(
                user=request.user,
                uploaded_file=data["audio"],
                language_code=data.get("language_code", "en-US"),
                duration_seconds=data.get("duration_seconds"),
                request_meta=_extract_request_meta(request),
            )
        except (DocumentAIError, AIEngineError) as exc:
            return _handle_domain_error(exc)
        return success_response(data=outcome, message="Audio transcribed successfully.")


class VoiceEmailGenerateView(APIView):
    permission_classes = [CanUseAIEngine]
    throttle_classes = [VoiceAIThrottle]

    @extend_schema(tags=["Voice-to-Email"], summary="Generate an editable email draft from a reviewed voice transcript")
    def post(self, request):
        serializer = VoiceEmailGenerateRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response("Invalid voice email generation request.", errors=serializer.errors)
        data = serializer.validated_data
        try:
            draft = VoiceEmailDraftService().generate_email_from_transcript(
                user=request.user,
                transcript=data["transcript"],
                purpose=data.get("purpose", "professional"),
                tone=data.get("tone", "professional"),
                formality=data.get("formality", "balanced"),
                length=data.get("length", "medium"),
                language_code=data.get("language_code", "en-US"),
                recipient_context=data.get("recipient_context", ""),
                additional_instructions=data.get("additional_instructions", ""),
                include_subject=data.get("include_subject", True),
                request_meta=_extract_request_meta(request),
            )
        except (DocumentAIError, AIEngineError) as exc:
            return _handle_domain_error(exc)
        return success_response(
            data={"draft": draft},
            message="Email draft generated from transcript. Review before inserting into Compose.",
        )
