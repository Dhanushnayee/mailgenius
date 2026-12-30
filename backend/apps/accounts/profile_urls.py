"""URL routing for Phase 06 /api/v1/profile/, /onboarding/, /preferences/, and /account/."""

from django.urls import path

from apps.accounts.profile_views import (
    AccountDataExportView,
    AccountDeletionConfirmView,
    AccountDeletionRequestView,
    EmailChangeConfirmView,
    EmailChangeRequestView,
    OnboardingCompleteView,
    OnboardingProgressView,
    PreferencesView,
    ProfileAvatarView,
    ProfileView,
)

profile_urlpatterns = [
    path("", ProfileView.as_view(), name="profile-detail"),
    path("avatar/", ProfileAvatarView.as_view(), name="profile-avatar"),
]

onboarding_urlpatterns = [
    path("", OnboardingProgressView.as_view(), name="onboarding-progress"),
    path("complete/", OnboardingCompleteView.as_view(), name="onboarding-complete"),
]

preferences_urlpatterns = [
    path("", PreferencesView.as_view(), name="preferences-detail"),
]

account_urlpatterns = [
    path(
        "email-change/request/",
        EmailChangeRequestView.as_view(),
        name="account-email-change-request",
    ),
    path(
        "email-change/confirm/",
        EmailChangeConfirmView.as_view(),
        name="account-email-change-confirm",
    ),
    path("export/", AccountDataExportView.as_view(), name="account-export"),
    path(
        "delete/request/",
        AccountDeletionRequestView.as_view(),
        name="account-delete-request",
    ),
    path(
        "delete/confirm/",
        AccountDeletionConfirmView.as_view(),
        name="account-delete-confirm",
    ),
]
