"""URL routes for MailGenius AI engine endpoints under /api/v1/ai/."""

from django.urls import path

from apps.ai_engine.views import (
    AIAdminConfigView,
    AIEmailGenerateView,
    AIEmailGenerationHistoryDetailView,
    AIEmailGenerationHistoryListView,
    AIEmailRegenerateView,
    AIEmailSummarizeView,
    AIEmailTranslateView,
    AIPhase12HistoryDetailView,
    AIPhase12HistoryListView,
    AIRequestHistoryListView,
    AISmartReplyGenerateView,
    AIStatusView,
    AISubjectGenerateView,
    AITestConnectionView,
    AIUsageListView,
    AIUsageSummaryView,
    AIWritingExpandView,
    AIWritingGrammarView,
    AIWritingHistoryDetailView,
    AIWritingHistoryListView,
    AIWritingImproveView,
    AIWritingRewriteView,
    AIWritingShortenView,
    AIWritingToneView,
)

app_name = "ai_engine"

urlpatterns = [
    path("status/", AIStatusView.as_view(), name="status"),
    path("test-connection/", AITestConnectionView.as_view(), name="test-connection"),
    path("usage/", AIUsageListView.as_view(), name="usage-list"),
    path("usage/summary/", AIUsageSummaryView.as_view(), name="usage-summary"),
    path("requests/", AIRequestHistoryListView.as_view(), name="request-list"),
    path("admin/config/", AIAdminConfigView.as_view(), name="admin-config"),
    # Phase 10 — AI Email Generation & Personalization
    path("email/generate/", AIEmailGenerateView.as_view(), name="email-generate"),
    path("email/regenerate/", AIEmailRegenerateView.as_view(), name="email-regenerate"),
    path(
        "email/generation-history/",
        AIEmailGenerationHistoryListView.as_view(),
        name="email-generation-history-list",
    ),
    path(
        "email/generation-history/<uuid:record_id>/",
        AIEmailGenerationHistoryDetailView.as_view(),
        name="email-generation-history-detail",
    ),
    # Phase 11 — Email Writing Improvement Toolkit
    path("writing/rewrite/", AIWritingRewriteView.as_view(), name="writing-rewrite"),
    path("writing/grammar/", AIWritingGrammarView.as_view(), name="writing-grammar"),
    path("writing/tone/", AIWritingToneView.as_view(), name="writing-tone"),
    path("writing/shorten/", AIWritingShortenView.as_view(), name="writing-shorten"),
    path("writing/expand/", AIWritingExpandView.as_view(), name="writing-expand"),
    path("writing/improve/", AIWritingImproveView.as_view(), name="writing-improve"),
    path("writing/history/", AIWritingHistoryListView.as_view(), name="writing-history-list"),
    path(
        "writing/history/<uuid:record_id>/",
        AIWritingHistoryDetailView.as_view(),
        name="writing-history-detail",
    ),
    # Phase 12 — Smart Reply, Summarization, Translation & Subject Generator
    path(
        "smart-reply/generate/",
        AISmartReplyGenerateView.as_view(),
        name="smart-reply-generate",
    ),
    path("summarize/", AIEmailSummarizeView.as_view(), name="email-summarize"),
    path("translate/", AIEmailTranslateView.as_view(), name="email-translate"),
    path(
        "subject/generate/",
        AISubjectGenerateView.as_view(),
        name="subject-generate",
    ),
    path(
        "phase12/history/",
        AIPhase12HistoryListView.as_view(),
        name="phase12-history-list",
    ),
    path(
        "phase12/history/<uuid:record_id>/",
        AIPhase12HistoryDetailView.as_view(),
        name="phase12-history-detail",
    ),
]


