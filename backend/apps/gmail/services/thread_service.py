"""Read-only Gmail conversation thread aggregation and retrieval service (Phase 15)."""

from __future__ import annotations

import logging
import uuid

from django.db import transaction
from django.utils import timezone

from apps.gmail.exceptions import GmailNotFoundError
from apps.gmail.helpers import clamp_pagination
from apps.gmail.models import GmailLabel, GmailMessage, GmailThread
from apps.gmail.services.message_service import GmailMessageService

logger = logging.getLogger("mailgenius.gmail.threads")


def _is_uuid(value: str) -> bool:
    try:
        uuid.UUID(str(value))
        return True
    except (ValueError, TypeError, AttributeError):
        return False


class GmailThreadService:
    """Builds and queries user-scoped Gmail conversation threads with chronological ordering."""

    def __init__(self, *, message_service: GmailMessageService | None = None):
        self.message_service = message_service or GmailMessageService()

    def rebuild_threads(
        self,
        *,
        user,
        connection,
        gmail_thread_ids: list[str] | set[str],
    ) -> int:
        """Recompute normalized `GmailThread` metadata from synchronized `GmailMessage` rows.

        Handles missing/deleted messages safely and links each `GmailMessage.thread` FK.
        """
        thread_ids = sorted({str(tid).strip() for tid in gmail_thread_ids if str(tid).strip()})
        if not thread_ids:
            return 0

        now = timezone.now()
        upserted = 0

        with transaction.atomic():
            for tid in thread_ids:
                messages = list(
                    GmailMessage.objects.filter(
                        user=user,
                        google_connection=connection,
                        gmail_thread_id=tid,
                        is_deleted=False,
                    )
                    .defer("body_text", "body_html")
                    .order_by("internal_date_ms", "received_at", "created_at")
                )

                if not messages:
                    GmailThread.objects.filter(
                        user=user,
                        google_connection=connection,
                        gmail_thread_id=tid,
                    ).update(is_deleted=True, message_count=0, unread_count=0, updated_at=now)
                    continue

                latest_msg = messages[-1]
                first_msg = messages[0]

                # Deduplicate participants preserving appearance order
                participants: list[dict] = []
                seen_keys: set[str] = set()
                all_labels: list[str] = []
                seen_labels: set[str] = set()
                unread_count = 0
                has_attachments = False
                is_starred = False
                is_important = False
                latest_history_id = ""

                for msg in messages:
                    if msg.sender_email or msg.sender_name:
                        key = (msg.sender_email or msg.sender_name).lower()
                        if key not in seen_keys:
                            seen_keys.add(key)
                            participants.append(
                                {
                                    "name": msg.sender_name or msg.sender_email,
                                    "email": msg.sender_email,
                                }
                            )
                    for recip in msg.recipient_metadata or []:
                        if not isinstance(recip, dict):
                            continue
                        r_email = str(recip.get("email") or "").strip().lower()
                        r_name = str(recip.get("name") or "").strip()
                        key = r_email or r_name.lower()
                        if key and key not in seen_keys:
                            seen_keys.add(key)
                            participants.append({"name": r_name or r_email, "email": r_email})

                    for lid in msg.label_ids or []:
                        if lid not in seen_labels:
                            seen_labels.add(lid)
                            all_labels.append(lid)

                    if msg.is_unread:
                        unread_count += 1
                    if msg.has_attachments:
                        has_attachments = True
                    if msg.is_starred:
                        is_starred = True
                    if msg.is_important:
                        is_important = True

                    meta = msg.provider_payload_metadata or {}
                    if meta.get("history_id"):
                        latest_history_id = str(meta["history_id"])[:64]

                subject = (first_msg.subject or latest_msg.subject or "")[:255]
                thread_obj, _ = GmailThread.objects.update_or_create(
                    google_connection=connection,
                    gmail_thread_id=tid,
                    defaults={
                        "user": user,
                        "subject": subject,
                        "snippet": latest_msg.snippet or "",
                        "participants": participants[:30],
                        "message_count": len(messages),
                        "unread_count": unread_count,
                        "has_attachments": has_attachments,
                        "is_starred": is_starred,
                        "is_important": is_important,
                        "label_ids": all_labels,
                        "latest_message_at": latest_msg.received_at or latest_msg.sent_at,
                        "history_id": latest_history_id,
                        "is_deleted": False,
                        "last_synced_at": now,
                    },
                )

                GmailMessage.objects.filter(
                    user=user,
                    google_connection=connection,
                    gmail_thread_id=tid,
                    is_deleted=False,
                ).exclude(thread=thread_obj).update(thread=thread_obj)

                upserted += 1

        return upserted

    def list_threads(
        self,
        *,
        user,
        connection,
        page=1,
        page_size=20,
        label: str = "",
        unread=None,
    ) -> dict:
        """Return paginated owner-scoped synchronized Gmail conversation threads."""
        safe_page, safe_page_size = clamp_pagination(page, page_size)
        qs = GmailThread.objects.filter(
            user=user,
            google_connection=connection,
            is_deleted=False,
            message_count__gt=0,
        )

        cleaned_label = str(label or "").strip()
        if cleaned_label and cleaned_label.upper() not in {"ALL", "ALL_MAIL"}:
            upper = cleaned_label.upper()
            if upper == "STARRED":
                qs = qs.filter(is_starred=True)
            elif upper == "IMPORTANT":
                qs = qs.filter(is_important=True)
            elif upper == "UNREAD":
                qs = qs.filter(unread_count__gt=0)
            else:
                qs = qs.filter(label_ids__contains=[cleaned_label])

        if unread is not None and str(unread).strip().lower() in {"true", "1", "yes"}:
            qs = qs.filter(unread_count__gt=0)
        elif unread is not None and str(unread).strip().lower() in {"false", "0", "no"}:
            qs = qs.filter(unread_count=0)

        qs = qs.order_by("-latest_message_at", "-updated_at")
        total_items = qs.count()
        total_pages = max(1, (total_items + safe_page_size - 1) // safe_page_size)
        offset = (safe_page - 1) * safe_page_size
        rows = list(qs[offset : offset + safe_page_size])

        return {
            "items": [self.serialize_thread_summary(t) for t in rows],
            "pagination": {
                "page": safe_page,
                "page_size": safe_page_size,
                "total_items": total_items,
                "total_pages": total_pages,
                "has_next": safe_page < total_pages,
                "has_previous": safe_page > 1,
            },
        }

    def get_thread_detail(
        self,
        *,
        user,
        connection,
        thread_identifier: str,
        page=1,
        page_size=25,
    ) -> dict:
        """Retrieve a single owner-scoped conversation thread with chronologically ordered messages."""
        ident = str(thread_identifier or "").strip()
        if not ident:
            raise GmailNotFoundError("Conversation thread not found.")

        base_qs = GmailThread.objects.filter(
            user=user,
            google_connection=connection,
            is_deleted=False,
        )
        thread_obj = None
        if _is_uuid(ident):
            thread_obj = base_qs.filter(id=ident).first()
        if thread_obj is None:
            thread_obj = base_qs.filter(gmail_thread_id=ident).first()
        if thread_obj is None:
            raise GmailNotFoundError("Synchronized Gmail conversation thread was not found.")

        safe_page, safe_page_size = clamp_pagination(page, page_size)
        messages_qs = GmailMessage.objects.filter(
            user=user,
            google_connection=connection,
            gmail_thread_id=thread_obj.gmail_thread_id,
            is_deleted=False,
        ).order_by("internal_date_ms", "received_at", "created_at")

        total_messages = messages_qs.count()
        total_pages = max(1, (total_messages + safe_page_size - 1) // safe_page_size)
        offset = (safe_page - 1) * safe_page_size
        page_messages = list(messages_qs[offset : offset + safe_page_size])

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

        summary = self.serialize_thread_summary(thread_obj)
        summary["messages"] = [
            self.message_service.serialize_message_detail(
                msg,
                include_body=True,
                label_lookup=label_lookup,
            )
            for msg in page_messages
        ]
        summary["messages_pagination"] = {
            "page": safe_page,
            "page_size": safe_page_size,
            "total_items": total_messages,
            "total_pages": total_pages,
            "has_next": safe_page < total_pages,
            "has_previous": safe_page > 1,
        }
        summary["is_read_only"] = True
        return summary

    def serialize_thread_summary(self, thread_obj: GmailThread) -> dict:
        return {
            "id": str(thread_obj.id),
            "gmail_thread_id": thread_obj.gmail_thread_id,
            "subject": thread_obj.subject or "(No subject)",
            "snippet": thread_obj.snippet,
            "participants": thread_obj.participants or [],
            "message_count": int(thread_obj.message_count or 0),
            "unread_count": int(thread_obj.unread_count or 0),
            "is_unread": bool(thread_obj.is_unread),
            "has_attachments": bool(thread_obj.has_attachments),
            "is_starred": bool(thread_obj.is_starred),
            "is_important": bool(thread_obj.is_important),
            "label_ids": thread_obj.label_ids or [],
            "latest_message_at": (
                thread_obj.latest_message_at.isoformat() if thread_obj.latest_message_at else None
            ),
            "last_synced_at": (
                thread_obj.last_synced_at.isoformat() if thread_obj.last_synced_at else None
            ),
            "is_read_only": True,
        }
