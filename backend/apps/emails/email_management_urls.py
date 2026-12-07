"""URL routing for /api/v1/email/ history, version management, and advanced search endpoints (Phase 13)."""

from django.urls import path

from apps.emails.phase13_views import (
    AdvancedEmailSearchSuggestionsView,
    AdvancedEmailSearchView,
    DraftVersionCompareView,
    DraftVersionDetailView,
    DraftVersionListCreateView,
    DraftVersionRestoreView,
    EmailHistoryArchiveView,
    EmailHistoryDetailView,
    EmailHistoryDuplicateView,
    EmailHistoryFavoriteView,
    EmailHistoryListView,
    EmailHistoryRestoreView,
)

app_name = "email_management"

urlpatterns = [
    # History management
    path("history/", EmailHistoryListView.as_view(), name="email-history-list"),
    path("history/<uuid:draft_id>/", EmailHistoryDetailView.as_view(), name="email-history-detail"),
    path(
        "history/<uuid:draft_id>/archive/",
        EmailHistoryArchiveView.as_view(),
        name="email-history-archive",
    ),
    path(
        "history/<uuid:draft_id>/restore/",
        EmailHistoryRestoreView.as_view(),
        name="email-history-restore",
    ),
    path(
        "history/<uuid:draft_id>/duplicate/",
        EmailHistoryDuplicateView.as_view(),
        name="email-history-duplicate",
    ),
    path(
        "history/<uuid:draft_id>/favorite/",
        EmailHistoryFavoriteView.as_view(),
        name="email-history-favorite",
    ),
    # Draft version management & visual comparison
    path(
        "drafts/<uuid:draft_id>/versions/",
        DraftVersionListCreateView.as_view(),
        name="draft-version-list-create",
    ),
    path(
        "drafts/<uuid:draft_id>/versions/compare/",
        DraftVersionCompareView.as_view(),
        name="draft-version-compare",
    ),
    path(
        "drafts/<uuid:draft_id>/versions/<uuid:version_id>/",
        DraftVersionDetailView.as_view(),
        name="draft-version-detail",
    ),
    path(
        "drafts/<uuid:draft_id>/versions/<uuid:version_id>/restore/",
        DraftVersionRestoreView.as_view(),
        name="draft-version-restore",
    ),
    # Advanced server-side search & privacy-safe suggestions
    path("search/", AdvancedEmailSearchView.as_view(), name="email-advanced-search"),
    path(
        "search/suggestions/",
        AdvancedEmailSearchSuggestionsView.as_view(),
        name="email-search-suggestions",
    ),
]
