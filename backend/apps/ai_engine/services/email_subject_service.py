"""Phase 12 AI Subject Generator service built exclusively on Phase 9 AIService."""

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
    normalize_subject_result,
    validate_subject_generation_input,
)
from apps.ai_engine.services.smart_reply_service import (
    _idempotency_cache_key,
    _normalize_idempotency_key,
    persist_phase12_record,
    resolve_owned_draft,
)


class EmailSubjectService:
    """Generates 3–5 honest, content-grounded email subject suggestions via AIService."""

    def __init__(self, *, ai_service: Optional[AIService] = None):
        self.ai_service = ai_service or AIService()

    def generate_subjects(
        self,
        *,
        user,
        payload: Dict[str, Any],
        idempotency_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        validated = validate_subject_generation_input(payload)
        normalized_idem_key = _normalize_idempotency_key(idempotency_key)
        operation = Phase12Operation.SUBJECT_GENERATION.value

        if normalized_idem_key:
            cached = cache.get(_idempotency_cache_key(user.id, operation, normalized_idem_key))
            if isinstance(cached, dict):
                return {**cached, "idempotent_replay": True}

        draft = resolve_owned_draft(user=user, draft_id=validated.get("draft_id"))

        regeneration_directive = (
            f"Alternative Subject Angle Requested: {validated['alternative_angle']}"
            if validated["alternative_angle"]
            else ""
        )

        ai_result = self.ai_service.execute_prompt(
            user=user,
            prompt_name="email_subject",
            variables={
                "suggestion_count": str(validated["suggestion_count"]),
                "category_label": validated["category_label"],
                "category_guidance": validated["category_guidance"],
                "email_purpose": validated["email_purpose"] or "Inferred directly from the email body.",
                "personalization_block": validated["personalization_block"],
                "additional_instructions": validated["additional_instructions"] or "None.",
                "regeneration_directive": regeneration_directive,
                "source_email": validated["email_body"],
            },
        )

        normalized = normalize_subject_result(
            ai_result.parsed_json,
            expected_count=validated["suggestion_count"],
            category=validated["category"],
        )

        ai_request_id = ai_result.metadata.get("request_id")
        ai_request_obj = (
            AIRequest.objects.filter(id=ai_request_id, user=user).first()
            if ai_request_id
            else None
        )
        prompt_def = self.ai_service.prompt_manager.registry.get("email_subject")

        output_words = sum(count_words(item["text"]) for item in normalized["subjects"])
        record = persist_phase12_record(
            user=user,
            idempotency_key=normalized_idem_key,
            defaults={
                "ai_request": ai_request_obj,
                "draft": draft,
                "operation": operation,
                "subtype": validated["category"],
                "secondary_option": f"{len(normalized['subjects'])}_subjects",
                "result_count": len(normalized["subjects"]),
                "input_word_count": count_words(validated["email_body"]),
                "output_word_count": output_words,
                "warnings_count": 0,
                "missing_information_count": 0,
                "personalization_fields_used": validated["personalization_keys"],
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
