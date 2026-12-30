"""Phase 10 AI Email Generation & Personalization service built on Phase 9 AIService.

Architectural guarantees:
- Reuses `AIService` and `GeminiProvider` exclusively; NEVER instantiates a second Gemini client.
- Enforces Phase 9 usage limits, timeouts, retries, and `AIRequest`/`AIUsage` auditing automatically.
- Supports idempotent retries via user-scoped cache + `AIEmailGenerationRecord` keys so accidental
  double-clicks or network retries do not trigger duplicate paid Gemini calls.
- Converts generated plain-text email bodies into strictly sanitized `<p>`/`<br>` HTML compatible
  with Phase 8 TipTap drafts while NEVER inventing or overwriting the email subject line.
"""

import hashlib
import logging
from typing import Any, Dict, Optional

from django.core.cache import cache
from django.db import IntegrityError

from apps.ai_engine.constants import (
    AIErrorCode,
    EMAIL_GEN_IDEMPOTENCY_TTL_SECONDS,
)
from apps.ai_engine.models import AIEmailGenerationRecord, AIRequest
from apps.ai_engine.services.ai_service import AIService
from apps.ai_engine.services.email_generation_helpers import (
    build_email_brief_block,
    build_personalization_payload,
    build_purpose_summary,
    normalize_generation_variations,
    validate_email_generation_input,
)
from apps.ai_engine.services.exceptions import AIValidationError
from apps.emails.models import EmailDraft

logger = logging.getLogger(__name__)


def _normalize_idempotency_key(raw_key: Optional[str]) -> str:
    cleaned = str(raw_key or "").strip()
    if not cleaned:
        return ""
    if len(cleaned) > 128:
        return hashlib.sha256(cleaned.encode("utf-8")).hexdigest()
    return cleaned


def _idempotency_cache_key(user_id: Any, idempotency_key: str) -> str:
    digest = hashlib.sha256(f"{user_id}:{idempotency_key}".encode("utf-8")).hexdigest()
    return f"mailgenius:ai_email_gen:idem:{digest}"


class EmailGenerationService:
    """Orchestrates real Gemini-powered personalized email body generation."""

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

    def _resolve_owned_parent_record(
        self, *, user, parent_record_id: Optional[Any]
    ) -> Optional[AIEmailGenerationRecord]:
        if not parent_record_id:
            return None
        record = AIEmailGenerationRecord.objects.filter(id=parent_record_id, user=user).first()
        if record is None:
            raise AIValidationError(
                "The referenced previous generation record could not be found.",
                code=AIErrorCode.INVALID_INPUT.value,
                details={"field": "parent_record_id"},
            )
        return record

    def generate_email(
        self,
        *,
        user,
        payload: Dict[str, Any],
        idempotency_key: Optional[str] = None,
        is_regeneration: bool = False,
        parent_record_id: Optional[Any] = None,
    ) -> Dict[str, Any]:
        """Generate 1–3 personalized email body variations via the Phase 9 AIService."""
        validated = validate_email_generation_input(payload)
        normalized_idem_key = _normalize_idempotency_key(
            idempotency_key or payload.get("idempotency_key")
        )

        # Replay cached response on identical idempotency key without making a duplicate Gemini call.
        if normalized_idem_key:
            cached = cache.get(_idempotency_cache_key(user.id, normalized_idem_key))
            if isinstance(cached, dict):
                return {**cached, "idempotent_replay": True}

        draft = self._resolve_owned_draft(user=user, draft_id=validated.get("draft_id"))
        resolved_parent_id = parent_record_id or validated.get("parent_record_id")
        parent_record = self._resolve_owned_parent_record(
            user=user,
            parent_record_id=resolved_parent_id,
        )

        _, supplied_keys, personalization_block = build_personalization_payload(validated)
        email_brief = build_email_brief_block(validated)

        regeneration_directive = ""
        if is_regeneration:
            angle = validated.get("alternative_angle")
            if angle:
                regeneration_directive = (
                    f"Regeneration Direction: Produce a fresh alternative phrasing focusing on: {angle}."
                )
            else:
                regeneration_directive = (
                    "Regeneration Direction: Produce a fresh, distinct phrasing while keeping all facts identical."
                )

        variation_count = validated["variation_count"]
        prompt_name = (
            "email_generation_variations" if variation_count > 1 else "email_generation_single"
        )

        variables: Dict[str, Any] = {
            "category_label": validated["category_label"],
            "category_group": validated["category_group"],
            "category_guidance": validated["category_guidance"],
            "communication_style": validated["communication_style"],
            "personalization_block": personalization_block,
            "email_brief": email_brief,
            "regeneration_directive": regeneration_directive,
        }
        if variation_count > 1:
            variables["variation_count"] = str(variation_count)

        # Delegate execution entirely to Phase 9 AIService (enforces quota, retries, timeout, AIRequest/AIUsage).
        ai_result = self.ai_service.execute_prompt(
            user=user,
            prompt_name=prompt_name,
            variables=variables,
        )

        variations = normalize_generation_variations(
            ai_result.parsed_json,
            expected_count=variation_count,
            supplied_personalization_keys=supplied_keys,
        )

        ai_request_id = ai_result.metadata.get("request_id")
        ai_request_obj = (
            AIRequest.objects.filter(id=ai_request_id, user=user).first()
            if ai_request_id
            else None
        )

        union_used_fields = sorted(
            {
                field_key
                for variation in variations
                for field_key in variation.get("used_personalization", [])
            }
        )
        max_missing = max(
            (len(variation.get("missing_information", [])) for variation in variations),
            default=0,
        )

        prompt_def = self.ai_service.prompt_manager.registry.get(prompt_name)
        purpose_summary = build_purpose_summary(validated)

        record_defaults = {
            "ai_request": ai_request_obj,
            "draft": draft,
            "parent_record": parent_record,
            "category": validated["category"],
            "category_group": validated["category_group"],
            "communication_style": validated["communication_style"],
            "variation_count": len(variations),
            "is_regeneration": bool(is_regeneration),
            "prompt_name": prompt_def.name,
            "prompt_version": prompt_def.version,
            "model": ai_result.model,
            "purpose_summary": purpose_summary,
            "personalization_fields_used": union_used_fields,
            "missing_information_count": max_missing,
            "idempotency_key": normalized_idem_key,
        }

        try:
            record = AIEmailGenerationRecord.objects.create(user=user, **record_defaults)
        except IntegrityError:
            # Handle race condition on identical idempotency key gracefully.
            record = AIEmailGenerationRecord.objects.filter(
                user=user,
                idempotency_key=normalized_idem_key,
            ).first()
            if record is None:
                record_defaults["idempotency_key"] = ""
                record = AIEmailGenerationRecord.objects.create(user=user, **record_defaults)

        response_payload = {
            "generation_id": str(record.id),
            "ai_request_id": str(ai_request_id) if ai_request_id else None,
            "draft_id": str(draft.id) if draft else None,
            "parent_record_id": str(parent_record.id) if parent_record else None,
            "is_regeneration": bool(is_regeneration),
            "category": validated["category"],
            "category_group": validated["category_group"],
            "category_label": validated["category_label"],
            "communication_style": validated["communication_style"],
            "provider": ai_result.provider,
            "model": ai_result.model,
            "prompt_name": prompt_def.name,
            "prompt_version": prompt_def.version,
            "duration_ms": ai_result.duration_ms,
            "usage": ai_result.usage.to_dict(),
            "idempotent_replay": False,
            "variations": variations,
        }

        if normalized_idem_key:
            try:
                cache.set(
                    _idempotency_cache_key(user.id, normalized_idem_key),
                    response_payload,
                    timeout=EMAIL_GEN_IDEMPOTENCY_TTL_SECONDS,
                )
            except Exception:
                logger.warning("Failed to persist Phase 10 idempotency cache entry.")

        return response_payload

    def regenerate_email(
        self,
        *,
        user,
        payload: Dict[str, Any],
        idempotency_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Generate a fresh alternative email body without inventing facts or altering subject."""
        return self.generate_email(
            user=user,
            payload=payload,
            idempotency_key=idempotency_key,
            is_regeneration=True,
            parent_record_id=payload.get("parent_record_id"),
        )
