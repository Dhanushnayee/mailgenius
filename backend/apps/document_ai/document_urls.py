"""URL patterns mounted under /api/v1/documents/."""

from django.urls import path

from apps.document_ai.views import (
    DocumentAskView,
    DocumentCompareView,
    DocumentDetailView,
    DocumentExtractView,
    DocumentListView,
    DocumentSearchView,
    DocumentStatusView,
    DocumentSummarizeView,
    DocumentUploadView,
)

app_name = "document_ai"

urlpatterns = [
    path("upload/", DocumentUploadView.as_view(), name="document-upload"),
    path("search/", DocumentSearchView.as_view(), name="document-search"),
    path("compare/", DocumentCompareView.as_view(), name="document-compare"),
    path("", DocumentListView.as_view(), name="document-list"),
    path("<uuid:document_id>/", DocumentDetailView.as_view(), name="document-detail"),
    path("<uuid:document_id>/status/", DocumentStatusView.as_view(), name="document-status"),
    path("<uuid:document_id>/summarize/", DocumentSummarizeView.as_view(), name="document-summarize"),
    path("<uuid:document_id>/ask/", DocumentAskView.as_view(), name="document-ask"),
    path("<uuid:document_id>/extract/", DocumentExtractView.as_view(), name="document-extract"),
]
