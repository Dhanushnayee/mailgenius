"""Pure-Python validation, personalization, and safe HTML conversion helpers for Phase 10.

Zero Django imports so these functions can be directly unit-tested with Python stdlib
as well as imported cleanly by Django services and serializers.
"""

import html
import re
from typing import Any, Dict, List, Tuple

from apps.ai_engine.constants import (
    AIErrorCode,
    ALLOWED_PERSONALIZATION_FIELDS,
    CommunicationStyle,
    EMAIL_CATEGORY_MAP,
    EMAIL_GEN_MAX_CONTEXT_CHARS,
    EMAIL_GEN_MAX_INSTRUCTIONS_CHARS,
    EMAIL_GEN_MAX_KEY_POINTS,
    EMAIL_GEN_MAX_KEY_POINT_CHARS,
    EMAIL_GEN_MAX_PURPOSE_CHARS,
    EMAIL_GEN_MAX_SHORT_FIELD_CHARS,
    EMAIL_GEN_MAX_VARIATIONS,
    EMAIL_GEN_MIN_VARIATIONS,
)
from apps.ai_engine.services.exceptions import AIResponseFormatError, AIValidationError
from apps.emails.sanitizer import sanitize_email_html

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_LEADING_SUBJECT_RE = re.compile(r"^\s*subject\s*:[^\n]*\n+", re.IGNORECASE)
_MULTI_BLANK_LINES_RE = re.compile(r"\n{3,}")

_PERSONALIZATION_LABELS = {
    "sender_name": "Sender Name",
    "sender_role": "Sender Role",
    "sender_organization": "Sender Organization",
    "recipient_name": "Recipient Name",
    "recipient_role": "Recipient Role",
    "recipient_organization": "Recipient Organization",
    "relationship": "Relationship",
}

_VALID_STYLES = {item.value for item in CommunicationStyle}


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


def validate_email_generation_input(raw_payload: Any) -> Dict[str, Any]:
    """Validate and normalize raw Phase 10 email generation inputs deterministically."""
    if not isinstance(raw_payload, dict):
        raise AIValidationError(
            "Email generation payload must be a JSON object.",
            code=AIErrorCode.INVALID_INPUT.value,
        )

    category = _clean_text(
        raw_payload.get("category") or "general",
        field_name="category",
        max_length=64,
    ).lower() or "general"
    if category not in EMAIL_CATEGORY_MAP:
        raise AIValidationError(
            f"Unsupported email generation category '{category}'.",
            code=AIErrorCode.INVALID_INPUT.value,
            details={"field": "category"},
        )

    communication_style = _clean_text(
        raw_payload.get("communication_style") or CommunicationStyle.PROFESSIONAL.value,
        field_name="communication_style",
        max_length=24,
    ).lower() or CommunicationStyle.PROFESSIONAL.value
    if communication_style not in _VALID_STYLES:
        raise AIValidationError(
            f"Unsupported communication style '{communication_style}'. Choose professional, formal, or informal.",
            code=AIErrorCode.INVALID_INPUT.value,
            details={"field": "communication_style"},
        )

    raw_variation_count = raw_payload.get("variation_count", 1)
    if isinstance(raw_variation_count, bool):
        raise AIValidationError(
            "variation_count must be an integer between 1 and 3.",
            code=AIErrorCode.INVALID_INPUT.value,
            details={"field": "variation_count"},
        )
    try:
        variation_count = int(raw_variation_count)
    except (TypeError, ValueError) as exc:
        raise AIValidationError(
            "variation_count must be an integer between 1 and 3.",
            code=AIErrorCode.INVALID_INPUT.value,
            details={"field": "variation_count"},
        ) from exc

    if not (EMAIL_GEN_MIN_VARIATIONS <= variation_count <= EMAIL_GEN_MAX_VARIATIONS):
        raise AIValidationError(
            f"variation_count must be between {EMAIL_GEN_MIN_VARIATIONS} and {EMAIL_GEN_MAX_VARIATIONS}.",
            code=AIErrorCode.INVALID_INPUT.value,
            details={"field": "variation_count"},
        )

    purpose = _clean_text(
        raw_payload.get("purpose"),
        field_name="purpose",
        max_length=EMAIL_GEN_MAX_PURPOSE_CHARS,
    )
    background_context = _clean_text(
        raw_payload.get("background_context"),
        field_name="background_context",
        max_length=EMAIL_GEN_MAX_CONTEXT_CHARS,
    )
    additional_instructions = _clean_text(
        raw_payload.get("additional_instructions"),
        field_name="additional_instructions",
        max_length=EMAIL_GEN_MAX_INSTRUCTIONS_CHARS,
    )

    raw_key_points = raw_payload.get("key_points")
    key_points: List[str] = []
    if raw_key_points is not None:
        if not isinstance(raw_key_points, list):
            raise AIValidationError(
                "key_points must be a list of strings.",
                code=AIErrorCode.INVALID_INPUT.value,
                details={"field": "key_points"},
            )
        if len(raw_key_points) > EMAIL_GEN_MAX_KEY_POINTS:
            raise AIValidationError(
                f"key_points supports at most {EMAIL_GEN_MAX_KEY_POINTS} items.",
                code=AIErrorCode.INVALID_INPUT.value,
                details={"field": "key_points", "max_items": EMAIL_GEN_MAX_KEY_POINTS},
            )
        for index, item in enumerate(raw_key_points):
            cleaned_point = _clean_text(
                item,
                field_name=f"key_points[{index}]",
                max_length=EMAIL_GEN_MAX_KEY_POINT_CHARS,
            )
            if cleaned_point:
                key_points.append(cleaned_point)

    if not (purpose or background_context or additional_instructions or key_points):
        raise AIValidationError(
            "Provide an email purpose, instruction, background context, or at least one key point.",
            code=AIErrorCode.INVALID_INPUT.value,
            details={"field": "purpose"},
        )

    personalization: Dict[str, str] = {}
    for field_name in ALLOWED_PERSONALIZATION_FIELDS:
        cleaned_val = _clean_text(
            raw_payload.get(field_name),
            field_name=field_name,
            max_length=EMAIL_GEN_MAX_SHORT_FIELD_CHARS,
        )
        if cleaned_val:
            personalization[field_name] = cleaned_val

    category_meta = EMAIL_CATEGORY_MAP[category]

    return {
        "category": category,
        "category_group": category_meta["group"],
        "category_label": category_meta["label"],
        "category_guidance": category_meta["guidance"],
        "communication_style": communication_style,
        "variation_count": variation_count,
        "purpose": purpose,
        "background_context": background_context,
        "key_points": key_points,
        "additional_instructions": additional_instructions,
        "personalization": personalization,
        "draft_id": raw_payload.get("draft_id") or None,
        "parent_record_id": raw_payload.get("parent_record_id") or None,
        "alternative_angle": _clean_text(
            raw_payload.get("alternative_angle"),
            field_name="alternative_angle",
            max_length=240,
        ),
    }


def build_personalization_payload(validated: Dict[str, Any]) -> Tuple[Dict[str, str], List[str], str]:
    """Build the minimal explicit personalization payload and prompt text block.

    Guarantees that ONLY non-empty fields explicitly provided by the user are included.
    """
    personalization = validated.get("personalization") or {}
    filtered = {
        key: personalization[key]
        for key in ALLOWED_PERSONALIZATION_FIELDS
        if personalization.get(key)
    }
    used_keys = list(filtered.keys())
    if not filtered:
        return {}, [], "No optional sender or recipient personalization fields provided."

    lines = [f"- {_PERSONALIZATION_LABELS[key]} ({key}): {value}" for key, value in filtered.items()]
    return filtered, used_keys, "\n".join(lines)


def build_email_brief_block(validated: Dict[str, Any]) -> str:
    """Format the validated user email brief into a structured plain-text block."""
    sections: List[str] = []
    if validated.get("purpose"):
        sections.append(f"Primary Goal / Purpose:\n{validated['purpose']}")
    if validated.get("background_context"):
        sections.append(f"Background Context:\n{validated['background_context']}")
    if validated.get("key_points"):
        bullet_lines = "\n".join(f"- {point}" for point in validated["key_points"])
        sections.append(f"Key Points to Cover:\n{bullet_lines}")
    if validated.get("additional_instructions"):
        sections.append(f"Additional User Instructions:\n{validated['additional_instructions']}")
    return "\n\n".join(sections)


def build_purpose_summary(validated: Dict[str, Any], max_length: int = 160) -> str:
    """Extract a short privacy-minimized metadata summary for history display."""
    candidate = (
        validated.get("purpose")
        or validated.get("additional_instructions")
        or (validated.get("key_points")[0] if validated.get("key_points") else "")
        or validated.get("background_context")
        or validated.get("category_label")
        or "Generated email"
    )
    single_line = " ".join(str(candidate).split())
    if len(single_line) <= max_length:
        return single_line
    return f"{single_line[: max_length - 1].rstrip()}…"


def strip_accidental_subject_header(body_text: str) -> str:
    """Remove an accidental leading 'Subject: ...' line if a model ever emits one."""
    cleaned = str(body_text or "").replace("\r\n", "\n").strip()
    cleaned = _LEADING_SUBJECT_RE.sub("", cleaned).strip()
    return _MULTI_BLANK_LINES_RE.sub("\n\n", cleaned)


def plain_text_to_safe_html(body_text: str) -> Tuple[str, str, int, int]:
    """Convert plain-text email body into paragraph-preserving, strictly sanitized HTML.

    Security guarantee:
    - Escapes all HTML special characters (`<`, `>`, `&`) before constructing `<p>` / `<br>` markup,
      so raw HTML/scripts/event handlers emitted by an LLM can NEVER execute.
    - Passes the resulting HTML through Phase 8's `sanitize_email_html` so the exact same
      allowlist policy governs generated content and saved drafts.
    """
    normalized = strip_accidental_subject_header(body_text)
    if not normalized:
        raise AIResponseFormatError(
            "Generated email body was empty.",
            code=AIErrorCode.EMPTY_RESPONSE.value,
        )

    paragraphs = [block.strip() for block in re.split(r"\n\s*\n", normalized) if block.strip()]
    html_blocks = []
    for paragraph in paragraphs:
        escaped_lines = [html.escape(line.strip(), quote=False) for line in paragraph.split("\n")]
        html_blocks.append(f"<p>{'<br>'.join(escaped_lines)}</p>")

    raw_html = "".join(html_blocks)
    safe_html, _, _, _ = sanitize_email_html(raw_html)
    word_count = len(normalized.split()) if normalized else 0
    char_count = len(normalized)
    return safe_html, normalized, word_count, char_count


def _normalize_string_list(raw_list: Any, *, max_items: int = 15, max_item_chars: int = 240) -> List[str]:
    if not isinstance(raw_list, list):
        return []
    result: List[str] = []
    seen = set()
    for item in raw_list:
        if not isinstance(item, str):
            continue
        cleaned = _CONTROL_CHARS_RE.sub("", item).strip()
        if not cleaned or len(cleaned) > max_item_chars:
            continue
        lowered = cleaned.lower()
        if lowered not in seen:
            seen.add(lowered)
            result.append(cleaned)
        if len(result) >= max_items:
            break
    return result


def _normalize_single_variation(
    raw_item: Dict[str, Any],
    *,
    index: int,
    supplied_personalization_keys: List[str],
) -> Dict[str, Any]:
    if not isinstance(raw_item, dict):
        raise AIResponseFormatError(
            "Generated email variation was not a valid JSON object.",
            code=AIErrorCode.INVALID_RESPONSE.value,
        )

    raw_body = raw_item.get("body_text")
    if not isinstance(raw_body, str) or not raw_body.strip():
        raise AIResponseFormatError(
            "Generated email variation returned an empty body.",
            code=AIErrorCode.EMPTY_RESPONSE.value,
        )

    safe_html, normalized_text, word_count, char_count = plain_text_to_safe_html(raw_body)
    if len(normalized_text) < 10:
        raise AIResponseFormatError(
            "Generated email body was unexpectedly short.",
            code=AIErrorCode.INVALID_RESPONSE.value,
        )

    raw_label = raw_item.get("label")
    label = (
        _CONTROL_CHARS_RE.sub("", raw_label).strip()[:120]
        if isinstance(raw_label, str) and raw_label.strip()
        else f"Option {index + 1}"
    )

    raw_notes = raw_item.get("generation_notes")
    generation_notes = (
        _CONTROL_CHARS_RE.sub("", raw_notes).strip()[:1000]
        if isinstance(raw_notes, str)
        else ""
    )

    missing_information = _normalize_string_list(
        raw_item.get("missing_information"), max_items=15, max_item_chars=240
    )

    supplied_set = set(supplied_personalization_keys)
    raw_used = _normalize_string_list(
        raw_item.get("used_personalization"), max_items=20, max_item_chars=64
    )
    # Only report personalization keys that were actually provided by the user.
    used_personalization = [key for key in raw_used if key in supplied_set]

    return {
        "index": index,
        "label": label,
        "body_text": normalized_text,
        "body_html": safe_html,
        "word_count": word_count,
        "char_count": char_count,
        "generation_notes": generation_notes,
        "missing_information": missing_information,
        "used_personalization": used_personalization,
    }


def normalize_generation_variations(
    parsed_json: Any,
    *,
    expected_count: int,
    supplied_personalization_keys: List[str],
) -> List[Dict[str, Any]]:
    """Normalize and validate structured Gemini JSON output into 1..3 safe variations."""
    if not isinstance(parsed_json, dict):
        raise AIResponseFormatError(
            "AI email generation returned an invalid response structure.",
            code=AIErrorCode.INVALID_RESPONSE.value,
        )

    if expected_count == 1 and "variations" not in parsed_json:
        return [
            _normalize_single_variation(
                parsed_json,
                index=0,
                supplied_personalization_keys=supplied_personalization_keys,
            )
        ]

    raw_variations = parsed_json.get("variations")
    if not isinstance(raw_variations, list) or not raw_variations:
        raise AIResponseFormatError(
            "AI email generation did not return any valid variations.",
            code=AIErrorCode.INVALID_RESPONSE.value,
        )

    normalized: List[Dict[str, Any]] = []
    for idx, item in enumerate(raw_variations[:expected_count]):
        normalized.append(
            _normalize_single_variation(
                item,
                index=idx,
                supplied_personalization_keys=supplied_personalization_keys,
            )
        )
    return normalized
