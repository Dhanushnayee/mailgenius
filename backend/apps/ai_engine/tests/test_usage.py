"""Django TestCase suite verifying AIUsageTracker isolation, nullable tokens, and quota limits."""

from django.contrib.auth import get_user_model
from django.test import TestCase

from apps.ai_engine.constants import AIFeatureCategory, AIProviderName, AIRequestStatus, DEFAULT_GEMINI_MODEL
from apps.ai_engine.models import AIUsage
from apps.ai_engine.services.base_provider import AIUsageMetrics
from apps.ai_engine.services.exceptions import AIUsageLimitError
from apps.ai_engine.services.usage_tracker import AIUsageTracker

User = get_user_model()


class AIUsageTrackerTestCase(TestCase):
    def setUp(self):
        self.user_a = User.objects.create_user(
            email="usage-a@example.com",
            password="StrongPassword123!",
            first_name="Usage",
            last_name="User A",
            is_email_verified=True,
        )
        self.user_b = User.objects.create_user(
            email="usage-b@example.com",
            password="StrongPassword123!",
            first_name="Usage",
            last_name="User B",
            is_email_verified=True,
        )

    def test_nullable_tokens_preserved_until_real_telemetry_arrives(self):
        tracker = AIUsageTracker(daily_request_limit=50, monthly_token_limit=10000)

        tracker.record_request(
            user=self.user_a,
            provider=AIProviderName.GEMINI.value,
            model=DEFAULT_GEMINI_MODEL,
            feature=AIFeatureCategory.CONNECTIVITY_TEST.value,
            request_status=AIRequestStatus.SUCCEEDED.value,
            usage=AIUsageMetrics(),
            duration_ms=120,
        )
        row = AIUsage.objects.get(user=self.user_a)
        self.assertEqual(row.request_count, 1)
        self.assertIsNone(row.total_tokens)

        tracker.record_request(
            user=self.user_a,
            provider=AIProviderName.GEMINI.value,
            model=DEFAULT_GEMINI_MODEL,
            feature=AIFeatureCategory.CONNECTIVITY_TEST.value,
            request_status=AIRequestStatus.SUCCEEDED.value,
            usage=AIUsageMetrics(input_tokens=10, output_tokens=5, total_tokens=15),
            duration_ms=95,
        )
        row.refresh_from_db()
        self.assertEqual(row.request_count, 2)
        self.assertEqual(row.input_tokens, 10)
        self.assertEqual(row.output_tokens, 5)
        self.assertEqual(row.total_tokens, 15)

    def test_user_usage_summary_strictly_isolated(self):
        tracker = AIUsageTracker(daily_request_limit=100, monthly_token_limit=50000)
        tracker.record_request(
            user=self.user_a,
            provider=AIProviderName.GEMINI.value,
            model=DEFAULT_GEMINI_MODEL,
            feature=AIFeatureCategory.CONNECTIVITY_TEST.value,
            request_status=AIRequestStatus.SUCCEEDED.value,
            usage=AIUsageMetrics(input_tokens=30, output_tokens=20, total_tokens=50),
            duration_ms=100,
        )

        summary_a = tracker.get_user_usage_summary(self.user_a)
        summary_b = tracker.get_user_usage_summary(self.user_b)

        self.assertEqual(summary_a["all_time"]["requests"], 1)
        self.assertEqual(summary_a["all_time"]["total_tokens"], 50)
        self.assertEqual(summary_b["all_time"]["requests"], 0)
        self.assertIsNone(summary_b["all_time"]["total_tokens"])

    def test_daily_request_limit_and_monthly_token_limit_enforced(self):
        daily_tracker = AIUsageTracker(daily_request_limit=1, monthly_token_limit=10000)
        daily_tracker.record_request(
            user=self.user_a,
            provider=AIProviderName.GEMINI.value,
            model=DEFAULT_GEMINI_MODEL,
            feature=AIFeatureCategory.CORE_GENERATION.value,
            request_status=AIRequestStatus.SUCCEEDED.value,
            usage=AIUsageMetrics(total_tokens=25),
            duration_ms=80,
        )
        with self.assertRaises(AIUsageLimitError):
            daily_tracker.check_user_limits(self.user_a)

        token_tracker = AIUsageTracker(daily_request_limit=100, monthly_token_limit=20)
        with self.assertRaises(AIUsageLimitError):
            token_tracker.check_user_limits(self.user_a)
