"""Django REST Framework APITestCase suite for /api/v1/ai/* endpoints."""

from types import SimpleNamespace
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import override_settings
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.constants import UserRole

from apps.ai_engine.constants import AIFeatureCategory, AIProviderName, AIRequestStatus, DEFAULT_GEMINI_MODEL
from apps.ai_engine.services.ai_service import AIService
from apps.ai_engine.services.base_provider import AIUsageMetrics, ProviderConfig
from apps.ai_engine.services.gemini_provider import GeminiProvider
from apps.ai_engine.services.usage_tracker import AIUsageTracker

User = get_user_model()


class _FakeModels:
    def __init__(self, outcomes):
        self._outcomes = list(outcomes)

    def generate_content(self, *, model, contents, config):
        outcome = self._outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def _build_mock_service(outcomes=None, api_key="AIzaSyApiTestSecretKey1234567890abcdef"):
    provider = GeminiProvider(
        ProviderConfig(
            provider_name="gemini",
            enabled=True,
            api_key=api_key,
            model=DEFAULT_GEMINI_MODEL,
            timeout_seconds=15,
            max_retries=0,
            retry_backoff_seconds=0.1,
            max_output_tokens=256,
            temperature=0.4,
            max_input_chars=20000,
        ),
        client=SimpleNamespace(models=_FakeModels(outcomes or [])),
        sleep_fn=lambda _: None,
    )
    return AIService(provider=provider)


class AIEngineAPITestCase(APITestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(
            email="verified@example.com",
            password="StrongPassword123!",
            first_name="Verified",
            last_name="User",
            is_email_verified=True,
            role=UserRole.INDIVIDUAL,
        )
        self.other_user = User.objects.create_user(
            email="other@example.com",
            password="StrongPassword123!",
            first_name="Other",
            last_name="User",
            is_email_verified=True,
            role=UserRole.INDIVIDUAL,
        )
        self.unverified_user = User.objects.create_user(
            email="unverified@example.com",
            password="StrongPassword123!",
            first_name="Unverified",
            last_name="User",
            is_email_verified=False,
            role=UserRole.INDIVIDUAL,
        )
        self.admin_user = User.objects.create_superuser(
            email="admin@example.com",
            password="StrongPassword123!",
            first_name="Admin",
            last_name="User",
            is_email_verified=True,
            role=UserRole.ADMIN,
        )

    def test_unauthenticated_access_rejected(self):
        for url in (
            "/api/v1/ai/status/",
            "/api/v1/ai/usage/",
            "/api/v1/ai/usage/summary/",
            "/api/v1/ai/requests/",
            "/api/v1/ai/admin/config/",
        ):
            response = self.client.get(url)
            self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED, url)

        post_resp = self.client.post("/api/v1/ai/test-connection/")
        self.assertEqual(post_resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_unverified_user_rejected(self):
        self.client.force_authenticate(user=self.unverified_user)
        response = self.client.get("/api/v1/ai/status/")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_status_endpoint_never_exposes_api_key(self):
        secret_key = "AIzaSyNeverExposeInStatusResponse1234567"
        mock_service = _build_mock_service(api_key=secret_key)
        self.client.force_authenticate(user=self.user)

        with patch("apps.ai_engine.views._build_ai_service", return_value=mock_service):
            response = self.client.get("/api/v1/ai/status/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        self.assertEqual(response.data["data"]["status"], "ready")
        self.assertNotIn(secret_key, str(response.content))
        self.assertNotIn("api_key", response.data["data"])

    def test_connection_test_endpoint_success_and_secret_safety(self):
        secret_key = "AIzaSyNeverExposeInTestConn1234567890"
        mock_service = _build_mock_service(
            outcomes=[
                SimpleNamespace(
                    text='{"status": "ok", "service": "gemini"}',
                    usage_metadata=SimpleNamespace(
                        prompt_token_count=14,
                        candidates_token_count=6,
                        total_token_count=20,
                    ),
                    candidates=[SimpleNamespace(finish_reason="STOP")],
                )
            ],
            api_key=secret_key,
        )
        self.client.force_authenticate(user=self.user)

        with patch("apps.ai_engine.views._build_ai_service", return_value=mock_service):
            response = self.client.post("/api/v1/ai/test-connection/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        self.assertTrue(response.data["data"]["connected"])
        self.assertEqual(response.data["data"]["model"], DEFAULT_GEMINI_MODEL)
        self.assertEqual(response.data["data"]["usage"]["total_tokens"], 20)
        self.assertNotIn(secret_key, str(response.content))

    def test_usage_and_request_history_strict_user_isolation(self):
        tracker = AIUsageTracker()
        tracker.record_request(
            user=self.user,
            provider=AIProviderName.GEMINI.value,
            model=DEFAULT_GEMINI_MODEL,
            feature=AIFeatureCategory.CONNECTIVITY_TEST.value,
            request_status=AIRequestStatus.SUCCEEDED.value,
            usage=AIUsageMetrics(input_tokens=10, output_tokens=5, total_tokens=15),
            duration_ms=110,
        )
        tracker.record_request(
            user=self.other_user,
            provider=AIProviderName.GEMINI.value,
            model=DEFAULT_GEMINI_MODEL,
            feature=AIFeatureCategory.CORE_GENERATION.value,
            request_status=AIRequestStatus.SUCCEEDED.value,
            usage=AIUsageMetrics(input_tokens=100, output_tokens=50, total_tokens=150),
            duration_ms=250,
        )

        self.client.force_authenticate(user=self.user)
        summary_resp = self.client.get("/api/v1/ai/usage/summary/")
        self.assertEqual(summary_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(summary_resp.data["data"]["all_time"]["requests"], 1)
        self.assertEqual(summary_resp.data["data"]["all_time"]["total_tokens"], 15)

        history_resp = self.client.get("/api/v1/ai/requests/")
        self.assertEqual(history_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(history_resp.data["data"]["items"]), 1)
        self.assertEqual(
            history_resp.data["data"]["items"][0]["feature"],
            AIFeatureCategory.CONNECTIVITY_TEST.value,
        )

        usage_resp = self.client.get("/api/v1/ai/usage/")
        self.assertEqual(usage_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(usage_resp.data["data"]["items"]), 1)

    def test_admin_config_endpoint_enforces_rbac_and_hides_key(self):
        secret_key = "AIzaSyNeverExposeInAdminConfig1234567"
        mock_service = _build_mock_service(api_key=secret_key)

        self.client.force_authenticate(user=self.user)
        forbidden_resp = self.client.get("/api/v1/ai/admin/config/")
        self.assertEqual(forbidden_resp.status_code, status.HTTP_403_FORBIDDEN)

        self.client.force_authenticate(user=self.admin_user)
        with patch("apps.ai_engine.views._build_ai_service", return_value=mock_service):
            admin_resp = self.client.get("/api/v1/ai/admin/config/")

        self.assertEqual(admin_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(admin_resp.data["data"]["api_key_configured"])
        self.assertNotIn("api_key", admin_resp.data["data"])
        self.assertNotIn(secret_key, str(admin_resp.content))

    @override_settings(
        REST_FRAMEWORK={
            **settings.REST_FRAMEWORK,
            "DEFAULT_THROTTLE_RATES": {
                **settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"],
                "ai_status": "60/min",
                "ai_test_connection": "2/min",
                "ai_usage": "60/min",
                "ai_generate": "20/min",
            },
        }
    )
    def test_connection_test_endpoint_rate_limited(self):
        outcomes = [
            SimpleNamespace(text='{"status": "ok"}', usage_metadata=None, candidates=[]),
            SimpleNamespace(text='{"status": "ok"}', usage_metadata=None, candidates=[]),
            SimpleNamespace(text='{"status": "ok"}', usage_metadata=None, candidates=[]),
        ]
        mock_service = _build_mock_service(outcomes=outcomes)
        self.client.force_authenticate(user=self.user)

        with patch("apps.ai_engine.views._build_ai_service", return_value=mock_service):
            r1 = self.client.post("/api/v1/ai/test-connection/")
            r2 = self.client.post("/api/v1/ai/test-connection/")
            r3 = self.client.post("/api/v1/ai/test-connection/")

        self.assertEqual(r1.status_code, status.HTTP_200_OK)
        self.assertEqual(r2.status_code, status.HTTP_200_OK)
        self.assertEqual(r3.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
