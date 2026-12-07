"""Root URL configuration for MailGenius AI backend."""

from django.contrib import admin
from django.urls import include, path

from core.views import health_check, readiness_check

admin.site.site_header = "MailGenius AI Administration"
admin.site.site_title = "MailGenius AI Admin"
admin.site.index_title = "Foundational Backend Administration"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("health/", health_check, name="health-check"),
    path("health/ready/", readiness_check, name="readiness-check"),
    path("api/v1/", include("config.api_v1_urls")),
]

handler400 = "core.exceptions.bad_request_view"
handler404 = "core.exceptions.not_found_view"
handler500 = "core.exceptions.server_error_view"
