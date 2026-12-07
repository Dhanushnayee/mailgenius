"""Pure-Python stdlib unittest suite for core AI engine modules.

Runnable directly with `python3 -m unittest` even without Django/PostgreSQL installed,
verifying GeminiProvider, PromptManager, PromptRegistry, response_parser, exceptions,
and core.logging secret redaction end-to-end with deterministic mocks.
"""

import asyncio
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest

BACKEND_DIR = Path(__file__).resolve().parents[3]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from apps.ai_engine.constants import (
    AIErrorCode,
    DEFAULT_GEMINI_MODEL,
    is_deprecated_gemini_model,
    is_gemini_4_series_model,
    is_placeholder_api_key,
)
from apps.ai_engine.prompts.registry import default_prompt_registry
from apps.ai_engine.services.base_provider import AIGenerationRequest, ProviderConfig
from apps.ai_engine.services.exceptions import (
    AIAuthenticationError,
    AIConfigurationError,
    AIModelUnavailableError,
    AIRateLimitError,
    AIResponseFormatError,
    AITimeoutError,
    AIValidationError,
    sanitize_error_message,
)
from apps.ai_engine.services.gemini_provider import GeminiProvider
from apps.ai_engine.services.prompt_manager import PromptManager
from apps.ai_engine.services.response_parser import (
    extract_json_payload,
    parse_and_validate_response,
    parse_text_response,
    validate_json_schema,
)
from core.logging import redact_sensitive_text


class FakeHTTPStatusError(Exception):
    """Minimal exception simulating an SDK HTTP error with status_code and headers."""

    def __init__(self, message, status_code, headers=None):
        super().__init__(message)
        self.status_code = status_code
        self.response = SimpleNamespace(status_code=status_code, headers=headers or {})


class FakeGeminiModels:
    """Deterministic fake `client.models` recording calls and replaying scripted outcomes."""

    def __init__(self, outcomes):
        self._outcomes = list(outcomes)
        self.calls = []

    def generate_content(self, *, model, contents, config):
        self.calls.append({"model": model, "contents": contents, "config": config})
        outcome = self._outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def make_config(**overrides):
    defaults = {
        "provider_name": "gemini",
        "enabled": True,
        "api_key": "AIzaSyValidMockKeyForTestingOnly12345678",
        "model": DEFAULT_GEMINI_MODEL,
        "timeout_seconds": 15,
        "max_retries": 2,
        "retry_backoff_seconds": 0.5,
        "max_output_tokens": 512,
        "temperature": 0.4,
        "max_input_chars": 20000,
    }
    defaults.update(overrides)
    return ProviderConfig(**defaults)


class TestConstantsAndRedaction(unittest.TestCase):
    def test_deprecated_models_rejected(self):
        for deprecated in (
            "gemini-pro",
            "gemini-1.5-flash",
            "gemini-1.5-pro",
            "gemini-2.0-flash",
            "gemini-2.0-pro",
            "gemini-2.0-flash-thinking",
        ):
            self.assertTrue(is_deprecated_gemini_model(deprecated), deprecated)

        self.assertFalse(is_deprecated_gemini_model("gemini-4-hydrogen"))
        self.assertFalse(is_deprecated_gemini_model("gemini-2.5-flash"))

    def test_gemini_4_detection(self):
        self.assertTrue(is_gemini_4_series_model("gemini-4-hydrogen"))
        self.assertTrue(is_gemini_4_series_model("gemini-4-neon"))
        self.assertFalse(is_gemini_4_series_model("gemini-2.5-flash"))

    def test_placeholder_key_detection(self):
        for bad in ("", "   ", "MY_GEMINI_API_KEY", "your_gemini_api_key", "<paste-key>"):
            self.assertTrue(is_placeholder_api_key(bad), bad)
        self.assertFalse(is_placeholder_api_key("AIzaSyValidMockKeyForTestingOnly12345678"))

    def test_secret_redaction_strips_google_api_keys(self):
        leaked = "Request failed with key AIzaSySecretKeyMaterial9876543210abcd and x-goog-api-key=secret123"
        sanitized = sanitize_error_message(leaked)
        self.assertNotIn("AIzaSySecretKeyMaterial9876543210abcd", sanitized)
        self.assertNotIn("secret123", sanitized)

        logged = redact_sensitive_text(leaked)
        self.assertNotIn("AIzaSySecretKeyMaterial9876543210abcd", logged)
        self.assertNotIn("secret123", logged)


class TestResponseParser(unittest.TestCase):
    def test_plain_text_parsing_and_empty_rejection(self):
        self.assertEqual(parse_text_response("  Hello world \n"), "Hello world")
        with self.assertRaises(AIResponseFormatError) as ctx:
            parse_text_response("   ")
        self.assertEqual(ctx.exception.code, AIErrorCode.EMPTY_RESPONSE.value)

    def test_json_extraction_raw_and_fenced(self):
        self.assertEqual(extract_json_payload('{"status": "ok"}'), {"status": "ok"})
        self.assertEqual(
            extract_json_payload('```json\n{"status": "ok", "count": 2}\n```'),
            {"status": "ok", "count": 2},
        )
        with self.assertRaises(AIResponseFormatError):
            extract_json_payload("not valid json at all")

    def test_schema_validation_enforces_required_and_types(self):
        schema = {
            "type": "object",
            "required": ["status", "items"],
            "properties": {
                "status": {"type": "string", "enum": ["ok"]},
                "items": {"type": "array", "items": {"type": "string"}},
            },
            "additionalProperties": False,
        }
        validate_json_schema({"status": "ok", "items": ["a"]}, schema)

        with self.assertRaises(AIResponseFormatError):
            validate_json_schema({"status": "bad", "items": ["a"]}, schema)
        with self.assertRaises(AIResponseFormatError):
            validate_json_schema({"status": "ok"}, schema)
        with self.assertRaises(AIResponseFormatError):
            validate_json_schema({"status": "ok", "items": [123]}, schema)
        with self.assertRaises(AIResponseFormatError):
            validate_json_schema({"status": "ok", "items": [], "extra": True}, schema)

    def test_parse_and_validate_response_combined(self):
        text, parsed = parse_and_validate_response(
            '{"status": "ok"}',
            expects_json=True,
            response_schema={"type": "object", "required": ["status"]},
        )
        self.assertEqual(text, '{"status": "ok"}')
        self.assertEqual(parsed, {"status": "ok"})


class TestPromptManager(unittest.TestCase):
    def test_connectivity_ping_prompt_registered(self):
        manager = PromptManager(default_prompt_registry, max_input_chars=500)
        rendered = manager.render_registered("connectivity_ping", variables={"check_id": "abc123"})
        self.assertEqual(rendered.prompt_name, "connectivity_ping")
        self.assertEqual(rendered.prompt_version, "1.0.0")
        self.assertTrue(rendered.expects_json)
        self.assertIn("abc123", rendered.user_prompt)
        self.assertTrue(rendered.system_instruction)

    def test_missing_required_variable_raises_validation_error(self):
        manager = PromptManager(default_prompt_registry, max_input_chars=500)
        with self.assertRaises(AIValidationError):
            manager.render_registered("connectivity_ping", variables={})

    def test_single_pass_substitution_prevents_template_injection(self):
        manager = PromptManager(max_input_chars=500)
        rendered = manager.render_template_string(
            "Hello {{name}}, note: {{note}}",
            variables={"name": "{{note}}", "note": "SECRET_VALUE"},
            required_variables=("name", "note"),
        )
        self.assertEqual(rendered, "Hello {{note}}, note: SECRET_VALUE")

    def test_direct_prompt_delimits_untrusted_input_and_enforces_budget(self):
        manager = PromptManager(max_input_chars=120)
        rendered = manager.build_direct_prompt(
            user_input="Draft note",
            system_instruction="Be concise.",
            context="Prior context",
        )
        self.assertEqual(rendered.system_instruction, "Be concise.")
        self.assertIn("<user_input>\nDraft note\n</user_input>", rendered.user_prompt)
        self.assertIn("<context>\nPrior context\n</context>", rendered.user_prompt)

        with self.assertRaises(AIValidationError):
            manager.build_direct_prompt(user_input="x" * 200)


class TestGeminiProvider(unittest.TestCase):
    def test_config_validation_rejects_missing_key_disabled_and_deprecated_model(self):
        with self.assertRaises(AIConfigurationError) as missing_ctx:
            GeminiProvider(make_config(api_key="")).validate_config()
        self.assertEqual(missing_ctx.exception.code, AIErrorCode.NOT_CONFIGURED.value)

        with self.assertRaises(AIConfigurationError) as disabled_ctx:
            GeminiProvider(make_config(enabled=False)).validate_config()
        self.assertEqual(disabled_ctx.exception.code, AIErrorCode.DISABLED.value)

        with self.assertRaises(AIConfigurationError) as deprecated_ctx:
            GeminiProvider(make_config(model="gemini-1.5-flash")).validate_config()
        self.assertEqual(deprecated_ctx.exception.code, AIErrorCode.DEPRECATED_MODEL.value)

    def test_gemini_4_omits_temperature_and_extracts_usage(self):
        fake_response = SimpleNamespace(
            text='{"status": "ok"}',
            usage_metadata=SimpleNamespace(
                prompt_token_count=12,
                candidates_token_count=8,
                total_token_count=20,
            ),
            candidates=[SimpleNamespace(finish_reason="STOP")],
        )
        fake_models = FakeGeminiModels([fake_response])
        provider = GeminiProvider(
            make_config(model="gemini-4-hydrogen", temperature=0.7),
            client=SimpleNamespace(models=fake_models),
            sleep_fn=lambda _: None,
        )

        result = provider.generate(
            AIGenerationRequest(
                user_prompt="ping",
                system_instruction="Return JSON",
                expects_json=True,
                response_schema={"type": "object", "required": ["status"]},
            )
        )
        self.assertEqual(result.parsed_json, {"status": "ok"})
        self.assertEqual(result.usage.input_tokens, 12)
        self.assertEqual(result.usage.output_tokens, 8)
        self.assertEqual(result.usage.total_tokens, 20)
        self.assertEqual(result.attempt_count, 1)

        sent_config = fake_models.calls[0]["config"]
        if isinstance(sent_config, dict):
            self.assertNotIn("temperature", sent_config)
        else:
            self.assertIsNone(getattr(sent_config, "temperature", None))

    def test_missing_usage_metadata_stays_none(self):
        fake_response = SimpleNamespace(text="Hello", usage_metadata=None, candidates=[])
        provider = GeminiProvider(
            make_config(),
            client=SimpleNamespace(models=FakeGeminiModels([fake_response])),
            sleep_fn=lambda _: None,
        )
        result = provider.generate(AIGenerationRequest(user_prompt="hi"))
        self.assertIsNone(result.usage.input_tokens)
        self.assertIsNone(result.usage.output_tokens)
        self.assertIsNone(result.usage.total_tokens)
        self.assertFalse(result.usage.is_available)

    def test_retryable_errors_retry_with_retry_after_and_recover(self):
        slept = []
        fake_models = FakeGeminiModels(
            [
                FakeHTTPStatusError("Rate limited", status_code=429, headers={"Retry-After": "2"}),
                TimeoutError("Request timed out"),
                SimpleNamespace(text="Recovered", usage_metadata=None, candidates=[]),
            ]
        )
        provider = GeminiProvider(
            make_config(max_retries=2),
            client=SimpleNamespace(models=fake_models),
            sleep_fn=lambda delay: slept.append(delay),
            jitter_fn=lambda a, b: 0.0,
        )
        result = provider.generate(AIGenerationRequest(user_prompt="retry me"))
        self.assertEqual(result.text, "Recovered")
        self.assertEqual(result.attempt_count, 3)
        self.assertEqual(len(fake_models.calls), 3)
        self.assertEqual(slept[0], 2.0)

    def test_non_retryable_errors_fail_immediately_and_never_leak_key(self):
        slept = []
        secret = "AIzaSyDoNotLeakThisKey1234567890abcdef"
        fake_models = FakeGeminiModels(
            [FakeHTTPStatusError(f"API key not valid: {secret}", status_code=401)]
        )
        provider = GeminiProvider(
            make_config(api_key=secret, max_retries=3),
            client=SimpleNamespace(models=fake_models),
            sleep_fn=lambda delay: slept.append(delay),
        )
        with self.assertRaises(AIAuthenticationError) as ctx:
            provider.generate(AIGenerationRequest(user_prompt="auth fail"))

        self.assertEqual(len(fake_models.calls), 1)
        self.assertEqual(slept, [])
        self.assertNotIn(secret, ctx.exception.message)

    def test_404_model_unavailable_does_not_retry_or_switch_models(self):
        fake_models = FakeGeminiModels(
            [FakeHTTPStatusError("Model not found", status_code=404)]
        )
        provider = GeminiProvider(
            make_config(model="gemini-4-hydrogen", max_retries=2),
            client=SimpleNamespace(models=fake_models),
            sleep_fn=lambda _: None,
        )
        with self.assertRaises(AIModelUnavailableError):
            provider.generate(AIGenerationRequest(user_prompt="test"))
        self.assertEqual(len(fake_models.calls), 1)
        self.assertEqual(fake_models.calls[0]["model"], "gemini-4-hydrogen")

    def test_async_generate_retries_and_succeeds(self):
        fake_models = FakeGeminiModels(
            [
                TimeoutError("timed out"),
                SimpleNamespace(text="Async ok", usage_metadata=None, candidates=[]),
            ]
        )

        async def _no_sleep(_):
            return None

        provider = GeminiProvider(
            make_config(max_retries=1),
            client=SimpleNamespace(models=fake_models),
            async_sleep_fn=_no_sleep,
        )
        result = asyncio.run(provider.agenerate(AIGenerationRequest(user_prompt="async")))
        self.assertEqual(result.text, "Async ok")
        self.assertEqual(result.attempt_count, 2)

    def test_exhausted_retries_raise_timeout(self):
        fake_models = FakeGeminiModels([TimeoutError("t1"), TimeoutError("t2")])
        provider = GeminiProvider(
            make_config(max_retries=1),
            client=SimpleNamespace(models=fake_models),
            sleep_fn=lambda _: None,
        )
        with self.assertRaises(AITimeoutError):
            provider.generate(AIGenerationRequest(user_prompt="timeout"))
        self.assertEqual(len(fake_models.calls), 2)

    def test_429_exhausted_raises_rate_limit(self):
        fake_models = FakeGeminiModels(
            [FakeHTTPStatusError("429 rate limit", status_code=429)]
        )
        provider = GeminiProvider(
            make_config(max_retries=0),
            client=SimpleNamespace(models=fake_models),
            sleep_fn=lambda _: None,
        )
        with self.assertRaises(AIRateLimitError):
            provider.generate(AIGenerationRequest(user_prompt="429"))


if __name__ == "__main__":
    unittest.main()
