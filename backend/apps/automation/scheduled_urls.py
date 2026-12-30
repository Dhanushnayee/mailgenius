"""URL routes mounted at /api/v1/scheduled-emails/."""

from django.urls import path

from apps.automation.views import (
    ScheduledEmailCancelView,
    ScheduledEmailDetailView,
    ScheduledEmailHistoryView,
    ScheduledEmailListCreateView,
    ScheduledEmailReconcileView,
    ScheduledEmailRescheduleView,
    ScheduledEmailUpcomingView,
)

app_name = "scheduled_emails"

urlpatterns = [
    path("", ScheduledEmailListCreateView.as_view(), name="list-create"),
    path("upcoming/", ScheduledEmailUpcomingView.as_view(), name="upcoming"),
    path("<uuid:scheduled_id>/", ScheduledEmailDetailView.as_view(), name="detail"),
    path("<uuid:scheduled_id>/reschedule/", ScheduledEmailRescheduleView.as_view(), name="reschedule"),
    path("<uuid:scheduled_id>/cancel/", ScheduledEmailCancelView.as_view(), name="cancel"),
    path("<uuid:scheduled_id>/history/", ScheduledEmailHistoryView.as_view(), name="history"),
    path("<uuid:scheduled_id>/reconcile/", ScheduledEmailReconcileView.as_view(), name="reconcile"),
]
