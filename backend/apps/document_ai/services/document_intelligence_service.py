"""Document Intelligence AI services: summarization, grounded Q&A, extraction, and comparison."""

from typing import Any, Dict, List, Optional

from django.conf import settings

from apps.accounts.constants import AuditAction
from apps.accounts.services.audit_service import record_audit_event
from apps.ai_engine.services.ai_service import AIService
from apps.document_ai.chunking import (
    compute_deterministic_text_diff,
    retrieve_relevant_chunks,
    sample_document_for_budget,
)
from apps.document_ai.constants import (
    DOCUMENT_SUMMARY_STYLE_MAP,
    DocumentOperationType,
    ProcessingStatus,
)
from apps.document_ai.exceptions import ExtractionError, FileValidationError, ResourceNotFoundError
from apps.document_ai.helpers import (
    build_cache_key,
    neutralize_prompt_boundaries,
    normalize_document_comparison,
    normalize_document_extraction,
    normalize_document_qa_answer,
    normalize_document_summary,
)
from apps.document_ai.models import AIDocument, DocumentAIInteraction, DocumentChunk


def _get_ready_document(*, user, document_id, label: str = "Document") -> AIDocument:
    try:
        doc = AIDocument.objects.get(id=document_id, user=user)
    except AIDocument.DoesNotExist as exc:
        raise ResourceNotFoundError(f"{label} not found.") from exc
    if doc.processing_status != ProcessingStatus.COMPLETED.value or not doc.extracted_text.strip():
        raise ExtractionError(
            doc.safe_error_message
            or f"{label} does not contain completed extracted text (status: {doc.processing_status}).",
            code=doc.error_code or "extraction_incomplete",
        )
    return doc


def _prompt_budget() -> int:
    return int(getattr(settings, "DOCUMENT_AI_PROMPT_CHAR_BUDGET", 14000))


class DocumentSummaryService:
    """Multi-style grounded document summarization using Phase 9 AIService."""

    def __init__(self, *, ai_service: Optional[AIService] = None):
        self.ai_service = ai_service or AIService()

    def summarize(
        self,
        *,
        user,
        document_id,
        style: str = "short",
        force_refresh: bool = False,
        request_meta: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        doc = _get_ready_document(user=user, document_id=document_id)
        style_key = (style or "short").strip().lower()
        style_meta = DOCUMENT_SUMMARY_STYLE_MAP.get(style_key)
        if style_meta is None:
            raise FileValidationError(
                f"Unsupported summary style '{style_key}'. Allowed: {', '.join(DOCUMENT_SUMMARY_STYLE_MAP)}."
            )

        cache_key = build_cache_key("document_summarize", "1.0.0", doc.checksum, style_key)
        if not force_refresh:
            cached = (
                DocumentAIInteraction.objects.filter(
                    user=user,
                    document=doc,
                    operation_type=DocumentOperationType.SUMMARIZE.value,
                    cache_key=cache_key,
                )
                .order_by("-created_at")
                .first()
            )
            if cached is not None:
                return {"interaction": cached, "result": cached.result_payload, "cached": True}

        chunks = list(DocumentChunk.objects.filter(document=doc, user=user).order_by("chunk_index"))
        sampled = sample_document_for_budget(
            chunks, fallback_text=doc.extracted_text, max_chars=min(_prompt_budget(), 12000)
        )
        safe_content = neutralize_prompt_boundaries(sampled["text"])
        ai_result = self.ai_service.execute_prompt(
            user=user,
            prompt_name="document_summarize",
            variables={
                "document_title": neutralize_prompt_boundaries(doc.title, max_chars=200),
                "summary_style_label": style_meta["label"],
                "summary_style_guidance": style_meta["guidance"],
                "coverage_note": sampled["coverage_note"],
                "document_content": safe_content,
            },
        )
        normalized = normalize_document_summary(
            ai_result.parsed_json,
            style=style_key,
            coverage_note=sampled["coverage_note"],
        )
        interaction = DocumentAIInteraction.objects.create(
            user=user,
            document=doc,
            operation_type=DocumentOperationType.SUMMARIZE.value,
            prompt_version="1.0.0",
            model_used=ai_result.model,
            cache_key=cache_key,
            safe_request_metadata={"style": style_key},
            result_payload=normalized,
            result_metadata={
                "is_sampled": sampled["is_sampled"],
                "included_chunks": sampled["included_chunks"],
                "total_chunks": sampled["total_chunks"],
            },
            ai_request_id=ai_result.metadata.get("request_id", ""),
        )
        meta = request_meta or {}
        record_audit_event(
            user=user,
            action=AuditAction.DOCUMENT_SUMMARIZED.value,
            ip_address=meta.get("ip_address"),
            user_agent=meta.get("user_agent", ""),
            metadata={"document_id": str(doc.id), "style": style_key, "model_used": ai_result.model},
        )
        return {"interaction": interaction, "result": normalized, "cached": False}


class DocumentQuestionService:
    """Strictly grounded single-document Q&A with chunk retrieval and page/section citations."""

    def __init__(self, *, ai_service: Optional[AIService] = None):
        self.ai_service = ai_service or AIService()

    def ask_question(
        self,
        *,
        user,
        document_id,
        question: str,
        request_meta: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        doc = _get_ready_document(user=user, document_id=document_id)
        clean_q = neutralize_prompt_boundaries(question, max_chars=1000)
        if len(clean_q) < 3:
            raise FileValidationError("Question must be at least 3 characters long.")

        top_k = int(getattr(settings, "DOCUMENT_AI_QA_TOP_K", 6))
        # STRICT single-document, single-owner chunk query — never leaks other docs!
        chunks = list(DocumentChunk.objects.filter(document=doc, user=user).order_by("chunk_index"))
        retrieved = retrieve_relevant_chunks(
            clean_q,
            chunks,
            top_k=top_k,
            max_total_chars=min(_prompt_budget() - 1800, 10500),
        )
        if not retrieved:
            retrieved = [
                {
                    "chunk_index": 0,
                    "page_number": 1,
                    "section_title": "Document",
                    "content": doc.extracted_text[:8000],
                    "score": 0.0,
                }
            ]

        formatted_blocks = []
        valid_indices = set()
        for item in retrieved:
            c_idx = item["chunk_index"]
            valid_indices.add(c_idx)
            p_label = f"Page {item['page_number']}" if item["page_number"] else "Page unknown"
            s_label = item["section_title"] or "Section"
            safe_chunk = neutralize_prompt_boundaries(item["content"])
            formatted_blocks.append(f"[Chunk {c_idx} | {p_label} | {s_label}]\n{safe_chunk}")

        ai_result = self.ai_service.execute_prompt(
            user=user,
            prompt_name="document_qa",
            variables={
                "document_title": neutralize_prompt_boundaries(doc.title, max_chars=200),
                "question": clean_q,
                "document_content": "\n\n".join(formatted_blocks),
            },
        )
        normalized = normalize_document_qa_answer(
            ai_result.parsed_json,
            valid_chunk_indices=valid_indices,
        )
        normalized["question"] = clean_q
        normalized["retrieved_chunk_count"] = len(retrieved)

        interaction = DocumentAIInteraction.objects.create(
            user=user,
            document=doc,
            operation_type=DocumentOperationType.ASK.value,
            prompt_version="1.0.0",
            model_used=ai_result.model,
            safe_request_metadata={"question_length": len(clean_q), "retrieved_chunks": sorted(valid_indices)},
            result_payload=normalized,
            result_metadata={"found_in_document": normalized["found_in_document"]},
            ai_request_id=ai_result.metadata.get("request_id", ""),
        )
        meta = request_meta or {}
        record_audit_event(
            user=user,
            action=AuditAction.DOCUMENT_QUESTION_ASKED.value,
            ip_address=meta.get("ip_address"),
            user_agent=meta.get("user_agent", ""),
            metadata={
                "document_id": str(doc.id),
                "found_in_document": normalized["found_in_document"],
                "retrieved_chunks": len(retrieved),
            },
        )
        return {"interaction": interaction, "result": normalized}


class DocumentStructuredExtractionService:
    """Structured entity, action-item, deadline, clause, and custom-field extraction."""

    def __init__(self, *, ai_service: Optional[AIService] = None):
        self.ai_service = ai_service or AIService()

    def extract_structured(
        self,
        *,
        user,
        document_id,
        custom_fields: Optional[List[str]] = None,
        force_refresh: bool = False,
        request_meta: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        doc = _get_ready_document(user=user, document_id=document_id)
        cleaned_fields = []
        seen = set()
        for raw_f in (custom_fields or [])[:20]:
            f_name = neutralize_prompt_boundaries(str(raw_f), max_chars=80)
            if f_name and f_name.lower() not in seen:
                seen.add(f_name.lower())
                cleaned_fields.append(f_name)

        cache_key = build_cache_key("document_extract", "1.0.0", doc.checksum, sorted(f.lower() for f in cleaned_fields))
        if not force_refresh:
            cached = (
                DocumentAIInteraction.objects.filter(
                    user=user,
                    document=doc,
                    operation_type=DocumentOperationType.EXTRACT.value,
                    cache_key=cache_key,
                )
                .order_by("-created_at")
                .first()
            )
            if cached is not None:
                return {"interaction": cached, "result": cached.result_payload, "cached": True}

        chunks = list(DocumentChunk.objects.filter(document=doc, user=user).order_by("chunk_index"))
        sampled = sample_document_for_budget(
            chunks, fallback_text=doc.extracted_text, max_chars=min(_prompt_budget(), 12000)
        )
        custom_block = (
            "Extract these additional user-requested fields under `custom_fields` (use null if absent): "
            + ", ".join(cleaned_fields)
            if cleaned_fields
            else "No custom fields requested; return `{}` for `custom_fields`."
        )
        ai_result = self.ai_service.execute_prompt(
            user=user,
            prompt_name="document_extract",
            variables={
                "document_title": neutralize_prompt_boundaries(doc.title, max_chars=200),
                "custom_fields_block": custom_block,
                "document_content": neutralize_prompt_boundaries(sampled["text"]),
            },
        )
        normalized = normalize_document_extraction(
            ai_result.parsed_json,
            requested_custom_fields=cleaned_fields,
        )
        normalized["coverage_note"] = sampled["coverage_note"]

        interaction = DocumentAIInteraction.objects.create(
            user=user,
            document=doc,
            operation_type=DocumentOperationType.EXTRACT.value,
            prompt_version="1.0.0",
            model_used=ai_result.model,
            cache_key=cache_key,
            safe_request_metadata={"custom_field_count": len(cleaned_fields)},
            result_payload=normalized,
            result_metadata={"is_sampled": sampled["is_sampled"]},
            ai_request_id=ai_result.metadata.get("request_id", ""),
        )
        meta = request_meta or {}
        record_audit_event(
            user=user,
            action=AuditAction.DOCUMENT_EXTRACTED.value,
            ip_address=meta.get("ip_address"),
            user_agent=meta.get("user_agent", ""),
            metadata={"document_id": str(doc.id), "custom_fields": len(cleaned_fields)},
        )
        return {"interaction": interaction, "result": normalized, "cached": False}


class DocumentComparisonService:
    """Two-document textual comparison combining deterministic diff and Gemini analysis."""

    def __init__(self, *, ai_service: Optional[AIService] = None):
        self.ai_service = ai_service or AIService()

    def compare_documents(
        self,
        *,
        user,
        document_a_id,
        document_b_id,
        force_refresh: bool = False,
        request_meta: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        if str(document_a_id) == str(document_b_id):
            raise FileValidationError("Select two distinct documents to compare.")

        doc_a = _get_ready_document(user=user, document_id=document_a_id, label="Document A")
        doc_b = _get_ready_document(user=user, document_id=document_b_id, label="Document B")

        cache_key = build_cache_key("document_compare", "1.0.0", doc_a.checksum, doc_b.checksum)
        if not force_refresh:
            cached = (
                DocumentAIInteraction.objects.filter(
                    user=user,
                    document=doc_a,
                    secondary_document=doc_b,
                    operation_type=DocumentOperationType.COMPARE.value,
                    cache_key=cache_key,
                )
                .order_by("-created_at")
                .first()
            )
            if cached is not None:
                return {"interaction": cached, "result": cached.result_payload, "cached": True}

        diff_stats = compute_deterministic_text_diff(doc_a.extracted_text, doc_b.extracted_text)
        per_doc_budget = max(2500, min(6000, (_prompt_budget() - 1500) // 2))
        chunks_a = list(DocumentChunk.objects.filter(document=doc_a, user=user).order_by("chunk_index"))
        chunks_b = list(DocumentChunk.objects.filter(document=doc_b, user=user).order_by("chunk_index"))
        samp_a = sample_document_for_budget(chunks_a, fallback_text=doc_a.extracted_text, max_chars=per_doc_budget)
        samp_b = sample_document_for_budget(chunks_b, fallback_text=doc_b.extracted_text, max_chars=per_doc_budget)

        ai_result = self.ai_service.execute_prompt(
            user=user,
            prompt_name="document_compare",
            variables={
                "doc_a_title": neutralize_prompt_boundaries(doc_a.title, max_chars=200),
                "doc_a_content": neutralize_prompt_boundaries(samp_a["text"]),
                "doc_b_title": neutralize_prompt_boundaries(doc_b.title, max_chars=200),
                "doc_b_content": neutralize_prompt_boundaries(samp_b["text"]),
            },
        )
        normalized = normalize_document_comparison(ai_result.parsed_json, diff_stats=diff_stats)
        normalized["document_a"] = {"id": str(doc_a.id), "title": doc_a.title, "coverage_note": samp_a["coverage_note"]}
        normalized["document_b"] = {"id": str(doc_b.id), "title": doc_b.title, "coverage_note": samp_b["coverage_note"]}

        interaction = DocumentAIInteraction.objects.create(
            user=user,
            document=doc_a,
            secondary_document=doc_b,
            operation_type=DocumentOperationType.COMPARE.value,
            prompt_version="1.0.0",
            model_used=ai_result.model,
            cache_key=cache_key,
            safe_request_metadata={"secondary_document_id": str(doc_b.id)},
            result_payload=normalized,
            result_metadata={
                "lexical_similarity_percent": diff_stats["lexical_similarity_percent"],
                "is_sampled": samp_a["is_sampled"] or samp_b["is_sampled"],
            },
            ai_request_id=ai_result.metadata.get("request_id", ""),
        )
        meta = request_meta or {}
        record_audit_event(
            user=user,
            action=AuditAction.DOCUMENT_COMPARED.value,
            ip_address=meta.get("ip_address"),
            user_agent=meta.get("user_agent", ""),
            metadata={"document_a_id": str(doc_a.id), "document_b_id": str(doc_b.id)},
        )
        return {"interaction": interaction, "result": normalized, "cached": False}
