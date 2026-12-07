"""URL routes mounted at /api/v1/automations/."""

from django.urls import path

from apps.automation.views import (
    AutomationApproveSendView,
    AutomationDetailView,
    AutomationExecutionsView,
    AutomationListCreateView,
    AutomationManualRunView,
    AutomationPauseView,
    AutomationResumeView,
    AutomationTemplatesView,
)

app_name = "automations"

urlpatterns = [
    path("", AutomationListCreateView.as_view(), name="list-create"),
    path("templates/", AutomationTemplatesView.as_view(), name="templates"),
    path("<uuid:automation_id>/", AutomationDetailView.as_view(), name="detail"),
    path("<uuid:automation_id>/pause/", AutomationPauseView.as_view(), name="pause"),
    path("<uuid:automation_id>/resume/", AutomationResumeView.as_view(), name="resume"),
    path("<uuid:automation_id>/approve-send/", AutomationApproveSendView.as_view(), name="approve-send"),
    path("<uuid:automation_id>/run/", AutomationManualRunView.as_view(), name="manual-run"),
    path("<uuid:automation_id>/executions/", AutomationExecutionsView.as_view(), name="executions"),
]
