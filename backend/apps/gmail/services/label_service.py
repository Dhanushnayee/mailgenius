"""Read-only Gmail label synchronization and query service (Phase 15)."""

from __future__ import annotations

import logging

from django.db import transaction
from django.utils import timezone

from apps.gmail.constants import GmailLabelType
from apps.gmail.helpers import SYSTEM_LABELS_META, normalize_system_label_name
from apps.gmail.models import GmailLabel
from apps.gmail.services.api_client import GmailAPIClient

logger = logging.getLogger("mailgenius.gmail.labels")


class GmailLabelService:
    """Synchronizes and queries user-scoped Gmail system and user-created labels."""

    def sync_labels(self, *, client: GmailAPIClient, fetch_details: bool = False) -> dict:
        """Fetch Gmail labels from Google API and upsert into PostgreSQL.

        Handles renamed and deleted provider labels safely without holding open DB transactions
        during outbound Gmail API requests.
        """
        connection = client.validate_connection_and_scope()
        raw_labels = client.list_labels()

        enriched: list[dict] = []
        for item in raw_labels:
            if not isinstance(item, dict):
                continue
            label_id = str(item.get("id") or "").strip()
            if not label_id:
                continue

            detail = item
            if fetch_details and (
                label_id in {"INBOX", "STARRED", "IMPORTANT", "SENT", "DRAFT", "SPAM", "TRASH"}
                or str(item.get("type") or "").lower() == "user"
            ):
                try:
                    detail = client.get_label(label_id)
                except Exception:
                    detail = item

            raw_type = str(detail.get("type") or item.get("type") or "").strip().lower()
            label_type = (
                GmailLabelType.SYSTEM
                if raw_type == "system" or label_id in SYSTEM_LABELS_META
                else GmailLabelType.USER
            )
            color = detail.get("color") if isinstance(detail.get("color"), dict) else {}
            enriched.append(
                {
                    "gmail_label_id": label_id[:160],
                    "name": normalize_system_label_name(label_id, detail.get("name") or item.get("name") or ""),
                    "label_type": label_type,
                    "message_list_visibility": str(detail.get("messageListVisibility") or "")[:32],
                    "label_list_visibility": str(detail.get("labelListVisibility") or "")[:32],
                    "color_background": str(color.get("backgroundColor") or "")[:32],
                    "color_text": str(color.get("textColor") or "")[:32],
                    "messages_total": max(0, int(detail.get("messagesTotal") or 0)),
                    "messages_unread": max(0, int(detail.get("messagesUnread") or 0)),
                    "threads_total": max(0, int(detail.get("threadsTotal") or 0)),
                    "threads_unread": max(0, int(detail.get("threadsUnread") or 0)),
                }
            )

        now = timezone.now()
        seen_ids: set[str] = set()
        upserted = 0

        with transaction.atomic():
            for row in enriched:
                lid = row["gmail_label_id"]
                seen_ids.add(lid)
                GmailLabel.objects.update_or_create(
                    google_connection=connection,
                    gmail_label_id=lid,
                    defaults={
                        "user": client.user,
                        "name": row["name"],
                        "label_type": row["label_type"],
                        "message_list_visibility": row["message_list_visibility"],
                        "label_list_visibility": row["label_list_visibility"],
                        "color_background": row["color_background"],
                        "color_text": row["color_text"],
                        "messages_total": row["messages_total"],
                        "messages_unread": row["messages_unread"],
                        "threads_total": row["threads_total"],
                        "threads_unread": row["threads_unread"],
                        "is_deleted": False,
                        "last_synced_at": now,
                    },
                )
                upserted += 1

            # Soft-mark labels removed from Gmail without destroying historical references
            deleted_count = (
                GmailLabel.objects.filter(
                    user=client.user,
                    google_connection=connection,
                    is_deleted=False,
                )
                .exclude(gmail_label_id__in=seen_ids)
                .update(is_deleted=True, updated_at=now)
            )

        return {
            "labels_synced": upserted,
            "labels_marked_deleted": deleted_count,
        }

    def list_user_labels(self, *, user, connection) -> list[dict]:
        """Return active synchronized labels ordered cleanly into folders, categories, and user labels."""
        qs = GmailLabel.objects.filter(
            user=user,
            google_connection=connection,
            is_deleted=False,
        )

        items: list[dict] = []
        for label in qs:
            sys_meta = SYSTEM_LABELS_META.get(label.gmail_label_id)
            folder_group = sys_meta["folder"] if sys_meta else "user"
            sort_order = sys_meta["sort_order"] if sys_meta else 500
            items.append(
                {
                    "id": str(label.id),
                    "gmail_label_id": label.gmail_label_id,
                    "name": label.name,
                    "label_type": label.label_type,
                    "folder_group": folder_group,
                    "message_list_visibility": label.message_list_visibility,
                    "label_list_visibility": label.label_list_visibility,
                    "color_background": label.color_background,
                    "color_text": label.color_text,
                    "messages_total": label.messages_total,
                    "messages_unread": label.messages_unread,
                    "threads_total": label.threads_total,
                    "threads_unread": label.threads_unread,
                    "last_synced_at": label.last_synced_at.isoformat() if label.last_synced_at else None,
                    "_sort_order": sort_order,
                }
            )

        items.sort(key=lambda x: (x["_sort_order"], x["name"].lower()))
        for item in items:
            item.pop("_sort_order", None)
        return items
