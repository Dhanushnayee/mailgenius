"""Private, owner-confined UUID file storage service for Phase 17 uploads.

Security guarantees:
- Files are stored outside public static URLs using randomized UUID filenames (never raw client filenames).
- All path resolutions enforce `Path.resolve()` confinement under `MEDIA_ROOT/<prefix>/` with `os.sep`.
- Disk deletions are scheduled via `transaction.on_commit()` when called during DB transactions.
- Never raises exceptions leaking raw filesystem paths to API clients.
"""

import logging
import os
from pathlib import Path
import uuid

from django.conf import settings
from django.db import transaction

from apps.document_ai.exceptions import StoragePathError

logger = logging.getLogger("apps.document_ai.storage")


def _get_media_root() -> Path:
    return Path(getattr(settings, "MEDIA_ROOT", Path.cwd() / "media")).resolve()


def _resolve_confined_path(relative_path: str) -> Path:
    if not relative_path or "\x00" in relative_path:
        raise StoragePathError("Invalid storage reference.")
    if os.path.isabs(relative_path):
        raise StoragePathError("Absolute storage paths are forbidden.")
    base_root = _get_media_root()
    candidate = (base_root / relative_path).resolve()
    base_prefix = str(base_root).rstrip(os.sep) + os.sep
    if not str(candidate).startswith(base_prefix):
        raise StoragePathError("Resolved storage path escapes private media root.")
    return candidate


def save_private_bytes(*, prefix: str, user_id, extension: str, data: bytes) -> str:
    """Persist bytes under private UUID storage and return the normalized relative path."""
    clean_prefix = prefix.strip("/\\")
    clean_ext = extension.lower().strip()
    if not clean_ext.startswith("."):
        clean_ext = f".{clean_ext}"
    user_segment = str(user_id).replace("/", "").replace("\\", "").replace("..", "")
    object_name = f"{uuid.uuid4().hex}{clean_ext}"
    relative_path = f"{clean_prefix}/{user_segment}/{object_name}"

    target = _resolve_confined_path(relative_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    # Write atomically via temp file in same private directory
    tmp_path = target.with_name(f".{object_name}.tmp")
    try:
        with open(tmp_path, "wb") as handle:
            handle.write(data)
        os.replace(tmp_path, target)
    except OSError as exc:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
        logger.error("private_storage_write_failed prefix=%s", clean_prefix)
        raise StoragePathError("Unable to persist uploaded file securely.") from exc
    return relative_path


def delete_private_file(relative_path: str) -> None:
    """Remove a private stored file silently if it exists inside confined MEDIA_ROOT."""
    if not relative_path:
        return
    try:
        target = _resolve_confined_path(relative_path)
        if target.is_file():
            target.unlink()
    except (StoragePathError, OSError):
        logger.warning("private_storage_delete_skipped")


def schedule_private_file_deletion(relative_path: str) -> None:
    """Defer private file removal until the enclosing DB transaction commits."""
    if not relative_path:
        return
    transaction.on_commit(lambda: delete_private_file(relative_path))
