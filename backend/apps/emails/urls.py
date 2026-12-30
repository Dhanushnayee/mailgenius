"""URL routing for Phase 08 /api/v1/emails/* endpoints."""

from django.urls import path

from apps.emails.views import (
    EmailAttachmentDeleteView,
    EmailAttachmentDownloadView,
    EmailDraftAttachmentUploadView,
    EmailDraftDetailView,
    EmailDraftListCreateView,
    EmailSearchView,
)

app_name = "emails"

urlpatterns = [
    path("drafts/", EmailDraftListCreateView.as_view(), name="draft-list-create"),
    path("drafts/<uuid:draft_id>/", EmailDraftDetailView.as_view(), name="draft-detail"),
    path(
        "drafts/<uuid:draft_id>/attachments/",
        EmailDraftAttachmentUploadView.as_view(),
        name="draft-attachment-upload",
    ),
    path(
        "attachments/<uuid:attachment_id>/",
        EmailAttachmentDeleteView.as_view(),
        name="attachment-delete",
    ),
    path(
        "attachments/<uuid:attachment_id>/download/",
        EmailAttachmentDownloadView.as_view(),
        name="attachment-download",
    ),
    path("search/", EmailSearchView.as_view(), name="email-search"),
]
