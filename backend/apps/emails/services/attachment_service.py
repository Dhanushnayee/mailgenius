"""Secure local attachment upload, validation, storage, download, and cleanup service.

Security safeguards:
- Strictly enforces extension allowlist + explicit executable/script denylist
- Inspects file header magic bytes to reject disguised executables (PE, ELF, Mach-O, shebang, HTML/SVG)
- Strips directory components, null bytes, and control characters from display filenames
- Generates UUID-based stored filenames inside email_attachments/<user_id>/<draft_id>/
- Confines resolved local filesystem paths strictly inside MEDIA_ROOT
- Enforces environment-configurable per-file, per-draft total size, and attachment count limits
- Serves downloads exclusively to the authenticated owner with Content-Disposition: attachment and nosniff
"""

import logging
import mimetypes
import os
import re
import uuid
from pathlib import Path

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import transaction
from django.db.models import Sum
from rest_framework import status

from apps.emails.constants import (
    ALLOWED_ATTACHMENT_CONTENT_TYPES,
    ALLOWED_ATTACHMENT_EXTENSIONS,
    BLOCKED_EXECUTABLE_EXTENSIONS,
)
from apps.emails.models import EmailAttachment, EmailDraft

logger = logging.getLogger("mailgenius.emails.attachments")

# Binary/script magic prefixes strictly blocked regardless of claimed extension
_DANGEROUS_PREFIXES = (
    b"MZ",  # Windows PE / EXE / DLL
    b"\x7fELF",  # Linux ELF binary
    b"\xca\xfe\xba\xbe",  # Mach-O / Java class
    b"\xfe\xed\xfa\xce",  # Mach-O 32-bit
    b"\xfe\xed\xfa\xcf",  # Mach-O 64-bit
    b"\xcf\xfa\xed\xfe",  # Mach-O little-endian 64-bit
    b"#!/",  # Unix shell script shebang
    b"#! ",  # Shebang variant
)

_FILENAME_SAFE_RE = re.compile(r"[^a-zA-Z0-9._\-\s()]")


class EmailServiceError(Exception):
    """Domain error with standardized API error code and HTTP status."""

    def __init__(self, message, *, code="EMAIL_ERROR", status_code=400, errors=None):
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.errors = errors or {}


def sanitize_display_filename(raw_name):
    """Strip path traversal segments, null bytes, and unsafe chars from original filename."""
    if not raw_name or not isinstance(raw_name, str):
        return "attachment"
    # Replace Windows separators before basename so "..\..\foo.pdf" cannot bypass on Linux
    normalized = raw_name.replace("\x00", "").replace("\\", "/")
    base = os.path.basename(normalized).strip()
    base = re.sub(r"[\x00-\x1f\x7f]+", "", base)
    base = _FILENAME_SAFE_RE.sub("_", base).strip(". ")
    if not base:
        return "attachment"
    if len(base) > 200:
        stem, ext = os.path.splitext(base)
        base = f"{stem[: 200 - len(ext)]}{ext}"
    return base


def _assert_safe_attachment_key(storage_key, *, expected_user_id=None):
    """Ensure storage key stays strictly inside email_attachments/<user_id>/..."""
    if not storage_key or not isinstance(storage_key, str):
        raise ValueError("Empty attachment storage key.")

    normalized = storage_key.replace("\\", "/").lstrip("/")
    prefix = getattr(settings, "EMAIL_ATTACHMENT_STORAGE_PREFIX", "email_attachments").strip("/")
    parts = normalized.split("/")
    if any(part in ("", ".", "..") for part in parts):
        raise ValueError("Invalid path segment in attachment storage key.")
    if parts[0] != prefix:
        raise ValueError("Attachment storage key outside allowed prefix.")
    if expected_user_id is not None and (len(parts) < 4 or parts[1] != str(expected_user_id)):
        raise ValueError("Attachment storage key does not belong to target user.")

    if hasattr(default_storage, "path"):
        base_dir = Path(default_storage.location).resolve()
        resolved = Path(default_storage.path(normalized)).resolve()
        if not str(resolved).startswith(str(base_dir) + os.sep):
            raise ValueError("Attachment resolved path escapes configured media directory.")

    return normalized


def _inspect_file_signature(raw_bytes, ext):
    """Block disguised executables, scripts, and HTML/SVG payloads."""
    head = raw_bytes[:512]
    for sig in _DANGEROUS_PREFIXES:
        if head.startswith(sig):
            raise EmailServiceError(
                "Executable or script files are not allowed as email attachments.",
                code="ATTACHMENT_EXECUTABLE_BLOCKED",
                status_code=status.HTTP_400_BAD_REQUEST,
                errors={"file": ["Executable and script files are prohibited."]},
            )

    # Guard against active HTML/SVG payloads renamed to safe extensions (e.g. .txt/.png)
    stripped_head = head.lstrip().lower()
    if ext not in (".txt", ".csv") and (
        stripped_head.startswith(b"<!doctype html")
        or stripped_head.startswith(b"<html")
        or stripped_head.startswith(b"<script")
        or stripped_head.startswith(b"<svg")
    ):
        raise EmailServiceError(
            "Active HTML or SVG files are not permitted as attachments.",
            code="ATTACHMENT_UNSAFE_CONTENT",
            status_code=status.HTTP_400_BAD_REQUEST,
            errors={"file": ["File content does not match an allowed attachment type."]},
        )

    if ext == ".pdf" and not raw_bytes[:8].startswith(b"%PDF-"):
        raise EmailServiceError(
            "Uploaded PDF file appears invalid or corrupted.",
            code="ATTACHMENT_INVALID_PDF",
            status_code=status.HTTP_400_BAD_REQUEST,
            errors={"file": ["File header is not a valid PDF document."]},
        )


def validate_attachment_file(*, draft, uploaded_file):
    """Validate uploaded attachment against size, count, extension, MIME, and signature rules."""
    if uploaded_file is None:
        raise EmailServiceError(
            "Please select a file to attach.",
            code="ATTACHMENT_REQUIRED",
            status_code=status.HTTP_400_BAD_REQUEST,
            errors={"file": ["Please select a file to attach."]},
        )

    max_file_mb = int(getattr(settings, "EMAIL_ATTACHMENT_MAX_FILE_SIZE_MB", 10))
    max_file_bytes = max_file_mb * 1024 * 1024
    max_total_mb = int(getattr(settings, "EMAIL_ATTACHMENT_MAX_TOTAL_SIZE_MB", 20))
    max_total_bytes = max_total_mb * 1024 * 1024
    max_count = int(getattr(settings, "EMAIL_ATTACHMENT_MAX_COUNT_PER_DRAFT", 10))

    existing_qs = EmailAttachment.objects.filter(draft=draft)
    current_count = existing_qs.count()
    if current_count >= max_count:
        raise EmailServiceError(
            f"A draft can include at most {max_count} attachments.",
            code="ATTACHMENT_LIMIT_REACHED",
            status_code=status.HTTP_400_BAD_REQUEST,
            errors={"file": [f"Maximum {max_count} attachments per draft allowed."]},
        )

    raw_name = getattr(uploaded_file, "name", "") or ""
    clean_name = sanitize_display_filename(raw_name)
    _, ext = os.path.splitext(clean_name)
    ext_lower = ext.lower()

    # Check both final extension and intermediate extensions for disguised executables (e.g. invoice.exe.pdf)
    all_suffixes = [s.lower() for s in Path(clean_name).suffixes]
    if ext_lower in BLOCKED_EXECUTABLE_EXTENSIONS or any(
        suffix in BLOCKED_EXECUTABLE_EXTENSIONS for suffix in all_suffixes
    ):
        raise EmailServiceError(
            "Executable and script files cannot be attached.",
            code="ATTACHMENT_EXECUTABLE_BLOCKED",
            status_code=status.HTTP_400_BAD_REQUEST,
            errors={"file": ["Executable and script files are prohibited."]},
        )

    if ext_lower not in ALLOWED_ATTACHMENT_EXTENSIONS:
        raise EmailServiceError(
            f"Unsupported file type '{ext_lower or 'unknown'}'. Upload a document, image, text, or ZIP archive.",
            code="ATTACHMENT_UNSUPPORTED_TYPE",
            status_code=status.HTTP_400_BAD_REQUEST,
            errors={"file": [f"File extension '{ext_lower or 'unknown'}' is not permitted."]},
        )

    declared_mime = (
        (getattr(uploaded_file, "content_type", "") or "").split(";")[0].strip().lower()
    )
    if declared_mime and declared_mime not in ALLOWED_ATTACHMENT_CONTENT_TYPES:
        raise EmailServiceError(
            "Unsupported file MIME type.",
            code="ATTACHMENT_INVALID_MIME",
            status_code=status.HTTP_400_BAD_REQUEST,
            errors={"file": [f"MIME type '{declared_mime}' is not permitted."]},
        )

    if uploaded_file.size is not None and uploaded_file.size > max_file_bytes:
        raise EmailServiceError(
            f"Attachment exceeds the maximum single-file limit of {max_file_mb} MB.",
            code="ATTACHMENT_TOO_LARGE",
            status_code=status.HTTP_400_BAD_REQUEST,
            errors={"file": [f"Maximum single file size is {max_file_mb} MB."]},
        )

    raw_bytes = uploaded_file.read(max_file_bytes + 1)
    if not raw_bytes:
        raise EmailServiceError(
            "Uploaded file is empty.",
            code="ATTACHMENT_EMPTY",
            status_code=status.HTTP_400_BAD_REQUEST,
            errors={"file": ["Uploaded file cannot be empty."]},
        )

    if len(raw_bytes) > max_file_bytes:
        raise EmailServiceError(
            f"Attachment exceeds the maximum single-file limit of {max_file_mb} MB.",
            code="ATTACHMENT_TOO_LARGE",
            status_code=status.HTTP_400_BAD_REQUEST,
            errors={"file": [f"Maximum single file size is {max_file_mb} MB."]},
        )

    current_total = existing_qs.aggregate(total=Sum("file_size")).get("total") or 0
    if current_total + len(raw_bytes) > max_total_bytes:
        raise EmailServiceError(
            f"Total attachments for this draft exceed the {max_total_mb} MB limit.",
            code="ATTACHMENT_TOTAL_TOO_LARGE",
            status_code=status.HTTP_400_BAD_REQUEST,
            errors={"file": [f"Total draft attachment limit is {max_total_mb} MB."]},
        )

    _inspect_file_signature(raw_bytes, ext_lower)

    guessed_mime, _ = mimetypes.guess_type(clean_name)
    resolved_mime = declared_mime or guessed_mime or "application/octet-stream"
    if resolved_mime not in ALLOWED_ATTACHMENT_CONTENT_TYPES:
        resolved_mime = "application/octet-stream"

    return raw_bytes, clean_name, ext_lower, resolved_mime


def delete_attachment_storage_safely(storage_key, *, expected_user_id=None):
    """Best-effort deletion of a stored attachment file."""
    if not storage_key:
        return
    try:
        safe_key = _assert_safe_attachment_key(storage_key, expected_user_id=expected_user_id)
        if default_storage.exists(safe_key):
            default_storage.delete(safe_key)
    except Exception as exc:
        logger.warning(
            "Failed to delete stored email attachment error_type=%s",
            exc.__class__.__name__,
        )


def attach_file_to_draft(*, user, draft: EmailDraft, uploaded_file) -> EmailAttachment:
    """Validate, securely store, and persist an EmailAttachment linked to user's draft."""
    if draft.user_id != user.id:
        raise EmailServiceError(
            "Draft not found.",
            code="DRAFT_NOT_FOUND",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    raw_bytes, clean_name, ext_lower, resolved_mime = validate_attachment_file(
        draft=draft,
        uploaded_file=uploaded_file,
    )

    from apps.billing.services.entitlement_service import EntitlementService

    EntitlementService().enforce_storage_if_plans_seeded(user, additional_bytes=len(raw_bytes))

    prefix = getattr(settings, "EMAIL_ATTACHMENT_STORAGE_PREFIX", "email_attachments").strip("/")
    stored_filename = f"{uuid.uuid4().hex}{ext_lower}"
    target_key = _assert_safe_attachment_key(
        f"{prefix}/{user.id}/{draft.id}/{stored_filename}",
        expected_user_id=user.id,
    )

    saved_key = default_storage.save(target_key, ContentFile(raw_bytes))
    try:
        with transaction.atomic():
            attachment = EmailAttachment.objects.create(
                draft=draft,
                user=user,
                original_filename=clean_name,
                stored_filename=stored_filename,
                storage_key=saved_key,
                content_type=resolved_mime,
                file_size=len(raw_bytes),
            )
            # Bump draft updated_at so recent activity ordering stays accurate
            draft.save(update_fields=["updated_at"])
    except Exception:
        delete_attachment_storage_safely(saved_key, expected_user_id=user.id)
        raise

    return attachment


def delete_user_attachment(*, user, attachment: EmailAttachment):
    """Delete an attachment owned by the user and remove its underlying file on commit."""
    if attachment.user_id != user.id or attachment.draft.user_id != user.id:
        raise EmailServiceError(
            "Attachment not found.",
            code="ATTACHMENT_NOT_FOUND",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    storage_key = attachment.storage_key
    draft = attachment.draft
    with transaction.atomic():
        attachment.delete()
        draft.save(update_fields=["updated_at"])
        transaction.on_commit(
            lambda: delete_attachment_storage_safely(storage_key, expected_user_id=user.id)
        )


def open_user_attachment(*, user, attachment: EmailAttachment):
    """Open an authenticated owner's stored attachment stream safely."""
    if attachment.user_id != user.id or attachment.draft.user_id != user.id:
        raise EmailServiceError(
            "Attachment not found.",
            code="ATTACHMENT_NOT_FOUND",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    try:
        safe_key = _assert_safe_attachment_key(
            attachment.storage_key,
            expected_user_id=user.id,
        )
    except ValueError as exc:
        raise EmailServiceError(
            "Attachment is unavailable.",
            code="ATTACHMENT_NOT_FOUND",
            status_code=status.HTTP_404_NOT_FOUND,
        ) from exc

    if not default_storage.exists(safe_key):
        raise EmailServiceError(
            "Attachment file could not be located.",
            code="ATTACHMENT_NOT_FOUND",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    file_handle = default_storage.open(safe_key, "rb")
    return file_handle, attachment.content_type or "application/octet-stream", attachment.original_filename
