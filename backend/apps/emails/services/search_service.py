"""Service layer for Phase 13 Advanced Server-Side Email & Template Search."""

from __future__ import annotations

from typing import Any

from django.db.models import Count, Q, TextField
from django.db.models.functions import Cast

from apps.emails.constants import (
    DraftSourceType,
    DraftStatus,
    TEMPLATE_CATEGORY_LOOKUP,
)
from apps.emails.models import EmailDraft, EmailTemplate
from apps.emails.services.history_service import AI_SOURCE_TYPES, _parse_bound_datetime
from apps.emails.services.phase13_helpers import (
    compute_relevance_score,
    tokenize_search_query,
)


def _extract_snippet(text: str, terms: list[str], max_len: int = 180) -> str:
    clean = " ".join((text or "").split())
    if not clean:
        return ""
    if not terms:
        return clean[:max_len] + ("..." if len(clean) > max_len else "")
    lower = clean.lower()
    first_idx = -1
    for term in terms:
        idx = lower.find(term)
        if idx != -1 and (first_idx == -1 or idx < first_idx):
            first_idx = idx
    if first_idx == -1 or first_idx < 40:
        return clean[:max_len] + ("..." if len(clean) > max_len else "")
    start = max(0, first_idx - 40)
    end = min(len(clean), start + max_len)
    prefix = "..." if start > 0 else ""
    suffix = "..." if end < len(clean) else ""
    return f"{prefix}{clean[start:end]}{suffix}"


def _serialize_draft_search_item(draft: EmailDraft, terms: list[str]) -> dict[str, Any]:
    recipients_joined = " ".join(
        list(draft.to_recipients or [])
        + list(draft.cc_recipients or [])
        + list(draft.bcc_recipients or [])
    )
    score = compute_relevance_score(
        terms,
        primary_text=draft.subject or "",
        secondary_text=draft.body_text or "",
        metadata_text=f"{draft.from_email} {recipients_joined} {draft.source_type} {draft.ai_operation}",
    )
    is_ai = draft.source_type in AI_SOURCE_TYPES or bool(draft.ai_operation)
    return {
        "result_type": "draft",
        "id": str(draft.id),
        "title": draft.subject or "(No subject)",
        "subject": draft.subject,
        "snippet": _extract_snippet(draft.body_text, terms),
        "from_email": draft.from_email,
        "to_recipients": draft.to_recipients or [],
        "cc_recipients": draft.cc_recipients or [],
        "status": draft.status,
        "source_type": draft.source_type,
        "ai_operation": draft.ai_operation,
        "ai_generated": is_ai,
        "is_favorite": draft.is_starred,
        "is_archived": draft.status == DraftStatus.ARCHIVED,
        "is_deleted": draft.deleted_at is not None,
        "category": draft.source_template.category if draft.source_template else None,
        "template_id": str(draft.source_template_id) if draft.source_template_id else None,
        "template_name": draft.source_template.name if draft.source_template else None,
        "word_count": draft.word_count,
        "attachment_count": getattr(draft, "attachment_count", 0),
        "version_count": getattr(draft, "version_count", 0),
        "tags": [],
        "created_at": draft.created_at.isoformat(),
        "updated_at": draft.updated_at.isoformat(),
        "relevance_score": score,
    }


def _serialize_template_search_item(template: EmailTemplate, terms: list[str]) -> dict[str, Any]:
    tags_joined = " ".join(template.tags or [])
    cat_info = TEMPLATE_CATEGORY_LOOKUP.get(template.category, {})
    score = compute_relevance_score(
        terms,
        primary_text=f"{template.name} {template.subject}",
        secondary_text=f"{template.description} {template.body_text}",
        metadata_text=f"{tags_joined} {template.category} {cat_info.get('label', '')}",
    )
    return {
        "result_type": "template",
        "id": str(template.id),
        "title": template.name,
        "subject": template.subject,
        "snippet": _extract_snippet(template.description or template.body_text, terms),
        "from_email": None,
        "to_recipients": [],
        "cc_recipients": [],
        "status": "archived" if template.is_archived else "active",
        "source_type": "template",
        "ai_operation": "",
        "ai_generated": False,
        "is_favorite": template.is_favorite,
        "is_archived": template.is_archived,
        "is_deleted": False,
        "category": template.category,
        "category_label": cat_info.get("label", template.category),
        "category_group": template.category_group,
        "template_id": str(template.id),
        "template_name": template.name,
        "word_count": template.word_count,
        "usage_count": template.usage_count,
        "attachment_count": 0,
        "version_count": 0,
        "tags": template.tags or [],
        "created_at": template.created_at.isoformat(),
        "updated_at": template.updated_at.isoformat(),
        "relevance_score": score,
    }


def execute_advanced_search(
    user,
    *,
    q: str | None = None,
    scope: str = "all",
    created_from: str | None = None,
    created_to: str | None = None,
    modified_from: str | None = None,
    modified_to: str | None = None,
    category: str | None = None,
    status_filter: str | None = None,
    is_favorite: bool | None = None,
    is_archived: bool | None = None,
    include_trash: bool = False,
    ai_generated: bool | None = None,
    template_id: str | None = None,
    recipient: str | None = None,
    source_type: str | None = None,
    sort_by: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> dict[str, Any]:
    """Run server-side indexed search across user's drafts and templates with pagination."""
    terms = tokenize_search_query(q)
    scope_key = (scope or "all").strip().lower()
    if scope_key not in {"all", "drafts", "templates"}:
        scope_key = "all"

    c_from = _parse_bound_datetime(created_from, end_of_day=False)
    c_to = _parse_bound_datetime(created_to, end_of_day=True)
    m_from = _parse_bound_datetime(modified_from, end_of_day=False)
    m_to = _parse_bound_datetime(modified_to, end_of_day=True)

    # Draft-only filters suppress template results when scope="all"
    has_draft_only_filters = bool(
        recipient or source_type or (ai_generated is True) or status_filter in {"draft", "ready"}
    )
    include_drafts = scope_key in {"all", "drafts"}
    include_templates = scope_key == "templates" or (
        scope_key == "all" and not has_draft_only_filters and not template_id
    )

    items: list[dict[str, Any]] = []
    draft_total = 0
    template_total = 0

    if include_drafts:
        d_qs = (
            EmailDraft.objects.filter(user=user)
            .select_related("source_template")
            .annotate(
                attachment_count=Count("attachments", distinct=True),
                version_count=Count("versions", distinct=True),
                _to_str=Cast("to_recipients", output_field=TextField()),
                _cc_str=Cast("cc_recipients", output_field=TextField()),
                _bcc_str=Cast("bcc_recipients", output_field=TextField()),
            )
        )
        if not include_trash:
            d_qs = d_qs.filter(deleted_at__isnull=True)

        if is_archived is True:
            d_qs = d_qs.filter(status=DraftStatus.ARCHIVED)
        elif is_archived is False:
            d_qs = d_qs.exclude(status=DraftStatus.ARCHIVED)

        if status_filter and status_filter in {c[0] for c in DraftStatus.choices}:
            d_qs = d_qs.filter(status=status_filter)

        if is_favorite is not None:
            d_qs = d_qs.filter(is_starred=is_favorite)

        if ai_generated is True:
            d_qs = d_qs.filter(Q(source_type__in=AI_SOURCE_TYPES) | ~Q(ai_operation=""))
        elif ai_generated is False:
            d_qs = d_qs.exclude(source_type__in=AI_SOURCE_TYPES).filter(ai_operation="")

        if source_type and source_type in {c[0] for c in DraftSourceType.choices}:
            d_qs = d_qs.filter(source_type=source_type)

        if category:
            d_qs = d_qs.filter(source_template__category=category.strip().lower())

        if template_id:
            d_qs = d_qs.filter(source_template_id=template_id)

        if recipient:
            rec = recipient.strip()
            d_qs = d_qs.filter(
                Q(_to_str__icontains=rec)
                | Q(_cc_str__icontains=rec)
                | Q(_bcc_str__icontains=rec)
                | Q(from_email__icontains=rec)
            )

        if c_from:
            d_qs = d_qs.filter(created_at__gte=c_from)
        if c_to:
            d_qs = d_qs.filter(created_at__lte=c_to)
        if m_from:
            d_qs = d_qs.filter(updated_at__gte=m_from)
        if m_to:
            d_qs = d_qs.filter(updated_at__lte=m_to)

        for term in terms:
            d_qs = d_qs.filter(
                Q(subject__icontains=term)
                | Q(body_text__icontains=term)
                | Q(from_email__icontains=term)
                | Q(_to_str__icontains=term)
                | Q(_cc_str__icontains=term)
                | Q(_bcc_str__icontains=term)
                | Q(source_type__icontains=term)
                | Q(ai_operation__icontains=term)
                | Q(source_template__name__icontains=term)
            )

        draft_total = d_qs.count()
        for draft in d_qs.order_by("-updated_at")[:500]:
            items.append(_serialize_draft_search_item(draft, terms))

    if include_templates:
        t_qs = EmailTemplate.objects.filter(user=user).annotate(
            _tags_str=Cast("tags", output_field=TextField())
        )
        if is_archived is not None:
            t_qs = t_qs.filter(is_archived=is_archived)
        elif status_filter == "archived":
            t_qs = t_qs.filter(is_archived=True)

        if is_favorite is not None:
            t_qs = t_qs.filter(is_favorite=is_favorite)

        if category:
            t_qs = t_qs.filter(category=category.strip().lower())

        if c_from:
            t_qs = t_qs.filter(created_at__gte=c_from)
        if c_to:
            t_qs = t_qs.filter(created_at__lte=c_to)
        if m_from:
            t_qs = t_qs.filter(updated_at__gte=m_from)
        if m_to:
            t_qs = t_qs.filter(updated_at__lte=m_to)

        for term in terms:
            t_qs = t_qs.filter(
                Q(name__icontains=term)
                | Q(description__icontains=term)
                | Q(subject__icontains=term)
                | Q(body_text__icontains=term)
                | Q(_tags_str__icontains=term)
                | Q(category__icontains=term)
                | Q(category_group__icontains=term)
            )

        template_total = t_qs.count()
        for tpl in t_qs.order_by("-updated_at")[:500]:
            items.append(_serialize_template_search_item(tpl, terms))

    default_sort = "relevance" if terms else "recently_modified"
    resolved_sort = (sort_by or default_sort).strip().lower()

    if resolved_sort == "newest":
        items.sort(key=lambda x: x["created_at"], reverse=True)
    elif resolved_sort == "oldest":
        items.sort(key=lambda x: x["created_at"])
    elif resolved_sort == "alphabetical":
        items.sort(key=lambda x: (x["title"] or "").lower())
    elif resolved_sort == "relevance" and terms:
        items.sort(key=lambda x: (x["relevance_score"], x["updated_at"]), reverse=True)
    else:
        items.sort(key=lambda x: x["updated_at"], reverse=True)

    total = draft_total + template_total
    safe_page = max(1, int(page))
    safe_size = max(1, min(100, int(page_size)))
    start = (safe_page - 1) * safe_size
    end = start + safe_size
    page_items = items[start:end]
    total_pages = max(1, (total + safe_size - 1) // safe_size) if total else 1

    return {
        "items": page_items,
        "query": (q or "").strip(),
        "terms": terms,
        "scope": scope_key,
        "sort": resolved_sort,
        "counts": {
            "total": total,
            "drafts": draft_total,
            "templates": template_total,
        },
        "pagination": {
            "page": safe_page,
            "page_size": safe_size,
            "total": total,
            "total_pages": total_pages,
            "has_next": safe_page < total_pages,
            "has_previous": safe_page > 1,
        },
    }


def get_search_suggestions(user, *, q: str | None = None, limit: int = 8) -> list[dict[str, str]]:
    """Return privacy-safe search suggestions strictly scoped to the authenticated user."""
    query_clean = (q or "").strip().lower()
    suggestions: list[dict[str, str]] = []
    seen: set[str] = set()

    def _add(text: str, kind: str) -> None:
        cleaned = (text or "").strip()
        if not cleaned:
            return
        key = cleaned.lower()
        if query_clean and query_clean not in key:
            return
        if key not in seen and len(suggestions) < limit:
            seen.add(key)
            suggestions.append({"text": cleaned, "type": kind})

    # Matching template names & tags (user-owned only)
    t_qs = EmailTemplate.objects.filter(user=user, is_archived=False).order_by("-updated_at")[:25]
    for tpl in t_qs:
        _add(tpl.name, "template")
        for tag in tpl.tags or []:
            _add(tag, "tag")

    # Matching recent draft subjects (user-owned only)
    d_qs = (
        EmailDraft.objects.filter(user=user, deleted_at__isnull=True)
        .exclude(subject="")
        .order_by("-updated_at")[:25]
    )
    for draft in d_qs:
        _add(draft.subject, "subject")

    # Matching category labels (public static taxonomy)
    for info in TEMPLATE_CATEGORY_LOOKUP.values():
        _add(info["label"], "category")

    return suggestions[:limit]
