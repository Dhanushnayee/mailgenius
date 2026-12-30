"""Pure-Python path safety and cache header helpers for SPA static serving."""

from __future__ import annotations

from pathlib import Path

STATIC_FILE_EXTENSIONS = frozenset(
    {
        ".css",
        ".eot",
        ".gif",
        ".ico",
        ".jpeg",
        ".jpg",
        ".js",
        ".json",
        ".map",
        ".mjs",
        ".otf",
        ".pdf",
        ".png",
        ".svg",
        ".ttf",
        ".txt",
        ".webmanifest",
        ".webp",
        ".woff",
        ".woff2",
        ".xml",
    }
)


def whitenoise_spa_headers(headers, path, url):
    """Apply safe cache headers for root SPA HTML vs. content-hashed Vite assets."""
    normalized_url = str(url or "").lower()
    if normalized_url.endswith(("/index.html", "/404.html")) or normalized_url in {"/", ""}:
        headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        headers["Pragma"] = "no-cache"
    elif "/assets/" in normalized_url:
        headers["Cache-Control"] = "public, max-age=31536000, immutable"


def resolve_safe_file(base_dir: Path, relative_path: str) -> Path | None:
    """Resolve relative_path inside base_dir while rejecting traversal or dotfiles."""
    cleaned = str(relative_path or "").lstrip("/")
    if not cleaned:
        return None
    parts = Path(cleaned).parts
    if any(part in {"", ".", ".."} or part.startswith(".") for part in parts):
        return None
    resolved_base = base_dir.resolve()
    candidate = (resolved_base / cleaned).resolve()
    if not candidate.is_relative_to(resolved_base) or not candidate.is_file():
        return None
    return candidate
