"""Reusable prompt composition and untrusted-input boundary manager.

Security guarantees:
- Strict separation between trusted `system_instruction` and untrusted `user_prompt` / `context`.
- Single-pass literal `{{ variable }}` substitution prevents recursive template injection
  and Python `.format()` attribute traversal.
- Enforces configurable `max_input_chars` to prevent oversized prompt payloads.
"""

from dataclasses import dataclass
import re
from typing import Any, Dict, Optional

from apps.ai_engine.constants import AIErrorCode
from apps.ai_engine.prompts.registry import PromptDefinition, PromptRegistry, default_prompt_registry
from apps.ai_engine.services.exceptions import AIValidationError

_PLACEHOLDER_RE = re.compile(r"\{\{\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*\}\}")
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


@dataclass(frozen=True)
class RenderedPrompt:
    """Fully rendered prompt ready for execution by AIService."""

    system_instruction: Optional[str]
    user_prompt: str
    prompt_name: str = ""
    prompt_version: str = ""
    feature: str = ""
    expects_json: bool = False
    response_schema: Optional[Dict[str, Any]] = None
    max_output_tokens: Optional[int] = None


class PromptManager:
    """Safely builds prompts from registered templates or direct instructions."""

    def __init__(
        self,
        registry: Optional[PromptRegistry] = None,
        *,
        max_input_chars: int = 20000,
    ):
        self.registry = registry or default_prompt_registry
        self.max_input_chars = max_input_chars

    def sanitize_user_text(self, text: Any, *, field_name: str = "input") -> str:
        """Normalize untrusted user text by removing null/control bytes and checking bounds."""
        if text is None:
            return ""
        if not isinstance(text, str):
            text = str(text)
        cleaned = _CONTROL_CHARS_RE.sub("", text).replace("\r\n", "\n").strip()
        if len(cleaned) > self.max_input_chars:
            raise AIValidationError(
                f"Input '{field_name}' exceeds maximum allowed length of {self.max_input_chars} characters.",
                code=AIErrorCode.INVALID_INPUT.value,
                details={"field": field_name, "max_chars": self.max_input_chars},
            )
        return cleaned

    def render_template_string(
        self,
        template: str,
        variables: Dict[str, Any],
        *,
        required_variables: tuple = (),
    ) -> str:
        """Substitute `{{var}}` placeholders in a single pass without recursive expansion."""
        safe_values: Dict[str, str] = {}
        missing = []
        for req_name in required_variables:
            raw_val = variables.get(req_name)
            if raw_val is None or (isinstance(raw_val, str) and not raw_val.strip()):
                missing.append(req_name)

        if missing:
            raise AIValidationError(
                f"Missing required prompt variable(s): {', '.join(missing)}.",
                code=AIErrorCode.INVALID_INPUT.value,
                details={"missing_variables": missing},
            )

        for key, value in variables.items():
            safe_values[str(key)] = self.sanitize_user_text(value, field_name=str(key))

        def _replace(match):
            var_name = match.group(1)
            return safe_values.get(var_name, "")

        rendered = _PLACEHOLDER_RE.sub(_replace, template)
        self._assert_within_budget(rendered)
        return rendered

    def render_registered(
        self,
        prompt_name: str,
        *,
        variables: Optional[Dict[str, Any]] = None,
        version: Optional[str] = None,
        context: Optional[str] = None,
    ) -> RenderedPrompt:
        """Render a registered PromptDefinition by name and optional version."""
        try:
            definition: PromptDefinition = self.registry.get(prompt_name, version=version)
        except KeyError as exc:
            raise AIValidationError(
                str(exc),
                code=AIErrorCode.INVALID_INPUT.value,
                details={"prompt_name": prompt_name, "version": version},
            ) from exc

        rendered_user = self.render_template_string(
            definition.user_template,
            variables or {},
            required_variables=definition.required_variables,
        )
        composed_user = self._attach_untrusted_context(rendered_user, context)
        self._assert_within_budget(composed_user)

        return RenderedPrompt(
            system_instruction=definition.system_instruction or None,
            user_prompt=composed_user,
            prompt_name=definition.name,
            prompt_version=definition.version,
            feature=definition.category,
            expects_json=definition.expects_json,
            response_schema=definition.response_schema,
            max_output_tokens=definition.max_output_tokens,
        )

    def build_direct_prompt(
        self,
        *,
        user_input: str,
        system_instruction: Optional[str] = None,
        context: Optional[str] = None,
        feature: str = "core_generation",
        expects_json: bool = False,
        response_schema: Optional[Dict[str, Any]] = None,
        max_output_tokens: Optional[int] = None,
    ) -> RenderedPrompt:
        """Build a prompt directly while isolating untrusted user input from system rules."""
        cleaned_input = self.sanitize_user_text(user_input, field_name="user_input")
        if not cleaned_input:
            raise AIValidationError(
                "AI prompt input cannot be empty.",
                code=AIErrorCode.INVALID_INPUT.value,
                details={"field": "user_input"},
            )

        cleaned_system = (
            _CONTROL_CHARS_RE.sub("", system_instruction).strip()
            if system_instruction
            else None
        )
        delimited_user = f"<user_input>\n{cleaned_input}\n</user_input>"
        composed_user = self._attach_untrusted_context(delimited_user, context)
        self._assert_within_budget(composed_user)

        return RenderedPrompt(
            system_instruction=cleaned_system,
            user_prompt=composed_user,
            feature=feature,
            expects_json=expects_json,
            response_schema=response_schema,
            max_output_tokens=max_output_tokens,
        )

    def _attach_untrusted_context(self, user_prompt: str, context: Optional[str]) -> str:
        if context is None:
            return user_prompt
        cleaned_context = self.sanitize_user_text(context, field_name="context")
        if not cleaned_context:
            return user_prompt
        return f"<context>\n{cleaned_context}\n</context>\n\n{user_prompt}"

    def _assert_within_budget(self, combined_prompt: str) -> None:
        if len(combined_prompt) > self.max_input_chars:
            raise AIValidationError(
                f"Combined AI prompt exceeds maximum allowed length of {self.max_input_chars} characters.",
                code=AIErrorCode.INVALID_INPUT.value,
                details={"max_chars": self.max_input_chars},
            )
