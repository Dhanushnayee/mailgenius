"""DRF API tests for Phase 10 AI email generation, regeneration, and history endpoints."""

import json
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from rest_framework import status
from rest_framework.test import APITestCase

from apps.ai_engine.models import AIEmailGenerationRecord
from apps.ai_engine.services.ai_service import AIService
from apps.ai_engine.services.email_generation_service import EmailGenerationService
from apps.ai_engine.services.exceptions import (
    AIProviderTimeoutError,
    AIUsageLimitExceededError,
)
from apps.ai_engine.tests.test_email_generation_service import FakeGeminiProvider

User = get_user_model()


class AIEmailGenerationAPITests(APITestCase):
    def setUp(self):
        cache.clear()
        self.verified_user = User.objects.create_user(
            email="verified_p10@example.com",
            password="StrongPassword123!",
            is_email_verified=True,
        )
        self.unverified_user = User.objects.create_user(
            email="unverified_p10@example.com",
            password="StrongPassword123!",
            is_email_verified=False,
        )
        self.other_user = User.objects.create_user(
            email="other_p10@example.com",
            password="StrongPassword123!",
            is_email_verified=True,
        )

    def _mock_service(self, provider):
        return EmailGenerationService(ai_service=AIService(provider=provider))

    def test_unauthenticated_requests_rejected_401(self):
        res = self.client.post("/api/v1/ai/email/generate/", {"purpose": "Hello"}, format="json")
        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)

        hist = self.client.get("/api/v1/ai/email/generation-history/")
        self.assertEqual(hist.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_unverified_user_rejected_403(self):
        self.client.force_authenticate(user=self.unverified_user)
        res = self.client.post("/api/v1/ai/email/generate/", {"purpose": "Hello"}, format="json")
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    def test_generate_and_regenerate_success_and_validation(self):
        self.client.force_authenticate(user=self.verified_user)

        invalid = self.client.post("/api/v1/ai/email/generate/", {}, format="json")
        self.assertEqual(invalid.status_code, status.HTTP_400_BAD_REQUEST)

        provider = FakeGeminiProvider()
        with patch(
            "apps.ai_engine.views._build_email_generation_service",
            return_value=self._mock_service(provider),
        ):
            res = self.client.post(
                "/api/v1/ai/email/generate/",
                {
                    "category": "client_communication",
                    "communication_style": "professional",
                    "purpose": "Share sprint milestone completion update.",
                    "sender_name": "Alex",
                    "recipient_name": "Jordan",
                },
                format="json",
                HTTP_IDEMPOTENCY_KEY="api-idem-001",
            )
            self.assertEqual(res.status_code, status.HTTP_200_OK)
            self.assertTrue(res.data["success"])
            generation_id = res.data["data"]["generation_id"]
            self.assertFalse(res.data["data"]["idempotent_replay"])

            replay = self.client.post(
                "/api/v1/ai/email/generate/",
                {
                    "category": "client_communication",
                    "communication_style": "professional",
                    "purpose": "Share sprint milestone completion update.",
                },
                format="json",
                HTTP_IDEMPOTENCY_KEY="api-idem-001",
            )
            self.assertEqual(replay.status_code, status.HTTP_200_OK)
            self.assertTrue(replay.data["data"]["idempotent_replay"])

            regen = self.client.post(
                "/api/v1/ai/email/regenerate/",
                {
                    "category": "client_communication",
                    "purpose": "Share sprint milestone completion update.",
                    "parent_record_id": generation_id,
                    "alternative_angle": "More concise executive summary",
                },
                format="json",
            )
            self.assertEqual(regen.status_code, status.HTTP_200_OK)
            self.assertTrue(regen.data["data"]["is_regeneration"])
            self.assertEqual(regen.data["data"]["parent_record_id"], generation_id)

    def test_timeout_returns_504_and_quota_returns_429(self):
        self.client.force_authenticate(user=self.verified_user)

        timeout_provider = FakeGeminiProvider(error=AIProviderTimeoutError("Gemini timed out"))
        with patch(
            "apps.ai_engine.views._build_email_generation_service",
            return_value=self._mock_service(timeout_provider),
        ):
            res = self.client.post(
                "/api/v1/ai/email/generate/",
                {"purpose": "Request a meeting"},
                format="json",
            )
            self.assertEqual(res.status_code, status.HTTP_504_GATEWAY_TIMEOUT)

        quota_provider = FakeGeminiProvider(
            error=AIUsageLimitExceededError("Daily limit exceeded", retry_after_seconds=60)
        )
        with patch(
            "apps.ai_engine.views._build_email_generation_service",
            return_value=self._mock_service(quota_provider),
        ):
            res = self.client.post(
                "/api/v1/ai/email/generate/",
                {"purpose": "Request a meeting"},
                format="json",
            )
            self.assertEqual(res.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_generation_history_filtering_and_cross_user_isolation(self):
        own_record = AIEmailGenerationRecord.objects.create(
            user=self.verified_user,
            category="job_application",
            category_group="career",
            communication_style="professional",
            purpose_summary="Apply for frontend engineer role",
        )
        other_record = AIEmailGenerationRecord.objects.create(
            user=self.other_user,
            category="apology",
            category_group="personal",
            communication_style="informal",
            purpose_summary="Private other user generation",
        )

        self.client.force_authenticate(user=self.verified_user)
        list_res = self.client.get("/api/v1/ai/email/generation-history/?category=job_application")
        self.assertEqual(list_res.status_code, status.HTTP_200_OK)
        ids = [item["id"] for item in list_res.data["data"]["items"]]
        self.assertEqual(ids, [str(own_record.id)])

        own_detail = self.client.get(f"/api/v1/ai/email/generation-history/{own_record.id}/")
        self.assertEqual(own_detail.status_code, status.HTTP_200_OK)

        other_detail = self.client.get(f"/api/v1/ai/email/generation-history/{other_record.id}/")
        self.assertEqual(other_detail.status_code, status.HTTP_404_NOT_FOUND)
