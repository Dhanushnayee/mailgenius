"""Django service-layer tests for Phase 12 AI Email Intelligence services (mocked Gemini provider)."""

import json
import time
from typing import Any, Dict, Optional

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase

from apps.ai_engine.constants import AIErrorCode, AIProviderName, Phase12Operation
from apps.ai_engine.models import AIEmailIntelligenceRecord, AIRequest
from apps.ai_engine.services.ai_service import AIService
from apps.ai_engine.services.base_provider import (
    AIGenerationResult,
    AIUsageMetrics,
    BaseAIProvider,
    ProviderConfig,
)
from apps.ai_engine.services.email_subject_service import EmailSubjectService
from apps.ai_engine.services.email_summarization_service import EmailSummarizationService
from apps.ai_engine.services.email_translation_service import EmailTranslationService
from apps.ai_engine.services.exceptions import (
    AIResponseFormatError,
    AITimeoutError,
    AIUsageLimitExceededError,
    AIValidationError,
)
from apps.ai_engine.services.smart_reply_service import SmartReplyService
from apps.emails.models import EmailDraft

User = get_user_model()


class FakePhase12Provider(BaseAIProvider):
    provider_name = AIProviderName.GEMINI.value

    def __init__(self, response_payload: Optional[Dict[str, Any]] = None, error: Optional[Exception] = None):
        super().__init__(
            ProviderConfig(
                provider_name=AIProviderName.GEMINI.value,
                enabled=True,
                api_key="test-key-not-real",
                model="gemini-4-hydrogen",
            )
        )
        self.response_payload = response_payload or {}
        self.error = error
        self.calls = 0
        self.last_request = None

    def is_configured(self) -> bool:
        return bool(self.config.enabled and self.config.api_key)

    def validate_config(self) -> None:
        return None

    async def agenerate(self, request):
        return self.generate(request)

    def test_connection(self, request):
        return self.generate(request)

    def generate(self, request):
        self.calls += 1
        self.last_request = request
        if self.error is not None:
            raise self.error
        raw_text = json.dumps(self.response_payload)
        return AIGenerationResult(
            text=raw_text,
            provider=self.provider_name,
            model=self.config.model,
            parsed_json=self.response_payload,
            usage=AIUsageMetrics(input_tokens=110, output_tokens=75, total_tokens=185),
            duration_ms=210,
            finish_reason="STOP",
            attempt_count=1,
            metadata={"mocked": True, "ts": time.time()},
        )


class Phase12ServicesTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(
            email="p12_service@example.com",
            password="StrongPassword!123",
            is_email_verified=True,
        )
        self.other_user = User.objects.create_user(
            email="p12_other@example.com",
            password="StrongPassword!123",
            is_email_verified=True,
        )
        self.draft = EmailDraft.objects.create(
            user=self.user,
            subject="Q3 Plan",
            body_html="<p>Initial draft body.</p>",
            body_text="Initial draft body.",
        )
        self.other_draft = EmailDraft.objects.create(
            user=self.other_user,
            subject="Private Draft",
            body_html="<p>Other user draft.</p>",
            body_text="Other user draft.",
        )

    def test_smart_reply_service_persists_privacy_minimized_metadata_and_idempotency(self):
        provider = FakePhase12Provider(
            response_payload={
                "replies": [
                    {
                        "approach": "Concise confirmation",
                        "body_text": "Hi Alex,\n\nThanks for sharing the timeline. I can join Thursday at 3 PM.\n\nBest,\nAvery",
                        "notes": "Confirms Thursday slot.",
                    },
                    {
                        "approach": "Warm acknowledgement",
                        "body_text": "Hello Alex,\n\nThursday at 3 PM works well on my end. Looking forward to reviewing the rollout.\n\nBest,\nAvery",
                        "notes": "Adds collaborative tone.",
                    },
                ],
                "missing_information": ["Video call link"],
                "used_personalization": ["sender_name"],
            }
        )
        service = SmartReplyService(ai_service=AIService(provider=provider))
        payload = {
            "email_content": "Hi Avery, can we meet Thursday at 3 PM to review the Q2 rollout?",
            "objective": "positive_response",
            "variation_count": 2,
            "sender_name": "Avery",
            "draft_id": str(self.draft.id),
        }

        first = service.generate_replies(user=self.user, payload=payload, idempotency_key="sr-idem-1")
        second = service.generate_replies(user=self.user, payload=payload, idempotency_key="sr-idem-1")

        self.assertEqual(provider.calls, 1)
        self.assertFalse(first["idempotent_replay"])
        self.assertTrue(second["idempotent_replay"])
        self.assertEqual(len(first["replies"]), 2)
        self.assertEqual(first["draft_id"], str(self.draft.id))

        record = AIEmailIntelligenceRecord.objects.get(id=first["record_id"])
        self.assertEqual(record.user_id, self.user.id)
        self.assertEqual(record.operation, Phase12Operation.SMART_REPLY.value)
        self.assertEqual(record.subtype, "positive_response")
        self.assertEqual(record.result_count, 2)
        self.assertEqual(record.personalization_fields_used, ["sender_name"])
        self.assertEqual(AIRequest.objects.filter(user=self.user).count(), 1)

    def test_cross_user_draft_id_rejected(self):
        provider = FakePhase12Provider(response_payload={"summary": "Should not run"})
        service = EmailSummarizationService(ai_service=AIService(provider=provider))
        with self.assertRaises(AIValidationError):
            service.summarize_email(
                user=self.user,
                payload={
                    "email_content": "Please review the attached project milestones before Friday.",
                    "draft_id": str(self.other_draft.id),
                },
            )
        self.assertEqual(provider.calls, 0)

    def test_summarization_service_extracts_structured_fields(self):
        provider = FakePhase12Provider(
            response_payload={
                "summary": "The product team confirmed beta launch on July 8 and requested final docs from Priya.",
                "key_points": ["Beta launches July 8", "Docs review needed"],
                "important_dates": ["July 8"],
                "people": ["Priya"],
                "decisions": ["Proceed with beta launch on July 8"],
                "action_items": [
                    {
                        "description": "Send final onboarding docs",
                        "owner": "Priya",
                        "due_date": "July 5",
                        "status": "Pending",
                    }
                ],
                "pending_questions": ["Should support hours be extended?"],
                "warnings": [],
            }
        )
        service = EmailSummarizationService(ai_service=AIService(provider=provider))
        result = service.summarize_email(
            user=self.user,
            payload={
                "email_content": "Team, we decided to launch beta on July 8. Priya, please send final onboarding docs by July 5. Should support hours be extended?",
                "summary_format": "executive",
                "summary_length": "medium",
            },
        )
        self.assertEqual(result["summary_format"], "executive")
        self.assertEqual(len(result["action_items"]), 1)
        self.assertEqual(result["action_items"][0]["owner"], "Priya")
        record = AIEmailIntelligenceRecord.objects.get(id=result["record_id"])
        self.assertEqual(record.operation, Phase12Operation.EMAIL_SUMMARIZE.value)
        self.assertEqual(record.result_count, 1)

    def test_translation_service_auto_detect_and_rtl_flag(self):
        provider = FakePhase12Provider(
            response_payload={
                "source_language": "English",
                "target_language": "Urdu",
                "translated_text": "سلام، براہ کرم 14 جون تک رپورٹ بھیج دیں۔",
                "warnings": [],
            }
        )
        service = EmailTranslationService(ai_service=AIService(provider=provider))
        result = service.translate_email(
            user=self.user,
            payload={
                "email_content": "Hello, please send the report by June 14.",
                "source_language": "auto",
                "target_language": "ur",
                "translation_mode": "formal",
            },
        )
        self.assertTrue(result["auto_detected"])
        self.assertTrue(result["target_language_rtl"])
        self.assertEqual(result["source_language"], "English")
        self.assertEqual(result["target_language_code"], "ur")
        record = AIEmailIntelligenceRecord.objects.get(id=result["record_id"])
        self.assertEqual(record.operation, Phase12Operation.EMAIL_TRANSLATE.value)
        self.assertEqual(record.subtype, "formal")
        self.assertEqual(record.source_language, "English")
        self.assertEqual(record.target_language, "Urdu")
        self.assertEqual(record.secondary_option, "auto_detect")

    def test_subject_service_generates_3_to_5_suggestions_and_handles_provider_errors(self):
        provider = FakePhase12Provider(
            response_payload={
                "subjects": [
                    {"text": "Q3 Budget Review Meeting — Thursday 2 PM", "reason": "States topic and time."},
                    {"text": "Confirming Thursday's Q3 Budget Review", "reason": "Action-oriented."},
                    {"text": "Agenda & Materials for Q3 Budget Review", "reason": "Highlights preparation."},
                    {"text": "Q3 Budget Review: Discussion Points", "reason": "Concise executive style."},
                ]
            }
        )
        service = EmailSubjectService(ai_service=AIService(provider=provider))
        result = service.generate_subjects(
            user=self.user,
            payload={
                "email_body": "Hi team, let's meet Thursday at 2 PM to review the Q3 budget and departmental forecasts.",
                "category": "meeting_request",
                "suggestion_count": 4,
            },
        )
        self.assertEqual(len(result["subjects"]), 4)
        self.assertEqual(result["category"], "meeting_request")

        # Provider timeout propagates cleanly
        timeout_service = EmailSubjectService(
            ai_service=AIService(
                provider=FakePhase12Provider(
                    error=AITimeoutError("Timed out", code=AIErrorCode.TIMEOUT.value)
                )
            )
        )
        with self.assertRaises(AITimeoutError):
            timeout_service.generate_subjects(
                user=self.user,
                payload={"email_body": "Please confirm your availability for Monday morning."},
            )

        # Malformed provider JSON raises AIResponseFormatError
        bad_service = EmailSubjectService(
            ai_service=AIService(provider=FakePhase12Provider(response_payload={"subjects": []}))
        )
        with self.assertRaises(AIResponseFormatError):
            bad_service.generate_subjects(
                user=self.user,
                payload={"email_body": "Please confirm your availability for Monday morning."},
            )

        # Quota exceeded propagates cleanly
        quota_service = EmailSubjectService(
            ai_service=AIService(
                provider=FakePhase12Provider(
                    error=AIUsageLimitExceededError(
                        "Quota exceeded", code=AIErrorCode.USAGE_LIMIT_EXCEEDED.value
                    )
                )
            )
        )
        with self.assertRaises(AIUsageLimitExceededError):
            quota_service.generate_subjects(
                user=self.user,
                payload={"email_body": "Please confirm your availability for Monday morning."},
            )
