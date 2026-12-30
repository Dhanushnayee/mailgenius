"""Strict plain-text and structured JSON response parsing and schema validation.

Security guarantees:
- Uses Python stdlib `json.loads` only; never uses `eval`, `exec`, or dynamic code execution.
- Rejects empty responses and malformed JSON deterministically.
"""

import json
import re
from typing import Any, Dict, Optional, Tuple

from apps.ai_engine.constants import AIErrorCode
from apps.ai_engine.services.exceptions import AIResponseFormatError

_FENCED_JSON_RE = re.compile(
    r"^\s*```(?:json)?\s*\n?(?P<body>[\s\S]*?)\n?\s*```\s*$",
    re.IGNORECASE,
)


def parse_text_response(raw_text: Optional[str]) -> str:
    """Normalize plain text output and fail cleanly if the provider returned empty text."""
    if raw_text is None:
        raise AIResponseFormatError(
            "The AI provider returned an empty response.",
            code=AIErrorCode.EMPTY_RESPONSE.value,
        )
    normalized = str(raw_text).strip()
    if not normalized:
        raise AIResponseFormatError(
            "The AI provider returned an empty response.",
            code=AIErrorCode.EMPTY_RESPONSE.value,
        )
    return normalized


def extract_json_payload(raw_text: Optional[str]) -> Any:
    """Parse a JSON response safely, unwrapping a single fenced JSON code block if present."""
    normalized = parse_text_response(raw_text)

    fenced_match = _FENCED_JSON_RE.match(normalized)
    candidate = fenced_match.group("body").strip() if fenced_match else normalized

    try:
        return json.loads(candidate)
    except json.JSONDecodeError:
        # Attempt a single conservative extraction if the model prefixed/suffixed prose around JSON.
        first_obj = candidate.find("{")
        last_obj = candidate.rfind("}")
        if first_obj != -1 and last_obj > first_obj:
            try:
                return json.loads(candidate[first_obj : last_obj + 1])
            except json.JSONDecodeError:
                pass

        first_arr = candidate.find("[")
        last_arr = candidate.rfind("]")
        if first_arr != -1 and last_arr > first_arr:
            try:
                return json.loads(candidate[first_arr : last_arr + 1])
            except json.JSONDecodeError:
                pass

        raise AIResponseFormatError(
            "The AI provider returned malformed JSON output.",
            code=AIErrorCode.INVALID_RESPONSE.value,
        )


def _matches_type(value: Any, expected_type: str) -> bool:
    if expected_type == "object":
        return isinstance(value, dict)
    if expected_type == "array":
        return isinstance(value, list)
    if expected_type == "string":
        return isinstance(value, str)
    if expected_type == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected_type == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected_type == "boolean":
        return isinstance(value, bool)
    if expected_type == "null":
        return value is None
    return True


def validate_json_schema(data: Any, schema: Dict[str, Any], path: str = "$") -> None:
    """Validate parsed JSON data against a lightweight JSON Schema subset."""
    if not isinstance(schema, dict):
        return

    expected_type = schema.get("type")
    if expected_type:
        allowed_types = expected_type if isinstance(expected_type, list) else [expected_type]
        if not any(_matches_type(data, t) for t in allowed_types):
            raise AIResponseFormatError(
                f"Structured AI output failed type validation at '{path}'.",
                code=AIErrorCode.INVALID_RESPONSE.value,
                details={"path": path, "expected_type": expected_type},
            )

    if "enum" in schema and data not in schema["enum"]:
        raise AIResponseFormatError(
            f"Structured AI output failed enum validation at '{path}'.",
            code=AIErrorCode.INVALID_RESPONSE.value,
            details={"path": path},
        )

    if isinstance(data, str):
        min_length = schema.get("minLength")
        max_length = schema.get("maxLength")
        if min_length is not None and len(data) < min_length:
            raise AIResponseFormatError(
                f"Structured AI output at '{path}' is shorter than allowed.",
                code=AIErrorCode.INVALID_RESPONSE.value,
                details={"path": path},
            )
        if max_length is not None and len(data) > max_length:
            raise AIResponseFormatError(
                f"Structured AI output at '{path}' exceeds maximum length.",
                code=AIErrorCode.INVALID_RESPONSE.value,
                details={"path": path},
            )

    if isinstance(data, dict):
        required_fields = schema.get("required", [])
        for field_name in required_fields:
            if field_name not in data:
                raise AIResponseFormatError(
                    f"Structured AI output is missing required field '{field_name}'.",
                    code=AIErrorCode.INVALID_RESPONSE.value,
                    details={"path": f"{path}.{field_name}"},
                )

        properties = schema.get("properties", {})
        if schema.get("additionalProperties") is False:
            extra_keys = sorted(set(data.keys()) - set(properties.keys()))
            if extra_keys:
                raise AIResponseFormatError(
                    f"Structured AI output included unexpected fields at '{path}'.",
                    code=AIErrorCode.INVALID_RESPONSE.value,
                    details={"path": path, "unexpected_fields": extra_keys},
                )

        for key, prop_schema in properties.items():
            if key in data:
                validate_json_schema(data[key], prop_schema, path=f"{path}.{key}")

    if isinstance(data, list):
        min_items = schema.get("minItems")
        max_items = schema.get("maxItems")
        if min_items is not None and len(data) < min_items:
            raise AIResponseFormatError(
                f"Structured AI output array at '{path}' has too few items.",
                code=AIErrorCode.INVALID_RESPONSE.value,
                details={"path": path},
            )
        if max_items is not None and len(data) > max_items:
            raise AIResponseFormatError(
                f"Structured AI output array at '{path}' exceeds maximum items.",
                code=AIErrorCode.INVALID_RESPONSE.value,
                details={"path": path},
            )
        item_schema = schema.get("items")
        if isinstance(item_schema, dict):
            for idx, item in enumerate(data):
                validate_json_schema(item, item_schema, path=f"{path}[{idx}]")


def parse_and_validate_response(
    raw_text: Optional[str],
    *,
    expects_json: bool = False,
    response_schema: Optional[Dict[str, Any]] = None,
) -> Tuple[str, Optional[Any]]:
    """Parse and optionally validate AI provider text into `(normalized_text, parsed_json)`."""
    normalized_text = parse_text_response(raw_text)
    if not expects_json and response_schema is None:
        return normalized_text, None

    parsed = extract_json_payload(normalized_text)
    if response_schema is not None:
        validate_json_schema(parsed, response_schema)
    return normalized_text, parsed
