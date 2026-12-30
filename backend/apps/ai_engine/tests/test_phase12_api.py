"""DRF API tests for Phase 12 /api/v1/ai/* email intelligence endpoints (mocked Gemini provider)."""

from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.ai_engine.constants import AIErrorCode
from apps.ai_engine.services.ai_service import AIService
from apps.ai_engine.services.email_subject_service import EmailSubjectService
from apps.ai_engine.services.email_summarization_service import EmailSummarizationService
from apps.ai_engine.services.email_translation_service import EmailTranslationService
from apps.ai_engine.services.exceptions import (
    AIRateLimitError,
    AITimeoutError,
    AIUsageLimitExceededError,
)
from apps.ai_engine.services.smart_reply_service import SmartReplyService
from apps.ai_engine.tests.test_phase12_services import FakePhase12Provider

User = get_user_model()


class Phase12APITests(APITestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(
            email="p12_api@example.com",
            password="StrongPassword!123",
            is_email_verified=True,
        )
        self.other_user = User.objects.create_user(
            email="p12_api_other@example.com",
            password="StrongPassword!123",
            is_email_verified=True,
        )
        self.unverified_user = User.objects.create_user(
            email="p12_unverified@example.com",
            password="StrongPassword!123",
            is_email_verified=False,
        )

    def test_authentication_and_verified_permission_enforced_across_all_endpoints(self):
        post_cases = [
            ("api_v1:ai_engine:smart-reply-generate", {"email_content": "Can we meet tomorrow?"}),
            ("api_v1:ai_engine:email-summarize", {"email_content": "Long project update for Friday."}),
            (
                "api_v1:ai_engine:email-translate",
                {"email_content": "Please review the attached file.", "target_language": "es"},
            ),
            ("api_v1:ai_engine:subject-generate", {"email_body": "Sharing our Q3 roadmap updates."}),
        ]

        for route_name, body in post_cases:
            url = reverse(route_name)
            resp_anon = self.client.post(url, body, format="json")
            self.assertEqual(resp_anon.status_code, status.HTTP_401_UNAUTHORIZED, route_name)

        self.client.force_authenticate(user=self.unverified_user)
        for route_name, body in post_cases:
            resp_unverified = self.client.post(reverse(route_name), body, format="json")
            self.assertEqual(resp_unverified.status_code, status.HTTP_403_FORBIDDEN, route_name)

    def test_all_four_phase12_generation_endpoints_succeed_and_populate_user_isolated_history(self):
        self.client.force_authenticate(user=self.user)

        sr_service = SmartReplyService(
            ai_service=AIService(
                provider=FakePhase12Provider(
                    response_payload={
                        "replies": [
                            {
                                "approach": "Direct",
                                "body_text": "Hi Sam,\n\nYes, Thursday at 3 PM works.\n\nBest,",
                                "notes": "Concise confirmation.",
                            }
                        ],
                        "missing_information": [],
                        "used_personalization": [],
                    }
                )
            )
        )
        with patch("apps.ai_engine.views._build_smart_reply_service", return_value=sr_service):
            sr_resp = self.client.post(
                reverse("api_v1:ai_engine:smart-reply-generate"),
                {
                    "email_content": "Hi, does Thursday at 3 PM work for our roadmap review?",
                    "objective": "positive_response",
                    "variation_count": 1,
                },
                format="json",
            )
            self.assertEqual(sr_resp.status_code, status.HTTP_200_OK)
            sr_record_id = sr_resp.data["data"]["record_id"]
            self.assertEqual(len(sr_resp.data["data"]["replies"]), 1)

        sum_service = EmailSummarizationService(
            ai_service=AIService(
                provider=FakePhase12Provider(
                    response_payload={
                        "summary": "Roadmap review scheduled for Thursday at 3 PM.",
                        "key_points": ["Roadmap review Thursday 3 PM"],
                        "important_dates": ["Thursday 3 PM"],
                        "people": ["Sam"],
                        "decisions": [],
                        "action_items": [
                            {
                                "description": "Confirm attendance",
                                "owner": None,
                                "due_date": None,
                                "status": None,
                            }
                        ],
                        "pending_questions": [],
                        "warnings": [],
                    }
                )
            )
        )
        with patch("apps.ai_engine.views._build_summarization_service", return_value=sum_service):
            sum_resp = self.client.post(
                reverse("api_v1:ai_engine:email-summarize"),
                {
                    "email_content": "Hi, does Thursday at 3 PM work for our roadmap review?",
                    "summary_format": "short",
                    "summary_length": "short",
                },
                format="json",
            )
            self.assertEqual(sum_resp.status_code, status.HTTP_200_OK)
            self.assertEqual(len(sum_resp.data["data"]["action_items"]), 1)

        tr_service = EmailTranslationService(
            ai_service=AIService(
                provider=FakePhase12Provider(
                    response_payload={
                        "source_language": "English",
                        "target_language": "Spanish",
                        "translated_text": "Hola, ¿te viene bien el jueves a las 3 PM para la revisión?",
                        "warnings": [],
                    }
                )
            )
        )
        with patch("apps.ai_engine.views._build_translation_service", return_value=tr_service):
            tr_resp = self.client.post(
                reverse("api_v1:ai_engine:email-translate"),
                {
                    "email_content": "Hi, does Thursday at 3 PM work for our roadmap review?",
                    "source_language": "auto",
                    "target_language": "es",
                    "translation_mode": "professional",
                },
                format="json",
            )
            self.assertEqual(tr_resp.status_code, status.HTTP_200_OK)
            self.assertEqual(tr_resp.data["data"]["target_language_code"], "es")

        subj_service = EmailSubjectService(
            ai_service=AIService(
                provider=FakePhase12Provider(
                    response_payload={
                        "subjects": [
                            {"text": "Thursday 3 PM Roadmap Review", "reason": "Clear and specific."},
                            {"text": "Confirming Roadmap Review Time", "reason": "Action-oriented."},
                            {"text": "Roadmap Review Availability — Thursday", "reason": "Direct."},
                        ]
                    }
                )
            )
        )
        with patch("apps.ai_engine.views._build_subject_service", return_value=subj_service):
            subj_resp = self.client.post(
                reverse("api_v1:ai_engine:subject-generate"),
                {
                    "email_body": "Hi, does Thursday at 3 PM work for our roadmap review?",
                    "category": "meeting_request",
                    "suggestion_count": 3,
                },
                format="json",
            )
            self.assertEqual(subj_resp.status_code, status.HTTP_200_OK)
            self.assertEqual(len(subj_resp.data["data"]["subjects"]), 3)

        # History listing & filter
        list_resp = self.client.get(reverse("api_v1:ai_engine:phase12-history-list"))
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(list_resp.data["data"]["pagination"]["total_items"], 4)

        filtered_resp = self.client.get(
            reverse("api_v1:ai_engine:phase12-history-list") + "?operation=email_translate"
        )
        self.assertEqual(filtered_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(filtered_resp.data["data"]["pagination"]["total_items"], 1)

        # Owner can read detail; another user gets 404
        detail_url = reverse("api_v1:ai_engine:phase12-history-detail", kwargs={"record_id": sr_record_id})
        own_detail = self.client.get(detail_url)
        self.assertEqual(own_detail.status_code, status.HTTP_200_OK)

        self.client.force_authenticate(user=self.other_user)
        other_detail = self.client.get(detail_url)
        self.assertEqual(other_detail.status_code, status.HTTP_404_NOT_FOUND)

    def test_validation_errors_and_provider_error_status_mapping(self):
        self.client.force_authenticate(user=self.user)

        bad_translate = self.client.post(
            reverse("api_v1:ai_engine:email-translate"),
            {
                "email_content": "Please confirm receipt.",
                "source_language": "en",
                "target_language": "en",
            },
            format="json",
        )
        self.assertEqual(bad_translate.status_code, status.HTTP_400_BAD_REQUEST)

        bad_subject = self.client.post(
            reverse("api_v1:ai_engine:subject-generate"),
            {"email_body": ""},
            format="json",
        )
        self.assertEqual(bad_subject.status_code, status.HTTP_400_BAD_REQUEST)

        rate_limited = SmartReplyService(
            ai_service=AIService(
                provider=FakePhase12Provider(
                    error=AIRateLimitError(
                        "Too many requests",
                        code=AIErrorCode.RATE_LIMITED.value,
                        retry_after_seconds=15,
                    )
                )
            )
        )
        with patch("apps.ai_engine.views._build_smart_reply_service", return_value=rate_limited):
            resp_429 = self.client.post(
                reverse("api_v1:ai_engine:smart-reply-generate"),
                {"email_content": "Could you send the updated invoice today?"},
                format="json",
            )
            self.assertEqual(resp_429.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
            self.assertEqual(resp_429["Retry-After"], "15")

        timed_out = EmailSummarizationService(
            ai_service=AIService(
                provider=FakePhase12Provider(
                    error=AITimeoutError("Timed out", code=AIErrorCode.TIMEOUT.value)
                )
            )
        )
        with patch("apps.ai_engine.views._build_summarization_service", return_value=timed_out):
            resp_504 = self.client.post(
                reverse("api_v1:ai_engine:email-summarize"),
                {"email_content": "Please summarize the contract notes from today's meeting."},
                format="json",
            )
            self.assertEqual(resp_504.status_code, status.HTTP_504_GATEWAY_TIMEOUT)

        quota_exceeded = EmailTranslationService(
            ai_service=AIService(
                provider=FakePhase12Provider(
                    error=AIUsageLimitExceededError(
                        "Quota reached", code=AIErrorCode.USAGE_LIMIT_EXCEEDED.value
                    )
                )
            )
        )
        with patch("apps.ai_engine.views._build_translation_service", return_value=quota_exceeded):
            resp_quota = self.client.post(
                reverse("api_v1:ai_engine:email-translate"),
                {
                    "email_content": "Please translate this message into French.",
                    "target_language": "fr",
                },
                format="json",
            )
            self.assertEqual(resp_quota.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
