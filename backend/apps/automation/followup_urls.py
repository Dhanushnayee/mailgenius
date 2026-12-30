"""URL routes mounted at /api/v1/follow-ups/."""

from django.urls import path

from apps.automation.views import (
    FollowUpCancelView,
    FollowUpCompleteView,
    FollowUpDetailView,
    FollowUpGenerateDraftView,
    FollowUpListCreateView,
    FollowUpSnoozeView,
)

app_name = "follow_ups"

urlpatterns = [
    path("", FollowUpListCreateView.as_view(), name="list-create"),
    path("<uuid:followup_id>/", FollowUpDetailView.as_view(), name="detail"),
    path("<uuid:followup_id>/complete/", FollowUpCompleteView.as_view(), name="complete"),
    path("<uuid:followup_id>/snooze/", FollowUpSnoozeView.as_view(), name="snooze"),
    path("<uuid:followup_id>/cancel/", FollowUpCancelView.as_view(), name="cancel"),
    path("<uuid:followup_id>/generate-draft/", FollowUpGenerateDraftView.as_view(), name="generate-draft"),
]
