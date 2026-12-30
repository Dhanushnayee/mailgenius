"""DRF API tests for Phase 11 /api/v1/ai/writing/* endpoints (mocked Gemini provider)."""

from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.ai_engine.constants import AIErrorCode
from apps.ai_engine.services.ai_service import AIService
from apps.ai_engine.services.exceptions import (
    AIRateLimitError,
    AITimeoutError,
    AIUsageLimitExceededError,
)
from apps.ai_engine.services.writing_improvement_service import WritingImprovementService
from apps.ai_engine.tests.test_writing_improvement_service import FakeWritingProvider

User = get_user_model()


class WritingImprovementAPITests(APITestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(
            email="api_writer@example.com",
            password="StrongPassword!123",
            is_email_verified=True,
        )
        self.other_user = User.objects.create_user(
            email="api_other@example.com",
            password="StrongPassword!123",
            is_email_verified=True,
        )
        self.unverified_user = User.objects.create_user(
            email="unverified@example.com",
            password="StrongPassword!123",
            is_email_verified=False,
        )

    def _service_factory(self, payload=None, error=None):
        provider = FakeWritingProvider(response_payload=payload, error=error)
        return WritingImprovementService(ai_service=AIService(provider=provider))

    def test_requires_authentication_and_verified_account(self):
        url = reverse("api_v1:ai_engine:writing-rewrite")
        resp = self.client.post(url, {"email_text": "Hello team, checking in."}, format="json")
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)

        self.client.force_authenticate(user=self.unverified_user)
        resp_unverified = self.client.post(
            url, {"email_text": "Hello team, checking in."}, format="json"
        )
        self.assertEqual(resp_unverified.status_code, status.HTTP_403_FORBIDDEN)

    def test_all_six_writing_endpoints_succeed_with_consistent_contract(self):
        self.client.force_authenticate(user=self.user)
        sample = "Hi Sam, please send the May 3 invoice ($1,800) when you get a chance."

        cases = [
            ("api_v1:ai_engine:writing-rewrite", {"email_text": sample, "objective": "confident"}),
            ("api_v1:ai_engine:writing-grammar", {"email_text": sample, "mode": "grammar_punctuation"}),
            (
                "api_v1:ai_engine:writing-tone",
                {"email_text": sample, "target_tone": "diplomatic", "tone_intensity": "subtle"},
            ),
            (
                "api_v1:ai_engine:writing-shorten",
                {"email_text": sample, "mode": "shorter_25", "preserve_tone": "polite"},
            ),
            ("api_v1:ai_engine:writing-expand", {"email_text": sample, "mode": "professional_details"}),
            ("api_v1:ai_engine:writing-improve", {"email_text": sample, "action": "improve_clarity"}),
        ]

        for route_name, body in cases:
            with patch(
                "apps.ai_engine.views._build_writing_improvement_service",
                return_value=self._service_factory(),
            ):
                resp = self.client.post(reverse(route_name), body, format="json")
                self.assertEqual(resp.status_code, status.HTTP_200_OK, route_name)
                data = resp.data["data"]
                for key in (
                    "record_id",
                    "operation",
                    "original_text",
                    "improved_text",
                    "improved_html",
                    "changes_made",
                    "warnings",
                    "missing_information",
                    "usage_metadata",
                ):
                    self.assertIn(key, data, f"Missing {key} on {route_name}")

    def test_invalid_inputs_return_400(self):
        self.client.force_authenticate(user=self.user)

        empty_resp = self.client.post(
            reverse("api_v1:ai_engine:writing-rewrite"),
            {"email_text": ""},
            format="json",
        )
        self.assertEqual(empty_resp.status_code, status.HTTP_400_BAD_REQUEST)

        bad_tone_resp = self.client.post(
            reverse("api_v1:ai_engine:writing-tone"),
            {"email_text": "Please share the updated deck.", "target_tone": "angry"},
            format="json",
        )
        self.assertEqual(bad_tone_resp.status_code, status.HTTP_400_BAD_REQUEST)

        bad_action_resp = self.client.post(
            reverse("api_v1:ai_engine:writing-improve"),
            {"email_text": "Please share the updated deck.", "action": "summarize"},
            format="json",
        )
        self.assertEqual(bad_action_resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_provider_errors_map_to_safe_http_statuses(self):
        self.client.force_authenticate(user=self.user)
        url = reverse("api_v1:ai_engine:writing-rewrite")
        body = {"email_text": "Please confirm Tuesday's onboarding call."}

        with patch(
            "apps.ai_engine.views._build_writing_improvement_service",
            return_value=self._service_factory(
                error=AIRateLimitError(
                    "Rate limited",
                    code=AIErrorCode.RATE_LIMITED.value,
                    retry_after_seconds=12,
                )
            ),
        ):
            resp_429 = self.client.post(url, body, format="json")
            self.assertEqual(resp_429.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
            self.assertEqual(resp_429["Retry-After"], "12")

        with patch(
            "apps.ai_engine.views._build_writing_improvement_service",
            return_value=self._service_factory(
                error=AITimeoutError("Timed out", code=AIErrorCode.TIMEOUT.value)
            ),
        ):
            resp_504 = self.client.post(url, body, format="json")
            self.assertEqual(resp_504.status_code, status.HTTP_504_GATEWAY_TIMEOUT)

        with patch(
            "apps.ai_engine.views._build_writing_improvement_service",
            return_value=self._service_factory(
                error=AIUsageLimitExceededError(
                    "Quota reached", code=AIErrorCode.USAGE_LIMIT_EXCEEDED.value
                )
            ),
        ):
            resp_quota = self.client.post(url, body, format="json")
            self.assertEqual(resp_quota.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_history_is_strictly_user_isolated(self):
        self.client.force_authenticate(user=self.user)
        with patch(
            "apps.ai_engine.views._build_writing_improvement_service",
            return_value=self._service_factory(),
        ):
            create_resp = self.client.post(
                reverse("api_v1:ai_engine:writing-grammar"),
                {"email_text": "I has sent the documents yesterday.", "mode": "grammar_only"},
                format="json",
            )
            record_id = create_resp.data["data"]["record_id"]

        list_resp = self.client.get(reverse("api_v1:ai_engine:writing-history-list") + "?operation=grammar")
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(list_resp.data["data"]["items"]), 1)

        detail_resp = self.client.get(
            reverse("api_v1:ai_engine:writing-history-detail", kwargs={"record_id": record_id})
        )
        self.assertEqual(detail_resp.status_code, status.HTTP_200_OK)

        # Cross-user access must return 404
        self.client.force_authenticate(user=self.other_user)
        foreign_detail = self.client.get(
            reverse("api_v1:ai_engine:writing-history-detail", kwargs={"record_id": record_id})
        )
        self.assertEqual(foreign_detail.status_code, status.HTTP_404_NOT_FOUND)
        foreign_list = self.client.get(reverse("api_v1:ai_engine:writing-history-list"))
        self.assertEqual(len(foreign_list.data["data"]["items"]), 0)
