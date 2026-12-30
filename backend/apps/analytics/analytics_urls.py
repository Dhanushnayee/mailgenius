"""URL patterns for /api/v1/analytics/* (Phase 19 Module A)."""

from django.urls import path

from apps.analytics.views import (
    AnalyticsAIUsageView,
    AnalyticsAutomationView,
    AnalyticsEmailView,
    AnalyticsExportView,
    AnalyticsOverviewView,
    AnalyticsProductivityView,
)

urlpatterns = [
    path("overview/", AnalyticsOverviewView.as_view(), name="analytics-overview"),
    path("email/", AnalyticsEmailView.as_view(), name="analytics-email"),
    path("ai-usage/", AnalyticsAIUsageView.as_view(), name="analytics-ai-usage"),
    path("productivity/", AnalyticsProductivityView.as_view(), name="analytics-productivity"),
    path("automation/", AnalyticsAutomationView.as_view(), name="analytics-automation"),
    path("export/", AnalyticsExportView.as_view(), name="analytics-export"),
]
