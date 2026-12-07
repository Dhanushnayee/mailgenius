"""Versioned /api/v1/ URL routing registry."""

from django.conf import settings
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView
from rest_framework.permissions import AllowAny

from apps.accounts.profile_urls import (
    account_urlpatterns,
    onboarding_urlpatterns,
    preferences_urlpatterns,
    profile_urlpatterns,
)
from apps.billing.urls import (
    billing_urlpatterns,
    plan_urlpatterns,
    subscription_urlpatterns,
)
from apps.workspace.urls import (
    dashboard_urlpatterns,
    navigation_urlpatterns,
    notifications_urlpatterns,
)
from core.views import health_check, readiness_check

app_name = "api_v1"

urlpatterns = [
    path("health/", health_check, name="health-check"),
    path("health/ready/", readiness_check, name="readiness-check"),
    path("auth/", include("apps.accounts.urls")),
    path("profile/", include((profile_urlpatterns, "accounts_profile"))),
    path("onboarding/", include((onboarding_urlpatterns, "accounts_onboarding"))),
    path("preferences/", include((preferences_urlpatterns, "accounts_preferences"))),
    path("account/", include((account_urlpatterns, "accounts_account"))),
    path("dashboard/", include((dashboard_urlpatterns, "workspace_dashboard"))),
    path("navigation/", include((navigation_urlpatterns, "workspace_navigation"))),
    path("notifications/", include((notifications_urlpatterns, "workspace_notifications"))),
    path("emails/", include("apps.emails.urls")),
    path("email/", include("apps.emails.email_management_urls")),
    path("templates/", include("apps.emails.template_urls")),
    path("ai/", include("apps.ai_engine.urls")),
    path("integrations/", include("apps.integrations.urls")),
    path("gmail/", include("apps.gmail.urls")),
    path("resume/", include("apps.document_ai.resume_urls")),
    path("documents/", include("apps.document_ai.document_urls")),
    path("voice/", include("apps.document_ai.voice_urls")),
    path("scheduled-emails/", include("apps.automation.scheduled_urls")),
    path("follow-ups/", include("apps.automation.followup_urls")),
    path("automations/", include("apps.automation.automation_urls")),
    path("plans/", include((plan_urlpatterns, "billing_plans"))),
    path("subscriptions/", include((subscription_urlpatterns, "billing_subscriptions"))),
    path("billing/", include((billing_urlpatterns, "billing_ledger"))),
    path("analytics/", include("apps.analytics.analytics_urls")),
    path("admin/", include("apps.analytics.admin_urls")),
]

if getattr(settings, "ENABLE_API_DOCS", False):
    urlpatterns += [
        path(
            "schema/",
            SpectacularAPIView.as_view(authentication_classes=[], permission_classes=[AllowAny]),
            name="schema",
        ),
        path(
            "docs/",
            SpectacularSwaggerView.as_view(
                url_name="api_v1:schema",
                authentication_classes=[],
                permission_classes=[AllowAny],
            ),
            name="swagger-ui",
        ),
        path(
            "redoc/",
            SpectacularRedocView.as_view(
                url_name="api_v1:schema",
                authentication_classes=[],
                permission_classes=[AllowAny],
            ),
            name="redoc",
        ),
    ]
