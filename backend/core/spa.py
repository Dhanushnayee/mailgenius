"""Single-domain React SPA and static asset serving helpers for Django + WhiteNoise."""

from __future__ import annotations

import mimetypes
from pathlib import Path

from django.conf import settings
from django.http import FileResponse, Http404, HttpResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import ensure_csrf_cookie

from core.spa_utils import (
    STATIC_FILE_EXTENSIONS as _STATIC_FILE_EXTENSIONS,
    resolve_safe_file as _resolve_safe_file,
    whitenoise_spa_headers,
)


def resolve_frontend_dist_dir(settings_obj=None) -> Path:
    """Return the resolved path to the built Vite frontend dist/ directory."""
    cfg = settings_obj if settings_obj is not None else settings
    configured = getattr(cfg, "FRONTEND_DIST_DIR", None)
    if configured:
        return Path(configured).resolve()
    base_dir = Path(getattr(cfg, "BASE_DIR", Path(__file__).resolve().parents[1]))
    return (base_dir.parent / "dist").resolve()


def is_spa_available(dist_dir: Path | None = None) -> bool:
    """Return True when the built React index.html bundle exists on disk."""
    target = dist_dir if dist_dir is not None else resolve_frontend_dist_dir()
    return (target / "index.html").is_file()


def _serve_static_file(file_path: Path, *, immutable: bool = False) -> FileResponse:
    content_type, _ = mimetypes.guess_type(str(file_path))
    response = FileResponse(
        file_path.open("rb"),
        content_type=content_type or "application/octet-stream",
    )
    response["X-Content-Type-Options"] = "nosniff"
    if immutable:
        response["Cache-Control"] = "public, max-age=31536000, immutable"
    return response


def spa_asset_view(request, asset_path: str, subdir: str = "assets"):
    """Serve built frontend static assets safely when WhiteNoise is not active."""
    if request.method not in ("GET", "HEAD"):
        raise Http404("Asset method not allowed.")
    dist_dir = resolve_frontend_dist_dir()
    asset_root = (dist_dir / subdir).resolve()
    target = _resolve_safe_file(asset_root, asset_path)
    if target is None:
        raise Http404("Requested frontend asset does not exist.")
    return _serve_static_file(target, immutable=(subdir == "assets"))


@never_cache
@ensure_csrf_cookie
def spa_index_view(request):
    """Serve the React SPA entry point for non-API routes while ensuring csrftoken cookie."""
    from core.exceptions import not_found_view

    if request.method not in ("GET", "HEAD"):
        return not_found_view(request)

    serve_flag = getattr(settings, "SERVE_FRONTEND_SPA", None)
    if serve_flag is False:
        return not_found_view(request)

    dist_dir = resolve_frontend_dist_dir()
    if not is_spa_available(dist_dir):
        return not_found_view(request)

    req_path = str(request.path_info or "/").lstrip("/")
    if req_path:
        static_candidate = _resolve_safe_file(dist_dir, req_path)
        if static_candidate is not None and static_candidate.name != "404.html":
            if static_candidate.name == "index.html":
                html_bytes = static_candidate.read_bytes()
                resp = HttpResponse(html_bytes, content_type="text/html; charset=utf-8")
                resp["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
                resp["Pragma"] = "no-cache"
                resp["X-Content-Type-Options"] = "nosniff"
                return resp
            return _serve_static_file(static_candidate)

        suffix = Path(req_path).suffix.lower()
        if suffix in _STATIC_FILE_EXTENSIONS:
            return not_found_view(request)

    index_file = dist_dir / "index.html"
    response = HttpResponse(
        index_file.read_bytes(),
        content_type="text/html; charset=utf-8",
    )
    response["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response["Pragma"] = "no-cache"
    response["X-Content-Type-Options"] = "nosniff"
    return response
