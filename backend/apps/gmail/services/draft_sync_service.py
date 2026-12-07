"""Read-only Gmail draft synchronization service (Phase 15).

Strictly isolates synchronized Gmail drafts inside `GmailDraftMapping` so internal
MailGenius AI editable drafts (`apps.emails.EmailDraft`) are never overwritten or confused.
Never creates, modifies, deletes, or sends drafts in Gmail.
"""

from __future__ import annotations

import logging
import uuid

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.gmail.constants import GmailDraftSyncStatus
from apps.gmail.exceptions import GmailNotFoundError
from apps.gmail.helpers import clamp_pagination, parse_internal_date_ms
from apps.gmail.mime_parser import parse_gmail_message_payload
from apps.gmail.models import GmailDraftMapping
from apps.gmail.services.api_client import GmailAPIClient

logger = logging.getLogger("mailgenius.gmail.drafts")


def _is_uuid(value: str) -> bool:
    try:
        uuid.UUID(str(value))
        return True
    except (ValueError, TypeError, AttributeError):
        return False


class GmailDraftSyncService:
    """Synchronizes and serves read-only Gmail drafts strictly separated from internal drafts."""

    def sync_drafts(self, *, client: GmailAPIClient, max_drafts: int = 100) -> dict:
        """Fetch Gmail drafts via read-only API, detect updates/deletions, and persist safely."""
        connection = client.validate_connection_and_scope()
        limit = max(1, min(int(max_drafts), 200))

        draft_stubs: list[dict] = []
        page_token: str | None = None
        while len(draft_stubs) < limit:
            remaining = limit - len(draft_stubs)
            listing = client.list_drafts(
                max_results=min(25, remaining),
                page_token=page_token,
            )
            batch = listing.get("drafts") or []
            for item in batch:
                if isinstance(item, dict) and item.get("id"):
                    draft_stubs.append(item)
                    if len(draft_stubs) >= limit:
                        break
            page_token = listing.get("nextPageToken")
            if not page_token or not batch:
                break

        fetched_drafts: list[dict] = []
        failed_items = 0
        for stub in draft_stubs:
            draft_id = str(stub.get("id") or "").strip()
            if not draft_id:
                continue
            try:
                detail = client.get_draft(draft_id, fmt="full")
                if isinstance(detail, dict) and detail.get("id"):
                    fetched_drafts.append(detail)
            except GmailNotFoundError:
                # Draft was deleted on Gmail between list & get
                continue
            except Exception:
                failed_items += 1
                logger.warning("gmail_draft_fetch_failed draft_id=%s", draft_id[:32])

        now = timezone.now()
        seen_ids: set[str] = set()
        upserted = 0
        updated_count = 0

        with transaction.atomic():
            existing_map = {
                row.gmail_draft_id: row
                for row in GmailDraftMapping.objects.filter(
                    user=client.user,
                    google_connection=connection,
                )
            }

            for raw_draft in fetched_drafts:
                draft_id = str(raw_draft.get("id") or "").strip()
                if not draft_id:
                    continue
                seen_ids.add(draft_id)
                raw_msg = raw_draft.get("message") if isinstance(raw_draft.get("message"), dict) else {}
                parsed = parse_gmail_message_payload(raw_msg)
                _, provider_dt = parse_internal_date_ms(parsed.pop("internal_date_raw", None))
                provider_updated_at = provider_dt or parsed["sent_at"]

                existing = existing_map.get(draft_id)
                next_status = GmailDraftSyncStatus.SYNCED
                if existing is not None:
                    content_changed = (
                        existing.subject != parsed["subject"]
                        or existing.snippet != parsed["snippet"]
                        or existing.gmail_message_id != parsed["gmail_message_id"]
                        or existing.sync_status == GmailDraftSyncStatus.DELETED_ON_PROVIDER
                    )
                    if content_changed:
                        next_status = GmailDraftSyncStatus.UPDATED
                        updated_count += 1

                GmailDraftMapping.objects.update_or_create(
                    google_connection=connection,
                    gmail_draft_id=draft_id,
                    defaults={
                        "user": client.user,
                        "gmail_message_id": parsed["gmail_message_id"],
                        "gmail_thread_id": parsed["gmail_thread_id"],
                        "subject": parsed["subject"],
                        "recipient_metadata": parsed["recipient_metadata"],
                        "cc_metadata": parsed["cc_metadata"],
                        "bcc_metadata": parsed["bcc_metadata"],
                        "snippet": parsed["snippet"],
                        "body_text": parsed["body_text"],
                        "body_html": parsed["body_html"],
                        "blocked_remote_images_count": parsed["blocked_remote_images_count"],
                        "has_attachments": parsed["has_attachments"],
                        "attachment_metadata": parsed["attachment_metadata"],
                        "label_ids": parsed["label_ids"],
                        "provider_updated_at": provider_updated_at,
                        "sync_status": next_status,
                        "is_read_only": True,
                        "last_synced_at": now,
                    },
                )
                upserted += 1

            # Mark drafts that disappeared from Gmail only if we fetched the complete listing
            deleted_count = 0
            if not page_token and failed_items == 0:
                deleted_count = (
                    GmailDraftMapping.objects.filter(
                        user=client.user,
                        google_connection=connection,
                    )
                    .exclude(gmail_draft_id__in=seen_ids)
                    .exclude(sync_status=GmailDraftSyncStatus.DELETED_ON_PROVIDER)
                    .update(
                        sync_status=GmailDraftSyncStatus.DELETED_ON_PROVIDER,
                        last_synced_at=now,
                        updated_at=now,
                    )
                )

        return {
            "drafts_synced": upserted,
            "drafts_updated": updated_count,
            "drafts_marked_deleted": deleted_count,
            "failed_items": failed_items,
        }

    def list_drafts(
        self,
        *,
        user,
        connection,
        page=1,
        page_size=20,
        q: str = "",
        include_deleted: bool = False,
    ) -> dict:
        """Return paginated read-only synchronized Gmail drafts for the authenticated user."""
        safe_page, safe_page_size = clamp_pagination(page, page_size)
        qs = (
            GmailDraftMapping.objects.filter(
                user=user,
                google_connection=connection,
            )
            .defer("body_text", "body_html")
        )
        if not include_deleted:
            qs = qs.exclude(sync_status=GmailDraftSyncStatus.DELETED_ON_PROVIDER)

        cleaned_q = str(q or "").strip()[:200]
        if cleaned_q:
            qs = qs.filter(
                Q(subject__icontains=cleaned_q)
                | Q(snippet__icontains=cleaned_q)
                | Q(recipient_metadata__icontains=cleaned_q)
            )

        qs = qs.order_by("-provider_updated_at", "-updated_at")
        total_items = qs.count()
        total_pages = max(1, (total_items + safe_page_size - 1) // safe_page_size)
        offset = (safe_page - 1) * safe_page_size
        rows = list(qs[offset : offset + safe_page_size])

        return {
            "items": [self.serialize_draft_summary(row) for row in rows],
            "pagination": {
                "page": safe_page,
                "page_size": safe_page_size,
                "total_items": total_items,
                "total_pages": total_pages,
                "has_next": safe_page < total_pages,
                "has_previous": safe_page > 1,
            },
        }

    def get_draft_detail(self, *, user, connection, draft_identifier: str) -> dict:
        ident = str(draft_identifier or "").strip()
        if not ident:
            raise GmailNotFoundError("Gmail draft not found.")

        qs = GmailDraftMapping.objects.filter(user=user, google_connection=connection)
        draft_obj = qs.filter(id=ident).first() if _is_uuid(ident) else None
        if draft_obj is None:
            draft_obj = qs.filter(gmail_draft_id=ident).first()
        if draft_obj is None:
            raise GmailNotFoundError("Synchronized Gmail draft was not found.")

        data = self.serialize_draft_summary(draft_obj)
        data.update(
            {
                "cc_metadata": draft_obj.cc_metadata or [],
                "bcc_metadata": draft_obj.bcc_metadata or [],
                "body_text": draft_obj.body_text or "",
                "body_html": draft_obj.body_html or "",
                "has_html_body": bool((draft_obj.body_html or "").strip()),
                "blocked_remote_images_count": int(draft_obj.blocked_remote_images_count or 0),
                "attachment_metadata": draft_obj.attachment_metadata or [],
            }
        )
        return data

    def serialize_draft_summary(self, draft_obj: GmailDraftMapping) -> dict:
        return {
            "id": str(draft_obj.id),
            "source": "gmail",
            "gmail_draft_id": draft_obj.gmail_draft_id,
            "gmail_message_id": draft_obj.gmail_message_id,
            "gmail_thread_id": draft_obj.gmail_thread_id,
            "application_draft_id": (
                str(draft_obj.application_draft_id) if draft_obj.application_draft_id else None
            ),
            "subject": draft_obj.subject or "(No subject)",
            "recipient_metadata": draft_obj.recipient_metadata or [],
            "snippet": draft_obj.snippet,
            "has_attachments": bool(draft_obj.has_attachments),
            "attachment_count": len(draft_obj.attachment_metadata or []),
            "label_ids": draft_obj.label_ids or [],
            "provider_updated_at": (
                draft_obj.provider_updated_at.isoformat() if draft_obj.provider_updated_at else None
            ),
            "sync_status": draft_obj.sync_status,
            "is_read_only": True,
            "last_synced_at": draft_obj.last_synced_at.isoformat() if draft_obj.last_synced_at else None,
        }
