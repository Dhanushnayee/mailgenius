"""Phase 12 Smart Reply service built exclusively on Phase 9 AIService."""

import hashlib
from typing import Any, Dict, Optional

from django.core.cache import cache
from django.db import IntegrityError

from apps.ai_engine.constants import (
    AIErrorCode,
    PHASE12_IDEMPOTENCY_TTL_SECONDS,
    Phase12Operation,
)
from apps.ai_engine.models import AIEmailIntelligenceRecord, AIRequest
from apps.ai_engine.services.ai_service import AIService
from apps.ai_engine.services.exceptions import AIValidationError
from apps.ai_engine.services.phase12_helpers import (
    count_words,
    normalize_smart_reply_result,
    validate_smart_reply_input,
)
from apps.emails.models import EmailDraft


def _normalize_idempotency_key(raw_key: Optional[str]) -> str:
    cleaned = str(raw_key or "").strip()
    if not cleaned:
        return ""
    if len(cleaned) > 128:
        return hashlib.sha256(cleaned.encode("utf-8")).hexdigest()
    return cleaned


def _idempotency_cache_key(user_id: Any, operation: str, idempotency_key: str) -> str:
    digest = hashlib.sha256(f"{user_id}:{operation}:{idempotency_key}".encode("utf-8")).hexdigest()
    return f"mailgenius:ai_p12:idem:{digest}"


def resolve_owned_draft(*, user, draft_id: Optional[Any]) -> Optional[EmailDraft]:
    """Validate that an optional draft_id belongs strictly to the authenticated user."""
    if not draft_id:
        return None
    draft = EmailDraft.objects.filter(id=draft_id, user=user).first()
    if draft is None:
        raise AIValidationError(
            "The referenced email draft could not be found.",
            code=AIErrorCode.INVALID_INPUT.value,
            details={"field": "draft_id"},
        )
    return draft


def persist_phase12_record(*, user, defaults: Dict[str, Any], idempotency_key: str):
    """Persist a privacy-minimized AIEmailIntelligenceRecord safely with idempotency handling."""
    try:
        return AIEmailIntelligenceRecord.objects.create(
            user=user,
            idempotency_key=idempotency_key,
            **defaults,
        )
    except IntegrityError:
        if idempotency_key:
            existing = AIEmailIntelligenceRecord.objects.filter(
                user=user,
                idempotency_key=idempotency_key,
            ).first()
            if existing is not None:
                return existing
        return AIEmailIntelligenceRecord.objects.create(
            user=user,
            idempotency_key="",
            **defaults,
        )


class SmartReplyService:
    """Generates 1–3 context-aware email reply variations via Phase 9 AIService."""

    def __init__(self, *, ai_service: Optional[AIService] = None):
        self.ai_service = ai_service or AIService()

    def generate_replies(
        self,
        *,
        user,
        payload: Dict[str, Any],
        idempotency_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        validated = validate_smart_reply_input(payload)
        normalized_idem_key = _normalize_idempotency_key(idempotency_key)
        operation = Phase12Operation.SMART_REPLY.value

        if normalized_idem_key:
            cached = cache.get(_idempotency_cache_key(user.id, operation, normalized_idem_key))
            if isinstance(cached, dict):
                return {**cached, "idempotent_replay": True}

        draft = resolve_owned_draft(user=user, draft_id=validated.get("draft_id"))

        regeneration_directive = (
            f"Fresh Alternative Angle Requested: {validated['alternative_angle']}"
            if validated["alternative_angle"]
            else ""
        )

        ai_result = self.ai_service.execute_prompt(
            user=user,
            prompt_name="smart_reply",
            variables={
                "variation_count": str(validated["variation_count"]),
                "objective_label": validated["objective_label"],
                "objective_guidance": validated["objective_guidance"],
                "personalization_block": validated["personalization_block"],
                "conversation_context": validated["conversation_context"]
                or "No additional conversation context provided.",
                "additional_instructions": validated["additional_instructions"]
                or "None.",
                "regeneration_directive": regeneration_directive,
                "source_email": validated["email_content"],
            },
        )

        normalized = normalize_smart_reply_result(
            ai_result.parsed_json,
            expected_count=validated["variation_count"],
            supplied_personalization_keys=validated["personalization_keys"],
            objective=validated["objective"],
        )

        ai_request_id = ai_result.metadata.get("request_id")
        ai_request_obj = (
            AIRequest.objects.filter(id=ai_request_id, user=user).first()
            if ai_request_id
            else None
        )
        prompt_def = self.ai_service.prompt_manager.registry.get("smart_reply")

        output_words = sum(item["word_count"] for item in normalized["replies"])
        record = persist_phase12_record(
            user=user,
            idempotency_key=normalized_idem_key,
            defaults={
                "ai_request": ai_request_obj,
                "draft": draft,
                "operation": operation,
                "subtype": validated["objective"],
                "secondary_option": f"{len(normalized['replies'])}_variations",
                "result_count": len(normalized["replies"]),
                "input_word_count": count_words(validated["email_content"]),
                "output_word_count": output_words,
                "warnings_count": 0,
                "missing_information_count": len(normalized["missing_information"]),
                "personalization_fields_used": normalized["used_personalization"],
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
