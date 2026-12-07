"""Phase 11 Email Writing Improvement service built exclusively on Phase 9 AIService.

Architectural guarantees:
- Reuses `AIService` and `GeminiProvider` exclusively; NEVER instantiates a second Gemini client.
- Enforces Phase 9 usage quotas, timeouts, bounded retries, and `AIRequest`/`AIUsage` auditing automatically.
- Supports user-scoped idempotent replay via Django cache + `AIWritingImprovementRecord` keys.
- Persists privacy-minimized metadata ONLY (never stores full email bodies).
- Converts Gemini plain-text output into strictly sanitized `<p>`/`<br>` HTML compatible
  with Phase 8 TipTap drafts while never modifying subjects or draft metadata.
"""

import hashlib
import logging
from typing import Any, Dict, Optional

from django.core.cache import cache
from django.db import IntegrityError

from apps.ai_engine.constants import (
    AIErrorCode,
    WRITING_IDEMPOTENCY_TTL_SECONDS,
    WritingOperation,
)
from apps.ai_engine.models import AIRequest, AIWritingImprovementRecord
from apps.ai_engine.services.ai_service import AIService
from apps.ai_engine.services.exceptions import AIValidationError
from apps.ai_engine.services.writing_improvement_helpers import (
    normalize_writing_result,
    validate_expand_input,
    validate_grammar_input,
    validate_improve_input,
    validate_rewrite_input,
    validate_shorten_input,
    validate_tone_input,
)
from apps.emails.models import EmailDraft

logger = logging.getLogger(__name__)


def _normalize_idempotency_key(raw_key: Optional[str]) -> str:
    cleaned = str(raw_key or "").strip()
    if not cleaned:
        return ""
    if len(cleaned) > 128:
        return hashlib.sha256(cleaned.encode("utf-8")).hexdigest()
    return cleaned


def _idempotency_cache_key(user_id: Any, operation: str, idempotency_key: str) -> str:
    digest = hashlib.sha256(f"{user_id}:{operation}:{idempotency_key}".encode("utf-8")).hexdigest()
    return f"mailgenius:ai_writing:idem:{digest}"


class WritingImprovementService:
    """Orchestrates real Gemini-powered Phase 11 email improvement operations."""

    def __init__(self, *, ai_service: Optional[AIService] = None):
        self.ai_service = ai_service or AIService()

    def _resolve_owned_draft(self, *, user, draft_id: Optional[Any]) -> Optional[EmailDraft]:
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

    def _execute_writing_operation(
        self,
        *,
        user,
        validated: Dict[str, Any],
        prompt_name: str,
        prompt_variables: Dict[str, Any],
        idempotency_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        operation = validated["operation"]
        normalized_idem_key = _normalize_idempotency_key(idempotency_key)

        if normalized_idem_key:
            cached = cache.get(_idempotency_cache_key(user.id, operation, normalized_idem_key))
            if isinstance(cached, dict):
                return {**cached, "idempotent_replay": True}

        draft = self._resolve_owned_draft(user=user, draft_id=validated.get("draft_id"))

        # Execute strictly through Phase 9 AIService (enforces quota, retries, timeout, AIRequest/AIUsage).
        ai_result = self.ai_service.execute_prompt(
            user=user,
            prompt_name=prompt_name,
            variables=prompt_variables,
        )

        normalized = normalize_writing_result(
            ai_result.parsed_json,
            operation=operation,
            original_text=validated["email_text"],
            selected_mode=validated.get("selected_mode", ""),
            selected_tone=validated.get("selected_tone", ""),
            tone_intensity=validated.get("tone_intensity", ""),
        )

        ai_request_id = ai_result.metadata.get("request_id")
        ai_request_obj = (
            AIRequest.objects.filter(id=ai_request_id, user=user).first()
            if ai_request_id
            else None
        )

        prompt_def = self.ai_service.prompt_manager.registry.get(prompt_name)

        record_defaults = {
            "ai_request": ai_request_obj,
            "draft": draft,
            "operation": operation,
            "selected_mode": validated.get("selected_mode", ""),
            "selected_tone": validated.get("selected_tone", ""),
            "tone_intensity": validated.get("tone_intensity", ""),
            "original_word_count": normalized["original_word_count"],
            "improved_word_count": normalized["improved_word_count"],
            "original_char_count": normalized["original_char_count"],
            "improved_char_count": normalized["improved_char_count"],
            "changes_count": len(normalized["changes_made"]) or len(normalized["corrections"]),
            "warnings_count": len(normalized["warnings"]),
            "missing_information_count": len(normalized["missing_information"]),
            "prompt_name": prompt_def.name,
            "prompt_version": prompt_def.version,
            "model": ai_result.model,
            "idempotency_key": normalized_idem_key,
        }

        try:
            record = AIWritingImprovementRecord.objects.create(user=user, **record_defaults)
        except IntegrityError:
            record = AIWritingImprovementRecord.objects.filter(
                user=user,
                idempotency_key=normalized_idem_key,
            ).first()
            if record is None:
                record_defaults["idempotency_key"] = ""
                record = AIWritingImprovementRecord.objects.create(user=user, **record_defaults)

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
            try:
                cache.set(
                    _idempotency_cache_key(user.id, operation, normalized_idem_key),
                    response_payload,
                    timeout=WRITING_IDEMPOTENCY_TTL_SECONDS,
                )
            except Exception:
                logger.warning("Failed to persist Phase 11 idempotency cache entry.")

        return response_payload

    def rewrite_email(
        self,
        *,
        user,
        payload: Dict[str, Any],
        idempotency_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        validated = validate_rewrite_input(payload)
        instructions = validated["additional_instructions"] or "No additional user instructions provided."
        return self._execute_writing_operation(
            user=user,
            validated=validated,
            prompt_name="writing_rewrite",
            prompt_variables={
                "objective_label": validated["selected_mode_label"],
                "objective_guidance": validated["mode_guidance"],
                "additional_instructions": instructions,
                "source_email": validated["email_text"],
            },
            idempotency_key=idempotency_key or payload.get("idempotency_key"),
        )

    def correct_grammar(
        self,
        *,
        user,
        payload: Dict[str, Any],
        idempotency_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        validated = validate_grammar_input(payload)
        instructions = validated["additional_instructions"] or "No additional user instructions provided."
        return self._execute_writing_operation(
            user=user,
            validated=validated,
            prompt_name="writing_grammar",
            prompt_variables={
                "mode_label": validated["selected_mode_label"],
                "mode_guidance": validated["mode_guidance"],
                "additional_instructions": instructions,
                "source_email": validated["email_text"],
            },
            idempotency_key=idempotency_key or payload.get("idempotency_key"),
        )

    def adjust_tone(
        self,
        *,
        user,
        payload: Dict[str, Any],
        idempotency_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        validated = validate_tone_input(payload)
        instructions = validated["additional_instructions"] or "No additional user instructions provided."
        return self._execute_writing_operation(
            user=user,
            validated=validated,
            prompt_name="writing_tone",
            prompt_variables={
                "tone_label": validated["selected_tone_label"],
                "tone_guidance": validated["tone_guidance"],
                "intensity_label": validated["intensity_label"],
                "intensity_guidance": validated["intensity_guidance"],
                "additional_instructions": instructions,
                "source_email": validated["email_text"],
            },
            idempotency_key=idempotency_key or payload.get("idempotency_key"),
        )

    def shorten_email(
        self,
        *,
        user,
        payload: Dict[str, Any],
        idempotency_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        validated = validate_shorten_input(payload)
        instructions = validated["additional_instructions"] or "No additional user instructions provided."
        return self._execute_writing_operation(
            user=user,
            validated=validated,
            prompt_name="writing_shorten",
            prompt_variables={
                "mode_label": validated["selected_mode_label"],
                "mode_guidance": validated["mode_guidance"],
                "tone_preservation": validated["tone_preservation"],
                "additional_instructions": instructions,
                "source_email": validated["email_text"],
            },
            idempotency_key=idempotency_key or payload.get("idempotency_key"),
        )

    def expand_email(
        self,
        *,
        user,
        payload: Dict[str, Any],
        idempotency_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        validated = validate_expand_input(payload)
        instructions = validated["additional_instructions"] or "No additional user instructions provided."
        return self._execute_writing_operation(
            user=user,
            validated=validated,
            prompt_name="writing_expand",
            prompt_variables={
                "mode_label": validated["selected_mode_label"],
                "mode_guidance": validated["mode_guidance"],
                "additional_instructions": instructions,
                "source_email": validated["email_text"],
            },
            idempotency_key=idempotency_key or payload.get("idempotency_key"),
        )

    def improve_writing(
        self,
        *,
        user,
        payload: Dict[str, Any],
        idempotency_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        validated = validate_improve_input(payload)
        instructions = validated["additional_instructions"] or "No additional user instructions provided."
        return self._execute_writing_operation(
            user=user,
            validated=validated,
            prompt_name="writing_improve",
            prompt_variables={
                "action_label": validated["selected_mode_label"],
                "action_guidance": validated["action_guidance"],
                "additional_instructions": instructions,
                "source_email": validated["email_text"],
            },
            idempotency_key=idempotency_key or payload.get("idempotency_key"),
        )

    def improve_professionalism(self, *, user, payload: Dict[str, Any], idempotency_key: Optional[str] = None):
        return self.improve_writing(
            user=user,
            payload={**payload, "action": WritingOperation.IMPROVE_PROFESSIONALISM.value},
            idempotency_key=idempotency_key,
        )

    def improve_clarity(self, *, user, payload: Dict[str, Any], idempotency_key: Optional[str] = None):
        return self.improve_writing(
            user=user,
            payload={**payload, "action": WritingOperation.IMPROVE_CLARITY.value},
            idempotency_key=idempotency_key,
        )

    def improve_readability(self, *, user, payload: Dict[str, Any], idempotency_key: Optional[str] = None):
        return self.improve_writing(
            user=user,
            payload={**payload, "action": WritingOperation.IMPROVE_READABILITY.value},
            idempotency_key=idempotency_key,
        )

    def simplify_language(self, *, user, payload: Dict[str, Any], idempotency_key: Optional[str] = None):
        return self.improve_writing(
            user=user,
            payload={**payload, "action": WritingOperation.SIMPLIFY_LANGUAGE.value},
            idempotency_key=idempotency_key,
        )

    def improve_sentence_structure(
        self, *, user, payload: Dict[str, Any], idempotency_key: Optional[str] = None
    ):
        return self.improve_writing(
            user=user,
            payload={**payload, "action": WritingOperation.IMPROVE_SENTENCE_STRUCTURE.value},
            idempotency_key=idempotency_key,
        )
