"""Pure-Python validation and structured response normalization helpers for Phase 11.

Zero Django imports so every validator and normalizer can be unit-tested directly
with Python stdlib as well as imported cleanly by Django services and serializers.
"""

import re
from typing import Any, Dict, List, Optional

from apps.ai_engine.constants import (
    AIErrorCode,
    EXPAND_MODE_MAP,
    GRAMMAR_MODE_MAP,
    REWRITE_OBJECTIVE_MAP,
    SHORTEN_MODE_MAP,
    TONE_INTENSITY_MAP,
    TONE_PRESET_MAP,
    WRITING_IMPROVE_ACTION_MAP,
    WRITING_MAX_INSTRUCTIONS_CHARS,
    WRITING_MAX_TEXT_CHARS,
    WRITING_MIN_TEXT_CHARS,
    WritingOperation,
)
from apps.ai_engine.services.email_generation_helpers import plain_text_to_safe_html
from apps.ai_engine.services.exceptions import AIResponseFormatError, AIValidationError

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def _clean_text(value: Any, *, field_name: str, max_length: int) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        raise AIValidationError(
            f"Field '{field_name}' must be a text string.",
            code=AIErrorCode.INVALID_INPUT.value,
            details={"field": field_name},
        )
    cleaned = _CONTROL_CHARS_RE.sub("", value).replace("\r\n", "\n").strip()
    if len(cleaned) > max_length:
        raise AIValidationError(
            f"Field '{field_name}' exceeds maximum length of {max_length} characters.",
            code=AIErrorCode.INVALID_INPUT.value,
            details={"field": field_name, "max_chars": max_length},
        )
    return cleaned


def count_text_metrics(text: str) -> Dict[str, int]:
    """Return deterministic word and character counts for plain text."""
    normalized = str(text or "").strip()
    return {
        "word_count": len(normalized.split()) if normalized else 0,
        "char_count": len(normalized),
    }


def _validate_base_email_text(raw_payload: Any) -> Dict[str, Any]:
    if not isinstance(raw_payload, dict):
        raise AIValidationError(
            "Writing improvement payload must be a JSON object.",
            code=AIErrorCode.INVALID_INPUT.value,
        )

    email_text = _clean_text(
        raw_payload.get("email_text"),
        field_name="email_text",
        max_length=WRITING_MAX_TEXT_CHARS,
    )
    if not email_text:
        raise AIValidationError(
            "Please enter or select email content to improve.",
            code=AIErrorCode.INVALID_INPUT.value,
            details={"field": "email_text"},
        )
    if len(email_text) < WRITING_MIN_TEXT_CHARS:
        raise AIValidationError(
            f"Email content must be at least {WRITING_MIN_TEXT_CHARS} characters.",
            code=AIErrorCode.INVALID_INPUT.value,
            details={"field": "email_text", "min_chars": WRITING_MIN_TEXT_CHARS},
        )

    additional_instructions = _clean_text(
        raw_payload.get("additional_instructions"),
        field_name="additional_instructions",
        max_length=WRITING_MAX_INSTRUCTIONS_CHARS,
    )

    return {
        "email_text": email_text,
        "additional_instructions": additional_instructions,
        "draft_id": raw_payload.get("draft_id") or None,
    }


def validate_rewrite_input(raw_payload: Any) -> Dict[str, Any]:
    base = _validate_base_email_text(raw_payload)
    objective = (
        _clean_text(raw_payload.get("objective") or "professional", field_name="objective", max_length=48).lower()
        or "professional"
    )
    if objective not in REWRITE_OBJECTIVE_MAP:
        raise AIValidationError(
            f"Unsupported rewrite objective '{objective}'.",
            code=AIErrorCode.INVALID_INPUT.value,
            details={"field": "objective"},
        )
    if objective == "custom" and not base["additional_instructions"]:
        raise AIValidationError(
            "Please provide custom rewrite instructions when selecting the Custom rewrite objective.",
            code=AIErrorCode.INVALID_INPUT.value,
            details={"field": "additional_instructions"},
        )
    meta = REWRITE_OBJECTIVE_MAP[objective]
    return {
        **base,
        "operation": WritingOperation.REWRITE.value,
        "selected_mode": objective,
        "selected_mode_label": meta["label"],
        "mode_guidance": meta["guidance"],
        "selected_tone": "",
        "tone_intensity": "",
    }


def validate_grammar_input(raw_payload: Any) -> Dict[str, Any]:
    base = _validate_base_email_text(raw_payload)
    mode = (
        _clean_text(raw_payload.get("mode") or "complete_proofreading", field_name="mode", max_length=48).lower()
        or "complete_proofreading"
    )
    if mode not in GRAMMAR_MODE_MAP:
        raise AIValidationError(
            f"Unsupported grammar correction mode '{mode}'.",
            code=AIErrorCode.INVALID_INPUT.value,
            details={"field": "mode"},
        )
    meta = GRAMMAR_MODE_MAP[mode]
    return {
        **base,
        "operation": WritingOperation.GRAMMAR.value,
        "selected_mode": mode,
        "selected_mode_label": meta["label"],
        "mode_guidance": meta["guidance"],
        "selected_tone": "",
        "tone_intensity": "",
    }


def validate_tone_input(raw_payload: Any) -> Dict[str, Any]:
    base = _validate_base_email_text(raw_payload)
    target_tone = _clean_text(
        raw_payload.get("target_tone"),
        field_name="target_tone",
        max_length=48,
    ).lower()
    if not target_tone or target_tone not in TONE_PRESET_MAP:
        raise AIValidationError(
            f"Unsupported target tone '{target_tone or ''}'. Please choose a supported tone preset.",
            code=AIErrorCode.INVALID_INPUT.value,
            details={"field": "target_tone"},
        )

    intensity = (
        _clean_text(
            raw_payload.get("tone_intensity") or "balanced",
            field_name="tone_intensity",
            max_length=24,
        ).lower()
        or "balanced"
    )
    if intensity not in TONE_INTENSITY_MAP:
        raise AIValidationError(
            f"Unsupported tone intensity '{intensity}'. Choose subtle, balanced, or strong.",
            code=AIErrorCode.INVALID_INPUT.value,
            details={"field": "tone_intensity"},
        )

    tone_meta = TONE_PRESET_MAP[target_tone]
    intensity_meta = TONE_INTENSITY_MAP[intensity]
    return {
        **base,
        "operation": WritingOperation.TONE.value,
        "selected_mode": intensity,
        "selected_mode_label": intensity_meta["label"],
        "selected_tone": target_tone,
        "selected_tone_label": tone_meta["label"],
        "tone_guidance": tone_meta["guidance"],
        "tone_intensity": intensity,
        "intensity_label": intensity_meta["label"],
        "intensity_guidance": intensity_meta["guidance"],
    }


def validate_shorten_input(raw_payload: Any) -> Dict[str, Any]:
    base = _validate_base_email_text(raw_payload)
    mode = (
        _clean_text(raw_payload.get("mode") or "shorter_25", field_name="mode", max_length=48).lower()
        or "shorter_25"
    )
    if mode not in SHORTEN_MODE_MAP:
        raise AIValidationError(
            f"Unsupported shortening mode '{mode}'.",
            code=AIErrorCode.INVALID_INPUT.value,
            details={"field": "mode"},
        )

    preserve_tone = _clean_text(
        raw_payload.get("preserve_tone"),
        field_name="preserve_tone",
        max_length=48,
    ).lower()
    if preserve_tone and preserve_tone not in TONE_PRESET_MAP:
        raise AIValidationError(
            f"Unsupported tone '{preserve_tone}' for shortening.",
            code=AIErrorCode.INVALID_INPUT.value,
            details={"field": "preserve_tone"},
        )

    meta = SHORTEN_MODE_MAP[mode]
    tone_label = TONE_PRESET_MAP[preserve_tone]["label"] if preserve_tone else ""
    tone_preservation = (
        f"Maintain a {tone_label} tone ({TONE_PRESET_MAP[preserve_tone]['guidance']})"
        if preserve_tone
        else "Preserve the email's existing natural tone."
    )
    return {
        **base,
        "operation": WritingOperation.SHORTEN.value,
        "selected_mode": mode,
        "selected_mode_label": meta["label"],
        "mode_guidance": meta["guidance"],
        "selected_tone": preserve_tone,
        "selected_tone_label": tone_label,
        "tone_preservation": tone_preservation,
        "tone_intensity": "",
    }


def validate_expand_input(raw_payload: Any) -> Dict[str, Any]:
    base = _validate_base_email_text(raw_payload)
    mode = (
        _clean_text(raw_payload.get("mode") or "slightly_expand", field_name="mode", max_length=48).lower()
        or "slightly_expand"
    )
    if mode not in EXPAND_MODE_MAP:
        raise AIValidationError(
            f"Unsupported expansion mode '{mode}'.",
            code=AIErrorCode.INVALID_INPUT.value,
            details={"field": "mode"},
        )
    meta = EXPAND_MODE_MAP[mode]
    return {
        **base,
        "operation": WritingOperation.EXPAND.value,
        "selected_mode": mode,
        "selected_mode_label": meta["label"],
        "mode_guidance": meta["guidance"],
        "selected_tone": "",
        "tone_intensity": "",
    }


def validate_improve_input(raw_payload: Any) -> Dict[str, Any]:
    base = _validate_base_email_text(raw_payload)
    action = _clean_text(
        raw_payload.get("action") or raw_payload.get("operation"),
        field_name="action",
        max_length=48,
    ).lower()
    if not action or action not in WRITING_IMPROVE_ACTION_MAP:
        raise AIValidationError(
            f"Unsupported writing improvement action '{action or ''}'.",
            code=AIErrorCode.INVALID_INPUT.value,
            details={"field": "action"},
        )
    meta = WRITING_IMPROVE_ACTION_MAP[action]
    return {
        **base,
        "operation": action,
        "selected_mode": action,
        "selected_mode_label": meta["label"],
        "action_guidance": meta["guidance"],
        "selected_tone": "",
        "tone_intensity": "",
    }


def _normalize_string_list(raw_list: Any, *, max_items: int = 20, max_item_chars: int = 300) -> List[str]:
    if not isinstance(raw_list, list):
        return []
    result: List[str] = []
    seen = set()
    for item in raw_list:
        if not isinstance(item, str):
            continue
        cleaned = _CONTROL_CHARS_RE.sub("", item).strip()
        if not cleaned:
            continue
        if len(cleaned) > max_item_chars:
            cleaned = cleaned[:max_item_chars].rstrip()
        key = cleaned.lower()
        if key not in seen:
            seen.add(key)
            result.append(cleaned)
        if len(result) >= max_items:
            break
    return result


def _normalize_corrections(raw_corrections: Any, *, max_items: int = 25) -> List[Dict[str, str]]:
    if not isinstance(raw_corrections, list):
        return []
    normalized: List[Dict[str, str]] = []
    for item in raw_corrections:
        if not isinstance(item, dict):
            continue
        original = _CONTROL_CHARS_RE.sub("", str(item.get("original") or "")).strip()[:400]
        corrected = _CONTROL_CHARS_RE.sub("", str(item.get("corrected") or "")).strip()[:400]
        reason = _CONTROL_CHARS_RE.sub("", str(item.get("reason") or "")).strip()[:300]
        category = _CONTROL_CHARS_RE.sub("", str(item.get("category") or "grammar")).strip().lower()[:64]
        if not (original or corrected or reason):
            continue
        # Do not claim an error if original and corrected are identical.
        if original and corrected and original == corrected:
            continue
        normalized.append(
            {
                "original": original,
                "corrected": corrected,
                "reason": reason,
                "category": category or "grammar",
            }
        )
        if len(normalized) >= max_items:
            break
    return normalized


def normalize_writing_result(
    parsed_json: Any,
    *,
    operation: str,
    original_text: str,
    selected_mode: str = "",
    selected_tone: str = "",
    tone_intensity: str = "",
) -> Dict[str, Any]:
    """Validate and normalize structured Gemini output into the shared Phase 11 contract."""
    if not isinstance(parsed_json, dict):
        raise AIResponseFormatError(
            "AI writing tool returned an invalid structured response.",
            code=AIErrorCode.INVALID_RESPONSE.value,
        )

    raw_improved = parsed_json.get("improved_text")
    if not isinstance(raw_improved, str) or not raw_improved.strip():
        raise AIResponseFormatError(
            "AI writing tool returned an empty improved email.",
            code=AIErrorCode.EMPTY_RESPONSE.value,
        )

    improved_html, improved_text, improved_word_count, improved_char_count = plain_text_to_safe_html(
        raw_improved
    )
    orig_metrics = count_text_metrics(original_text)

    raw_summary = parsed_json.get("correction_summary")
    correction_summary = (
        _CONTROL_CHARS_RE.sub("", raw_summary).strip()[:1200]
        if isinstance(raw_summary, str)
        else ""
    )

    changes_made = _normalize_string_list(parsed_json.get("changes_made"), max_items=20, max_item_chars=300)
    corrections = _normalize_corrections(parsed_json.get("corrections"), max_items=25)
    warnings = _normalize_string_list(parsed_json.get("warnings"), max_items=15, max_item_chars=300)
    missing_information = _normalize_string_list(
        parsed_json.get("missing_information"), max_items=15, max_item_chars=240
    )

    # Grammar honesty safeguard: if original and improved texts are identical,
    # never fabricate phantom corrections.
    if operation == WritingOperation.GRAMMAR.value and improved_text.strip() == original_text.strip():
        corrections = []
        changes_made = []
        if not correction_summary:
            correction_summary = "No grammar, spelling, or punctuation issues were detected for the selected mode."

    return {
        "operation": operation,
        "original_text": original_text,
        "improved_text": improved_text,
        "improved_html": improved_html,
        "original_word_count": orig_metrics["word_count"],
        "original_char_count": orig_metrics["char_count"],
        "improved_word_count": improved_word_count,
        "improved_char_count": improved_char_count,
        "selected_mode": selected_mode or None,
        "selected_tone": selected_tone or None,
        "tone_intensity": tone_intensity or None,
        "correction_summary": correction_summary,
        "corrections": corrections,
        "changes_made": changes_made,
        "warnings": warnings,
        "missing_information": missing_information,
    }
