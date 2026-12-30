"""URL routing for /api/v1/templates/ endpoints (Phase 13)."""

from django.urls import path

from apps.emails.phase13_views import (
    TemplateArchiveView,
    TemplateCategoriesView,
    TemplateDetailView,
    TemplateDuplicateView,
    TemplateFavoriteView,
    TemplateListCreateView,
    TemplatePreviewView,
)

app_name = "email_templates"

urlpatterns = [
    path("", TemplateListCreateView.as_view(), name="template-list-create"),
    path("categories/", TemplateCategoriesView.as_view(), name="template-categories"),
    path("<uuid:template_id>/", TemplateDetailView.as_view(), name="template-detail"),
    path(
        "<uuid:template_id>/duplicate/",
        TemplateDuplicateView.as_view(),
        name="template-duplicate",
    ),
    path("<uuid:template_id>/preview/", TemplatePreviewView.as_view(), name="template-preview"),
    path("<uuid:template_id>/favorite/", TemplateFavoriteView.as_view(), name="template-favorite"),
    path("<uuid:template_id>/archive/", TemplateArchiveView.as_view(), name="template-archive"),
]
