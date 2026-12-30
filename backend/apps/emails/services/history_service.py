"""Service layer for Phase 13 Complete Email History Management.

Reuses the existing EmailDraft model and links Phase 10-12 AI metadata via
batched queries without duplicating email bodies or claiming Gmail sent history.
"""

from __future__ import annotations

from datetime import datetime, time
from typing import Any

from django.db import transaction
from django.db.models import Count, Q, TextField
from django.db.models.functions import Cast
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime
from rest_framework.exceptions import NotFound

from apps.emails.constants import (
    DraftSourceType,
    DraftStatus,
    VersionChangeSource,
)
from apps.emails.models import EmailDraft
from apps.emails.services.phase13_helpers import tokenize_search_query
from apps.emails.services.version_service import create_draft_version

AI_SOURCE_TYPES = (
    DraftSourceType.AI_GENERATED,
    DraftSourceType.AI_IMPROVED,
    DraftSourceType.SMART_REPLY,
    DraftSourceType.SUMMARIZED,
    DraftSourceType.TRANSLATED,
)


def _parse_bound_datetime(raw: str | None, *, end_of_day: bool = False) -> datetime | None:
    if not raw:
        return None
    dt = parse_datetime(raw)
    if dt is not None:
        return timezone.make_aware(dt) if timezone.is_naive(dt) else dt
    d = parse_date(raw)
    if d is not None:
        combined = datetime.combine(d, time.max if end_of_day else time.min)
        return timezone.make_aware(combined)
    return None


def get_history_queryset(
    user,
    *,
    view: str = "all",
    q: str | None = None,
    status_filter: str | None = None,
    source_type: str | None = None,
    ai_generated: bool | None = None,
    is_favorite: bool | None = None,
    category: str | None = None,
    template_id: str | None = None,
    created_from: str | None = None,
    created_to: str | None = None,
    modified_from: str | None = None,
    modified_to: str | None = None,
    sort_by: str | None = None,
):
    """Build a strictly user-scoped EmailDraft history queryset."""
    qs = (
        EmailDraft.objects.filter(user=user)
        .select_related("source_template")
        .annotate(
            attachment_count=Count("attachments", distinct=True),
            version_count=Count("versions", distinct=True),
        )
    )

    view_key = (view or "all").strip().lower()
    if view_key == "trash":
        qs = qs.filter(deleted_at__isnull=False)
    elif view_key == "archived":
        qs = qs.filter(deleted_at__isnull=True, status=DraftStatus.ARCHIVED)
    elif view_key == "favorites":
        qs = qs.filter(deleted_at__isnull=True, is_starred=True)
    elif view_key == "ai_generated":
        qs = qs.filter(deleted_at__isnull=True).filter(
            Q(source_type__in=AI_SOURCE_TYPES) | ~Q(ai_operation="")
        )
    elif view_key == "everything":
        qs = qs.filter(deleted_at__isnull=True)
    else:
        # "all", "recent_modified", "recent_created" show active non-archived, non-trashed drafts
        qs = qs.filter(deleted_at__isnull=True).exclude(status=DraftStatus.ARCHIVED)

    if status_filter and status_filter in {c[0] for c in DraftStatus.choices}:
        qs = qs.filter(status=status_filter)

    if source_type and source_type in {c[0] for c in DraftSourceType.choices}:
        qs = qs.filter(source_type=source_type)

    if ai_generated is True:
        qs = qs.filter(Q(source_type__in=AI_SOURCE_TYPES) | ~Q(ai_operation=""))
    elif ai_generated is False:
        qs = qs.exclude(source_type__in=AI_SOURCE_TYPES).filter(ai_operation="")

    if is_favorite is not None:
        qs = qs.filter(is_starred=is_favorite)

    if category:
        qs = qs.filter(source_template__category=category.strip().lower())

    if template_id:
        qs = qs.filter(source_template_id=template_id)

    c_from = _parse_bound_datetime(created_from, end_of_day=False)
    c_to = _parse_bound_datetime(created_to, end_of_day=True)
    m_from = _parse_bound_datetime(modified_from, end_of_day=False)
    m_to = _parse_bound_datetime(modified_to, end_of_day=True)
    if c_from:
        qs = qs.filter(created_at__gte=c_from)
    if c_to:
        qs = qs.filter(created_at__lte=c_to)
    if m_from:
        qs = qs.filter(updated_at__gte=m_from)
    if m_to:
        qs = qs.filter(updated_at__lte=m_to)

    terms = tokenize_search_query(q)
    if terms:
        qs = qs.annotate(
            _to_str=Cast("to_recipients", output_field=TextField()),
            _cc_str=Cast("cc_recipients", output_field=TextField()),
            _bcc_str=Cast("bcc_recipients", output_field=TextField()),
        )
        for term in terms:
            qs = qs.filter(
                Q(subject__icontains=term)
                | Q(body_text__icontains=term)
                | Q(from_email__icontains=term)
                | Q(_to_str__icontains=term)
                | Q(_cc_str__icontains=term)
                | Q(_bcc_str__icontains=term)
                | Q(source_template__name__icontains=term)
            )

    default_sort = "newest" if view_key == "recent_created" else "recently_modified"
    resolved_sort = (sort_by or default_sort).strip().lower()
    sort_map = {
        "newest": ("-created_at", "-updated_at"),
        "oldest": ("created_at", "updated_at"),
        "recently_modified": ("-updated_at", "-created_at"),
        "alphabetical": ("subject", "-updated_at"),
    }
    return qs.order_by(*sort_map.get(resolved_sort, ("-updated_at", "-created_at")))


def get_history_counts(user) -> dict[str, int]:
    """Return per-view counts for history tabs in a single user-scoped query."""
    base = EmailDraft.objects.filter(user=user)
    active = base.filter(deleted_at__isnull=True)
    return {
        "all": active.exclude(status=DraftStatus.ARCHIVED).count(),
        "favorites": active.filter(is_starred=True).count(),
        "ai_generated": active.filter(
            Q(source_type__in=AI_SOURCE_TYPES) | ~Q(ai_operation="")
        ).count(),
        "archived": active.filter(status=DraftStatus.ARCHIVED).count(),
        "trash": base.filter(deleted_at__isnull=False).count(),
    }


def get_ai_metadata_for_drafts(user, draft_ids: list) -> dict[str, dict[str, Any]]:
    """Batch-fetch linked Phase 10-12 AI activity summaries for a list of draft IDs."""
    if not draft_ids:
        return {}

    summary: dict[str, dict[str, Any]] = {
        str(did): {
            "has_ai_activity": False,
            "generation_count": 0,
            "improvement_count": 0,
            "intelligence_count": 0,
            "operations": [],
        }
        for did in draft_ids
    }

    try:
        from apps.ai_engine.models import (
            AIEmailGenerationRecord,
            AIEmailIntelligenceRecord,
            AIWritingImprovementRecord,
        )

        gen_rows = (
            AIEmailGenerationRecord.objects.filter(user=user, draft_id__in=draft_ids)
            .values("draft_id", "purpose", "tone")
        )
        for row in gen_rows:
            entry = summary.get(str(row["draft_id"]))
            if entry is not None:
                entry["has_ai_activity"] = True
                entry["generation_count"] += 1
                if "email_generation" not in entry["operations"]:
                    entry["operations"].append("email_generation")

        imp_rows = (
            AIWritingImprovementRecord.objects.filter(user=user, draft_id__in=draft_ids)
            .values("draft_id", "operation_type")
        )
        for row in imp_rows:
            entry = summary.get(str(row["draft_id"]))
            if entry is not None:
                entry["has_ai_activity"] = True
                entry["improvement_count"] += 1
                op = row["operation_type"]
                if op and op not in entry["operations"]:
                    entry["operations"].append(op)

        intel_rows = (
            AIEmailIntelligenceRecord.objects.filter(user=user, draft_id__in=draft_ids)
            .values("draft_id", "feature_type")
        )
        for row in intel_rows:
            entry = summary.get(str(row["draft_id"]))
            if entry is not None:
                entry["has_ai_activity"] = True
                entry["intelligence_count"] += 1
                op = row["feature_type"]
                if op and op not in entry["operations"]:
                    entry["operations"].append(op)
    except Exception:
        # Keep history resilient even if AI models are unavailable in minimal setups
        pass

    return summary


def get_user_history_draft(user, draft_id) -> EmailDraft:
    """Fetch any user-owned draft (including archived or trashed) for history detail/actions."""
    draft = (
        EmailDraft.objects.filter(user=user, id=draft_id)
        .select_related("source_template")
        .prefetch_related("attachments")
        .annotate(
            attachment_count=Count("attachments", distinct=True),
            version_count=Count("versions", distinct=True),
        )
        .first()
    )
    if draft is None:
        raise NotFound("Email history item not found.")
    return draft


def archive_draft_in_history(draft: EmailDraft, *, is_archived: bool = True) -> EmailDraft:
    """Archive or unarchive an EmailDraft cleanly."""
    draft.deleted_at = None
    draft.status = DraftStatus.ARCHIVED if is_archived else DraftStatus.DRAFT
    draft.save(update_fields=["status", "deleted_at", "updated_at"])
    return draft


def trash_draft_in_history(draft: EmailDraft) -> EmailDraft:
    """Soft-delete a draft into Trash so it can be restored or permanently removed."""
    draft.deleted_at = timezone.now()
    draft.save(update_fields=["deleted_at", "updated_at"])
    return draft


def restore_draft_in_history(draft: EmailDraft) -> EmailDraft:
    """Restore a trashed or archived draft back into active Draft status."""
    draft.deleted_at = None
    if draft.status == DraftStatus.ARCHIVED:
        draft.status = DraftStatus.DRAFT
    draft.save(update_fields=["status", "deleted_at", "updated_at"])
    return draft


@transaction.atomic
def duplicate_draft_in_history(draft: EmailDraft, user) -> EmailDraft:
    """Duplicate an EmailDraft into a new editable draft and create its initial v1 snapshot."""
    base_subject = (draft.subject or "Untitled Draft").strip()
    suffix = " (Copy)"
    copy_subject = f"{base_subject[: max(1, 255 - len(suffix))]}{suffix}"

    clone = EmailDraft.objects.create(
        user=user,
        from_email=draft.from_email or user.email,
        to_recipients=list(draft.to_recipients or []),
        cc_recipients=list(draft.cc_recipients or []),
        bcc_recipients=list(draft.bcc_recipients or []),
        subject=copy_subject,
        body_html=draft.body_html,
        body_text=draft.body_text,
        status=DraftStatus.DRAFT,
        word_count=draft.word_count,
        character_count=draft.character_count,
        is_starred=False,
        source_type=DraftSourceType.DUPLICATED,
        ai_operation="",
        source_template=draft.source_template,
    )
    create_draft_version(
        clone,
        user,
        change_description=f"Duplicated from '{base_subject[:80]}'",
        change_source=VersionChangeSource.INITIAL,
    )
    return clone


def toggle_favorite_in_history(draft: EmailDraft, *, is_favorite: bool | None = None) -> EmailDraft:
    draft.is_starred = (not draft.is_starred) if is_favorite is None else bool(is_favorite)
    draft.save(update_fields=["is_starred", "updated_at"])
    return draft
