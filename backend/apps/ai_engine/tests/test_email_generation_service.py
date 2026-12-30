"""Django service tests for Phase 10 EmailGenerationService (reusing Phase 9 AIService)."""

import json

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase

from apps.ai_engine.constants import AIFeatureCategory, AIRequestStatus
from apps.ai_engine.models import AIEmailGenerationRecord, AIRequest, AIUsage
from apps.ai_engine.services.ai_service import AIService
from apps.ai_engine.services.base_provider import (
    AIGenerationRequest,
    AIGenerationResult,
    AIUsageMetrics,
    BaseAIProvider,
    ProviderConfig,
)
from apps.ai_engine.services.email_generation_service import EmailGenerationService
from apps.ai_engine.services.exceptions import (
    AIProviderTimeoutError,
    AIUsageLimitExceededError,
    AIValidationError,
)
from apps.ai_engine.services.response_parser import parse_and_validate_response
from apps.ai_engine.services.usage_tracker import AIUsageTracker
from apps.emails.models import EmailDraft

User = get_user_model()


class FakeGeminiProvider(BaseAIProvider):
    """Deterministic stub provider verifying EmailGenerationService calls Phase 9 AIService."""

    provider_name = "gemini"

    def __init__(self, responses=None, error=None):
        super().__init__(
            ProviderConfig(
                provider_name="gemini",
                enabled=True,
                api_key="test-key-123456",
                model="gemini-4-hydrogen",
            )
        )
        self.responses = list(responses or [])
        self.error = error
        self.calls = []

    def is_configured(self) -> bool:
        return bool(self.config.enabled and self.config.api_key)

    def validate_config(self) -> None:
        return None

    async def agenerate(self, request: AIGenerationRequest) -> AIGenerationResult:
        return self.generate(request)

    def test_connection(self, request: AIGenerationRequest) -> AIGenerationResult:
        return self.generate(request)

    def generate(self, request: AIGenerationRequest) -> AIGenerationResult:
        self.calls.append(request)
        if self.error is not None:
            raise self.error
        raw_text = self.responses.pop(0) if self.responses else json.dumps(
            {
                "body_text": "Hi Jordan,\n\nThanks for connecting regarding the Q3 rollout.\n\nBest,\nAlex",
                "generation_notes": "Balanced professional structure.",
                "missing_information": [],
                "used_personalization": ["sender_name", "recipient_name"],
            }
        )
        normalized, parsed = parse_and_validate_response(
            raw_text,
            expects_json=request.expects_json,
            response_schema=request.response_schema,
        )
        return AIGenerationResult(
            text=normalized,
            provider="gemini",
            model=self.config.model,
            parsed_json=parsed,
            usage=AIUsageMetrics(input_tokens=120, output_tokens=85, total_tokens=205),
            duration_ms=410,
            finish_reason="STOP",
            attempt_count=1,
        )


class EmailGenerationServiceTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(
            email="gen_user@example.com",
            password="StrongPassword123!",
            is_email_verified=True,
        )
        self.other_user = User.objects.create_user(
            email="other_user@example.com",
            password="StrongPassword123!",
            is_email_verified=True,
        )

    def _build_service(self, provider, daily_limit=100, monthly_limit=500000):
        tracker = AIUsageTracker(
            daily_request_limit=daily_limit,
            monthly_token_limit=monthly_limit,
        )
        ai_service = AIService(provider=provider, usage_tracker=tracker)
        return EmailGenerationService(ai_service=ai_service)

    def test_single_generation_records_ai_request_usage_and_generation_history(self):
        provider = FakeGeminiProvider()
        service = self._build_service(provider)

        result = service.generate_email(
            user=self.user,
            payload={
                "category": "meeting_request",
                "communication_style": "professional",
                "purpose": "Schedule a 20-minute Q3 rollout alignment call.",
                "sender_name": "Alex",
                "recipient_name": "Jordan",
            },
        )

        self.assertEqual(len(provider.calls), 1)
        self.assertEqual(provider.calls[0].feature, AIFeatureCategory.EMAIL_GENERATION.value)
        self.assertEqual(len(result["variations"]), 1)
        self.assertIn("<p>Hi Jordan,</p>", result["variations"][0]["body_html"])
        self.assertEqual(AIRequest.objects.filter(user=self.user).count(), 1)
        self.assertEqual(AIUsage.objects.filter(user=self.user).count(), 1)
        self.assertEqual(AIEmailGenerationRecord.objects.filter(user=self.user).count(), 1)

    def test_multiple_variations_use_single_gemini_call(self):
        multi_payload = json.dumps(
            {
                "variations": [
                    {
                        "label": "Option 1 — Direct",
                        "body_text": "Hi Jordan,\n\nAre you free Thursday at 10 AM for a quick sync?\n\nBest,\nAlex",
                        "generation_notes": "Concise ask.",
                        "missing_information": [],
                        "used_personalization": ["sender_name", "recipient_name"],
                    },
                    {
                        "label": "Option 2 — Warm",
                        "body_text": "Hello Jordan,\n\nHope your week is going well. Could we connect Thursday at 10 AM?\n\nWarm regards,\nAlex",
                        "generation_notes": "Warmer opening.",
                        "missing_information": [],
                        "used_personalization": ["sender_name", "recipient_name"],
                    },
                ]
            }
        )
        provider = FakeGeminiProvider(responses=[multi_payload])
        service = self._build_service(provider)

        result = service.generate_email(
            user=self.user,
            payload={
                "category": "meeting_request",
                "purpose": "Meet Thursday at 10 AM.",
                "variation_count": 2,
                "sender_name": "Alex",
                "recipient_name": "Jordan",
            },
        )

        self.assertEqual(len(provider.calls), 1)
        self.assertEqual(len(result["variations"]), 2)
        self.assertEqual(result["prompt_name"], "email_generation_variations")

    def test_idempotency_key_prevents_duplicate_gemini_calls(self):
        provider = FakeGeminiProvider()
        service = self._build_service(provider)
        payload = {"purpose": "Thank client for signing the renewal."}

        first = service.generate_email(user=self.user, payload=payload, idempotency_key="req-abc-123")
        second = service.generate_email(user=self.user, payload=payload, idempotency_key="req-abc-123")

        self.assertEqual(len(provider.calls), 1)
        self.assertFalse(first["idempotent_replay"])
        self.assertTrue(second["idempotent_replay"])
        self.assertEqual(first["generation_id"], second["generation_id"])

    def test_usage_limit_blocks_generation_before_provider_call(self):
        provider = FakeGeminiProvider()
        service = self._build_service(provider, daily_limit=1)
        service.ai_service.usage_tracker.record_request(
            user=self.user,
            provider="gemini",
            model=provider.config.model,
            feature=AIFeatureCategory.CORE_GENERATION.value,
            request_status=AIRequestStatus.SUCCEEDED.value,
        )
        with self.assertRaises(AIUsageLimitExceededError):
            service.generate_email(user=self.user, payload={"purpose": "Follow up on invoice."})
        self.assertEqual(len(provider.calls), 0)

    def test_timeout_records_failed_ai_request_and_no_generation_record(self):
        provider = FakeGeminiProvider(error=AIProviderTimeoutError("Timed out"))
        service = self._build_service(provider)
        with self.assertRaises(AIProviderTimeoutError):
            service.generate_email(user=self.user, payload={"purpose": "Request feedback."})

        req = AIRequest.objects.get(user=self.user)
        self.assertEqual(req.request_status, AIRequestStatus.TIMED_OUT.value)
        self.assertEqual(AIEmailGenerationRecord.objects.filter(user=self.user).count(), 0)

    def test_foreign_draft_id_is_rejected_and_deleted_draft_sets_null(self):
        own_draft = EmailDraft.objects.create(
            user=self.user,
            from_email=self.user.email,
            subject="Keep My Subject",
            body_html="<p>Initial</p>",
            body_text="Initial",
        )
        other_draft = EmailDraft.objects.create(
            user=self.other_user,
            from_email=self.other_user.email,
            subject="Other User Draft",
        )
        provider = FakeGeminiProvider()
        service = self._build_service(provider)

        with self.assertRaises(AIValidationError):
            service.generate_email(
                user=self.user,
                payload={"purpose": "Update", "draft_id": str(other_draft.id)},
            )

        res = service.generate_email(
            user=self.user,
            payload={"purpose": "Update", "draft_id": str(own_draft.id)},
        )
        record = AIEmailGenerationRecord.objects.get(id=res["generation_id"])
        self.assertEqual(record.draft_id, own_draft.id)

        own_draft.delete()
        record.refresh_from_db()
        self.assertIsNone(record.draft_id)
