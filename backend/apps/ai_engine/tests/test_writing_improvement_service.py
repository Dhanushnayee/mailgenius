"""Django unit tests for Phase 11 WritingImprovementService (mocked Gemini provider)."""

import json
import uuid
from unittest.mock import MagicMock

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase

from apps.ai_engine.constants import (
    AIErrorCode,
    AIFeatureCategory,
    AIProviderName,
    AIRequestStatus,
    WritingOperation,
)
from apps.ai_engine.models import AIRequest, AIWritingImprovementRecord
from apps.ai_engine.services.ai_service import AIService
from apps.ai_engine.services.base_provider import (
    AIGenerationResult,
    AIUsageMetrics,
    BaseAIProvider,
    ProviderConfig,
)
from apps.ai_engine.services.exceptions import (
    AITimeoutError,
    AIUsageLimitExceededError,
    AIValidationError,
)
from apps.ai_engine.services.writing_improvement_service import WritingImprovementService
from apps.emails.models import EmailDraft

User = get_user_model()


class FakeWritingProvider(BaseAIProvider):
    """Deterministic mocked provider verifying single-call AIService reuse."""

    provider_name = AIProviderName.GEMINI.value

    def __init__(self, response_payload=None, error=None):
        super().__init__(
            ProviderConfig(
                provider_name=AIProviderName.GEMINI.value,
                enabled=True,
                api_key="test-key-not-real",
                model="gemini-4-hydrogen",
            )
        )
        self.response_payload = response_payload or {
            "improved_text": "Hi Dana,\n\nCould we reschedule our April 18 review ($4,200 budget) to 3:00 PM?\n\nBest regards,",
            "correction_summary": "Polished tone and clarity while preserving April 18 and $4,200.",
            "changes_made": ["Improved professionalism", "Clarified meeting request"],
            "corrections": [],
            "warnings": [],
            "missing_information": [],
        }
        self.error = error
        self.calls = []

    def is_configured(self) -> bool:
        return bool(self.config.enabled and self.config.api_key)

    def validate_config(self) -> None:
        return None

    async def agenerate(self, request):
        return self.generate(request)

    def test_connection(self, request):
        return self.generate(request)

    def generate(self, request):
        self.calls.append(request)
        if self.error:
            raise self.error
        raw_text = json.dumps(self.response_payload)
        return AIGenerationResult(
            text=raw_text,
            provider=self.provider_name,
            model=self.config.model,
            parsed_json=self.response_payload,
            usage=AIUsageMetrics(input_tokens=85, output_tokens=62, total_tokens=147),
            duration_ms=215,
            finish_reason="STOP",
            attempt_count=1,
        )


class WritingImprovementServiceTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(
            email="writer@example.com",
            password="StrongPassword!123",
            is_email_verified=True,
        )
        self.other_user = User.objects.create_user(
            email="other@example.com",
            password="StrongPassword!123",
            is_email_verified=True,
        )

    def _make_service(self, provider=None, usage_tracker=None):
        ai_service = AIService(
            provider=provider or FakeWritingProvider(),
            usage_tracker=usage_tracker,
        )
        return WritingImprovementService(ai_service=ai_service), ai_service.provider

    def test_rewrite_executes_via_ai_service_and_stores_privacy_minimized_record(self):
        service, provider = self._make_service()
        draft = EmailDraft.objects.create(
            user=self.user,
            subject="Budget review",
            body_html="<p>Original text</p>",
            body_text="Original text",
        )

        result = service.rewrite_email(
            user=self.user,
            payload={
                "email_text": "hey dana move april 18 review $4,200 to 3pm?",
                "objective": "professional",
                "draft_id": str(draft.id),
            },
            idempotency_key="idem-rewrite-1",
        )

        self.assertEqual(len(provider.calls), 1)
        self.assertEqual(provider.calls[0].feature, AIFeatureCategory.EMAIL_REWRITE.value)
        self.assertEqual(result["operation"], WritingOperation.REWRITE.value)
        self.assertEqual(result["selected_mode"], "professional")
        self.assertEqual(result["draft_id"], str(draft.id))
        self.assertFalse(result["idempotent_replay"])

        record = AIWritingImprovementRecord.objects.get(id=result["record_id"])
        self.assertEqual(record.user_id, self.user.id)
        self.assertEqual(record.operation, WritingOperation.REWRITE.value)
        self.assertEqual(record.draft_id, draft.id)
        self.assertFalse(hasattr(record, "original_text"))
        self.assertFalse(hasattr(record, "improved_text"))

        # Deleting draft preserves history record via SET_NULL
        draft.delete()
        record.refresh_from_db()
        self.assertIsNone(record.draft_id)

    def test_idempotency_replay_avoids_duplicate_gemini_calls(self):
        service, provider = self._make_service()
        payload = {
            "email_text": "Please confirm receipt of invoice #8812.",
            "target_tone": "diplomatic",
            "tone_intensity": "balanced",
        }
        first = service.adjust_tone(user=self.user, payload=payload, idempotency_key="same-key")
        second = service.adjust_tone(user=self.user, payload=payload, idempotency_key="same-key")

        self.assertEqual(len(provider.calls), 1)
        self.assertFalse(first["idempotent_replay"])
        self.assertTrue(second["idempotent_replay"])
        self.assertEqual(first["record_id"], second["record_id"])

    def test_rejects_foreign_draft_id(self):
        service, provider = self._make_service()
        foreign_draft = EmailDraft.objects.create(
            user=self.other_user,
            subject="Private",
            body_html="<p>Secret</p>",
            body_text="Secret",
        )
        with self.assertRaises(AIValidationError):
            service.shorten_email(
                user=self.user,
                payload={
                    "email_text": "This email is slightly longer than it needs to be.",
                    "mode": "shorter_25",
                    "draft_id": str(foreign_draft.id),
                },
            )
        self.assertEqual(len(provider.calls), 0)

    def test_all_dedicated_improvement_helpers_invoke_correct_operations(self):
        service, provider = self._make_service()
        sample = {"email_text": "We need to talk about the Q3 launch timeline soon."}

        r1 = service.correct_grammar(user=self.user, payload={**sample, "mode": "grammar_only"})
        r2 = service.shorten_email(user=self.user, payload={**sample, "mode": "very_concise"})
        r3 = service.expand_email(user=self.user, payload={**sample, "mode": "more_explanation"})
        r4 = service.improve_professionalism(user=self.user, payload=sample)
        r5 = service.improve_clarity(user=self.user, payload=sample)
        r6 = service.improve_readability(user=self.user, payload=sample)
        r7 = service.simplify_language(user=self.user, payload=sample)
        r8 = service.improve_sentence_structure(user=self.user, payload=sample)

        self.assertEqual(r1["operation"], WritingOperation.GRAMMAR.value)
        self.assertEqual(r2["operation"], WritingOperation.SHORTEN.value)
        self.assertEqual(r3["operation"], WritingOperation.EXPAND.value)
        self.assertEqual(r4["operation"], WritingOperation.IMPROVE_PROFESSIONALISM.value)
        self.assertEqual(r5["operation"], WritingOperation.IMPROVE_CLARITY.value)
        self.assertEqual(r6["operation"], WritingOperation.IMPROVE_READABILITY.value)
        self.assertEqual(r7["operation"], WritingOperation.SIMPLIFY_LANGUAGE.value)
        self.assertEqual(r8["operation"], WritingOperation.IMPROVE_SENTENCE_STRUCTURE.value)
        self.assertEqual(len(provider.calls), 8)

    def test_quota_and_timeout_errors_propagate_safely(self):
        tracker = MagicMock()
        tracker.check_user_limits.side_effect = AIUsageLimitExceededError(
            "Daily AI request limit reached.",
            code=AIErrorCode.USAGE_LIMIT_EXCEEDED.value,
        )
        service, provider = self._make_service(usage_tracker=tracker)
        with self.assertRaises(AIUsageLimitExceededError):
            service.rewrite_email(
                user=self.user,
                payload={"email_text": "Please review the attached notes."},
            )
        self.assertEqual(len(provider.calls), 0)

        timeout_provider = FakeWritingProvider(
            error=AITimeoutError("Gemini timed out.", code=AIErrorCode.TIMEOUT.value)
        )
        timeout_service, _ = self._make_service(provider=timeout_provider)
        with self.assertRaises(AITimeoutError):
            timeout_service.rewrite_email(
                user=self.user,
                payload={"email_text": "Please review the attached notes."},
            )
        failed_req = AIRequest.objects.filter(user=self.user).order_by("-created_at").first()
        self.assertIsNotNone(failed_req)
        self.assertEqual(failed_req.request_status, AIRequestStatus.TIMED_OUT.value)
