"""Phase 12 Email Summarization service built exclusively on Phase 9 AIService."""

from typing import Any, Dict, Optional

from django.core.cache import cache

from apps.ai_engine.constants import (
    PHASE12_IDEMPOTENCY_TTL_SECONDS,
    Phase12Operation,
)
from apps.ai_engine.models import AIRequest
from apps.ai_engine.services.ai_service import AIService
from apps.ai_engine.services.phase12_helpers import (
    count_words,
    normalize_summarization_result,
    validate_summarization_input,
)
from apps.ai_engine.services.smart_reply_service import (
    _idempotency_cache_key,
    _normalize_idempotency_key,
    persist_phase12_record,
    resolve_owned_draft,
)


class EmailSummarizationService:
    """Summarizes supplied email content into structured insights and action items via AIService."""

    def __init__(self, *, ai_service: Optional[AIService] = None):
        self.ai_service = ai_service or AIService()

    def summarize_email(
        self,
        *,
        user,
        payload: Dict[str, Any],
        idempotency_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        validated = validate_summarization_input(payload)
        normalized_idem_key = _normalize_idempotency_key(idempotency_key)
        operation = Phase12Operation.EMAIL_SUMMARIZE.value

        if normalized_idem_key:
            cached = cache.get(_idempotency_cache_key(user.id, operation, normalized_idem_key))
            if isinstance(cached, dict):
                return {**cached, "idempotent_replay": True}

        draft = resolve_owned_draft(user=user, draft_id=validated.get("draft_id"))
        original_word_count = count_words(validated["email_content"])

        ai_result = self.ai_service.execute_prompt(
            user=user,
            prompt_name="email_summarization",
            variables={
                "format_label": validated["format_label"],
                "format_guidance": validated["format_guidance"],
                "length_label": validated["length_label"],
                "length_guidance": validated["length_guidance"],
                "conversation_context": validated["conversation_context"]
                or "No additional conversation context provided.",
                "source_email": validated["email_content"],
            },
        )

        normalized = normalize_summarization_result(
            ai_result.parsed_json,
            summary_format=validated["summary_format"],
            summary_length=validated["summary_length"],
            original_word_count=original_word_count,
        )

        ai_request_id = ai_result.metadata.get("request_id")
        ai_request_obj = (
            AIRequest.objects.filter(id=ai_request_id, user=user).first()
            if ai_request_id
            else None
        )
        prompt_def = self.ai_service.prompt_manager.registry.get("email_summarization")

        record = persist_phase12_record(
            user=user,
            idempotency_key=normalized_idem_key,
            defaults={
                "ai_request": ai_request_obj,
                "draft": draft,
                "operation": operation,
                "subtype": validated["summary_format"],
                "secondary_option": validated["summary_length"],
                "result_count": max(1, len(normalized["action_items"])),
                "input_word_count": original_word_count,
                "output_word_count": normalized["summary_word_count"],
                "warnings_count": len(normalized["warnings"]),
                "missing_information_count": len(normalized["pending_questions"]),
                "personalization_fields_used": [],
                "prompt_name": prompt_def.name,
                "prompt_version": prompt_def.version,
                "model": ai_result.model,
            },
        )

        response_payload = {
            "record_id": str(record.id),
            "ai_request_id": str(ai_request_id) if ai_request_id else None,
            "draft_id": str(draft.id) if draft else None,
            **normalized,
            "provider": ai_result.provider,
            "model": ai_result.model,
            "prompt_name": prompt_def.name,
            "prompt_version": prompt_def.version,
            "duration_ms": ai_result.duration_ms,
            "usage_metadata": ai_result.usage.to_dict(),
            "idempotent_replay": False,
        }

        if normalized_idem_key:
            cache.set(
                _idempotency_cache_key(user.id, operation, normalized_idem_key),
                response_payload,
                timeout=PHASE12_IDEMPOTENCY_TTL_SECONDS,
            )

        return response_payload
