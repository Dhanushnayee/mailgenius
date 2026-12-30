"""Root URL configuration for MailGenius AI backend and single-domain React SPA."""

import re

from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path

from core.spa import spa_asset_view, spa_index_view
from core.views import health_check, readiness_check

admin.site.site_header = "MailGenius AI Administration"
admin.site.site_title = "MailGenius AI Admin"
admin.site.index_title = "Foundational Backend Administration"

_ADMIN_PATH = (
    str(getattr(settings, "DJANGO_ADMIN_PATH", "django-admin/")).strip("/") or "django-admin"
) + "/"
_ADMIN_SEGMENT = re.escape(_ADMIN_PATH.strip("/"))

urlpatterns = [
    path(_ADMIN_PATH, admin.site.urls),
    path("health/", health_check, name="health-check"),
    path("health/ready/", readiness_check, name="readiness-check"),
    path("api/v1/", include("config.api_v1_urls")),
    re_path(
        r"^assets/(?P<asset_path>.+)$",
        spa_asset_view,
        {"subdir": "assets"},
        name="spa-assets",
    ),
    re_path(
        r"^src/assets/(?P<asset_path>.+)$",
        spa_asset_view,
        {"subdir": "src/assets"},
        name="spa-src-assets",
    ),
    re_path(
        rf"^(?!(?:api|health|static|media|assets|{_ADMIN_SEGMENT})(?:/|$)).*$",
        spa_index_view,
        name="spa-fallback",
    ),
]

handler400 = "core.exceptions.bad_request_view"
handler404 = "core.exceptions.not_found_view"
handler500 = "core.exceptions.server_error_view"
