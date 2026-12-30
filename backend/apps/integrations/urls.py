"""URL routing for /api/v1/integrations/* (Phase 14 Google OAuth 2.0)."""

from django.urls import path

from apps.integrations.views import (
    GoogleAccountDetailView,
    GoogleConnectionDisconnectView,
    GoogleConnectionStatusView,
    GoogleConnectionVerifyView,
    GoogleOAuthCallbackView,
    GoogleOAuthConnectView,
)

app_name = "integrations"

urlpatterns = [
    path("google/connect/", GoogleOAuthConnectView.as_view(), name="google-connect"),
    path("google/callback/", GoogleOAuthCallbackView.as_view(), name="google-callback"),
    path("google/status/", GoogleConnectionStatusView.as_view(), name="google-status"),
    path("google/account/", GoogleAccountDetailView.as_view(), name="google-account"),
    path("google/verify/", GoogleConnectionVerifyView.as_view(), name="google-verify"),
    path("google/disconnect/", GoogleConnectionDisconnectView.as_view(), name="google-disconnect"),
]
