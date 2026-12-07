"""URL routing for Phase 15 Read-Only Gmail & Phase 16 Real Gmail Sending APIs."""

from django.urls import path

from apps.gmail.send_views import (
    GmailAttachmentDetailView,
    GmailAttachmentUploadView,
    GmailSendPreviewView,
    GmailSendReadinessView,
    GmailSendReconcileView,
    GmailSendStatusView,
    GmailSendView,
    GmailSentHistoryDetailView,
    GmailSentHistoryListView,
    GmailSentHistorySearchView,
)
from apps.gmail.views import (
    GmailDraftDetailView,
    GmailDraftsListView,
    GmailInboxView,
    GmailLabelMessagesView,
    GmailLabelsListView,
    GmailMessageBodyView,
    GmailMessageDetailView,
    GmailProfileView,
    GmailSyncHistoryView,
    GmailSyncPauseView,
    GmailSyncRefreshView,
    GmailSyncResumeView,
    GmailSyncStartView,
    GmailSyncStatusView,
    GmailThreadDetailView,
    GmailThreadsListView,
)

app_name = "gmail"

urlpatterns = [
    # Phase 15: Read-Only Gmail Inbox, Threads, Labels, Drafts & Synchronization
    path("inbox/", GmailInboxView.as_view(), name="gmail-inbox"),
    path("messages/<str:message_id>/", GmailMessageDetailView.as_view(), name="gmail-message-detail"),
    path(
        "messages/<str:message_id>/body/",
        GmailMessageBodyView.as_view(),
        name="gmail-message-body",
    ),
    path("threads/", GmailThreadsListView.as_view(), name="gmail-threads-list"),
    path("threads/<str:thread_id>/", GmailThreadDetailView.as_view(), name="gmail-thread-detail"),
    path("labels/", GmailLabelsListView.as_view(), name="gmail-labels-list"),
    path(
        "labels/<str:label_id>/messages/",
        GmailLabelMessagesView.as_view(),
        name="gmail-label-messages",
    ),
    path("drafts/", GmailDraftsListView.as_view(), name="gmail-drafts-list"),
    path("drafts/<str:draft_id>/", GmailDraftDetailView.as_view(), name="gmail-draft-detail"),
    path("sync/status/", GmailSyncStatusView.as_view(), name="gmail-sync-status"),
    path("sync/start/", GmailSyncStartView.as_view(), name="gmail-sync-start"),
    path("sync/refresh/", GmailSyncRefreshView.as_view(), name="gmail-sync-refresh"),
    path("sync/pause/", GmailSyncPauseView.as_view(), name="gmail-sync-pause"),
    path("sync/resume/", GmailSyncResumeView.as_view(), name="gmail-sync-resume"),
    path("sync/history/", GmailSyncHistoryView.as_view(), name="gmail-sync-history"),
    path("profile/", GmailProfileView.as_view(), name="gmail-profile"),
    # Phase 16: Real Gmail Sending, Outgoing Attachments & Sent History
    path("send/", GmailSendView.as_view(), name="gmail-send"),
    path("send/readiness/", GmailSendReadinessView.as_view(), name="gmail-send-readiness"),
    path("send/preview/", GmailSendPreviewView.as_view(), name="gmail-send-preview"),
    path(
        "send/status/<uuid:attempt_id>/",
        GmailSendStatusView.as_view(),
        name="gmail-send-status",
    ),
    path(
        "send/reconcile/<uuid:attempt_id>/",
        GmailSendReconcileView.as_view(),
        name="gmail-send-reconcile",
    ),
    path(
        "attachments/upload/",
        GmailAttachmentUploadView.as_view(),
        name="gmail-attachment-upload",
    ),
    path(
        "attachments/<uuid:attachment_id>/",
        GmailAttachmentDetailView.as_view(),
        name="gmail-attachment-detail",
    ),
    path("sent/", GmailSentHistoryListView.as_view(), name="gmail-sent-list"),
    path("sent/search/", GmailSentHistorySearchView.as_view(), name="gmail-sent-search"),
    path(
        "sent/<uuid:attempt_id>/",
        GmailSentHistoryDetailView.as_view(),
        name="gmail-sent-detail",
    ),
]
