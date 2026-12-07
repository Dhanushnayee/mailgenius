"""Secure server-side outgoing attachment service for Phase 16 Gmail sending.

Security safeguards:
- Private storage key isolation (`gmail_attachments/<user_id>/<uuid><ext>`)
- Strict `Path.resolve()` + `os.sep` confinement preventing directory traversal
- Positive magic-byte signature validation & server-determined MIME type (never trusts browser MIME)
- Double-extension & executable/script/HTML/SVG blocking
- Strict per-user ownership enforcement across both `GmailOutgoingAttachment` (Phase 16)
  and existing `EmailAttachment` (Phase 8 draft attachments)
- Deletion blocked while an attachment is attached to an in-flight `queued`/`sending` attempt
- Deferred storage cleanup via `transaction.on_commit` and abandoned upload expiry cleanup
- Zero attachment byte logging
"""

from __future__ import annotations

import hashlib
import logging
import os
import uuid
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import transaction
from django.utils import timezone

from apps.accounts.constants import AuditAction
from apps.accounts.services.audit_service import record_audit_event
from apps.emails.models import EmailAttachment, EmailDraft
from apps.emails.services.attachment_service import (
    delete_user_attachment as delete_draft_attachment,
    open_user_attachment as open_draft_attachment,
)
from apps.gmail.constants import EmailSendStatus, OutgoingAttachmentStatus
from apps.gmail.exceptions import GmailNotFoundError, GmailSendAttachmentError
from apps.gmail.mime_builder import (
    GMAIL_DEFAULT_MAX_ATTACHMENTS,
    GMAIL_DEFAULT_MAX_FILE_SIZE_BYTES,
    OutgoingAttachmentPayload,
    inspect_outgoing_file_signature,
    sanitize_attachment_filename,
)
from apps.gmail.models import EmailSendAttempt, GmailOutgoingAttachment

logger = logging.getLogger("mailgenius.gmail.attachments")

_IN_FLIGHT_SEND_STATUSES = {EmailSendStatus.QUEUED, EmailSendStatus.SENDING}


def _storage_prefix() -> str:
    return str(
        getattr(settings, "GMAIL_ATTACHMENT_STORAGE_PREFIX", "gmail_attachments")
        or "gmail_attachments"
    ).strip("/")


def _assert_safe_gmail_attachment_key(storage_key: str, *, expected_user_id=None) -> str:
    """Confirm storage key stays strictly inside `<prefix>/<user_id>/<uuid><ext>`."""
    if not storage_key or not isinstance(storage_key, str):
        raise ValueError("Empty attachment storage key.")

    normalized = storage_key.replace("\\", "/").lstrip("/")
    prefix = _storage_prefix()
    parts = normalized.split("/")
    if any(part in ("", ".", "..") for part in parts):
        raise ValueError("Invalid path segment in attachment storage key.")
    if parts[0] != prefix:
        raise ValueError("Attachment storage key escapes allowed prefix.")
    if expected_user_id is not None and (len(parts) < 3 or parts[1] != str(expected_user_id)):
        raise ValueError("Attachment storage key does not belong to target user.")

    if hasattr(default_storage, "path"):
        base_dir = Path(default_storage.location).resolve()
        resolved = Path(default_storage.path(normalized)).resolve()
        if not str(resolved).startswith(str(base_dir) + os.sep):
            raise ValueError("Attachment resolved path escapes configured private media directory.")

    return normalized


def _delete_storage_key_safely(storage_key: str, *, expected_user_id=None) -> None:
    if not storage_key:
        return
    try:
        safe_key = _assert_safe_gmail_attachment_key(
            storage_key, expected_user_id=expected_user_id
        )
        if default_storage.exists(safe_key):
            default_storage.delete(safe_key)
    except Exception as exc:
        logger.warning(
            "gmail_attachment_storage_delete_failed error_type=%s",
            exc.__class__.__name__,
        )


class GmailAttachmentService:
    """Manages private outgoing attachments and resolves draft attachments safely for sending."""

    def get_limits(self) -> dict:
        max_file_mb = int(getattr(settings, "GMAIL_SEND_MAX_FILE_SIZE_MB", 10) or 10)
        max_attachments = int(
            getattr(settings, "GMAIL_SEND_MAX_ATTACHMENTS", GMAIL_DEFAULT_MAX_ATTACHMENTS)
            or GMAIL_DEFAULT_MAX_ATTACHMENTS
        )
        max_raw_bytes = int(
            getattr(settings, "GMAIL_SEND_MAX_RAW_MESSAGE_BYTES", 25 * 1024 * 1024)
            or (25 * 1024 * 1024)
        )
        retention_hours = int(
            getattr(settings, "GMAIL_ATTACHMENT_TEMP_RETENTION_HOURS", 24) or 24
        )
        return {
            "max_file_size_mb": max_file_mb,
            "max_file_size_bytes": max_file_mb * 1024 * 1024,
            "max_attachments": max_attachments,
            "max_raw_message_bytes": max_raw_bytes,
            "max_raw_message_mb": round(max_raw_bytes / (1024 * 1024), 1),
            "temp_retention_hours": max(1, retention_hours),
        }

    def serialize_attachment(
        self,
        attachment: GmailOutgoingAttachment | EmailAttachment,
    ) -> dict:
        if isinstance(attachment, GmailOutgoingAttachment):
            return {
                "id": str(attachment.id),
                "source": "gmail_outgoing",
                "draft_id": str(attachment.draft_id) if attachment.draft_id else None,
                "send_attempt_id": (
                    str(attachment.send_attempt_id) if attachment.send_attempt_id else None
                ),
                "original_filename": attachment.original_filename,
                "content_type": attachment.content_type,
                "file_size": int(attachment.file_size),
                "status": attachment.status,
                "is_temporary": bool(attachment.is_temporary),
                "expires_at": attachment.expires_at.isoformat() if attachment.expires_at else None,
                "uploaded_at": (
                    attachment.uploaded_at.isoformat() if attachment.uploaded_at else None
                ),
            }
        return {
            "id": str(attachment.id),
            "source": "draft_attachment",
            "draft_id": str(attachment.draft_id) if attachment.draft_id else None,
            "send_attempt_id": None,
            "original_filename": attachment.original_filename,
            "content_type": attachment.content_type,
            "file_size": int(attachment.file_size),
            "status": OutgoingAttachmentStatus.ATTACHED,
            "is_temporary": False,
            "expires_at": None,
            "uploaded_at": attachment.uploaded_at.isoformat() if attachment.uploaded_at else None,
        }

    def upload_attachment(
        self,
        *,
        user,
        uploaded_file,
        draft_id=None,
        ip_address: str | None = None,
        user_agent: str = "",
    ) -> GmailOutgoingAttachment:
        """Validate, scan magic bytes, and store a private outgoing Gmail attachment."""
        if uploaded_file is None:
            raise GmailSendAttachmentError(
                "Please select a file to upload.",
                code="attachment_required",
                field_errors={"file": ["Please select a file to upload."]},
            )

        limits = self.get_limits()
        max_file_bytes = limits["max_file_size_bytes"]
        max_file_mb = limits["max_file_size_mb"]

        linked_draft = None
        if draft_id:
            linked_draft = EmailDraft.objects.filter(id=draft_id, user=user).first()
            if linked_draft is None:
                raise GmailNotFoundError(
                    "Referenced email draft was not found.", code="draft_not_found"
                )
            existing_count = (
                GmailOutgoingAttachment.objects.filter(
                    user=user,
                    draft=linked_draft,
                    status__in=[
                        OutgoingAttachmentStatus.UPLOADED,
                        OutgoingAttachmentStatus.ATTACHED,
                    ],
                ).count()
                + EmailAttachment.objects.filter(user=user, draft=linked_draft).count()
            )
            if existing_count >= limits["max_attachments"]:
                raise GmailSendAttachmentError(
                    f"You can attach at most {limits['max_attachments']} files per email.",
                    code="attachment_limit_reached",
                    field_errors={
                        "file": [f"Maximum {limits['max_attachments']} attachments per email."]
                    },
                )

        raw_name = getattr(uploaded_file, "name", "") or ""
        try:
            safe_filename, ext_lower = sanitize_attachment_filename(raw_name)
        except ValueError as exc:
            raise GmailSendAttachmentError(
                str(exc),
                code="attachment_invalid_filename",
                field_errors={"file": [str(exc)]},
            ) from exc

        declared_size = getattr(uploaded_file, "size", None)
        if declared_size is not None and int(declared_size) > max_file_bytes:
            raise GmailSendAttachmentError(
                f"Attachment exceeds the maximum single-file size of {max_file_mb} MB.",
                code="attachment_too_large",
                field_errors={"file": [f"Maximum single file size is {max_file_mb} MB."]},
            )

        raw_bytes = uploaded_file.read(max_file_bytes + 1)
        if not raw_bytes:
            raise GmailSendAttachmentError(
                "Uploaded file is empty (0 bytes) and cannot be attached.",
                code="attachment_empty",
                field_errors={"file": ["Empty files cannot be attached."]},
            )
        if len(raw_bytes) > max_file_bytes:
            raise GmailSendAttachmentError(
                f"Attachment exceeds the maximum single-file size of {max_file_mb} MB.",
                code="attachment_too_large",
                field_errors={"file": [f"Maximum single file size is {max_file_mb} MB."]},
            )

        from apps.billing.services.entitlement_service import EntitlementService

        entitlement_svc = EntitlementService()
        entitlement_svc.enforce_feature_if_plans_seeded(user, "gmail_integration")
        entitlement_svc.enforce_storage_if_plans_seeded(user, additional_bytes=len(raw_bytes))

        declared_mime = (
            (getattr(uploaded_file, "content_type", "") or "").split(";")[0].strip().lower()
        )
        try:
            canonical_mime = inspect_outgoing_file_signature(
                raw_bytes, ext_lower, declared_mime=declared_mime
            )
        except ValueError as exc:
            raise GmailSendAttachmentError(
                str(exc),
                code="attachment_invalid_signature",
                field_errors={"file": [str(exc)]},
            ) from exc

        sha256_hex = hashlib.sha256(raw_bytes).hexdigest()
        stored_filename = f"{uuid.uuid4().hex}{ext_lower}"
        target_key = _assert_safe_gmail_attachment_key(
            f"{_storage_prefix()}/{user.id}/{stored_filename}",
            expected_user_id=user.id,
        )
        expires_at = timezone.now() + timedelta(hours=limits["temp_retention_hours"])
        saved_key = default_storage.save(target_key, ContentFile(raw_bytes))

        try:
            with transaction.atomic():
                attachment = GmailOutgoingAttachment.objects.create(
                    user=user,
                    draft=linked_draft,
                    original_filename=safe_filename,
                    stored_filename=stored_filename,
                    storage_key=saved_key,
                    content_type=canonical_mime,
                    file_size=len(raw_bytes),
                    sha256_digest=sha256_hex,
                    status=(
                        OutgoingAttachmentStatus.ATTACHED
                        if linked_draft is not None
                        else OutgoingAttachmentStatus.UPLOADED
                    ),
                    is_temporary=linked_draft is None,
                    expires_at=expires_at if linked_draft is None else None,
                )
        except Exception:
            _delete_storage_key_safely(saved_key, expected_user_id=user.id)
            raise

        record_audit_event(
            user=user,
            action=AuditAction.GMAIL_ATTACHMENT_UPLOADED,
            ip_address=ip_address,
            user_agent=user_agent,
            metadata={
                "attachment_id": str(attachment.id),
                "content_type": canonical_mime,
                "file_size": len(raw_bytes),
                "draft_id": str(linked_draft.id) if linked_draft else None,
            },
        )
        return attachment

    def get_owned_attachment(
        self, *, user, attachment_id
    ) -> GmailOutgoingAttachment | EmailAttachment:
        """Return an owned outgoing attachment (or Phase 8 draft attachment) or raise 404."""
        outgoing = (
            GmailOutgoingAttachment.objects.filter(id=attachment_id, user=user)
            .exclude(status=OutgoingAttachmentStatus.DELETED)
            .first()
        )
        if outgoing is not None:
            return outgoing

        draft_att = EmailAttachment.objects.select_related("draft").filter(
            id=attachment_id, user=user
        ).first()
        if draft_att is not None and draft_att.draft.user_id == user.id:
            return draft_att

        raise GmailNotFoundError("Attachment was not found.", code="attachment_not_found")

    def delete_owned_attachment(
        self,
        *,
        user,
        attachment_id,
        ip_address: str | None = None,
        user_agent: str = "",
    ) -> dict:
        """Delete a user-owned attachment cleanly unless tied to an in-flight send attempt."""
        outgoing = (
            GmailOutgoingAttachment.objects.select_related("send_attempt")
            .filter(id=attachment_id, user=user)
            .exclude(status=OutgoingAttachmentStatus.DELETED)
            .first()
        )
        if outgoing is not None:
            if (
                outgoing.send_attempt is not None
                and outgoing.send_attempt.status in _IN_FLIGHT_SEND_STATUSES
            ):
                raise GmailSendAttachmentError(
                    "Cannot delete an attachment while its email is currently being sent.",
                    code="attachment_in_use",
                    status_code=409,
                )

            storage_key = outgoing.storage_key
            att_id_str = str(outgoing.id)
            with transaction.atomic():
                outgoing.status = OutgoingAttachmentStatus.DELETED
                outgoing.is_temporary = False
                outgoing.save(update_fields=["status", "is_temporary", "updated_at"])
                transaction.on_commit(
                    lambda: _delete_storage_key_safely(storage_key, expected_user_id=user.id)
                )

            record_audit_event(
                user=user,
                action=AuditAction.GMAIL_ATTACHMENT_DELETED,
                ip_address=ip_address,
                user_agent=user_agent,
                metadata={"attachment_id": att_id_str, "source": "gmail_outgoing"},
            )
            return {"deleted": True, "id": att_id_str, "source": "gmail_outgoing"}

        draft_att = EmailAttachment.objects.select_related("draft").filter(
            id=attachment_id, user=user
        ).first()
        if draft_att is not None and draft_att.draft.user_id == user.id:
            att_id_str = str(draft_att.id)
            delete_draft_attachment(user=user, attachment=draft_att)
            record_audit_event(
                user=user,
                action=AuditAction.GMAIL_ATTACHMENT_DELETED,
                ip_address=ip_address,
                user_agent=user_agent,
                metadata={"attachment_id": att_id_str, "source": "draft_attachment"},
            )
            return {"deleted": True, "id": att_id_str, "source": "draft_attachment"}

        raise GmailNotFoundError("Attachment was not found.", code="attachment_not_found")

    def resolve_owned_attachments_for_send(
        self,
        *,
        user,
        attachment_ids: list[str] | tuple[str, ...] | None = None,
        draft: EmailDraft | None = None,
        load_bytes: bool = True,
    ) -> tuple[list[OutgoingAttachmentPayload], list[GmailOutgoingAttachment], list[dict]]:
        """Resolve and verify all owned attachments requested for preview or sending.

        Supports both Phase 16 `GmailOutgoingAttachment` IDs and Phase 8 `EmailAttachment` IDs
        so users can attach files seamlessly in Compose without duplicating attachment storage.
        Rejects any ID not owned by `user` (never leaks cross-user file existence).
        """
        limits = self.get_limits()
        max_attachments = limits["max_attachments"]
        max_file_bytes = limits["max_file_size_bytes"]

        requested_ids: list[str] = []
        seen_ids: set[str] = set()
        for raw_id in attachment_ids or []:
            key = str(raw_id).strip()
            if not key:
                continue
            try:
                normalized_id = str(uuid.UUID(key))
            except (ValueError, TypeError) as exc:
                raise GmailSendAttachmentError(
                    "Invalid attachment identifier.", code="attachment_invalid_id"
                ) from exc
            if normalized_id not in seen_ids:
                seen_ids.add(normalized_id)
                requested_ids.append(normalized_id)

        # If caller supplied a draft and omitted explicit attachment_ids (None), include draft's files
        if attachment_ids is None and draft is not None:
            for att_id in EmailAttachment.objects.filter(user=user, draft=draft).values_list(
                "id", flat=True
            ):
                s = str(att_id)
                if s not in seen_ids:
                    seen_ids.add(s)
                    requested_ids.append(s)
            for att_id in GmailOutgoingAttachment.objects.filter(
                user=user,
                draft=draft,
                status__in=[
                    OutgoingAttachmentStatus.UPLOADED,
                    OutgoingAttachmentStatus.ATTACHED,
                ],
            ).values_list("id", flat=True):
                s = str(att_id)
                if s not in seen_ids:
                    seen_ids.add(s)
                    requested_ids.append(s)

        if len(requested_ids) > max_attachments:
            raise GmailSendAttachmentError(
                f"You can attach at most {max_attachments} files per email.",
                code="attachment_limit_reached",
            )

        if not requested_ids:
            return [], [], []

        outgoing_map = {
            str(att.id): att
            for att in GmailOutgoingAttachment.objects.filter(
                user=user,
                id__in=requested_ids,
            ).exclude(
                status__in=[OutgoingAttachmentStatus.DELETED, OutgoingAttachmentStatus.EXPIRED]
            )
        }
        remaining_ids = [aid for aid in requested_ids if aid not in outgoing_map]
        draft_att_map = {
            str(att.id): att
            for att in EmailAttachment.objects.select_related("draft").filter(
                user=user,
                id__in=remaining_ids,
            )
            if att.draft.user_id == user.id
        }

        payloads: list[OutgoingAttachmentPayload] = []
        outgoing_models: list[GmailOutgoingAttachment] = []
        metadata_list: list[dict] = []

        for aid in requested_ids:
            if aid in outgoing_map:
                att = outgoing_map[aid]
                if att.expires_at and att.is_temporary and att.expires_at <= timezone.now():
                    raise GmailSendAttachmentError(
                        f"Temporary attachment '{att.original_filename}' has expired. Please upload it again.",
                        code="attachment_expired",
                    )
                if att.file_size > max_file_bytes:
                    raise GmailSendAttachmentError(
                        f"Attachment '{att.original_filename}' exceeds the {limits['max_file_size_mb']} MB limit.",
                        code="attachment_too_large",
                    )
                raw_bytes = b""
                if load_bytes:
                    try:
                        safe_key = _assert_safe_gmail_attachment_key(
                            att.storage_key, expected_user_id=user.id
                        )
                    except ValueError as exc:
                        raise GmailSendAttachmentError(
                            f"Attachment '{att.original_filename}' could not be accessed securely.",
                            code="attachment_unavailable",
                        ) from exc
                    if not default_storage.exists(safe_key):
                        raise GmailSendAttachmentError(
                            f"Attachment '{att.original_filename}' is no longer available in storage. Please re-upload it.",
                            code="attachment_missing_file",
                        )
                    with default_storage.open(safe_key, "rb") as fh:
                        raw_bytes = fh.read(max_file_bytes + 1)
                    if len(raw_bytes) > max_file_bytes:
                        raise GmailSendAttachmentError(
                            f"Attachment '{att.original_filename}' exceeds the {limits['max_file_size_mb']} MB limit.",
                            code="attachment_too_large",
                        )
                payloads.append(
                    OutgoingAttachmentPayload(
                        attachment_id=aid,
                        filename=att.original_filename,
                        content_type=att.content_type,
                        content_bytes=raw_bytes,
                        source="gmail_outgoing",
                    )
                )
                outgoing_models.append(att)
                metadata_list.append(
                    {
                        "id": aid,
                        "filename": att.original_filename,
                        "content_type": att.content_type,
                        "file_size": int(att.file_size),
                        "source": "gmail_outgoing",
                    }
                )
            elif aid in draft_att_map:
                att = draft_att_map[aid]
                if att.file_size > max_file_bytes:
                    raise GmailSendAttachmentError(
                        f"Attachment '{att.original_filename}' exceeds the {limits['max_file_size_mb']} MB limit.",
                        code="attachment_too_large",
                    )
                raw_bytes = b""
                if load_bytes:
                    try:
                        fh, _, _ = open_draft_attachment(user=user, attachment=att)
                        with fh:
                            raw_bytes = fh.read(max_file_bytes + 1)
                    except Exception as exc:
                        raise GmailSendAttachmentError(
                            f"Attachment '{att.original_filename}' could not be read. Please re-upload it.",
                            code="attachment_missing_file",
                        ) from exc
                    if len(raw_bytes) > max_file_bytes:
                        raise GmailSendAttachmentError(
                            f"Attachment '{att.original_filename}' exceeds the {limits['max_file_size_mb']} MB limit.",
                            code="attachment_too_large",
                        )
                payloads.append(
                    OutgoingAttachmentPayload(
                        attachment_id=aid,
                        filename=att.original_filename,
                        content_type=att.content_type,
                        content_bytes=raw_bytes,
                        source="draft_attachment",
                    )
                )
                metadata_list.append(
                    {
                        "id": aid,
                        "filename": att.original_filename,
                        "content_type": att.content_type,
                        "file_size": int(att.file_size),
                        "source": "draft_attachment",
                    }
                )
            else:
                # Never disclose whether the attachment belongs to another user vs does not exist
                raise GmailNotFoundError(
                    "One or more referenced attachments were not found.",
                    code="attachment_not_found",
                )

        return payloads, outgoing_models, metadata_list

    def cleanup_expired_temporary_attachments(self, *, user_id=None) -> dict:
        """Expire and remove abandoned temporary outgoing attachments past retention."""
        now = timezone.now()
        qs = GmailOutgoingAttachment.objects.filter(
            is_temporary=True,
            status=OutgoingAttachmentStatus.UPLOADED,
            expires_at__isnull=False,
            expires_at__lte=now,
        ).exclude(send_attempt__status__in=list(_IN_FLIGHT_SEND_STATUSES))
        if user_id is not None:
            qs = qs.filter(user_id=user_id)

        rows = list(qs.values("id", "user_id", "storage_key")[:200])
        cleaned = 0
        for row in rows:
            with transaction.atomic():
                updated = GmailOutgoingAttachment.objects.filter(
                    id=row["id"],
                    status=OutgoingAttachmentStatus.UPLOADED,
                ).update(
                    status=OutgoingAttachmentStatus.EXPIRED,
                    is_temporary=False,
                    updated_at=now,
                )
                if updated:
                    key = row["storage_key"]
                    uid = row["user_id"]
                    transaction.on_commit(
                        lambda k=key, u=uid: _delete_storage_key_safely(k, expected_user_id=u)
                    )
                    cleaned += 1

        return {"cleaned_count": cleaned, "checked_count": len(rows)}

    def cleanup_sent_temporary_attachments(self, attempt: EmailSendAttempt) -> int:
        """Optionally delete temporary files linked to a confirmed sent attempt."""
        if not bool(getattr(settings, "GMAIL_SEND_DELETE_TEMP_ATTACHMENTS_AFTER_SEND", False)):
            return 0
        if attempt.status != EmailSendStatus.SENT:
            return 0

        rows = list(
            GmailOutgoingAttachment.objects.filter(
                send_attempt=attempt,
                user_id=attempt.user_id,
                is_temporary=True,
                status=OutgoingAttachmentStatus.SENT,
            ).values("id", "storage_key")
        )
        now = timezone.now()
        deleted = 0
        for row in rows:
            with transaction.atomic():
                GmailOutgoingAttachment.objects.filter(id=row["id"]).update(
                    is_temporary=False,
                    updated_at=now,
                )
                key = row["storage_key"]
                uid = attempt.user_id
                transaction.on_commit(
                    lambda k=key, u=uid: _delete_storage_key_safely(k, expected_user_id=u)
                )
                deleted += 1
        return deleted


# Keep exported reference for constant consistency checks
DEFAULT_MAX_FILE_BYTES = GMAIL_DEFAULT_MAX_FILE_SIZE_BYTES
