"""Pure-Python validation and structured output normalization helpers for Phase 12.

Zero Django imports so these functions can be unit-tested directly with Python stdlib
and imported cleanly by Django services and DRF serializers.
"""

import re
from typing import Any, Dict, List, Optional, Tuple

from apps.ai_engine.constants import (
    AIErrorCode,
    ALLOWED_PERSONALIZATION_FIELDS,
    PHASE12_MAX_CONTEXT_CHARS,
    PHASE12_MAX_EMAIL_CHARS,
    PHASE12_MAX_INSTRUCTIONS_CHARS,
    PHASE12_MAX_PURPOSE_CHARS,
    PHASE12_MAX_SHORT_FIELD_CHARS,
    PHASE12_MIN_EMAIL_CHARS,
    SMART_REPLY_MAX_VARIATIONS,
    SMART_REPLY_MIN_VARIATIONS,
    SMART_REPLY_OBJECTIVE_MAP,
    SUBJECT_CATEGORY_MAP,
    SUBJECT_MAX_CHARS,
    SUBJECT_MAX_SUGGESTIONS,
    SUBJECT_MIN_SUGGESTIONS,
    SUMMARY_FORMAT_MAP,
    SUMMARY_LENGTH_MAP,
    TRANSLATION_LANGUAGE_BY_CODE,
    TRANSLATION_LANGUAGE_BY_NAME,
    TRANSLATION_MODE_MAP,
    TRANSLATION_SOURCE_AUTO,
)
from apps.ai_engine.services.email_generation_helpers import (
    build_personalization_payload,
    plain_text_to_safe_html,
)
from apps.ai_engine.services.exceptions import AIResponseFormatError, AIValidationError

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_SUBJECT_PREFIX_RE = re.compile(r"^\s*subject\s*:\s*", re.IGNORECASE)
_HTML_TAG_RE = re.compile(r"<[^>]+>")
_DISALLOWED_PLACEHOLDER_SUBJECTS = frozenset(
    {
        "no subject",
        "untitled",
        "email",
        "test",
        "hello",
        "hi",
        "subject",
        "n/a",
        "none",
    }
)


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


def _require_email_text(raw_payload: Dict[str, Any], field_name: str = "email_content") -> str:
    raw = raw_payload.get(field_name)
    text = _clean_text(raw, field_name=field_name, max_length=PHASE12_MAX_EMAIL_CHARS)
    if len(text) < PHASE12_MIN_EMAIL_CHARS:
        raise AIValidationError(
            f"Please enter at least {PHASE12_MIN_EMAIL_CHARS} characters of email content.",
            code=AIErrorCode.INVALID_INPUT.value,
            details={"field": field_name, "min_chars": PHASE12_MIN_EMAIL_CHARS},
        )
    return text


def _extract_personalization(raw_payload: Dict[str, Any]) -> Dict[str, str]:
    personalization: Dict[str, str] = {}
    for field_name in ALLOWED_PERSONALIZATION_FIELDS:
        cleaned = _clean_text(
            raw_payload.get(field_name),
            field_name=field_name,
            max_length=PHASE12_MAX_SHORT_FIELD_CHARS,
        )
        if cleaned:
            personalization[field_name] = cleaned
    return personalization


def _normalize_string_list(
    raw_items: Any, *, max_items: int = 20, max_item_chars: int = 280
) -> List[str]:
    if not isinstance(raw_items, list):
        return []
    cleaned_items: List[str] = []
    seen = set()
    for item in raw_items:
        if not isinstance(item, str):
            continue
        cleaned = _HTML_TAG_RE.sub("", _CONTROL_CHARS_RE.sub("", item)).strip()
        if not cleaned or len(cleaned) > max_item_chars:
            continue
        key = cleaned.lower()
        if key not in seen:
            seen.add(key)
            cleaned_items.append(cleaned)
        if len(cleaned_items) >= max_items:
            break
    return cleaned_items


def count_words(text: str) -> int:
    normalized = str(text or "").strip()
    return len(normalized.split()) if normalized else 0


def resolve_translation_language(
    raw_value: Any, *, allow_auto: bool = False, field_name: str = "target_language"
) -> Dict[str, Any]:
    """Resolve a supported language code or canonical name against the Phase 12 catalog."""
    cleaned = _clean_text(raw_value, field_name=field_name, max_length=64)
    lowered = cleaned.lower()
    if allow_auto and (not lowered or lowered in (TRANSLATION_SOURCE_AUTO, "auto-detect", "detect")):
        return {
            "code": TRANSLATION_SOURCE_AUTO,
            "name": "Auto-detect",
            "native_name": "Auto-detect",
            "rtl": False,
        }
    if lowered in TRANSLATION_LANGUAGE_BY_CODE:
        return TRANSLATION_LANGUAGE_BY_CODE[lowered]
    if lowered in TRANSLATION_LANGUAGE_BY_NAME:
        return TRANSLATION_LANGUAGE_BY_NAME[lowered]
    raise AIValidationError(
        f"Unsupported language '{cleaned}'. Please select a supported language from the catalog.",
        code=AIErrorCode.INVALID_INPUT.value,
        details={"field": field_name},
    )


# ---------------------------------------------------------------------------
# Feature A — Smart Reply validation & normalization
# ---------------------------------------------------------------------------


def validate_smart_reply_input(raw_payload: Any) -> Dict[str, Any]:
    if not isinstance(raw_payload, dict):
        raise AIValidationError(
            "Smart Reply payload must be a JSON object.",
            code=AIErrorCode.INVALID_INPUT.value,
        )

    email_content = _require_email_text(raw_payload, "email_content")
    objective = (
        _clean_text(
            raw_payload.get("objective") or "neutral_response",
            field_name="objective",
            max_length=64,
        ).lower()
        or "neutral_response"
    )
    if objective not in SMART_REPLY_OBJECTIVE_MAP:
        raise AIValidationError(
            f"Unsupported reply objective '{objective}'.",
            code=AIErrorCode.INVALID_INPUT.value,
            details={"field": "objective"},
        )

    raw_count = raw_payload.get("variation_count", 2)
    if isinstance(raw_count, bool):
        raise AIValidationError(
            "variation_count must be an integer between 1 and 3.",
            code=AIErrorCode.INVALID_INPUT.value,
            details={"field": "variation_count"},
        )
    try:
        variation_count = int(raw_count)
    except (TypeError, ValueError) as exc:
        raise AIValidationError(
            "variation_count must be an integer between 1 and 3.",
            code=AIErrorCode.INVALID_INPUT.value,
            details={"field": "variation_count"},
        ) from exc

    if not (SMART_REPLY_MIN_VARIATIONS <= variation_count <= SMART_REPLY_MAX_VARIATIONS):
        raise AIValidationError(
            f"variation_count must be between {SMART_REPLY_MIN_VARIATIONS} and {SMART_REPLY_MAX_VARIATIONS}.",
            code=AIErrorCode.INVALID_INPUT.value,
            details={"field": "variation_count"},
        )

    conversation_context = _clean_text(
        raw_payload.get("conversation_context"),
        field_name="conversation_context",
        max_length=PHASE12_MAX_CONTEXT_CHARS,
    )
    additional_instructions = _clean_text(
        raw_payload.get("additional_instructions"),
        field_name="additional_instructions",
        max_length=PHASE12_MAX_INSTRUCTIONS_CHARS,
    )
    if objective == "custom" and not additional_instructions:
        raise AIValidationError(
            "Please provide additional instructions when selecting Custom Response.",
            code=AIErrorCode.INVALID_INPUT.value,
            details={"field": "additional_instructions"},
        )

    personalization = _extract_personalization(raw_payload)
    _, personalization_keys, personalization_block = build_personalization_payload(
        {"personalization": personalization}
    )

    objective_meta = SMART_REPLY_OBJECTIVE_MAP[objective]
    return {
        "email_content": email_content,
        "objective": objective,
        "objective_label": objective_meta["label"],
        "objective_guidance": objective_meta["guidance"],
        "variation_count": variation_count,
        "conversation_context": conversation_context,
        "additional_instructions": additional_instructions,
        "personalization": personalization,
        "personalization_keys": personalization_keys,
        "personalization_block": personalization_block,
        "alternative_angle": _clean_text(
            raw_payload.get("alternative_angle"),
            field_name="alternative_angle",
            max_length=240,
        ),
        "draft_id": raw_payload.get("draft_id") or None,
    }


def normalize_smart_reply_result(
    parsed_json: Any,
    *,
    expected_count: int,
    supplied_personalization_keys: List[str],
    objective: str,
) -> Dict[str, Any]:
    if not isinstance(parsed_json, dict):
        raise AIResponseFormatError(
            "Smart Reply returned an invalid response structure.",
            code=AIErrorCode.INVALID_RESPONSE.value,
        )

    raw_replies = parsed_json.get("replies")
    if not isinstance(raw_replies, list) or not raw_replies:
        raise AIResponseFormatError(
            "Smart Reply did not return any reply variations.",
            code=AIErrorCode.EMPTY_RESPONSE.value,
        )

    replies: List[Dict[str, Any]] = []
    for idx, item in enumerate(raw_replies[:expected_count]):
        if not isinstance(item, dict):
            raise AIResponseFormatError(
                "Each Smart Reply variation must be a JSON object.",
                code=AIErrorCode.INVALID_RESPONSE.value,
            )
        raw_body = item.get("body_text")
        if not isinstance(raw_body, str) or not raw_body.strip():
            raise AIResponseFormatError(
                "A generated Smart Reply variation was empty.",
                code=AIErrorCode.EMPTY_RESPONSE.value,
            )
        safe_html, normalized_text, word_count, char_count = plain_text_to_safe_html(raw_body)
        if len(normalized_text) < 5:
            raise AIResponseFormatError(
                "A generated Smart Reply variation was unexpectedly short.",
                code=AIErrorCode.INVALID_RESPONSE.value,
            )
        raw_approach = item.get("approach")
        approach = (
            _HTML_TAG_RE.sub("", _CONTROL_CHARS_RE.sub("", raw_approach)).strip()[:80]
            if isinstance(raw_approach, str) and raw_approach.strip()
            else f"Option {idx + 1}"
        )
        raw_notes = item.get("notes")
        notes = (
            _HTML_TAG_RE.sub("", _CONTROL_CHARS_RE.sub("", raw_notes)).strip()[:500]
            if isinstance(raw_notes, str)
            else ""
        )
        replies.append(
            {
                "index": idx,
                "approach": approach,
                "body_text": normalized_text,
                "body_html": safe_html,
                "notes": notes,
                "word_count": word_count,
                "char_count": char_count,
            }
        )

    missing_information = _normalize_string_list(
        parsed_json.get("missing_information"), max_items=15, max_item_chars=240
    )
    supplied_set = set(supplied_personalization_keys)
    raw_used = _normalize_string_list(
        parsed_json.get("used_personalization"), max_items=20, max_item_chars=64
    )
    used_personalization = [key for key in raw_used if key in supplied_set]

    return {
        "objective": objective,
        "replies": replies,
        "missing_information": missing_information,
        "used_personalization": used_personalization,
    }


# ---------------------------------------------------------------------------
# Feature B — Email Summarization validation & normalization
# ---------------------------------------------------------------------------


def validate_summarization_input(raw_payload: Any) -> Dict[str, Any]:
    if not isinstance(raw_payload, dict):
        raise AIValidationError(
            "Summarization payload must be a JSON object.",
            code=AIErrorCode.INVALID_INPUT.value,
        )

    email_content = _require_email_text(raw_payload, "email_content")
    summary_format = (
        _clean_text(
            raw_payload.get("summary_format") or "short",
            field_name="summary_format",
            max_length=48,
        ).lower()
        or "short"
    )
    if summary_format not in SUMMARY_FORMAT_MAP:
        raise AIValidationError(
            f"Unsupported summary format '{summary_format}'.",
            code=AIErrorCode.INVALID_INPUT.value,
            details={"field": "summary_format"},
        )

    summary_length = (
        _clean_text(
            raw_payload.get("summary_length") or "short",
            field_name="summary_length",
            max_length=32,
        ).lower()
        or "short"
    )
    if summary_length not in SUMMARY_LENGTH_MAP:
        raise AIValidationError(
            f"Unsupported summary length '{summary_length}'.",
            code=AIErrorCode.INVALID_INPUT.value,
            details={"field": "summary_length"},
        )

    conversation_context = _clean_text(
        raw_payload.get("conversation_context"),
        field_name="conversation_context",
        max_length=PHASE12_MAX_CONTEXT_CHARS,
    )

    fmt_meta = SUMMARY_FORMAT_MAP[summary_format]
    len_meta = SUMMARY_LENGTH_MAP[summary_length]

    return {
        "email_content": email_content,
        "conversation_context": conversation_context,
        "summary_format": summary_format,
        "format_label": fmt_meta["label"],
        "format_guidance": fmt_meta["guidance"],
        "summary_length": summary_length,
        "length_label": len_meta["label"],
        "length_guidance": len_meta["guidance"],
        "draft_id": raw_payload.get("draft_id") or None,
    }


def _normalize_optional_field(value: Any, max_len: int = 160) -> Optional[str]:
    if not isinstance(value, str):
        return None
    cleaned = _HTML_TAG_RE.sub("", _CONTROL_CHARS_RE.sub("", value)).strip()[:max_len]
    if not cleaned or cleaned.lower() in ("none", "n/a", "unknown", "unassigned", "not specified"):
        return None
    return cleaned


def _normalize_action_items(raw_items: Any) -> List[Dict[str, Optional[str]]]:
    if not isinstance(raw_items, list):
        return []
    items: List[Dict[str, Optional[str]]] = []
    for entry in raw_items[:25]:
        if isinstance(entry, str):
            desc = _HTML_TAG_RE.sub("", _CONTROL_CHARS_RE.sub("", entry)).strip()[:400]
            if desc:
                items.append(
                    {
                        "description": desc,
                        "owner": None,
                        "due_date": None,
                        "status": None,
                    }
                )
            continue
        if not isinstance(entry, dict):
            continue
        raw_desc = entry.get("description") or entry.get("action") or entry.get("task")
        if not isinstance(raw_desc, str):
            continue
        desc = _HTML_TAG_RE.sub("", _CONTROL_CHARS_RE.sub("", raw_desc)).strip()[:400]
        if not desc:
            continue
        items.append(
            {
                "description": desc,
                "owner": _normalize_optional_field(
                    entry.get("owner") or entry.get("responsible_person"), max_len=120
                ),
                "due_date": _normalize_optional_field(entry.get("due_date"), max_len=120),
                "status": _normalize_optional_field(entry.get("status"), max_len=80),
            }
        )
    return items


def normalize_summarization_result(
    parsed_json: Any,
    *,
    summary_format: str,
    summary_length: str,
    original_word_count: int,
) -> Dict[str, Any]:
    if not isinstance(parsed_json, dict):
        raise AIResponseFormatError(
            "Email Summarization returned an invalid response structure.",
            code=AIErrorCode.INVALID_RESPONSE.value,
        )

    raw_summary = parsed_json.get("summary")
    if not isinstance(raw_summary, str) or not raw_summary.strip():
        raise AIResponseFormatError(
            "Email Summarization returned an empty summary.",
            code=AIErrorCode.EMPTY_RESPONSE.value,
        )

    summary_html, summary_text, summary_word_count, summary_char_count = plain_text_to_safe_html(
        raw_summary
    )

    return {
        "summary_format": summary_format,
        "summary_length": summary_length,
        "summary": summary_text,
        "summary_html": summary_html,
        "key_points": _normalize_string_list(parsed_json.get("key_points"), max_items=20),
        "important_dates": _normalize_string_list(parsed_json.get("important_dates"), max_items=20),
        "people": _normalize_string_list(parsed_json.get("people"), max_items=25),
        "decisions": _normalize_string_list(parsed_json.get("decisions"), max_items=20),
        "action_items": _normalize_action_items(parsed_json.get("action_items")),
        "pending_questions": _normalize_string_list(
            parsed_json.get("pending_questions"), max_items=20
        ),
        "warnings": _normalize_string_list(parsed_json.get("warnings"), max_items=15),
        "original_word_count": original_word_count,
        "summary_word_count": summary_word_count,
        "summary_char_count": summary_char_count,
    }


# ---------------------------------------------------------------------------
# Feature C — Email Translation validation & normalization
# ---------------------------------------------------------------------------


def validate_translation_input(raw_payload: Any) -> Dict[str, Any]:
    if not isinstance(raw_payload, dict):
        raise AIValidationError(
            "Translation payload must be a JSON object.",
            code=AIErrorCode.INVALID_INPUT.value,
        )

    email_content = _require_email_text(raw_payload, "email_content")
    source_lang = resolve_translation_language(
        raw_payload.get("source_language") or TRANSLATION_SOURCE_AUTO,
        allow_auto=True,
        field_name="source_language",
    )
    target_lang = resolve_translation_language(
        raw_payload.get("target_language"),
        allow_auto=False,
        field_name="target_language",
    )

    if source_lang["code"] != TRANSLATION_SOURCE_AUTO and source_lang["code"] == target_lang["code"]:
        raise AIValidationError(
            "Source language and target language must be different.",
            code=AIErrorCode.INVALID_INPUT.value,
            details={"field": "target_language"},
        )

    translation_mode = (
        _clean_text(
            raw_payload.get("translation_mode") or "natural",
            field_name="translation_mode",
            max_length=32,
        ).lower()
        or "natural"
    )
    if translation_mode not in TRANSLATION_MODE_MAP:
        raise AIValidationError(
            f"Unsupported translation mode '{translation_mode}'.",
            code=AIErrorCode.INVALID_INPUT.value,
            details={"field": "translation_mode"},
        )

    additional_instructions = _clean_text(
        raw_payload.get("additional_instructions"),
        field_name="additional_instructions",
        max_length=PHASE12_MAX_INSTRUCTIONS_CHARS,
    )

    preserve_formatting = bool(raw_payload.get("preserve_formatting", True))
    preserve_names_and_terms = bool(raw_payload.get("preserve_names_and_terms", True))
    preserve_links_and_numbers = bool(raw_payload.get("preserve_links_and_numbers", True))

    preservation_notes: List[str] = []
    if preserve_formatting:
        preservation_notes.append("Preserve paragraph structure, greetings, sign-offs, and lists.")
    if preserve_names_and_terms:
        preservation_notes.append("Preserve proper names, company names, and technical terms accurately.")
    if preserve_links_and_numbers:
        preservation_notes.append("Preserve exact dates, numbers, amounts, URLs, and email addresses.")

    mode_meta = TRANSLATION_MODE_MAP[translation_mode]
    source_directive = (
        "Auto-detect the source language of <source_email> accurately and report its name in `source_language`."
        if source_lang["code"] == TRANSLATION_SOURCE_AUTO
        else f"{source_lang['name']} ({source_lang['code']})"
    )

    return {
        "email_content": email_content,
        "source_language_code": source_lang["code"],
        "source_language_name": source_lang["name"],
        "source_language_directive": source_directive,
        "target_language_code": target_lang["code"],
        "target_language_name": target_lang["name"],
        "target_language_rtl": bool(target_lang["rtl"]),
        "translation_mode": translation_mode,
        "mode_label": mode_meta["label"],
        "mode_guidance": mode_meta["guidance"],
        "preservation_preferences": " ".join(preservation_notes)
        or "Preserve original meaning and factual details faithfully.",
        "preserve_formatting": preserve_formatting,
        "preserve_names_and_terms": preserve_names_and_terms,
        "preserve_links_and_numbers": preserve_links_and_numbers,
        "additional_instructions": additional_instructions,
        "draft_id": raw_payload.get("draft_id") or None,
    }


def normalize_translation_result(
    parsed_json: Any,
    *,
    requested_source_code: str,
    requested_source_name: str,
    target_language_code: str,
    target_language_name: str,
    target_language_rtl: bool,
    translation_mode: str,
    original_text: str,
) -> Dict[str, Any]:
    if not isinstance(parsed_json, dict):
        raise AIResponseFormatError(
            "Email Translation returned an invalid response structure.",
            code=AIErrorCode.INVALID_RESPONSE.value,
        )

    raw_translated = parsed_json.get("translated_text")
    if not isinstance(raw_translated, str) or not raw_translated.strip():
        raise AIResponseFormatError(
            "Email Translation returned empty translated text.",
            code=AIErrorCode.EMPTY_RESPONSE.value,
        )

    translated_html, translated_text, translated_word_count, translated_char_count = (
        plain_text_to_safe_html(raw_translated)
    )

    raw_detected_source = parsed_json.get("source_language")
    detected_source_name = (
        _HTML_TAG_RE.sub("", _CONTROL_CHARS_RE.sub("", raw_detected_source)).strip()[:64]
        if isinstance(raw_detected_source, str) and raw_detected_source.strip()
        else (
            "Detected"
            if requested_source_code == TRANSLATION_SOURCE_AUTO
            else requested_source_name
        )
    )
    detected_source_meta = TRANSLATION_LANGUAGE_BY_NAME.get(detected_source_name.lower())
    detected_source_code = (
        detected_source_meta["code"]
        if detected_source_meta
        else (requested_source_code if requested_source_code != TRANSLATION_SOURCE_AUTO else "auto")
    )

    warnings = _normalize_string_list(parsed_json.get("warnings"), max_items=15)

    return {
        "source_language": detected_source_name,
        "source_language_code": detected_source_code,
        "auto_detected": requested_source_code == TRANSLATION_SOURCE_AUTO,
        "target_language": target_language_name,
        "target_language_code": target_language_code,
        "target_language_rtl": target_language_rtl,
        "translation_mode": translation_mode,
        "original_text": original_text,
        "translated_text": translated_text,
        "translated_html": translated_html,
        "original_word_count": count_words(original_text),
        "original_char_count": len(original_text),
        "translated_word_count": translated_word_count,
        "translated_char_count": translated_char_count,
        "warnings": warnings,
    }


# ---------------------------------------------------------------------------
# Feature D — Subject Generator validation & normalization
# ---------------------------------------------------------------------------


def validate_subject_generation_input(raw_payload: Any) -> Dict[str, Any]:
    if not isinstance(raw_payload, dict):
        raise AIValidationError(
            "Subject Generator payload must be a JSON object.",
            code=AIErrorCode.INVALID_INPUT.value,
        )

    email_body = _require_email_text(raw_payload, "email_body")
    category = (
        _clean_text(
            raw_payload.get("category") or "general",
            field_name="category",
            max_length=48,
        ).lower()
        or "general"
    )
    if category not in SUBJECT_CATEGORY_MAP:
        raise AIValidationError(
            f"Unsupported subject category '{category}'.",
            code=AIErrorCode.INVALID_INPUT.value,
            details={"field": "category"},
        )

    raw_count = raw_payload.get("suggestion_count", 4)
    if isinstance(raw_count, bool):
        raise AIValidationError(
            "suggestion_count must be an integer between 3 and 5.",
            code=AIErrorCode.INVALID_INPUT.value,
            details={"field": "suggestion_count"},
        )
    try:
        suggestion_count = int(raw_count)
    except (TypeError, ValueError) as exc:
        raise AIValidationError(
            "suggestion_count must be an integer between 3 and 5.",
            code=AIErrorCode.INVALID_INPUT.value,
            details={"field": "suggestion_count"},
        ) from exc

    if not (SUBJECT_MIN_SUGGESTIONS <= suggestion_count <= SUBJECT_MAX_SUGGESTIONS):
        raise AIValidationError(
            f"suggestion_count must be between {SUBJECT_MIN_SUGGESTIONS} and {SUBJECT_MAX_SUGGESTIONS}.",
            code=AIErrorCode.INVALID_INPUT.value,
            details={"field": "suggestion_count"},
        )

    email_purpose = _clean_text(
        raw_payload.get("email_purpose"),
        field_name="email_purpose",
        max_length=PHASE12_MAX_PURPOSE_CHARS,
    )
    additional_instructions = _clean_text(
        raw_payload.get("additional_instructions"),
        field_name="additional_instructions",
        max_length=PHASE12_MAX_INSTRUCTIONS_CHARS,
    )

    personalization = _extract_personalization(raw_payload)
    _, personalization_keys, personalization_block = build_personalization_payload(
        {"personalization": personalization}
    )

    category_meta = SUBJECT_CATEGORY_MAP[category]
    return {
        "email_body": email_body,
        "email_purpose": email_purpose,
        "category": category,
        "category_label": category_meta["label"],
        "category_guidance": category_meta["guidance"],
        "suggestion_count": suggestion_count,
        "additional_instructions": additional_instructions,
        "personalization": personalization,
        "personalization_keys": personalization_keys,
        "personalization_block": personalization_block,
        "alternative_angle": _clean_text(
            raw_payload.get("alternative_angle"),
            field_name="alternative_angle",
            max_length=240,
        ),
        "draft_id": raw_payload.get("draft_id") or None,
    }


def _clean_subject_line(raw_text: Any) -> str:
    if not isinstance(raw_text, str):
        return ""
    cleaned = _CONTROL_CHARS_RE.sub("", raw_text).replace("\r", " ").replace("\n", " ")
    cleaned = _HTML_TAG_RE.sub("", cleaned)
    cleaned = _SUBJECT_PREFIX_RE.sub("", cleaned).strip().strip('"').strip("'").strip()
    cleaned = " ".join(cleaned.split())
    return cleaned[:SUBJECT_MAX_CHARS]


def normalize_subject_result(
    parsed_json: Any,
    *,
    expected_count: int,
    category: str,
) -> Dict[str, Any]:
    if not isinstance(parsed_json, dict):
        raise AIResponseFormatError(
            "Subject Generator returned an invalid response structure.",
            code=AIErrorCode.INVALID_RESPONSE.value,
        )

    raw_subjects = parsed_json.get("subjects")
    if not isinstance(raw_subjects, list) or not raw_subjects:
        raise AIResponseFormatError(
            "Subject Generator did not return any subject suggestions.",
            code=AIErrorCode.EMPTY_RESPONSE.value,
        )

    suggestions: List[Dict[str, Any]] = []
    seen = set()
    for item in raw_subjects:
        if not isinstance(item, dict):
            continue
        text = _clean_subject_line(item.get("text"))
        if len(text) < 3 or text.lower() in _DISALLOWED_PLACEHOLDER_SUBJECTS:
            continue
        key = text.lower()
        if key in seen:
            continue
        seen.add(key)

        raw_reason = item.get("reason")
        reason = (
            _HTML_TAG_RE.sub("", _CONTROL_CHARS_RE.sub("", raw_reason)).strip()[:300]
            if isinstance(raw_reason, str) and raw_reason.strip()
            else "Reflects the main topic of your email."
        )
        char_count = len(text)
        suggestions.append(
            {
                "index": len(suggestions),
                "text": text,
                "reason": reason,
                "char_count": char_count,
                "mobile_friendly": char_count <= 60,
            }
        )
        if len(suggestions) >= expected_count:
            break

    if len(suggestions) < SUBJECT_MIN_SUGGESTIONS:
        raise AIResponseFormatError(
            f"Subject Generator returned fewer than {SUBJECT_MIN_SUGGESTIONS} valid, distinct subject suggestions.",
            code=AIErrorCode.INVALID_RESPONSE.value,
        )

    return {
        "category": category,
        "subjects": suggestions,
    }
