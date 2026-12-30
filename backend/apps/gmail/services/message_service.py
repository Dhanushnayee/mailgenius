"""Read-only Gmail message normalization, persistence, search, and pagination service."""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, time as dt_time, timezone as dt_timezone

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.gmail.exceptions import GmailNotFoundError
from apps.gmail.helpers import (
    clamp_pagination,
    normalize_sort_option,
    parse_internal_date_ms,
    parse_local_gmail_search_query,
)
from apps.gmail.mime_parser import parse_gmail_message_payload
from apps.gmail.models import GmailLabel, GmailMessage, GmailThread

logger = logging.getLogger("mailgenius.gmail.messages")


def _parse_iso_date(value: str | None, *, end_of_day: bool = False) -> datetime | None:
    if not value or not str(value).strip():
        return None
    raw = str(value).strip()
    try:
        if len(raw) == 10:
            parsed_date = datetime.strptime(raw, "%Y-%m-%d").date()
            dt = datetime.combine(
                parsed_date,
                dt_time(23, 59, 59, 999999) if end_of_day else dt_time(0, 0, 0),
                tzinfo=dt_timezone.utc,
            )
            return dt
        parsed_dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if parsed_dt.tzinfo is None:
            return parsed_dt.replace(tzinfo=dt_timezone.utc)
        return parsed_dt.astimezone(dt_timezone.utc)
    except ValueError:
        return None


def _parse_optional_bool(value) -> bool | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return value
    lowered = str(value).strip().lower()
    if lowered in {"true", "1", "yes"}:
        return True
    if lowered in {"false", "0", "no"}:
        return False
    return None


def _is_uuid(value: str) -> bool:
    try:
        uuid.UUID(str(value))
        return True
    except (ValueError, TypeError, AttributeError):
        return False


class GmailMessageService:
    """Normalizes, stores, searches, and retrieves user-scoped synchronized Gmail messages."""

    def upsert_parsed_messages(
        self,
        *,
        user,
        connection,
        raw_messages: list[dict],
        thread_map: dict[str, GmailThread] | None = None,
    ) -> tuple[int, set[str]]:
        """Normalize and atomically upsert a batch of Gmail API message resources.

        Returns `(upserted_count, affected_gmail_thread_ids)`.
        Never logs email bodies or raw payloads.
        """
        if not raw_messages:
            return 0, set()

        parsed_rows: list[dict] = []
        for raw in raw_messages:
            if not isinstance(raw, dict):
                continue
            parsed = parse_gmail_message_payload(raw)
            if not parsed["gmail_message_id"]:
                continue
            internal_ms, received_dt = parse_internal_date_ms(parsed.pop("internal_date_raw", None))
            parsed["internal_date_ms"] = internal_ms
            parsed["received_at"] = received_dt or parsed["sent_at"]
            parsed_rows.append(parsed)

        if not parsed_rows:
            return 0, set()

        now = timezone.now()
        affected_threads: set[str] = set()
        upserted = 0

        with transaction.atomic():
            for row in parsed_rows:
                tid = row["gmail_thread_id"] or row["gmail_message_id"]
                affected_threads.add(tid)
                linked_thread = thread_map.get(tid) if thread_map else None

                GmailMessage.objects.update_or_create(
                    google_connection=connection,
                    gmail_message_id=row["gmail_message_id"],
                    defaults={
                        "user": user,
                        "thread": linked_thread,
                        "gmail_thread_id": tid,
                        "subject": row["subject"],
                        "sender_name": row["sender_name"],
                        "sender_email": row["sender_email"],
                        "recipient_metadata": row["recipient_metadata"],
                        "cc_metadata": row["cc_metadata"],
                        "bcc_metadata": row["bcc_metadata"],
                        "snippet": row["snippet"],
                        "body_text": row["body_text"],
                        "body_html": row["body_html"],
                        "blocked_remote_images_count": row["blocked_remote_images_count"],
                        "sent_at": row["sent_at"],
                        "internal_date_ms": row["internal_date_ms"],
                        "received_at": row["received_at"],
                        "label_ids": row["label_ids"],
                        "is_unread": row["is_unread"],
                        "is_starred": row["is_starred"],
                        "is_important": row["is_important"],
                        "is_draft": row["is_draft"],
                        "has_attachments": row["has_attachments"],
                        "attachment_metadata": row["attachment_metadata"],
                        "provider_payload_metadata": row["provider_payload_metadata"],
                        "is_deleted": False,
                        "last_synced_at": now,
                    },
                )
                upserted += 1

            # Reconcile matching Phase 16 EmailSendAttempt rows by provider_message_id (zero duplicates)
            upserted_msg_ids = [row["gmail_message_id"] for row in parsed_rows]
            if upserted_msg_ids:
                try:
                    from apps.gmail.models import EmailSendAttempt

                    synced_map = {
                        m.gmail_message_id: m.id
                        for m in GmailMessage.objects.filter(
                            user=user,
                            google_connection=connection,
                            gmail_message_id__in=upserted_msg_ids,
                        ).only("id", "gmail_message_id")
                    }
                    pending_links = EmailSendAttempt.objects.filter(
                        user=user,
                        provider_message_id__in=list(synced_map.keys()),
                        synced_gmail_message__isnull=True,
                    ).only("id", "provider_message_id")
                    for attempt in pending_links:
                        msg_pk = synced_map.get(attempt.provider_message_id)
                        if msg_pk:
                            EmailSendAttempt.objects.filter(id=attempt.id).update(
                                synced_gmail_message_id=msg_pk,
                                last_reconciled_at=now,
                                updated_at=now,
                            )
                except Exception:
                    logger.debug("gmail_send_attempt_reconcile_link_skipped user_id=%s", user.id)

        return upserted, affected_threads

    def mark_messages_deleted(
        self,
        *,
        user,
        connection,
        gmail_message_ids: list[str] | set[str],
    ) -> tuple[int, set[str]]:
        """Soft-mark messages removed on Gmail and return affected thread IDs."""
        ids = [str(mid).strip() for mid in gmail_message_ids if str(mid).strip()]
        if not ids:
            return 0, set()

        now = timezone.now()
        with transaction.atomic():
            qs = GmailMessage.objects.filter(
                user=user,
                google_connection=connection,
                gmail_message_id__in=ids,
                is_deleted=False,
            )
            affected_threads = set(qs.values_list("gmail_thread_id", flat=True))
            updated = qs.update(is_deleted=True, updated_at=now)
        return updated, affected_threads

    def _resolve_label_id(self, *, user, connection, raw_label: str) -> str:
        """Resolve a label ID or user label display name into its canonical Gmail label ID."""
        cleaned = str(raw_label or "").strip()
        if not cleaned:
            return ""
        upper = cleaned.upper()
        if upper in {
            "INBOX",
            "STARRED",
            "IMPORTANT",
            "SENT",
            "DRAFT",
            "SPAM",
            "TRASH",
            "UNREAD",
            "ALL",
            "ALL_MAIL",
            "CATEGORY_PERSONAL",
            "CATEGORY_SOCIAL",
            "CATEGORY_PROMOTIONS",
            "CATEGORY_UPDATES",
            "CATEGORY_FORUMS",
        }:
            return upper

        match = (
            GmailLabel.objects.filter(
                user=user,
                google_connection=connection,
                is_deleted=False,
            )
            .filter(Q(gmail_label_id=cleaned) | Q(name__iexact=cleaned))
            .first()
        )
        return match.gmail_label_id if match else cleaned

    def query_inbox_messages(
        self,
        *,
        user,
        connection,
        page=1,
        page_size=20,
        q: str = "",
        label: str = "",
        sender: str = "",
        date_from: str = "",
        date_to: str = "",
        unread=None,
        starred=None,
        important=None,
        has_attachments=None,
        sort: str = "newest",
    ) -> dict:
        """Execute owner-scoped, server-side filtered & paginated inbox list query.

        Defers `body_text` and `body_html` so list views never fetch large email bodies.
        """
        safe_page, safe_page_size = clamp_pagination(page, page_size)
        safe_sort = normalize_sort_option(sort)

        qs = (
            GmailMessage.objects.filter(
                user=user,
                google_connection=connection,
                is_deleted=False,
            )
            .select_related("thread")
            .defer("body_text", "body_html")
        )

        # Parse local Gmail-style query operators + free-text terms
        parsed_q = parse_local_gmail_search_query(q)

        effective_label = self._resolve_label_id(
            user=user,
            connection=connection,
            raw_label=label or parsed_q["label_filter"],
        )

        if effective_label and effective_label not in {"ALL", "ALL_MAIL"}:
            if effective_label == "UNREAD":
                qs = qs.filter(is_unread=True)
            elif effective_label == "STARRED":
                qs = qs.filter(is_starred=True)
            elif effective_label == "IMPORTANT":
                qs = qs.filter(is_important=True)
            elif effective_label == "DRAFT":
                qs = qs.filter(is_draft=True)
            else:
                qs = qs.filter(label_ids__contains=[effective_label])
        elif not effective_label:
            # Exclude SPAM & TRASH from default All/unfiltered views unless explicitly requested
            qs = qs.exclude(label_ids__contains=["SPAM"]).exclude(label_ids__contains=["TRASH"])

        sender_filter = str(sender or "").strip() or parsed_q["from_filter"]
        if sender_filter:
            qs = qs.filter(
                Q(sender_email__icontains=sender_filter)
                | Q(sender_name__icontains=sender_filter)
            )

        if parsed_q["to_filter"]:
            qs = qs.filter(recipient_metadata__icontains=parsed_q["to_filter"])

        if parsed_q["subject_filter"]:
            qs = qs.filter(subject__icontains=parsed_q["subject_filter"])

        unread_bool = _parse_optional_bool(unread)
        if unread_bool is None:
            unread_bool = parsed_q["is_unread"]
        if unread_bool is not None:
            qs = qs.filter(is_unread=unread_bool)

        starred_bool = _parse_optional_bool(starred)
        if starred_bool is None:
            starred_bool = parsed_q["is_starred"]
        if starred_bool is not None:
            qs = qs.filter(is_starred=starred_bool)

        important_bool = _parse_optional_bool(important)
        if important_bool is None:
            important_bool = parsed_q["is_important"]
        if important_bool is not None:
            qs = qs.filter(is_important=important_bool)

        att_bool = _parse_optional_bool(has_attachments)
        if att_bool is None:
            att_bool = parsed_q["has_attachment"]
        if att_bool is not None:
            qs = qs.filter(has_attachments=att_bool)

        dt_from = _parse_iso_date(date_from, end_of_day=False)
        if dt_from is not None:
            qs = qs.filter(received_at__gte=dt_from)

        dt_to = _parse_iso_date(date_to, end_of_day=True)
        if dt_to is not None:
            qs = qs.filter(received_at__lte=dt_to)

        for term in parsed_q["terms"]:
            qs = qs.filter(
                Q(subject__icontains=term)
                | Q(sender_name__icontains=term)
                | Q(sender_email__icontains=term)
                | Q(snippet__icontains=term)
                | Q(body_text__icontains=term)
            )

        order_map = {
            "newest": ("-received_at", "-internal_date_ms", "-created_at"),
            "oldest": ("received_at", "internal_date_ms", "created_at"),
            "sender": ("sender_name", "sender_email", "-received_at"),
            "subject": ("subject", "-received_at"),
        }
        qs = qs.order_by(*order_map[safe_sort])

        total_items = qs.count()
        total_pages = max(1, (total_items + safe_page_size - 1) // safe_page_size)
        offset = (safe_page - 1) * safe_page_size
        page_rows = list(qs[offset : offset + safe_page_size])

        # Resolve human-readable label metadata in one small query
        label_lookup = {
            lbl.gmail_label_id: {
                "gmail_label_id": lbl.gmail_label_id,
                "name": lbl.name,
                "label_type": lbl.label_type,
                "color_background": lbl.color_background,
                "color_text": lbl.color_text,
            }
            for lbl in GmailLabel.objects.filter(
                user=user,
                google_connection=connection,
                is_deleted=False,
            )
        }

        items = [self.serialize_message_summary(msg, label_lookup=label_lookup) for msg in page_rows]
        return {
            "items": items,
            "pagination": {
                "page": safe_page,
                "page_size": safe_page_size,
                "total_items": total_items,
                "total_pages": total_pages,
                "has_next": safe_page < total_pages,
                "has_previous": safe_page > 1,
            },
            "applied_filters": {
                "q": str(q or "").strip()[:300],
                "label": effective_label or None,
                "sender": sender_filter or None,
                "date_from": str(date_from or "").strip() or None,
                "date_to": str(date_to or "").strip() or None,
                "unread": unread_bool,
                "starred": starred_bool,
                "important": important_bool,
                "has_attachments": att_bool,
                "sort": safe_sort,
            },
        }

    def get_user_message(self, *, user, connection, message_identifier: str) -> GmailMessage:
        """Fetch a single owner-scoped synchronized message by UUID or gmail_message_id."""
        ident = str(message_identifier or "").strip()
        if not ident:
            raise GmailNotFoundError("Message not found.")

        base_qs = GmailMessage.objects.filter(
            user=user,
            google_connection=connection,
            is_deleted=False,
        ).select_related("thread")

        msg = None
        if _is_uuid(ident):
            msg = base_qs.filter(id=ident).first()
        if msg is None:
            msg = base_qs.filter(gmail_message_id=ident).first()
        if msg is None:
            raise GmailNotFoundError("Synchronized Gmail message was not found.")
        return msg

    def serialize_message_summary(
        self,
        msg: GmailMessage,
        *,
        label_lookup: dict | None = None,
    ) -> dict:
        labels_detailed = []
        for lid in msg.label_ids or []:
            if label_lookup and lid in label_lookup:
                labels_detailed.append(label_lookup[lid])
            else:
                labels_detailed.append({"gmail_label_id": lid, "name": lid, "label_type": "system"})

        return {
            "id": str(msg.id),
            "gmail_message_id": msg.gmail_message_id,
            "gmail_thread_id": msg.gmail_thread_id,
            "thread_uuid": str(msg.thread_id) if msg.thread_id else None,
            "thread_message_count": msg.thread.message_count if msg.thread else 1,
            "subject": msg.subject or "(No subject)",
            "sender_name": msg.sender_name or msg.sender_email or "Unknown sender",
            "sender_email": msg.sender_email,
            "recipient_metadata": msg.recipient_metadata or [],
            "cc_metadata": msg.cc_metadata or [],
            "snippet": msg.snippet,
            "received_at": msg.received_at.isoformat() if msg.received_at else None,
            "sent_at": msg.sent_at.isoformat() if msg.sent_at else None,
            "internal_date_ms": msg.internal_date_ms,
            "label_ids": msg.label_ids or [],
            "labels": labels_detailed,
            "is_unread": bool(msg.is_unread),
            "is_starred": bool(msg.is_starred),
            "is_important": bool(msg.is_important),
            "is_draft": bool(msg.is_draft),
            "has_attachments": bool(msg.has_attachments),
            "attachment_count": len(msg.attachment_metadata or []),
            "last_synced_at": msg.last_synced_at.isoformat() if msg.last_synced_at else None,
        }

    def serialize_message_detail(
        self,
        msg: GmailMessage,
        *,
        include_body: bool = True,
        label_lookup: dict | None = None,
    ) -> dict:
        data = self.serialize_message_summary(msg, label_lookup=label_lookup)
        data.update(
            {
                "bcc_metadata": msg.bcc_metadata or [],
                "attachment_metadata": msg.attachment_metadata or [],
                "blocked_remote_images_count": int(msg.blocked_remote_images_count or 0),
                "has_html_body": bool((msg.body_html or "").strip()),
                "has_plain_body": bool((msg.body_text or "").strip()),
                "is_read_only": True,
            }
        )
        if include_body:
            data["body_text"] = msg.body_text or ""
            data["body_html"] = msg.body_html or ""
        return data

    def serialize_message_body(self, msg: GmailMessage) -> dict:
        return {
            "id": str(msg.id),
            "gmail_message_id": msg.gmail_message_id,
            "body_text": msg.body_text or "",
            "body_html": msg.body_html or "",
            "has_html_body": bool((msg.body_html or "").strip()),
            "has_plain_body": bool((msg.body_text or "").strip()),
            "blocked_remote_images_count": int(msg.blocked_remote_images_count or 0),
            "remote_images_blocked": int(msg.blocked_remote_images_count or 0) > 0,
            "attachment_metadata": msg.attachment_metadata or [],
            "is_read_only": True,
        }
