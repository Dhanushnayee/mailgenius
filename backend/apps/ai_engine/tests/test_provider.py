"""Django SimpleTestCase suite verifying GeminiProvider configuration, retries, and parsing."""

from types import SimpleNamespace

from django.test import SimpleTestCase

from apps.ai_engine.constants import AIErrorCode, DEFAULT_GEMINI_MODEL
from apps.ai_engine.services.base_provider import AIGenerationRequest, ProviderConfig
from apps.ai_engine.services.exceptions import (
    AIAuthenticationError,
    AIConfigurationError,
    AIModelUnavailableError,
    AIResponseFormatError,
    AITimeoutError,
)
from apps.ai_engine.services.gemini_provider import GeminiProvider


class _StubError(Exception):
    def __init__(self, message, status_code, headers=None):
        super().__init__(message)
        self.status_code = status_code
        self.response = SimpleNamespace(status_code=status_code, headers=headers or {})


class _StubModels:
    def __init__(self, outcomes):
        self._outcomes = list(outcomes)
        self.calls = []

    def generate_content(self, *, model, contents, config):
        self.calls.append({"model": model, "contents": contents, "config": config})
        outcome = self._outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def _make_config(**overrides):
    data = {
        "provider_name": "gemini",
        "enabled": True,
        "api_key": "AIzaSyDjangoTestMockKey1234567890abcdef",
        "model": DEFAULT_GEMINI_MODEL,
        "timeout_seconds": 20,
        "max_retries": 2,
        "retry_backoff_seconds": 0.25,
        "max_output_tokens": 512,
        "temperature": 0.4,
        "max_input_chars": 20000,
    }
    data.update(overrides)
    return ProviderConfig(**data)


class GeminiProviderTestCase(SimpleTestCase):
    def test_missing_api_key_fails_gracefully(self):
        provider = GeminiProvider(_make_config(api_key=""))
        self.assertFalse(provider.is_configured())
        with self.assertRaises(AIConfigurationError) as ctx:
            provider.validate_config()
        self.assertEqual(ctx.exception.code, AIErrorCode.NOT_CONFIGURED.value)

    def test_deprecated_model_rejected_explicitly(self):
        provider = GeminiProvider(_make_config(model="gemini-1.5-pro"))
        with self.assertRaises(AIConfigurationError) as ctx:
            provider.validate_config()
        self.assertEqual(ctx.exception.code, AIErrorCode.DEPRECATED_MODEL.value)

    def test_mocked_success_and_token_extraction(self):
        stub = _StubModels(
            [
                SimpleNamespace(
                    text='{"status": "ok"}',
                    usage_metadata=SimpleNamespace(
                        prompt_token_count=15,
                        candidates_token_count=5,
                        total_token_count=20,
                    ),
                    candidates=[SimpleNamespace(finish_reason="STOP")],
                )
            ]
        )
        provider = GeminiProvider(
            _make_config(),
            client=SimpleNamespace(models=stub),
            sleep_fn=lambda _: None,
        )
        result = provider.generate(
            AIGenerationRequest(
                user_prompt="ping",
                expects_json=True,
                response_schema={"type": "object", "required": ["status"]},
            )
        )
        self.assertEqual(result.model, DEFAULT_GEMINI_MODEL)
        self.assertEqual(result.parsed_json, {"status": "ok"})
        self.assertEqual(result.usage.total_tokens, 20)

    def test_malformed_json_raises_response_format_error(self):
        stub = _StubModels([SimpleNamespace(text="not-json", usage_metadata=None, candidates=[])])
        provider = GeminiProvider(
            _make_config(),
            client=SimpleNamespace(models=stub),
            sleep_fn=lambda _: None,
        )
        with self.assertRaises(AIResponseFormatError):
            provider.generate(AIGenerationRequest(user_prompt="ping", expects_json=True))

    def test_transient_timeout_retries_then_succeeds(self):
        stub = _StubModels(
            [
                TimeoutError("timed out"),
                SimpleNamespace(text="hello", usage_metadata=None, candidates=[]),
            ]
        )
        provider = GeminiProvider(
            _make_config(max_retries=2),
            client=SimpleNamespace(models=stub),
            sleep_fn=lambda _: None,
        )
        result = provider.generate(AIGenerationRequest(user_prompt="hi"))
        self.assertEqual(result.text, "hello")
        self.assertEqual(result.attempt_count, 2)

    def test_timeout_exhausted_raises_ai_timeout_error(self):
        stub = _StubModels([TimeoutError("t1"), TimeoutError("t2")])
        provider = GeminiProvider(
            _make_config(max_retries=1),
            client=SimpleNamespace(models=stub),
            sleep_fn=lambda _: None,
        )
        with self.assertRaises(AITimeoutError):
            provider.generate(AIGenerationRequest(user_prompt="hi"))

    def test_401_and_404_never_retry(self):
        stub_401 = _StubModels([_StubError("Invalid API key", status_code=401)])
        p1 = GeminiProvider(
            _make_config(max_retries=3),
            client=SimpleNamespace(models=stub_401),
            sleep_fn=lambda _: None,
        )
        with self.assertRaises(AIAuthenticationError):
            p1.generate(AIGenerationRequest(user_prompt="hi"))
        self.assertEqual(len(stub_401.calls), 1)

        stub_404 = _StubModels([_StubError("Model not found", status_code=404)])
        p2 = GeminiProvider(
            _make_config(max_retries=3),
            client=SimpleNamespace(models=stub_404),
            sleep_fn=lambda _: None,
        )
        with self.assertRaises(AIModelUnavailableError):
            p2.generate(AIGenerationRequest(user_prompt="hi"))
        self.assertEqual(len(stub_404.calls), 1)
