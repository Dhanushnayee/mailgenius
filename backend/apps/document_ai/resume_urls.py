"""URL patterns mounted under /api/v1/resume/."""

from django.urls import path

from apps.document_ai.views import (
    ResumeAnalyzeView,
    ResumeCompareView,
    ResumeDetailView,
    ResumeExportView,
    ResumeHistoryView,
    ResumeImproveView,
    ResumeJobMatchView,
    ResumeListView,
    ResumeParseView,
    ResumeUploadView,
)

app_name = "resume_ai"

urlpatterns = [
    path("upload/", ResumeUploadView.as_view(), name="resume-upload"),
    path("", ResumeListView.as_view(), name="resume-list"),
    path("<uuid:resume_id>/", ResumeDetailView.as_view(), name="resume-detail"),
    path("<uuid:resume_id>/parse/", ResumeParseView.as_view(), name="resume-parse"),
    path("<uuid:resume_id>/analyze/", ResumeAnalyzeView.as_view(), name="resume-analyze"),
    path("<uuid:resume_id>/match-job/", ResumeJobMatchView.as_view(), name="resume-match-job"),
    path("<uuid:resume_id>/improve/", ResumeImproveView.as_view(), name="resume-improve"),
    path("<uuid:resume_id>/history/", ResumeHistoryView.as_view(), name="resume-history"),
    path("<uuid:resume_id>/compare/", ResumeCompareView.as_view(), name="resume-compare"),
    path("<uuid:resume_id>/export/", ResumeExportView.as_view(), name="resume-export"),
]
