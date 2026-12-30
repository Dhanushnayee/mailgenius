"""DRF API views for Phase 13 Templates, Email History, Draft Versions, and Advanced Search.

Every endpoint enforces CookieJWTAuthentication, IsVerifiedActiveUser, and strict
request.user ownership filtering (returning 404 for unauthorized resource IDs).
"""

from __future__ import annotations

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.views import APIView

from apps.accounts.authentication import CookieJWTAuthentication
from apps.accounts.permissions import IsVerifiedActiveUser
from apps.emails.models import EmailDraft, EmailTemplate
from apps.emails.phase13_serializers import (
    EmailDraftVersionCreateSerializer,
    EmailDraftVersionSerializer,
    EmailHistoryDetailSerializer,
    EmailHistoryListItemSerializer,
    EmailTemplateCreateSerializer,
    EmailTemplatePreviewSerializer,
    EmailTemplateSerializer,
    EmailTemplateUpdateSerializer,
)
from apps.emails.serializers import EmailDraftSerializer
from apps.emails.services.draft_service import delete_draft
from apps.emails.services.history_service import (
    archive_draft_in_history,
    duplicate_draft_in_history,
    get_ai_metadata_for_drafts,
    get_history_counts,
    get_history_queryset,
    get_user_history_draft,
    restore_draft_in_history,
    toggle_favorite_in_history,
    trash_draft_in_history,
)
from apps.emails.services.search_service import (
    execute_advanced_search,
    get_search_suggestions,
)
from apps.emails.services.template_service import (
    create_template,
    delete_template,
    duplicate_template,
    get_template_categories_summary,
    get_user_templates_queryset,
    preview_template,
    toggle_template_archive,
    toggle_template_favorite,
    update_template,
)
from apps.emails.services.version_service import (
    compare_draft_versions,
    create_draft_version,
    delete_draft_version,
    get_draft_version,
    list_draft_versions,
    restore_draft_version,
)
from core.responses import error_response, success_response


def _parse_bool_param(raw: str | None) -> bool | None:
    if raw is None or raw == "":
        return None
    low = str(raw).strip().lower()
    if low in {"true", "1", "yes"}:
        return True
    if low in {"false", "0", "no"}:
        return False
    return None


def _parse_pagination_params(request, *, default_size: int = 20, max_size: int = 100) -> tuple[int, int]:
    try:
        page = max(1, int(request.query_params.get("page", 1)))
    except (TypeError, ValueError):
        page = 1
    try:
        page_size = max(1, min(max_size, int(request.query_params.get("page_size", default_size))))
    except (TypeError, ValueError):
        page_size = default_size
    return page, page_size


def _paginate_queryset(qs, page: int, page_size: int):
    total = qs.count()
    total_pages = max(1, (total + page_size - 1) // page_size) if total else 1
    safe_page = min(page, total_pages)
    start = (safe_page - 1) * page_size
    items = list(qs[start : start + page_size])
    return items, {
        "page": safe_page,
        "page_size": page_size,
        "total": total,
        "total_pages": total_pages,
        "has_next": safe_page < total_pages,
        "has_previous": safe_page > 1,
    }


def _get_owned_template(user, template_id) -> EmailTemplate:
    template = (
        EmailTemplate.objects.filter(user=user, id=template_id)
        .prefetch_related("variables")
        .first()
    )
    if template is None:
        raise NotFound("Email template not found.")
    return template


def _get_owned_draft(user, draft_id) -> EmailDraft:
    draft = EmailDraft.objects.filter(user=user, id=draft_id).first()
    if draft is None:
        raise NotFound("Email draft not found.")
    return draft


class BasePhase13View(APIView):
    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]


# ---------------------------------------------------------------------------
# 1. Template Library Views (/api/v1/templates/...)
# ---------------------------------------------------------------------------


class TemplateCategoriesView(BasePhase13View):
    """GET /api/v1/templates/categories/ — Configurable template categories with user counts."""

    @extend_schema(summary="List template category groups and counts", tags=["Email Templates"])
    def get(self, request):
        groups = get_template_categories_summary(request.user)
        return success_response(
            data={"groups": groups},
            message="Template categories loaded.",
        )


class TemplateListCreateView(BasePhase13View):
    """GET/POST /api/v1/templates/ — List, filter, search, sort, or create templates."""

    @extend_schema(summary="List user email templates", tags=["Email Templates"])
    def get(self, request):
        qp = request.query_params
        qs = get_user_templates_queryset(
            request.user,
            q=qp.get("q"),
            category=qp.get("category"),
            category_group=qp.get("category_group"),
            tag=qp.get("tag"),
            is_favorite=_parse_bool_param(qp.get("is_favorite") or qp.get("favorite")),
            is_archived=_parse_bool_param(qp.get("is_archived") or qp.get("archived")),
            include_archived=_parse_bool_param(qp.get("include_archived")) is True,
            sort_by=qp.get("sort", "recently_modified"),
        )
        page, page_size = _parse_pagination_params(request, default_size=24)
        items, pagination = _paginate_queryset(qs, page, page_size)
        serialized = EmailTemplateSerializer(items, many=True).data

        # Lightweight user summary counts for library tabs
        all_user_tpls = EmailTemplate.objects.filter(user=request.user)
        counts = {
            "active": all_user_tpls.filter(is_archived=False).count(),
            "favorites": all_user_tpls.filter(is_archived=False, is_favorite=True).count(),
            "archived": all_user_tpls.filter(is_archived=True).count(),
        }

        return success_response(
            data={
                "items": serialized,
                "pagination": pagination,
                "counts": counts,
            },
            message="Email templates loaded.",
        )

    @extend_schema(
        summary="Create a new email template",
        request=EmailTemplateCreateSerializer,
        tags=["Email Templates"],
    )
    def post(self, request):
        serializer = EmailTemplateCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        template = create_template(request.user, serializer.validated_data)
        return success_response(
            data={"template": EmailTemplateSerializer(template).data},
            message="Email template created.",
            status_code=status.HTTP_201_CREATED,
        )


class TemplateDetailView(BasePhase13View):
    """GET/PATCH/DELETE /api/v1/templates/<uuid>/ — Retrieve, update, or delete a template."""

    @extend_schema(summary="Retrieve an email template", tags=["Email Templates"])
    def get(self, request, template_id):
        template = _get_owned_template(request.user, template_id)
        return success_response(
            data={"template": EmailTemplateSerializer(template).data},
            message="Email template loaded.",
        )

    @extend_schema(
        summary="Update an email template",
        request=EmailTemplateUpdateSerializer,
        tags=["Email Templates"],
    )
    def patch(self, request, template_id):
        template = _get_owned_template(request.user, template_id)
        serializer = EmailTemplateUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        updated = update_template(template, serializer.validated_data)
        return success_response(
            data={"template": EmailTemplateSerializer(updated).data},
            message="Email template updated.",
        )

    @extend_schema(summary="Delete an email template", tags=["Email Templates"])
    def delete(self, request, template_id):
        template = _get_owned_template(request.user, template_id)
        delete_template(template)
        return success_response(
            data={"deleted_id": str(template_id)},
            message="Email template deleted.",
        )


class TemplateDuplicateView(BasePhase13View):
    """POST /api/v1/templates/<uuid>/duplicate/ — Clone a user-owned template."""

    @extend_schema(summary="Duplicate an email template", tags=["Email Templates"])
    def post(self, request, template_id):
        template = _get_owned_template(request.user, template_id)
        clone = duplicate_template(template, request.user)
        return success_response(
            data={"template": EmailTemplateSerializer(clone).data},
            message="Email template duplicated.",
            status_code=status.HTTP_201_CREATED,
        )


class TemplatePreviewView(BasePhase13View):
    """POST /api/v1/templates/<uuid>/preview/ — Safely substitute variables and preview template."""

    @extend_schema(
        summary="Render template preview with variable values",
        request=EmailTemplatePreviewSerializer,
        tags=["Email Templates"],
    )
    def post(self, request, template_id):
        template = _get_owned_template(request.user, template_id)
        serializer = EmailTemplatePreviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        result = preview_template(
            template,
            variable_values=data.get("variables") or {},
            strict_required=bool(data.get("strict_required", False)),
            record_usage=bool(data.get("record_usage", False)),
        )
        if data.get("strict_required") and not result["is_valid"]:
            return error_response(
                message="Please fill in all required template variables before applying.",
                errors={
                    "code": "MISSING_REQUIRED_VARIABLES",
                    "missing_required": result["missing_required"],
                },
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        return success_response(
            data={
                "template_id": str(template.id),
                "template_name": template.name,
                "preview": result,
            },
            message="Template preview rendered.",
        )


class TemplateFavoriteView(BasePhase13View):
    """POST /api/v1/templates/<uuid>/favorite/ — Toggle or set template favorite status."""

    @extend_schema(summary="Toggle template favorite flag", tags=["Email Templates"])
    def post(self, request, template_id):
        template = _get_owned_template(request.user, template_id)
        explicit = request.data.get("is_favorite") if isinstance(request.data, dict) else None
        updated = toggle_template_favorite(
            template, is_favorite=None if explicit is None else bool(explicit)
        )
        return success_response(
            data={"template": EmailTemplateSerializer(updated).data},
            message=(
                "Template added to favorites."
                if updated.is_favorite
                else "Template removed from favorites."
            ),
        )


class TemplateArchiveView(BasePhase13View):
    """POST /api/v1/templates/<uuid>/archive/ — Toggle or set template archive status."""

    @extend_schema(summary="Toggle template archive flag", tags=["Email Templates"])
    def post(self, request, template_id):
        template = _get_owned_template(request.user, template_id)
        explicit = request.data.get("is_archived") if isinstance(request.data, dict) else None
        updated = toggle_template_archive(
            template, is_archived=None if explicit is None else bool(explicit)
        )
        return success_response(
            data={"template": EmailTemplateSerializer(updated).data},
            message="Template archived." if updated.is_archived else "Template restored from archive.",
        )


# ---------------------------------------------------------------------------
# 2. Email History Management Views (/api/v1/email/history/...)
# ---------------------------------------------------------------------------


class EmailHistoryListView(BasePhase13View):
    """GET /api/v1/email/history/ — Paginated, filterable email draft & AI history."""

    @extend_schema(summary="List email draft and AI activity history", tags=["Email History"])
    def get(self, request):
        qp = request.query_params
        qs = get_history_queryset(
            request.user,
            view=qp.get("view", "all"),
            q=qp.get("q"),
            status_filter=qp.get("status"),
            source_type=qp.get("source_type"),
            ai_generated=_parse_bool_param(qp.get("ai_generated")),
            is_favorite=_parse_bool_param(qp.get("is_favorite") or qp.get("favorite")),
            category=qp.get("category"),
            template_id=qp.get("template_id"),
            created_from=qp.get("created_from"),
            created_to=qp.get("created_to"),
            modified_from=qp.get("modified_from"),
            modified_to=qp.get("modified_to"),
            sort_by=qp.get("sort"),
        )
        page, page_size = _parse_pagination_params(request, default_size=20)
        items, pagination = _paginate_queryset(qs, page, page_size)
        ai_map = get_ai_metadata_for_drafts(request.user, [d.id for d in items])
        serialized = EmailHistoryListItemSerializer(
            items, many=True, context={"ai_metadata_map": ai_map}
        ).data

        return success_response(
            data={
                "items": serialized,
                "pagination": pagination,
                "counts": get_history_counts(request.user),
            },
            message="Email history loaded.",
        )


class EmailHistoryDetailView(BasePhase13View):
    """GET/DELETE /api/v1/email/history/<uuid>/ — Retrieve or delete/trash history item."""

    @extend_schema(summary="Retrieve an email history item", tags=["Email History"])
    def get(self, request, draft_id):
        draft = get_user_history_draft(request.user, draft_id)
        ai_map = get_ai_metadata_for_drafts(request.user, [draft.id])
        serialized = EmailHistoryDetailSerializer(
            draft, context={"ai_metadata_map": ai_map}
        ).data
        return success_response(
            data={"item": serialized},
            message="Email history item loaded.",
        )

    @extend_schema(
        summary="Move email draft to Trash (or permanently delete with ?permanent=true)",
        tags=["Email History"],
    )
    def delete(self, request, draft_id):
        draft = get_user_history_draft(request.user, draft_id)
        permanent = _parse_bool_param(request.query_params.get("permanent")) is True
        if permanent or draft.deleted_at is not None:
            delete_draft(user=request.user, draft=draft)
            return success_response(
                data={"deleted_id": str(draft_id), "permanent": True},
                message="Email draft permanently deleted.",
            )
        trashed = trash_draft_in_history(draft)
        ai_map = get_ai_metadata_for_drafts(request.user, [trashed.id])
        return success_response(
            data={
                "item": EmailHistoryListItemSerializer(
                    trashed, context={"ai_metadata_map": ai_map}
                ).data,
                "permanent": False,
            },
            message="Email draft moved to Trash.",
        )


class EmailHistoryArchiveView(BasePhase13View):
    """POST /api/v1/email/history/<uuid>/archive/ — Archive or unarchive a draft."""

    @extend_schema(summary="Archive or unarchive an email history item", tags=["Email History"])
    def post(self, request, draft_id):
        draft = get_user_history_draft(request.user, draft_id)
        explicit = request.data.get("is_archived") if isinstance(request.data, dict) else None
        target_archived = (draft.status != "archived") if explicit is None else bool(explicit)
        updated = archive_draft_in_history(draft, is_archived=target_archived)
        ai_map = get_ai_metadata_for_drafts(request.user, [updated.id])
        return success_response(
            data={
                "item": EmailHistoryListItemSerializer(
                    updated, context={"ai_metadata_map": ai_map}
                ).data
            },
            message="Email archived." if target_archived else "Email restored to active drafts.",
        )


class EmailHistoryRestoreView(BasePhase13View):
    """POST /api/v1/email/history/<uuid>/restore/ — Restore a draft from Trash or Archive."""

    @extend_schema(summary="Restore a trashed or archived email draft", tags=["Email History"])
    def post(self, request, draft_id):
        draft = get_user_history_draft(request.user, draft_id)
        restored = restore_draft_in_history(draft)
        ai_map = get_ai_metadata_for_drafts(request.user, [restored.id])
        return success_response(
            data={
                "item": EmailHistoryListItemSerializer(
                    restored, context={"ai_metadata_map": ai_map}
                ).data
            },
            message="Email draft restored.",
        )


class EmailHistoryDuplicateView(BasePhase13View):
    """POST /api/v1/email/history/<uuid>/duplicate/ — Duplicate an email draft."""

    @extend_schema(summary="Duplicate an email draft from history", tags=["Email History"])
    def post(self, request, draft_id):
        draft = get_user_history_draft(request.user, draft_id)
        clone = duplicate_draft_in_history(draft, request.user)
        return success_response(
            data={"draft": EmailDraftSerializer(clone).data},
            message="Email draft duplicated.",
            status_code=status.HTTP_201_CREATED,
        )


class EmailHistoryFavoriteView(BasePhase13View):
    """POST /api/v1/email/history/<uuid>/favorite/ — Toggle favorite/starred on history item."""

    @extend_schema(summary="Toggle favorite status on an email history item", tags=["Email History"])
    def post(self, request, draft_id):
        draft = get_user_history_draft(request.user, draft_id)
        explicit = request.data.get("is_favorite") if isinstance(request.data, dict) else None
        updated = toggle_favorite_in_history(
            draft, is_favorite=None if explicit is None else bool(explicit)
        )
        ai_map = get_ai_metadata_for_drafts(request.user, [updated.id])
        return success_response(
            data={
                "item": EmailHistoryListItemSerializer(
                    updated, context={"ai_metadata_map": ai_map}
                ).data
            },
            message=(
                "Added to favorites." if updated.is_starred else "Removed from favorites."
            ),
        )


# ---------------------------------------------------------------------------
# 3. Draft Version Management Views (/api/v1/email/drafts/<uuid>/versions/...)
# ---------------------------------------------------------------------------


class DraftVersionListCreateView(BasePhase13View):
    """GET/POST /api/v1/email/drafts/<uuid>/versions/ — List snapshots or save checkpoint."""

    @extend_schema(summary="List versions for an email draft", tags=["Draft Versions"])
    def get(self, request, draft_id):
        draft = _get_owned_draft(request.user, draft_id)
        qs = list_draft_versions(draft)
        page, page_size = _parse_pagination_params(request, default_size=30, max_size=50)
        items, pagination = _paginate_queryset(qs, page, page_size)
        return success_response(
            data={
                "draft": {
                    "id": str(draft.id),
                    "subject": draft.subject,
                    "word_count": draft.word_count,
                    "character_count": draft.character_count,
                    "status": draft.status,
                    "updated_at": draft.updated_at.isoformat(),
                },
                "items": EmailDraftVersionSerializer(items, many=True).data,
                "pagination": pagination,
            },
            message="Draft versions loaded.",
        )

    @extend_schema(
        summary="Create a manual version checkpoint for an email draft",
        request=EmailDraftVersionCreateSerializer,
        tags=["Draft Versions"],
    )
    def post(self, request, draft_id):
        draft = _get_owned_draft(request.user, draft_id)
        serializer = EmailDraftVersionCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        version = create_draft_version(
            draft,
            request.user,
            change_description=serializer.validated_data.get("change_description", ""),
            change_source=serializer.validated_data.get("change_source", "manual_checkpoint"),
        )
        return success_response(
            data={"version": EmailDraftVersionSerializer(version).data},
            message=f"Checkpoint saved as Version {version.version_number}.",
            status_code=status.HTTP_201_CREATED,
        )


class DraftVersionDetailView(BasePhase13View):
    """GET/DELETE /api/v1/email/drafts/<uuid>/versions/<uuid>/ — View or delete a snapshot."""

    @extend_schema(summary="Retrieve a specific draft version snapshot", tags=["Draft Versions"])
    def get(self, request, draft_id, version_id):
        draft = _get_owned_draft(request.user, draft_id)
        version = get_draft_version(draft, version_id)
        return success_response(
            data={"version": EmailDraftVersionSerializer(version).data},
            message="Draft version loaded.",
        )

    @extend_schema(summary="Delete a non-latest historical draft version", tags=["Draft Versions"])
    def delete(self, request, draft_id, version_id):
        draft = _get_owned_draft(request.user, draft_id)
        version = get_draft_version(draft, version_id)
        delete_draft_version(draft, version)
        return success_response(
            data={"deleted_id": str(version_id)},
            message="Draft version deleted.",
        )


class DraftVersionRestoreView(BasePhase13View):
    """POST /api/v1/email/drafts/<uuid>/versions/<uuid>/restore/ — Restore non-destructively."""

    @extend_schema(
        summary="Restore a draft to a historical version (creates a new version snapshot)",
        tags=["Draft Versions"],
    )
    def post(self, request, draft_id, version_id):
        draft = _get_owned_draft(request.user, draft_id)
        target = get_draft_version(draft, version_id)
        updated_draft, restored_version = restore_draft_version(draft, target, request.user)
        return success_response(
            data={
                "draft": EmailDraftSerializer(updated_draft).data,
                "version": EmailDraftVersionSerializer(restored_version).data,
                "restored_from_version_number": target.version_number,
            },
            message=(
                f"Restored Version {target.version_number} as new Version "
                f"{restored_version.version_number}."
            ),
        )


class DraftVersionCompareView(BasePhase13View):
    """GET /api/v1/email/drafts/<uuid>/versions/compare/ — Real visual diff between snapshots."""

    @extend_schema(
        summary="Compare two draft versions (or a version against the current draft)",
        tags=["Draft Versions"],
    )
    def get(self, request, draft_id):
        draft = _get_owned_draft(request.user, draft_id)
        from_id = request.query_params.get("from_version_id") or request.query_params.get("from")
        to_id = request.query_params.get("to_version_id") or request.query_params.get("to")
        result = compare_draft_versions(
            draft,
            from_version_id=from_id,
            to_version_id=to_id,
        )
        return success_response(
            data=result,
            message="Version comparison computed.",
        )


# ---------------------------------------------------------------------------
# 4. Advanced Server-Side Search Views (/api/v1/email/search/...)
# ---------------------------------------------------------------------------


class AdvancedEmailSearchView(BasePhase13View):
    """GET /api/v1/email/search/ — Unified server-side search across drafts and templates."""

    @extend_schema(summary="Advanced server-side email and template search", tags=["Email Search"])
    def get(self, request):
        qp = request.query_params
        page, page_size = _parse_pagination_params(request, default_size=20)
        result = execute_advanced_search(
            request.user,
            q=qp.get("q"),
            scope=qp.get("scope", "all"),
            created_from=qp.get("created_from"),
            created_to=qp.get("created_to"),
            modified_from=qp.get("modified_from"),
            modified_to=qp.get("modified_to"),
            category=qp.get("category"),
            status_filter=qp.get("status"),
            is_favorite=_parse_bool_param(qp.get("is_favorite") or qp.get("favorite") or qp.get("starred")),
            is_archived=_parse_bool_param(qp.get("is_archived") or qp.get("archived")),
            include_trash=_parse_bool_param(qp.get("include_trash")) is True,
            ai_generated=_parse_bool_param(qp.get("ai_generated")),
            template_id=qp.get("template_id"),
            recipient=qp.get("recipient"),
            source_type=qp.get("source_type"),
            sort_by=qp.get("sort"),
            page=page,
            page_size=page_size,
        )
        return success_response(
            data=result,
            message="Search results loaded.",
        )


class AdvancedEmailSearchSuggestionsView(BasePhase13View):
    """GET /api/v1/email/search/suggestions/ — Privacy-safe user-scoped suggestions."""

    @extend_schema(summary="Get privacy-safe search suggestions", tags=["Email Search"])
    def get(self, request):
        q = request.query_params.get("q", "")
        suggestions = get_search_suggestions(request.user, q=q)
        return success_response(
            data={"suggestions": suggestions},
            message="Search suggestions loaded.",
        )
