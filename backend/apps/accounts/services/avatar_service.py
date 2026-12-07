"""Secure private avatar upload, validation, re-encoding, serving, and deletion service.

Uses Django's configured default_storage abstraction so local FileSystemStorage works
in development while production can swap seamlessly to S3-compatible object storage
without touching React or exposing storage credentials to the browser.
"""

import io
import logging
import os
import uuid
from pathlib import Path

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.utils import timezone
from PIL import Image, ImageOps, UnidentifiedImageError
from rest_framework import status

from apps.accounts.constants import AuditAction
from apps.accounts.services.audit_service import record_audit_event
from apps.accounts.services.auth_service import AuthServiceError

logger = logging.getLogger("mailgenius.accounts.avatar")

# Guard against decompression bombs (16 megapixels max input image)
Image.MAX_IMAGE_PIXELS = 16_000_000

_FORMAT_SPECS = {
    "JPEG": {
        "extension": ".jpg",
        "content_type": "image/jpeg",
        "save_kwargs": {"format": "JPEG", "quality": 86, "optimize": True},
    },
    "PNG": {
        "extension": ".png",
        "content_type": "image/png",
        "save_kwargs": {"format": "PNG", "optimize": True},
    },
    "WEBP": {
        "extension": ".webp",
        "content_type": "image/webp",
        "save_kwargs": {"format": "WEBP", "quality": 85, "method": 4},
    },
}


def _assert_safe_storage_key(storage_key, *, expected_user_id=None):
    """Ensure a storage key stays strictly inside the private avatars/ namespace."""
    if not storage_key or not isinstance(storage_key, str):
        raise ValueError("Empty avatar storage key.")

    normalized = storage_key.replace("\\", "/").lstrip("/")
    prefix = getattr(settings, "AVATAR_STORAGE_PREFIX", "avatars").strip("/")
    parts = normalized.split("/")
    if any(part in ("", ".", "..") for part in parts):
        raise ValueError("Invalid path segment in avatar storage key.")
    if parts[0] != prefix:
        raise ValueError("Avatar storage key outside allowed prefix.")
    if expected_user_id is not None and (len(parts) < 3 or parts[1] != str(expected_user_id)):
        raise ValueError("Avatar storage key does not belong to target user.")

    # For local filesystem storage, enforce canonical Path.resolve() confinement inside MEDIA_ROOT
    if hasattr(default_storage, "path"):
        base_dir = Path(default_storage.location).resolve()
        resolved = Path(default_storage.path(normalized)).resolve()
        if not str(resolved).startswith(str(base_dir) + os.sep):
            raise ValueError("Avatar resolved path escapes configured media directory.")

    return normalized


def _validate_and_sanitize_image(uploaded_file):
    """Validate extension, MIME type, size, magic bytes via Pillow, strip EXIF, and resize."""
    if uploaded_file is None:
        raise AuthServiceError(
            "Please select an image file to upload.",
            code="AVATAR_REQUIRED",
            status_code=status.HTTP_400_BAD_REQUEST,
            errors={"avatar": ["Please select an image file to upload."]},
        )

    max_bytes = int(getattr(settings, "AVATAR_MAX_SIZE_BYTES", 2 * 1024 * 1024))
    max_mb = getattr(settings, "AVATAR_MAX_SIZE_MB", 2)
    default_exts = (".jpg", ".jpeg", ".png", ".webp")
    allowed_exts = tuple(
        ext.lower() for ext in getattr(settings, "AVATAR_ALLOWED_EXTENSIONS", default_exts)
    )
    allowed_mimes = tuple(
        mime.lower()
        for mime in getattr(
            settings,
            "AVATAR_ALLOWED_CONTENT_TYPES",
            ("image/jpeg", "image/png", "image/webp"),
        )
    )

    if uploaded_file.size is not None and uploaded_file.size > max_bytes:
        raise AuthServiceError(
            f"Image file exceeds the maximum allowed size of {max_mb} MB.",
            code="AVATAR_TOO_LARGE",
            status_code=status.HTTP_400_BAD_REQUEST,
            errors={"avatar": [f"Maximum allowed file size is {max_mb} MB."]},
        )

    raw_name = os.path.basename(getattr(uploaded_file, "name", "") or "")
    _, ext = os.path.splitext(raw_name)
    if ext.lower() not in allowed_exts:
        raise AuthServiceError(
            "Unsupported image extension. Please upload a JPG, PNG, or WebP image.",
            code="AVATAR_INVALID_EXTENSION",
            status_code=status.HTTP_400_BAD_REQUEST,
            errors={"avatar": ["Allowed formats are JPG, PNG, and WebP."]},
        )

    content_type = (getattr(uploaded_file, "content_type", "") or "").split(";")[0].strip().lower()
    if content_type and content_type not in allowed_mimes:
        raise AuthServiceError(
            "Unsupported image MIME type. Please upload a JPG, PNG, or WebP image.",
            code="AVATAR_INVALID_MIME",
            status_code=status.HTTP_400_BAD_REQUEST,
            errors={"avatar": ["Allowed MIME types are image/jpeg, image/png, and image/webp."]},
        )

    raw_bytes = uploaded_file.read(max_bytes + 1)
    if not raw_bytes:
        raise AuthServiceError(
            "Uploaded image file is empty.",
            code="AVATAR_EMPTY",
            status_code=status.HTTP_400_BAD_REQUEST,
            errors={"avatar": ["The uploaded file is empty."]},
        )
    if len(raw_bytes) > max_bytes:
        raise AuthServiceError(
            f"Image file exceeds the maximum allowed size of {max_mb} MB.",
            code="AVATAR_TOO_LARGE",
            status_code=status.HTTP_400_BAD_REQUEST,
            errors={"avatar": [f"Maximum allowed file size is {max_mb} MB."]},
        )

    try:
        with Image.open(io.BytesIO(raw_bytes)) as probe:
            detected_format = (probe.format or "").upper()
            probe.verify()
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError) as exc:
        raise AuthServiceError(
            "Invalid or corrupted image file. Please upload a valid JPG, PNG, or WebP image.",
            code="AVATAR_INVALID_IMAGE",
            status_code=status.HTTP_400_BAD_REQUEST,
            errors={"avatar": ["File could not be verified as a valid JPG, PNG, or WebP image."]},
        ) from exc

    spec = _FORMAT_SPECS.get(detected_format)
    if spec is None:
        raise AuthServiceError(
            "Unsupported image format. Only JPG, PNG, and WebP images are permitted.",
            code="AVATAR_UNSUPPORTED_FORMAT",
            status_code=status.HTTP_400_BAD_REQUEST,
            errors={"avatar": ["Only JPG, PNG, and WebP images are permitted."]},
        )

    # Re-open, apply EXIF orientation, clamp dimensions, and re-encode cleanly (strips EXIF & GPS)
    max_dim = int(getattr(settings, "AVATAR_MAX_DIMENSION", 512))
    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            normalized_img = ImageOps.exif_transpose(img)
            if detected_format == "JPEG" and normalized_img.mode not in ("RGB", "L"):
                normalized_img = normalized_img.convert("RGB")
            elif detected_format in ("PNG", "WEBP") and normalized_img.mode == "P":
                normalized_img = normalized_img.convert("RGBA")

            normalized_img.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)

            output = io.BytesIO()
            normalized_img.save(output, **spec["save_kwargs"])
            clean_bytes = output.getvalue()
    except (Image.DecompressionBombError, OSError, ValueError) as exc:
        raise AuthServiceError(
            "Unable to process the uploaded image. Please try another JPG, PNG, or WebP file.",
            code="AVATAR_PROCESSING_FAILED",
            status_code=status.HTTP_400_BAD_REQUEST,
            errors={"avatar": ["Unable to process this image file."]},
        ) from exc

    return clean_bytes, spec["extension"], spec["content_type"]


def delete_storage_key_safely(storage_key, *, expected_user_id=None):
    """Best-effort delete of an avatar object from configured storage backend."""
    if not storage_key:
        return
    try:
        safe_key = _assert_safe_storage_key(storage_key, expected_user_id=expected_user_id)
        if default_storage.exists(safe_key):
            default_storage.delete(safe_key)
    except Exception as exc:
        logger.warning(
            "Failed to delete previous avatar object error_type=%s", exc.__class__.__name__
        )


def upload_user_avatar(*, user, profile, uploaded_file, ip_address=None, user_agent=""):
    """Validate, re-encode, store a new private avatar, and remove any superseded avatar."""
    clean_bytes, ext, content_type = _validate_and_sanitize_image(uploaded_file)

    prefix = getattr(settings, "AVATAR_STORAGE_PREFIX", "avatars").strip("/")
    generated_name = f"{uuid.uuid4().hex}{ext}"
    target_key = _assert_safe_storage_key(
        f"{prefix}/{user.id}/{generated_name}",
        expected_user_id=user.id,
    )

    old_key = profile.avatar_storage_key
    saved_key = default_storage.save(target_key, ContentFile(clean_bytes))

    now = timezone.now()
    profile.avatar_storage_key = saved_key
    profile.avatar_content_type = content_type
    profile.avatar_size_bytes = len(clean_bytes)
    profile.avatar_updated_at = now
    profile.version += 1
    profile.save(
        update_fields=[
            "avatar_storage_key",
            "avatar_content_type",
            "avatar_size_bytes",
            "avatar_updated_at",
            "version",
            "updated_at",
        ]
    )

    if old_key and old_key != saved_key:
        delete_storage_key_safely(old_key, expected_user_id=user.id)

    record_audit_event(
        user=user,
        action=AuditAction.AVATAR_UPLOADED,
        ip_address=ip_address,
        user_agent=user_agent,
        metadata={"content_type": content_type, "size_bytes": len(clean_bytes)},
    )
    return profile


def remove_user_avatar(*, user, profile, ip_address=None, user_agent=""):
    """Remove the user's current private avatar from storage and clear metadata."""
    old_key = profile.avatar_storage_key
    if not old_key:
        return profile

    profile.avatar_storage_key = ""
    profile.avatar_content_type = ""
    profile.avatar_size_bytes = 0
    profile.avatar_updated_at = None
    profile.version += 1
    profile.save(
        update_fields=[
            "avatar_storage_key",
            "avatar_content_type",
            "avatar_size_bytes",
            "avatar_updated_at",
            "version",
            "updated_at",
        ]
    )

    delete_storage_key_safely(old_key, expected_user_id=user.id)

    record_audit_event(
        user=user,
        action=AuditAction.AVATAR_REMOVED,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return profile


def open_own_avatar(*, user, profile):
    """Open the authenticated owner's private avatar stream safely."""
    if not profile.avatar_storage_key:
        raise AuthServiceError(
            "No profile picture uploaded.",
            code="AVATAR_NOT_FOUND",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    try:
        safe_key = _assert_safe_storage_key(
            profile.avatar_storage_key,
            expected_user_id=user.id,
        )
    except ValueError as exc:
        raise AuthServiceError(
            "Profile picture is unavailable.",
            code="AVATAR_NOT_FOUND",
            status_code=status.HTTP_404_NOT_FOUND,
        ) from exc

    if not default_storage.exists(safe_key):
        raise AuthServiceError(
            "Profile picture file could not be located.",
            code="AVATAR_NOT_FOUND",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    file_handle = default_storage.open(safe_key, "rb")
    content_type = profile.avatar_content_type or "application/octet-stream"
    return file_handle, content_type
