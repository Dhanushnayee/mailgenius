"""Django TestCase suite verifying AIService orchestration, prompt rendering, and single-row logging."""

from types import SimpleNamespace

from django.contrib.auth import get_user_model
from django.test import TestCase

from apps.ai_engine.constants import AIErrorCode, AIFeatureCategory, AIRequestStatus, DEFAULT_GEMINI_MODEL
from apps.ai_engine.models import AIRequest, AIUsage
from apps.ai_engine.services.ai_service import AIService
from apps.ai_engine.services.base_provider import ProviderConfig
from apps.ai_engine.services.exceptions import AITimeoutError
from apps.ai_engine.services.gemini_provider import GeminiProvider

User = get_user_model()


class _FakeModels:
    def __init__(self, outcomes):
        self._outcomes = list(outcomes)
        self.calls = []

    def generate_content(self, *, model, contents, config):
        self.calls.append({"model": model, "contents": contents, "config": config})
        outcome = self._outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def _make_provider(outcomes, **config_overrides):
    cfg = {
        "provider_name": "gemini",
        "enabled": True,
        "api_key": "AIzaSyServiceTestMockKey1234567890abcdef",
        "model": DEFAULT_GEMINI_MODEL,
        "timeout_seconds": 15,
        "max_retries": 2,
        "retry_backoff_seconds": 0.1,
        "max_output_tokens": 512,
        "temperature": 0.4,
        "max_input_chars": 20000,
    }
    cfg.update(config_overrides)
    fake_models = _FakeModels(outcomes)
    provider = GeminiProvider(
        ProviderConfig(**cfg),
        client=SimpleNamespace(models=fake_models),
        sleep_fn=lambda _: None,
    )
    return provider, fake_models


class AIServiceTestCase(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="ai-service-user@example.com",
            password="StrongPassword123!",
            first_name="AI Service",
            last_name="Tester",
            is_email_verified=True,
        )

    def test_get_status_does_not_call_external_gemini_api(self):
        provider, fake_models = _make_provider([])
        service = AIService(provider=provider)
        status_payload = service.get_status(user=self.user)

        self.assertTrue(status_payload["configured"])
        self.assertEqual(status_payload["status"], "ready")
        self.assertEqual(status_payload["model"], DEFAULT_GEMINI_MODEL)
        self.assertEqual(len(fake_models.calls), 0)
        self.assertNotIn("api_key", status_payload)

    def test_test_connection_records_one_request_even_after_retry(self):
        provider, fake_models = _make_provider(
            [
                TimeoutError("transient timeout"),
                SimpleNamespace(
                    text='{"status": "ok", "service": "gemini"}',
                    usage_metadata=SimpleNamespace(
                        prompt_token_count=21,
                        candidates_token_count=9,
                        total_token_count=30,
                    ),
                    candidates=[SimpleNamespace(finish_reason="STOP")],
                ),
            ]
        )
        service = AIService(provider=provider)
        result = service.test_connection(self.user)

        self.assertTrue(result["connected"])
        self.assertEqual(result["attempt_count"], 2)
        self.assertEqual(result["usage"]["total_tokens"], 30)
        self.assertEqual(len(fake_models.calls), 2)

        # Must record exactly ONE logical AIRequest and ONE AIUsage increment (not 2 per retry).
        self.assertEqual(AIRequest.objects.filter(user=self.user).count(), 1)
        req = AIRequest.objects.get(user=self.user)
        self.assertEqual(req.feature, AIFeatureCategory.CONNECTIVITY_TEST.value)
        self.assertEqual(req.request_status, AIRequestStatus.SUCCEEDED.value)
        self.assertEqual(req.prompt_name, "connectivity_ping")
        self.assertEqual(req.total_token_count, 30)

        usage = AIUsage.objects.get(user=self.user)
        self.assertEqual(usage.request_count, 1)
        self.assertEqual(usage.successful_request_count, 1)
        self.assertEqual(usage.failed_request_count, 0)
        self.assertEqual(usage.total_tokens, 30)

    def test_failed_request_is_logged_with_safe_error_code(self):
        provider, _ = _make_provider([TimeoutError("t1"), TimeoutError("t2")], max_retries=1)
        service = AIService(provider=provider)

        with self.assertRaises(AITimeoutError):
            service.generate_text(user=self.user, user_input="Hello world")

        self.assertEqual(AIRequest.objects.filter(user=self.user).count(), 1)
        req = AIRequest.objects.get(user=self.user)
        self.assertEqual(req.request_status, AIRequestStatus.TIMED_OUT.value)
        self.assertEqual(req.error_code, AIErrorCode.TIMEOUT.value)
        self.assertIsNone(req.total_token_count)

        usage = AIUsage.objects.get(user=self.user)
        self.assertEqual(usage.request_count, 1)
        self.assertEqual(usage.successful_request_count, 0)
        self.assertEqual(usage.failed_request_count, 1)
        self.assertIsNone(usage.total_tokens)
