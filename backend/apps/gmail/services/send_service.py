"""Real Gmail sending, preview, idempotency, safe reconciliation, and sent-history service.

Architectural & security invariants:
- Reuses Phase 14 `GoogleAccountConnection` & `GoogleTokenService` and Phase 15 `GmailAPIClient`.
- Strictly verifies `https://www.googleapis.com/auth/gmail.send` before every send.
- Always derives `From` strictly from verified `connection.google_email` (blocks spoofing).
- Never holds an open database transaction during external Gmail API HTTP requests.
- Enforces application-level idempotency via `UniqueConstraint(fields=["user", "idempotency_key"])`.
- On ambiguous timeout/network drops, transitions attempt to `unknown` and NEVER auto-resends.
- Safe reconciliation (`reconcile_send_attempt`) is strictly read-only (`rfc822msgid:...`).
- Never logs full email bodies, raw MIME payloads, BCC addresses, or OAuth tokens.
- Never reports false "Delivered", "Opened", or "Read by recipient" claims.
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, time as dt_time, timezone as dt_timezone

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Max, Q
from django.utils import timezone

from apps.accounts.constants import AuditAction
from apps.accounts.services.audit_service import record_audit_event
from apps.emails.constants import DraftStatus, VersionChangeSource
from apps.emails.models import EmailDraft, EmailDraftVersion
from apps.emails.sanitizer import sanitize_email_html
from apps.emails.services.version_service import create_draft_version
from apps.gmail.constants import EmailSendStatus, OutgoingAttachmentStatus
from apps.gmail.exceptions import (
    GmailConnectionRequiredError,
    GmailDraftConflictError,
    GmailIntegrationError,
    GmailNotFoundError,
    GmailReauthorizationRequiredError,
    GmailSendAmbiguousError,
    GmailSendDisabledError,
    GmailSendScopeRequiredError,
    GmailSendValidationError,
)
from apps.gmail.helpers import clamp_pagination
from apps.gmail.mime_builder import (
    GmailMessageBuilder,
    build_safe_gmail_message_url,
    estimate_mime_size_bytes,
    generate_rfc_message_id,
    normalize_and_validate_email,
    validate_and_normalize_recipients,
    validate_idempotency_key,
)
from apps.gmail.models import EmailSendAttempt, GmailMessage, GmailOutgoingAttachment
from apps.gmail.services.api_client import GmailAPIClient
from apps.gmail.services.attachment_service import GmailAttachmentService
from apps.integrations.constants import ConnectionStatus, GMAIL_SEND_SCOPE
from apps.integrations.helpers import has_gmail_readonly_scope, has_gmail_send_scope
from apps.integrations.services.account_service import GoogleAccountService
from apps.integrations.services.token_service import GoogleTokenService

logger = logging.getLogger("mailgenius.gmail.send")

STATUS_DISPLAY_LABELS = {
    EmailSendStatus.DRAFT: "Draft",
    EmailSendStatus.QUEUED: "Queued",
    EmailSendStatus.SENDING: "Sending",
    EmailSendStatus.SENT: "Accepted by Gmail",
    EmailSendStatus.FAILED: "Send Failed",
    EmailSendStatus.UNKNOWN: "Outcome Uncertain",
    EmailSendStatus.PENDING_CONFIRMATION: "Pending Confirmation",
    EmailSendStatus.CANCELLED: "Cancelled",
}

HONEST_DELIVERY_NOTE = (
    "Status reflects Gmail API submission acceptance only — Gmail does not guarantee "
    "recipient inbox placement, open, or read tracking."
)


def _parse_iso_date(value: str | None, *, end_of_day: bool = False) -> datetime | None:
    if not value or not str(value).strip():
        return None
    raw = str(value).strip()
    try:
        if len(raw) == 10:
            parsed_date = datetime.strptime(raw, "%Y-%m-%d").date()
            return datetime.combine(
                parsed_date,
                dt_time(23, 59, 59, 999999) if end_of_day else dt_time(0, 0, 0),
                tzinfo=dt_timezone.utc,
            )
        parsed_dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if parsed_dt.tzinfo is None:
            return parsed_dt.replace(tzinfo=dt_timezone.utc)
        return parsed_dt.astimezone(dt_timezone.utc)
    except ValueError:
        return None


def _safe_error_text(raw_message: str | None, max_len: int = 380) -> str:
    cleaned = " ".join(str(raw_message or "").split()).strip()
    return cleaned[:max_len]


class GmailSendService:
    """Orchestrates real Gmail sending, preview, safe reconciliation, and sent history."""

    def __init__(
        self,
        *,
        account_service: GoogleAccountService | None = None,
        token_service: GoogleTokenService | None = None,
        attachment_service: GmailAttachmentService | None = None,
        http_client=None,
        api_client_factory=None,
    ):
        self.http_client = http_client
        self.token_service = token_service or GoogleTokenService(http_client=http_client)
        self.account_service = account_service or GoogleAccountService(
            token_service=self.token_service,
            http_client=http_client,
        )
        self.attachment_service = attachment_service or GmailAttachmentService()
        self.api_client_factory = api_client_factory

    def _build_api_client(self, *, user, connection) -> GmailAPIClient:
        if self.api_client_factory is not None:
            return self.api_client_factory(user=user, connection=connection)
        return GmailAPIClient(
            user=user,
            connection=connection,
            token_service=self.token_service,
            account_service=self.account_service,
            http_client=self.http_client,
        )

    def _build_mime_builder(self) -> GmailMessageBuilder:
        att_limits = self.attachment_service.get_limits()
        return GmailMessageBuilder(
            max_raw_message_bytes=att_limits["max_raw_message_bytes"],
            max_recipients_per_field=int(
                getattr(settings, "GMAIL_SEND_MAX_RECIPIENTS_PER_FIELD", 50) or 50
            ),
            max_total_recipients=int(getattr(settings, "GMAIL_SEND_MAX_RECIPIENTS", 100) or 100),
            max_attachments=att_limits["max_attachments"],
            max_file_size_bytes=att_limits["max_file_size_bytes"],
        )

    def get_limits(self) -> dict:
        att_limits = self.attachment_service.get_limits()
        return {
            **att_limits,
            "max_recipients_total": int(getattr(settings, "GMAIL_SEND_MAX_RECIPIENTS", 100) or 100),
            "max_recipients_per_field": int(
                getattr(settings, "GMAIL_SEND_MAX_RECIPIENTS_PER_FIELD", 50) or 50
            ),
        }

    def get_send_readiness(self, user) -> dict:
        """Return safe Gmail send readiness & OAuth permission summary for Compose UI."""
        send_enabled = bool(getattr(settings, "GMAIL_SEND_ENABLED", True))
        oauth_cfg = self.account_service.get_configuration_summary()
        connection = self.account_service.get_active_connection(user)
        limits = self.get_limits()

        if not connection:
            return {
                "send_enabled": send_enabled,
                "oauth_enabled": oauth_cfg["oauth_enabled"],
                "oauth_configured": oauth_cfg["oauth_configured"],
                "connected": False,
                "connection_status": ConnectionStatus.DISCONNECTED,
                "google_email": None,
                "google_display_name": None,
                "gmail_send_authorized": False,
                "gmail_readonly_authorized": False,
                "requires_reauthorization": False,
                "can_send": False,
                "required_scope": GMAIL_SEND_SCOPE,
                "reason_code": "gmail_connection_required",
                "limits": limits,
            }

        scopes = connection.granted_scopes if isinstance(connection.granted_scopes, list) else []
        is_connected = connection.connection_status == ConnectionStatus.CONNECTED
        send_granted = has_gmail_send_scope(scopes)
        readonly_granted = has_gmail_readonly_scope(scopes)
        needs_reauth = bool(connection.requires_reauthorization)

        reason_code = None
        if not send_enabled:
            reason_code = "gmail_send_disabled"
        elif needs_reauth:
            reason_code = "gmail_reauthorization_required"
        elif not is_connected:
            reason_code = "gmail_connection_required"
        elif not send_granted:
            reason_code = "gmail_send_scope_required"

        return {
            "send_enabled": send_enabled,
            "oauth_enabled": oauth_cfg["oauth_enabled"],
            "oauth_configured": oauth_cfg["oauth_configured"],
            "connected": is_connected,
            "connection_status": connection.connection_status,
            "google_email": connection.google_email,
            "google_display_name": connection.google_display_name or connection.google_email,
            "gmail_send_authorized": send_granted,
            "gmail_readonly_authorized": readonly_granted,
            "requires_reauthorization": needs_reauth,
            "can_send": bool(send_enabled and is_connected and send_granted and not needs_reauth),
            "required_scope": GMAIL_SEND_SCOPE,
            "reason_code": reason_code,
            "limits": limits,
        }

    def _require_send_connection(self, user):
        if not bool(getattr(settings, "GMAIL_SEND_ENABLED", True)):
            raise GmailSendDisabledError()

        connection = self.account_service.get_active_connection(user)
        if not connection or not connection.is_active or connection.user_id != user.id:
            raise GmailConnectionRequiredError(
                "Connect a Google account before sending emails via Gmail."
            )
        if connection.requires_reauthorization:
            raise GmailReauthorizationRequiredError(
                "Your Google authorization expired or was revoked. Please reauthorize before sending."
            )
        if connection.connection_status != ConnectionStatus.CONNECTED:
            raise GmailConnectionRequiredError(
                "Your Google account is not currently connected. Reconnect before sending."
            )
        if not has_gmail_send_scope(connection.granted_scopes):
            raise GmailSendScopeRequiredError()
        return connection

    def _get_latest_draft_version_number(self, draft: EmailDraft) -> int:
        agg = EmailDraftVersion.objects.filter(draft=draft).aggregate(max_num=Max("version_number"))
        return int(agg["max_num"] or 0)

    def _serialize_attempt(
        self,
        attempt: EmailSendAttempt,
        *,
        include_detail: bool = False,
        include_owner_bcc: bool = True,
        idempotent_replay: bool = False,
        reconciliation_note: str | None = None,
    ) -> dict:
        status_val = attempt.status
        gmail_url = (
            build_safe_gmail_message_url(attempt.provider_message_id)
            if status_val == EmailSendStatus.SENT
            else None
        )
        can_retry_failed = status_val == EmailSendStatus.FAILED
        can_reconcile = status_val in {
            EmailSendStatus.UNKNOWN,
            EmailSendStatus.PENDING_CONFIRMATION,
            EmailSendStatus.SENDING,
        }

        payload = {
            "id": str(attempt.id),
            "attempt_id": str(attempt.id),
            "application_draft_id": (
                str(attempt.application_draft_id) if attempt.application_draft_id else None
            ),
            "google_connection_id": (
                str(attempt.google_connection_id) if attempt.google_connection_id else None
            ),
            "synced_gmail_message_id": (
                str(attempt.synced_gmail_message_id) if attempt.synced_gmail_message_id else None
            ),
            "is_reconciled_with_gmail_sync": bool(attempt.synced_gmail_message_id),
            "sender_email": attempt.sender_email,
            "provider_message_id": attempt.provider_message_id or None,
            "provider_thread_id": attempt.provider_thread_id or None,
            "rfc_message_id": attempt.rfc_message_id or None,
            "gmail_message_url": gmail_url,
            "subject": attempt.subject_snapshot or "(No subject)",
            "subject_snapshot": attempt.subject_snapshot or "",
            "body_preview_snippet": attempt.body_preview_snippet or "",
            "to_recipients": list(attempt.to_recipients or []),
            "cc_recipients": list(attempt.cc_recipients or []),
            "bcc_count": int(attempt.bcc_count or 0),
            "recipient_count": int(attempt.recipient_count or 0),
            "has_html_body": bool(attempt.has_html_body),
            "has_attachments": bool(attempt.has_attachments),
            "attachment_count": int(attempt.attachment_count or 0),
            "attachment_metadata": list(attempt.attachment_metadata or []),
            "mime_size_bytes": int(attempt.mime_size_bytes or 0),
            "status": status_val,
            "status_label": STATUS_DISPLAY_LABELS.get(status_val, status_val),
            "delivery_note": HONEST_DELIVERY_NOTE,
            "error_code": attempt.error_code or None,
            "error_message": attempt.safe_error_message or None,
            "can_retry": can_retry_failed,
            "can_reconcile": can_reconcile,
            "reconciliation_attempts": int(attempt.reconciliation_attempts or 0),
            "last_reconciled_at": (
                attempt.last_reconciled_at.isoformat() if attempt.last_reconciled_at else None
            ),
            "requested_at": attempt.requested_at.isoformat() if attempt.requested_at else None,
            "started_at": attempt.started_at.isoformat() if attempt.started_at else None,
            "completed_at": attempt.completed_at.isoformat() if attempt.completed_at else None,
            "provider_accepted_at": (
                attempt.provider_accepted_at.isoformat() if attempt.provider_accepted_at else None
            ),
            "draft_version_snapshot": attempt.draft_version_snapshot,
            "idempotent_replay": bool(idempotent_replay),
        }

        if include_detail:
            # BCC addresses are returned strictly to the authenticated sending user on owner endpoints
            payload["bcc_recipients"] = list(attempt.bcc_recipients or []) if include_owner_bcc else []
            payload["bcc_visibility_note"] = (
                "BCC recipients are visible only to you as the sender."
                if payload["bcc_recipients"]
                else None
            )
            payload["provider_label_ids"] = list(attempt.provider_label_ids or [])
            payload["retried_from_attempt_id"] = (
                str(attempt.retried_from_attempt_id) if attempt.retried_from_attempt_id else None
            )

        if reconciliation_note:
            payload["reconciliation_note"] = reconciliation_note

        return payload

    def preview_message(self, *, user, data: dict) -> dict:
        """Validate & preview an outgoing email without sending or mutating records."""
        readiness = self.get_send_readiness(user)
        limits = readiness["limits"]

        draft = None
        draft_id = data.get("draft_id")
        if draft_id:
            draft = EmailDraft.objects.filter(id=draft_id, user=user).first()
            if draft is None:
                raise GmailNotFoundError(
                    "Referenced email draft was not found.", code="draft_not_found"
                )

        # Reject explicit spoofed From address when a verified Google email is connected
        requested_from = (data.get("from_email") or "").strip().lower()
        verified_sender = (readiness.get("google_email") or "").strip().lower()
        warnings: list[str] = []
        if requested_from and verified_sender and requested_from != verified_sender:
            warnings.append(
                f"Emails are always sent from your verified connected Gmail account ({verified_sender})."
            )

        try:
            recipients = validate_and_normalize_recipients(
                data.get("to_recipients"),
                data.get("cc_recipients"),
                data.get("bcc_recipients"),
                max_per_field=limits["max_recipients_per_field"],
                max_total=limits["max_recipients_total"],
                require_at_least_one=True,
            )
        except ValueError as exc:
            raise GmailSendValidationError(
                str(exc),
                code="invalid_recipients",
                field_errors=getattr(exc, "field_errors", {}),
            ) from exc

        subject = str(data.get("subject") or "").strip()
        if "\r" in subject or "\n" in subject or "\x00" in subject:
            raise GmailSendValidationError(
                "Email subject cannot contain newline or control characters.",
                code="invalid_subject",
                field_errors={"subject": ["Remove newline or control characters from subject."]},
            )
        if not subject:
            warnings.append("This email has no subject line.")

        raw_html = str(data.get("body_html") or "")
        clean_html, extracted_text, word_count, char_count = sanitize_email_html(raw_html)
        explicit_text = str(data.get("body_text") or "").strip()
        effective_plain = explicit_text or extracted_text

        attachment_ids = data.get("attachment_ids", None)
        _, _, att_meta = self.attachment_service.resolve_owned_attachments_for_send(
            user=user,
            attachment_ids=attachment_ids,
            draft=draft,
            load_bytes=False,
        )

        if not effective_plain and not clean_html and not att_meta:
            raise GmailSendValidationError(
                "Write an email message or attach a file before previewing to send.",
                code="empty_message",
                field_errors={"body_html": ["Email body or at least one attachment is required."]},
            )

        size_est = estimate_mime_size_bytes(
            body_text_bytes=len(effective_plain.encode("utf-8")),
            body_html_bytes=len(clean_html.encode("utf-8")),
            attachment_sizes=[item["file_size"] for item in att_meta],
        )
        max_raw_bytes = limits["max_raw_message_bytes"]
        exceeds_limit = size_est["estimated_mime_bytes"] > max_raw_bytes
        if exceeds_limit:
            raise GmailSendValidationError(
                f"Estimated encoded email size ({size_est['estimated_mime_bytes'] / (1024 * 1024):.1f} MB) "
                f"exceeds Gmail's {max_raw_bytes / (1024 * 1024):.0f} MB limit after MIME/base64 encoding.",
                code="gmail_message_too_large",
                field_errors={"attachment_ids": ["Total encoded message size exceeds Gmail limit."]},
            )
        if size_est["estimated_mime_bytes"] > int(max_raw_bytes * 0.85):
            warnings.append(
                "Your email size is close to Gmail's 25 MB limit once attachment encoding is included."
            )

        draft_version_number = (
            self._get_latest_draft_version_number(draft) if draft is not None else None
        )

        return {
            "can_send": readiness["can_send"],
            "permission_status": {
                "connected": readiness["connected"],
                "gmail_send_authorized": readiness["gmail_send_authorized"],
                "gmail_readonly_authorized": readiness["gmail_readonly_authorized"],
                "requires_reauthorization": readiness["requires_reauthorization"],
                "reason_code": readiness["reason_code"],
                "required_scope": GMAIL_SEND_SCOPE,
            },
            "preview": {
                "from_email": verified_sender or requested_from or user.email,
                "from_name": readiness.get("google_display_name") or user.full_name or "",
                "to_recipients": recipients["to_recipients"],
                "cc_recipients": recipients["cc_recipients"],
                "bcc_recipients": recipients["bcc_recipients"],
                "bcc_count": len(recipients["bcc_recipients"]),
                "bcc_visibility_note": (
                    "BCC recipients are shown here for your verification only and are hidden from To/CC recipients."
                    if recipients["bcc_recipients"]
                    else None
                ),
                "recipient_count": recipients["recipient_count"],
                "duplicate_notices": recipients["duplicate_notices"],
                "subject": subject or "(No subject)",
                "has_empty_subject": not bool(subject),
                "body_html": clean_html,
                "body_text": effective_plain,
                "word_count": word_count,
                "character_count": char_count,
                "attachments": att_meta,
                "attachment_count": len(att_meta),
                "raw_attachments_bytes": size_est["raw_attachments_bytes"],
                "estimated_mime_bytes": size_est["estimated_mime_bytes"],
                "estimated_base64url_bytes": size_est["estimated_base64url_bytes"],
                "max_raw_message_bytes": max_raw_bytes,
                "draft_id": str(draft.id) if draft else None,
                "draft_version": draft_version_number,
                "draft_updated_at": draft.updated_at.isoformat() if draft else None,
            },
            "warnings": warnings,
            "delivery_note": HONEST_DELIVERY_NOTE,
        }

    def send_message(
        self,
        *,
        user,
        data: dict,
        ip_address: str | None = None,
        user_agent: str = "",
    ) -> dict:
        """Validate, idempotently persist, construct MIME, and send via Gmail API v1.

        NEVER runs external HTTP calls inside a database transaction.
        NEVER automatically resends on ambiguous timeout/connection drops.
        """
        if not bool(getattr(settings, "GMAIL_SEND_ENABLED", True)):
            raise GmailSendDisabledError()

        try:
            idem_key = validate_idempotency_key(data.get("idempotency_key"))
        except ValueError as exc:
            raise GmailSendValidationError(
                str(exc),
                code="invalid_idempotency_key",
                field_errors={"idempotency_key": [str(exc)]},
            ) from exc

        # 1. Fast idempotency check BEFORE invoking any external API
        existing_attempt = EmailSendAttempt.objects.filter(
            user=user,
            idempotency_key=idem_key,
        ).first()
        if existing_attempt is not None:
            return self._serialize_attempt(
                existing_attempt,
                include_detail=True,
                idempotent_replay=True,
            )

        # 2. Validate active owned Google connection + verified gmail.send scope
        connection = self._require_send_connection(user)
        verified_sender = normalize_and_validate_email(connection.google_email)

        # Prevent arbitrary sender spoofing
        requested_from = (data.get("from_email") or "").strip().lower()
        if requested_from and requested_from != verified_sender:
            raise GmailSendValidationError(
                f"Sender address must match your connected Gmail account ({verified_sender}).",
                code="sender_mismatch",
                field_errors={
                    "from_email": [
                        f"Emails can only be sent from your verified Gmail address ({verified_sender})."
                    ]
                },
            )

        # 3. Validate optional draft ownership & optimistic concurrency check
        draft = None
        draft_id = data.get("draft_id")
        draft_version_num = None
        if draft_id:
            draft = EmailDraft.objects.filter(id=draft_id, user=user).first()
            if draft is None:
                raise GmailNotFoundError(
                    "Referenced email draft was not found.", code="draft_not_found"
                )
            draft_version_num = self._get_latest_draft_version_number(draft)
            expected_version = data.get("expected_draft_version")
            if expected_version is not None and int(expected_version) != draft_version_num:
                raise GmailDraftConflictError()
            expected_updated = data.get("expected_draft_updated_at")
            if expected_updated:
                parsed_expected = _parse_iso_date(str(expected_updated))
                if parsed_expected and draft.updated_at:
                    delta = abs((draft.updated_at - parsed_expected).total_seconds())
                    if delta > 2.0:
                        raise GmailDraftConflictError()

        retried_from = None
        retry_from_id = data.get("retried_from_attempt_id")
        if retry_from_id:
            retried_from = EmailSendAttempt.objects.filter(
                id=retry_from_id,
                user=user,
                status=EmailSendStatus.FAILED,
            ).first()

        # 4. Resolve & read verified user-owned attachments (outside DB transaction)
        attachment_ids = data.get("attachment_ids", None)
        att_payloads, outgoing_models, _ = (
            self.attachment_service.resolve_owned_attachments_for_send(
                user=user,
                attachment_ids=attachment_ids,
                draft=draft,
                load_bytes=True,
            )
        )

        # 5. Build and validate complete RFC 5322 MIME message & base64url payload
        attempt_uuid = uuid.uuid4()
        rfc_msg_id = generate_rfc_message_id(attempt_uuid, sender_email=verified_sender)
        builder = self._build_mime_builder()
        try:
            built = builder.build(
                sender_email=verified_sender,
                sender_name=connection.google_display_name or "",
                to_recipients=data.get("to_recipients"),
                cc_recipients=data.get("cc_recipients"),
                bcc_recipients=data.get("bcc_recipients"),
                subject=str(data.get("subject") or ""),
                body_html=str(data.get("body_html") or ""),
                body_text=str(data.get("body_text") or ""),
                attachments=att_payloads,
                rfc_message_id=rfc_msg_id,
            )
        except ValueError as exc:
            raise GmailSendValidationError(
                str(exc),
                code="gmail_send_validation_error",
                field_errors=getattr(exc, "field_errors", {}),
            ) from exc

        # 6. Short atomic transaction: create durable EmailSendAttempt BEFORE calling Gmail API
        now = timezone.now()
        try:
            with transaction.atomic():
                attempt = EmailSendAttempt.objects.create(
                    id=attempt_uuid,
                    user=user,
                    application_draft=draft,
                    google_connection=connection,
                    retried_from_attempt=retried_from,
                    sender_email=built.sender_email,
                    idempotency_key=idem_key,
                    rfc_message_id=built.rfc_message_id,
                    recipient_count=(
                        len(built.to_recipients)
                        + len(built.cc_recipients)
                        + len(built.bcc_recipients)
                    ),
                    to_recipients=built.to_recipients,
                    cc_recipients=built.cc_recipients,
                    bcc_recipients=built.bcc_recipients,
                    bcc_count=len(built.bcc_recipients),
                    recipient_metadata={
                        "to": built.to_recipients,
                        "cc": built.cc_recipients,
                        "bcc_count": len(built.bcc_recipients),
                    },
                    subject_snapshot=built.subject[:255],
                    body_preview_snippet=built.body_preview_snippet[:200],
                    has_html_body=built.has_html_body,
                    has_attachments=built.has_attachments,
                    attachment_count=len(built.attachment_metadata),
                    attachment_metadata=built.attachment_metadata,
                    mime_size_bytes=built.mime_size_bytes,
                    draft_version_snapshot=draft_version_num,
                    status=EmailSendStatus.SENDING,
                    requested_at=now,
                    started_at=now,
                )
                if outgoing_models:
                    GmailOutgoingAttachment.objects.filter(
                        id__in=[m.id for m in outgoing_models],
                        user=user,
                    ).update(
                        send_attempt=attempt,
                        status=OutgoingAttachmentStatus.ATTACHED,
                        updated_at=now,
                    )
        except IntegrityError:
            # Concurrent race with identical (user, idempotency_key): return the winner cleanly
            replay = EmailSendAttempt.objects.filter(
                user=user,
                idempotency_key=idem_key,
            ).first()
            if replay is not None:
                return self._serialize_attempt(
                    replay,
                    include_detail=True,
                    idempotent_replay=True,
                )
            raise

        record_audit_event(
            user=user,
            action=AuditAction.GMAIL_SEND_REQUESTED,
            ip_address=ip_address,
            user_agent=user_agent,
            metadata={
                "attempt_id": str(attempt.id),
                "connection_id": str(connection.id),
                "draft_id": str(draft.id) if draft else None,
                "recipient_count": attempt.recipient_count,
                "attachment_count": attempt.attachment_count,
                "mime_size_bytes": attempt.mime_size_bytes,
            },
        )

        # 7. Call Gmail API strictly OUTSIDE any database transaction
        api_client = self._build_api_client(user=user, connection=connection)
        try:
            provider_result = api_client.send_raw_message(raw_base64url=built.raw_base64url)
        except GmailSendAmbiguousError as exc:
            # CRITICAL: Timeout/dropped socket — outcome is UNCERTAIN; NEVER auto-resend!
            finished_at = timezone.now()
            with transaction.atomic():
                EmailSendAttempt.objects.filter(id=attempt.id, user=user).update(
                    status=EmailSendStatus.UNKNOWN,
                    error_code=exc.code[:64],
                    safe_error_message=_safe_error_text(exc.message),
                    completed_at=finished_at,
                    updated_at=finished_at,
                )
            attempt.refresh_from_db()
            record_audit_event(
                user=user,
                action=AuditAction.GMAIL_SEND_UNCERTAIN,
                ip_address=ip_address,
                user_agent=user_agent,
                metadata={
                    "attempt_id": str(attempt.id),
                    "error_code": exc.code,
                },
            )
            return self._serialize_attempt(
                attempt,
                include_detail=True,
                reconciliation_note=(
                    "Use 'Check Status' to reconcile with Gmail safely without resending."
                    if has_gmail_readonly_scope(connection.granted_scopes)
                    else "Check your Gmail Sent folder manually before attempting to send again."
                ),
            )
        except GmailIntegrationError as exc:
            # Definite provider rejection before acceptance — draft stays completely untouched
            finished_at = timezone.now()
            with transaction.atomic():
                EmailSendAttempt.objects.filter(id=attempt.id, user=user).update(
                    status=EmailSendStatus.FAILED,
                    error_code=exc.code[:64],
                    safe_error_message=_safe_error_text(exc.message),
                    completed_at=finished_at,
                    updated_at=finished_at,
                )
                if outgoing_models:
                    GmailOutgoingAttachment.objects.filter(
                        id__in=[m.id for m in outgoing_models],
                        user=user,
                        send_attempt_id=attempt.id,
                    ).update(
                        send_attempt=None,
                        status=(
                            OutgoingAttachmentStatus.ATTACHED
                            if draft is not None
                            else OutgoingAttachmentStatus.UPLOADED
                        ),
                        updated_at=finished_at,
                    )
            attempt.refresh_from_db()
            record_audit_event(
                user=user,
                action=AuditAction.GMAIL_SEND_FAILED,
                ip_address=ip_address,
                user_agent=user_agent,
                metadata={
                    "attempt_id": str(attempt.id),
                    "error_code": exc.code,
                },
            )
            exc.attempt_data = self._serialize_attempt(attempt, include_detail=True)  # type: ignore[attr-defined]
            raise
        except Exception as exc:
            # Unexpected non-network error treated safely as failed/uncertain
            finished_at = timezone.now()
            logger.exception("gmail_send_unexpected_exception attempt_id=%s", attempt.id)
            with transaction.atomic():
                EmailSendAttempt.objects.filter(id=attempt.id, user=user).update(
                    status=EmailSendStatus.UNKNOWN,
                    error_code="unexpected_send_error",
                    safe_error_message=(
                        "An unexpected interruption occurred while sending. "
                        "Check your send status or Gmail Sent folder before trying again."
                    ),
                    completed_at=finished_at,
                    updated_at=finished_at,
                )
            attempt.refresh_from_db()
            record_audit_event(
                user=user,
                action=AuditAction.GMAIL_SEND_UNCERTAIN,
                ip_address=ip_address,
                user_agent=user_agent,
                metadata={
                    "attempt_id": str(attempt.id),
                    "error_code": "unexpected_send_error",
                },
            )
            return self._serialize_attempt(attempt, include_detail=True)

        # 8. Confirmed HTTP 200 acceptance from Gmail API: short atomic commit
        accepted_at = timezone.now()
        provider_msg_id = provider_result["id"]
        provider_thread_id = provider_result.get("threadId", "")
        provider_labels = provider_result.get("labelIds", [])

        with transaction.atomic():
            synced_msg = GmailMessage.objects.filter(
                user=user,
                google_connection=connection,
                gmail_message_id=provider_msg_id,
            ).first()

            attempt.status = EmailSendStatus.SENT
            attempt.provider_message_id = provider_msg_id
            attempt.provider_thread_id = provider_thread_id
            attempt.provider_label_ids = provider_labels
            attempt.synced_gmail_message = synced_msg
            attempt.provider_accepted_at = accepted_at
            attempt.completed_at = accepted_at
            attempt.error_code = ""
            attempt.safe_error_message = ""
            attempt.save(
                update_fields=[
                    "status",
                    "provider_message_id",
                    "provider_thread_id",
                    "provider_label_ids",
                    "synced_gmail_message",
                    "provider_accepted_at",
                    "completed_at",
                    "error_code",
                    "safe_error_message",
                    "updated_at",
                ]
            )

            if outgoing_models:
                GmailOutgoingAttachment.objects.filter(
                    id__in=[m.id for m in outgoing_models],
                    user=user,
                ).update(
                    status=OutgoingAttachmentStatus.SENT,
                    send_attempt=attempt,
                    updated_at=accepted_at,
                )

            if draft is not None:
                # Preserve draft UUID, versions, and audit history; record immutable sent snapshot
                snapshot = create_draft_version(
                    draft,
                    user,
                    change_description=f"Accepted by Gmail (message ID: {provider_msg_id})",
                    change_source=VersionChangeSource.SENT_SNAPSHOT,
                    subject_override=built.subject[:255],
                    body_html_override=built.body_html,
                    body_text_override=built.body_text,
                    word_count_override=len(built.body_text.split()) if built.body_text else 0,
                    character_count_override=len(built.body_text),
                )
                EmailDraft.objects.filter(id=draft.id, user=user).update(
                    status=DraftStatus.SENT,
                    from_email=built.sender_email,
                    updated_at=accepted_at,
                )
                EmailSendAttempt.objects.filter(id=attempt.id).update(
                    draft_version_snapshot=snapshot.version_number,
                )
                attempt.draft_version_snapshot = snapshot.version_number

        # Optional post-send temporary attachment cleanup (strictly off by default)
        self.attachment_service.cleanup_sent_temporary_attachments(attempt)

        record_audit_event(
            user=user,
            action=AuditAction.GMAIL_SEND_ACCEPTED,
            ip_address=ip_address,
            user_agent=user_agent,
            metadata={
                "attempt_id": str(attempt.id),
                "provider_message_id": provider_msg_id,
                "provider_thread_id": provider_thread_id,
                "draft_id": str(draft.id) if draft else None,
                "recipient_count": attempt.recipient_count,
                "attachment_count": attempt.attachment_count,
            },
        )
        return self._serialize_attempt(attempt, include_detail=True)

    def get_send_status(self, *, user, attempt_id) -> dict:
        """Fetch owner-scoped status metadata for a single send attempt."""
        attempt = EmailSendAttempt.objects.filter(id=attempt_id, user=user).first()
        if attempt is None:
            raise GmailNotFoundError(
                "Email send attempt was not found.", code="send_attempt_not_found"
            )
        return self._serialize_attempt(attempt, include_detail=True)

    def reconcile_send_attempt(
        self,
        *,
        user,
        attempt_id,
        ip_address: str | None = None,
        user_agent: str = "",
    ) -> dict:
        """Safely check the outcome of an uncertain send attempt (STRICTLY READ-ONLY).

        NEVER calls `messages.send` or automatically resends the email.
        """
        attempt = (
            EmailSendAttempt.objects.select_related("google_connection", "application_draft")
            .filter(id=attempt_id, user=user)
            .first()
        )
        if attempt is None:
            raise GmailNotFoundError(
                "Email send attempt was not found.", code="send_attempt_not_found"
            )

        now = timezone.now()

        # Already confirmed sent: optionally link local synced GmailMessage if available
        if attempt.status == EmailSendStatus.SENT:
            if attempt.provider_message_id and not attempt.synced_gmail_message_id:
                synced = GmailMessage.objects.filter(
                    user=user,
                    gmail_message_id=attempt.provider_message_id,
                ).first()
                if synced:
                    attempt.synced_gmail_message = synced
                    attempt.last_reconciled_at = now
                    attempt.save(
                        update_fields=["synced_gmail_message", "last_reconciled_at", "updated_at"]
                    )
            return {
                "outcome": "confirmed_sent",
                "reconciled": True,
                "attempt": self._serialize_attempt(attempt, include_detail=True),
                "message": "This email was already confirmed as accepted by Gmail.",
            }

        if attempt.status in {EmailSendStatus.FAILED, EmailSendStatus.CANCELLED}:
            return {
                "outcome": attempt.status,
                "reconciled": False,
                "attempt": self._serialize_attempt(attempt, include_detail=True),
                "message": "This send attempt did not succeed. Your draft is preserved if you wish to create a new send attempt.",
            }

        # Step A: Check local synchronized GmailMessage table first (zero external call)
        local_match = None
        if attempt.provider_message_id:
            local_match = GmailMessage.objects.filter(
                user=user,
                gmail_message_id=attempt.provider_message_id,
            ).first()
        if local_match is None and attempt.rfc_message_id:
            bare_id = attempt.rfc_message_id.strip().strip("<>")
            if bare_id:
                local_match = GmailMessage.objects.filter(
                    user=user,
                    provider_payload_metadata__rfc_message_id__icontains=bare_id,
                ).first()

        if local_match is not None:
            self._mark_attempt_reconciled_sent(
                user=user,
                attempt=attempt,
                provider_message_id=local_match.gmail_message_id,
                provider_thread_id=local_match.gmail_thread_id,
                provider_label_ids=list(local_match.label_ids or []),
                synced_message=local_match,
                now=now,
                ip_address=ip_address,
                user_agent=user_agent,
            )
            return {
                "outcome": "confirmed_sent",
                "reconciled": True,
                "attempt": self._serialize_attempt(attempt, include_detail=True),
                "message": "Confirmed from synchronized Gmail records: this email was accepted by Gmail.",
            }

        # Step B: If active connection holds gmail.readonly, do a read-only rfc822msgid search
        connection = attempt.google_connection or self.account_service.get_active_connection(user)
        has_readonly = bool(
            connection
            and connection.is_active
            and connection.user_id == user.id
            and connection.connection_status == ConnectionStatus.CONNECTED
            and has_gmail_readonly_scope(connection.granted_scopes)
        )

        if not has_readonly or not attempt.rfc_message_id:
            EmailSendAttempt.objects.filter(id=attempt.id, user=user).update(
                reconciliation_attempts=attempt.reconciliation_attempts + 1,
                last_reconciled_at=now,
                updated_at=now,
            )
            attempt.refresh_from_db()
            return {
                "outcome": "manual_check_required",
                "reconciled": False,
                "attempt": self._serialize_attempt(
                    attempt,
                    include_detail=True,
                    reconciliation_note=(
                        "Read-only Gmail access is not granted for automatic verification. "
                        "Open your Gmail Sent folder to check whether this message was sent before creating a new send attempt."
                    ),
                ),
                "message": (
                    "Automatic verification requires Gmail read-only permission. "
                    "Please check your Gmail Sent folder manually before sending again."
                ),
            }

        bare_rfc_id = attempt.rfc_message_id.strip().strip("<>")
        api_client = self._build_api_client(user=user, connection=connection)
        try:
            search_res = api_client.list_messages(
                q=f"rfc822msgid:{bare_rfc_id}",
                max_results=5,
                include_spam_trash=True,
            )
        except GmailIntegrationError:
            EmailSendAttempt.objects.filter(id=attempt.id, user=user).update(
                reconciliation_attempts=attempt.reconciliation_attempts + 1,
                last_reconciled_at=now,
                updated_at=now,
            )
            attempt.refresh_from_db()
            return {
                "outcome": "still_uncertain",
                "reconciled": False,
                "attempt": self._serialize_attempt(attempt, include_detail=True),
                "message": (
                    "Could not reach Gmail to verify this send attempt. "
                    "No duplicate email was sent. Check again shortly or verify in your Gmail Sent folder."
                ),
            }

        matches = search_res.get("messages") if isinstance(search_res, dict) else []
        if isinstance(matches, list) and matches:
            top = matches[0]
            found_msg_id = str(top.get("id") or "").strip()[:160]
            found_thread_id = str(top.get("threadId") or "").strip()[:160]
            if found_msg_id:
                synced_msg = GmailMessage.objects.filter(
                    user=user,
                    google_connection=connection,
                    gmail_message_id=found_msg_id,
                ).first()
                self._mark_attempt_reconciled_sent(
                    user=user,
                    attempt=attempt,
                    provider_message_id=found_msg_id,
                    provider_thread_id=found_thread_id,
                    provider_label_ids=["SENT"],
                    synced_message=synced_msg,
                    now=now,
                    ip_address=ip_address,
                    user_agent=user_agent,
                )
                return {
                    "outcome": "confirmed_sent",
                    "reconciled": True,
                    "attempt": self._serialize_attempt(attempt, include_detail=True),
                    "message": "Reconciliation confirmed: Gmail accepted this email. No duplicate was sent.",
                }

        EmailSendAttempt.objects.filter(id=attempt.id, user=user).update(
            reconciliation_attempts=attempt.reconciliation_attempts + 1,
            last_reconciled_at=now,
            updated_at=now,
        )
        attempt.refresh_from_db()
        return {
            "outcome": "not_found_yet",
            "reconciled": False,
            "attempt": self._serialize_attempt(
                attempt,
                include_detail=True,
                reconciliation_note=(
                    "No matching message was found in Gmail yet. Gmail indexing can take a moment — "
                    "verify your Gmail Sent folder before sending a new copy."
                ),
            ),
            "message": (
                "No matching message was found in Gmail yet. Check your Gmail Sent folder "
                "before starting a new send attempt."
            ),
        }

    def _mark_attempt_reconciled_sent(
        self,
        *,
        user,
        attempt: EmailSendAttempt,
        provider_message_id: str,
        provider_thread_id: str,
        provider_label_ids: list[str],
        synced_message: GmailMessage | None,
        now,
        ip_address: str | None = None,
        user_agent: str = "",
    ) -> None:
        with transaction.atomic():
            attempt.status = EmailSendStatus.SENT
            attempt.provider_message_id = provider_message_id
            attempt.provider_thread_id = provider_thread_id
            attempt.provider_label_ids = provider_label_ids
            attempt.synced_gmail_message = synced_message
            attempt.provider_accepted_at = attempt.provider_accepted_at or now
            attempt.completed_at = attempt.completed_at or now
            attempt.reconciliation_attempts = int(attempt.reconciliation_attempts or 0) + 1
            attempt.last_reconciled_at = now
            attempt.error_code = ""
            attempt.safe_error_message = ""
            attempt.save(
                update_fields=[
                    "status",
                    "provider_message_id",
                    "provider_thread_id",
                    "provider_label_ids",
                    "synced_gmail_message",
                    "provider_accepted_at",
                    "completed_at",
                    "reconciliation_attempts",
                    "last_reconciled_at",
                    "error_code",
                    "safe_error_message",
                    "updated_at",
                ]
            )
            if attempt.application_draft_id:
                EmailDraft.objects.filter(
                    id=attempt.application_draft_id,
                    user=user,
                ).update(status=DraftStatus.SENT, updated_at=now)
            GmailOutgoingAttachment.objects.filter(
                send_attempt=attempt,
                user=user,
            ).update(status=OutgoingAttachmentStatus.SENT, updated_at=now)

        record_audit_event(
            user=user,
            action=AuditAction.GMAIL_SEND_RECONCILED,
            ip_address=ip_address,
            user_agent=user_agent,
            metadata={
                "attempt_id": str(attempt.id),
                "provider_message_id": provider_message_id,
            },
        )

    def link_synced_gmail_messages(self, *, user, connection, gmail_message_ids: list[str]) -> int:
        """Link Phase 15 synced GmailMessage rows to Phase 16 EmailSendAttempt records without duplication."""
        clean_ids = [str(mid).strip() for mid in gmail_message_ids if str(mid).strip()]
        if not clean_ids:
            return 0
        synced_by_mid = {
            msg.gmail_message_id: msg
            for msg in GmailMessage.objects.filter(
                user=user,
                google_connection=connection,
                gmail_message_id__in=clean_ids,
            ).only("id", "gmail_message_id")
        }
        if not synced_by_mid:
            return 0

        linked = 0
        attempts = EmailSendAttempt.objects.filter(
            user=user,
            provider_message_id__in=list(synced_by_mid.keys()),
            synced_gmail_message__isnull=True,
        ).only("id", "provider_message_id")
        now = timezone.now()
        for attempt in attempts:
            match = synced_by_mid.get(attempt.provider_message_id)
            if match:
                EmailSendAttempt.objects.filter(id=attempt.id).update(
                    synced_gmail_message=match,
                    last_reconciled_at=now,
                    updated_at=now,
                )
                linked += 1
        return linked

    def list_sent_history(
        self,
        *,
        user,
        q: str = "",
        status_filter: str = "",
        date_from: str = "",
        date_to: str = "",
        page=1,
        page_size=20,
    ) -> dict:
        """Return paginated, user-scoped sent-email history with search and date/status filtering."""
        page_num, size_num = clamp_pagination(page, page_size, max_size=50, default_size=20)
        qs = EmailSendAttempt.objects.filter(user=user)

        cleaned_status = str(status_filter or "").strip().lower()
        if cleaned_status and cleaned_status != "all":
            if cleaned_status in EmailSendStatus.values:
                qs = qs.filter(status=cleaned_status)

        cleaned_q = str(q or "").strip()[:200]
        if cleaned_q:
            qs = qs.filter(
                Q(subject_snapshot__icontains=cleaned_q)
                | Q(sender_email__icontains=cleaned_q)
                | Q(provider_message_id__icontains=cleaned_q)
                | Q(body_preview_snippet__icontains=cleaned_q)
                | Q(to_recipients__icontains=cleaned_q)
                | Q(cc_recipients__icontains=cleaned_q)
            )

        from_dt = _parse_iso_date(date_from, end_of_day=False)
        if from_dt is not None:
            qs = qs.filter(requested_at__gte=from_dt)

        to_dt = _parse_iso_date(date_to, end_of_day=True)
        if to_dt is not None:
            qs = qs.filter(requested_at__lte=to_dt)

        total_count = qs.count()
        total_pages = max(1, (total_count + size_num - 1) // size_num)
        offset = (page_num - 1) * size_num
        items = list(qs.order_by("-requested_at", "-created_at")[offset : offset + size_num])

        # Summary counts strictly for this user (fast aggregate query)
        base_qs = EmailSendAttempt.objects.filter(user=user)
        summary = {
            "total": base_qs.count(),
            "sent": base_qs.filter(status=EmailSendStatus.SENT).count(),
            "failed": base_qs.filter(status=EmailSendStatus.FAILED).count(),
            "uncertain": base_qs.filter(
                status__in=[EmailSendStatus.UNKNOWN, EmailSendStatus.PENDING_CONFIRMATION]
            ).count(),
            "in_progress": base_qs.filter(
                status__in=[EmailSendStatus.QUEUED, EmailSendStatus.SENDING]
            ).count(),
        }

        return {
            "items": [self._serialize_attempt(item, include_detail=False) for item in items],
            "pagination": {
                "page": page_num,
                "page_size": size_num,
                "total_count": total_count,
                "total_pages": total_pages,
                "has_next": page_num < total_pages,
                "has_previous": page_num > 1,
            },
            "summary": summary,
            "filters": {
                "q": cleaned_q,
                "status": cleaned_status or "all",
                "date_from": str(date_from or "").strip() or None,
                "date_to": str(date_to or "").strip() or None,
            },
            "delivery_note": HONEST_DELIVERY_NOTE,
        }

    def get_sent_detail(self, *, user, attempt_id) -> dict:
        """Return owner-scoped detailed view of a single sent/attempted Gmail send record."""
        attempt = EmailSendAttempt.objects.filter(id=attempt_id, user=user).first()
        if attempt is None:
            raise GmailNotFoundError(
                "Sent email record was not found.", code="send_attempt_not_found"
            )
        return self._serialize_attempt(attempt, include_detail=True, include_owner_bcc=True)
