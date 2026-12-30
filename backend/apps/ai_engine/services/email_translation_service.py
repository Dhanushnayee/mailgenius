"""Phase 12 Email Translation service built exclusively on Phase 9 AIService."""

from typing import Any, Dict, Optional

from django.core.cache import cache

from apps.ai_engine.constants import (
    PHASE12_IDEMPOTENCY_TTL_SECONDS,
    Phase12Operation,
)
from apps.ai_engine.models import AIRequest
from apps.ai_engine.services.ai_service import AIService
from apps.ai_engine.services.phase12_helpers import (
    normalize_translation_result,
    validate_translation_input,
)
from apps.ai_engine.services.smart_reply_service import (
    _idempotency_cache_key,
    _normalize_idempotency_key,
    persist_phase12_record,
    resolve_owned_draft,
)


class EmailTranslationService:
    """Translates email content accurately across 20 supported languages via AIService."""

    def __init__(self, *, ai_service: Optional[AIService] = None):
        self.ai_service = ai_service or AIService()

    def translate_email(
        self,
        *,
        user,
        payload: Dict[str, Any],
        idempotency_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        validated = validate_translation_input(payload)
        normalized_idem_key = _normalize_idempotency_key(idempotency_key)
        operation = Phase12Operation.EMAIL_TRANSLATE.value

        if normalized_idem_key:
            cached = cache.get(_idempotency_cache_key(user.id, operation, normalized_idem_key))
            if isinstance(cached, dict):
                return {**cached, "idempotent_replay": True}

        draft = resolve_owned_draft(user=user, draft_id=validated.get("draft_id"))

        ai_result = self.ai_service.execute_prompt(
            user=user,
            prompt_name="email_translation",
            variables={
                "source_language_directive": validated["source_language_directive"],
                "target_language_name": validated["target_language_name"],
                "target_language_code": validated["target_language_code"],
                "mode_label": validated["mode_label"],
                "mode_guidance": validated["mode_guidance"],
                "preservation_preferences": validated["preservation_preferences"],
                "additional_instructions": validated["additional_instructions"] or "None.",
                "source_email": validated["email_content"],
            },
        )

        normalized = normalize_translation_result(
            ai_result.parsed_json,
            requested_source_code=validated["source_language_code"],
            requested_source_name=validated["source_language_name"],
            target_language_code=validated["target_language_code"],
            target_language_name=validated["target_language_name"],
            target_language_rtl=validated["target_language_rtl"],
            translation_mode=validated["translation_mode"],
            original_text=validated["email_content"],
        )

        ai_request_id = ai_result.metadata.get("request_id")
        ai_request_obj = (
            AIRequest.objects.filter(id=ai_request_id, user=user).first()
            if ai_request_id
            else None
        )
        prompt_def = self.ai_service.prompt_manager.registry.get("email_translation")

        record = persist_phase12_record(
            user=user,
            idempotency_key=normalized_idem_key,
            defaults={
                "ai_request": ai_request_obj,
                "draft": draft,
                "operation": operation,
                "subtype": validated["translation_mode"],
                "secondary_option": "auto_detect" if normalized["auto_detected"] else "explicit_source",
                "source_language": normalized["source_language"][:48],
                "target_language": normalized["target_language"][:48],
                "result_count": 1,
                "input_word_count": normalized["original_word_count"],
                "output_word_count": normalized["translated_word_count"],
                "warnings_count": len(normalized["warnings"]),
                "missing_information_count": 0,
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
