"""Authenticated REST API views for Phase 08 local email drafts, search, and attachments."""

import urllib.parse

from django.http import FileResponse
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.views import APIView

from apps.accounts.authentication import CookieJWTAuthentication
from apps.accounts.permissions import IsVerifiedActiveUser
from apps.accounts.serializers import StandardEnvelopeSerializer
from apps.emails.models import EmailAttachment, EmailDraft
from apps.emails.serializers import (
    AttachmentUploadSerializer,
    EmailAttachmentSerializer,
    EmailDraftSerializer,
    EmailDraftWriteSerializer,
)
from apps.emails.services.attachment_service import (
    EmailServiceError,
    attach_file_to_draft,
    delete_user_attachment,
    open_user_attachment,
)
from apps.emails.services.draft_service import (
    create_draft,
    delete_draft,
    get_user_drafts_queryset,
    update_draft,
)
from core.pagination import StandardResultsSetPagination
from core.responses import error_response, success_response


def _parse_optional_bool(raw_val):
    if raw_val is None or raw_val == "":
        return None
    lowered = str(raw_val).strip().lower()
    if lowered in ("true", "1", "yes"):
        return True
    if lowered in ("false", "0", "no"):
        return False
    return None


def _email_error_response(exc: EmailServiceError):
    return error_response(
        message=exc.message,
        errors={"code": exc.code, **(exc.errors or {})},
        status_code=exc.status_code,
    )


def _get_owned_draft_or_404(user, draft_id):
    return (
        EmailDraft.objects.filter(id=draft_id, user=user)
        .prefetch_related("attachments")
        .first()
    )


@method_decorator(never_cache, name="dispatch")
class EmailDraftListCreateView(APIView):
    """List paginated user-owned local drafts (with search/filter/sort) or create a new draft."""

    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]

    @extend_schema(
        tags=["Email Workspace"],
        summary="List authenticated user's local email drafts",
        parameters=[
            OpenApiParameter(name="q", type=str, description="Search subject, recipient, or body"),
            OpenApiParameter(name="status", type=str, description="all | draft | ready | archived"),
            OpenApiParameter(name="starred", type=bool, description="Filter by starred flag"),
            OpenApiParameter(
                name="has_attachments", type=bool, description="Filter drafts with attachments"
            ),
            OpenApiParameter(
                name="sort",
                type=str,
                description="updated_desc | updated_asc | created_desc | subject_asc",
            ),
            OpenApiParameter(name="page", type=int),
            OpenApiParameter(name="page_size", type=int),
        ],
        responses={200: StandardEnvelopeSerializer},
    )
    def get(self, request):
        qs = get_user_drafts_queryset(
            request.user,
            query=request.query_params.get("q", ""),
            status_filter=request.query_params.get("status", ""),
            starred=_parse_optional_bool(request.query_params.get("starred")),
            has_attachments=_parse_optional_bool(request.query_params.get("has_attachments")),
            sort=request.query_params.get("sort", "updated_desc"),
        )
        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        serializer = EmailDraftSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)

    @extend_schema(
        tags=["Email Workspace"],
        summary="Create a new local email draft",
        request=EmailDraftWriteSerializer,
        responses={201: StandardEnvelopeSerializer},
    )
    def post(self, request):
        serializer = EmailDraftWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            draft = create_draft(user=request.user, validated_data=serializer.validated_data)
        except EmailServiceError as exc:
            return _email_error_response(exc)

        return success_response(
            data={"draft": EmailDraftSerializer(draft).data},
            message="Draft created successfully.",
            status_code=status.HTTP_201_CREATED,
        )


@method_decorator(never_cache, name="dispatch")
class EmailDraftDetailView(APIView):
    """Retrieve, update/autosave, or delete an authenticated user's local email draft."""

    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]

    @extend_schema(
        tags=["Email Workspace"],
        summary="Retrieve a single local email draft",
        responses={
            200: StandardEnvelopeSerializer,
            404: OpenApiResponse(description="Draft not found"),
        },
    )
    def get(self, request, draft_id):
        draft = _get_owned_draft_or_404(request.user, draft_id)
        if draft is None:
            return error_response(
                message="Draft not found.",
                errors={"code": "DRAFT_NOT_FOUND"},
                status_code=status.HTTP_404_NOT_FOUND,
            )
        return success_response(
            data={"draft": EmailDraftSerializer(draft).data},
            message="Draft retrieved successfully.",
        )

    @extend_schema(
        tags=["Email Workspace"],
        summary="Update or autosave a local email draft",
        request=EmailDraftWriteSerializer,
        responses={
            200: StandardEnvelopeSerializer,
            404: OpenApiResponse(description="Draft not found"),
        },
    )
    def patch(self, request, draft_id):
        draft = _get_owned_draft_or_404(request.user, draft_id)
        if draft is None:
            return error_response(
                message="Draft not found.",
                errors={"code": "DRAFT_NOT_FOUND"},
                status_code=status.HTTP_404_NOT_FOUND,
            )

        serializer = EmailDraftWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        try:
            updated = update_draft(
                user=request.user,
                draft=draft,
                validated_data=serializer.validated_data,
            )
        except EmailServiceError as exc:
            return _email_error_response(exc)

        return success_response(
            data={"draft": EmailDraftSerializer(updated).data},
            message="Draft saved successfully.",
        )

    @extend_schema(
        tags=["Email Workspace"],
        summary="Delete a local email draft and its attachments",
        responses={
            200: StandardEnvelopeSerializer,
            404: OpenApiResponse(description="Draft not found"),
        },
    )
    def delete(self, request, draft_id):
        draft = _get_owned_draft_or_404(request.user, draft_id)
        if draft is None:
            return error_response(
                message="Draft not found.",
                errors={"code": "DRAFT_NOT_FOUND"},
                status_code=status.HTTP_404_NOT_FOUND,
            )

        try:
            delete_draft(user=request.user, draft=draft)
        except EmailServiceError as exc:
            return _email_error_response(exc)

        return success_response(
            data={"deleted_id": str(draft_id)},
            message="Draft deleted successfully.",
        )


@method_decorator(never_cache, name="dispatch")
class EmailDraftAttachmentUploadView(APIView):
    """Upload a validated attachment file to an authenticated user's local draft."""

    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]
    parser_classes = [MultiPartParser, FormParser]

    @extend_schema(
        tags=["Email Workspace"],
        summary="Upload a local attachment to a draft",
        request=AttachmentUploadSerializer,
        responses={
            201: StandardEnvelopeSerializer,
            400: OpenApiResponse(description="Invalid file type or size"),
            404: OpenApiResponse(description="Draft not found"),
        },
    )
    def post(self, request, draft_id):
        draft = _get_owned_draft_or_404(request.user, draft_id)
        if draft is None:
            return error_response(
                message="Draft not found.",
                errors={"code": "DRAFT_NOT_FOUND"},
                status_code=status.HTTP_404_NOT_FOUND,
            )

        uploaded_file = request.FILES.get("file")
        try:
            attachment = attach_file_to_draft(
                user=request.user,
                draft=draft,
                uploaded_file=uploaded_file,
            )
        except EmailServiceError as exc:
            return _email_error_response(exc)

        return success_response(
            data={"attachment": EmailAttachmentSerializer(attachment).data},
            message="Attachment uploaded successfully.",
            status_code=status.HTTP_201_CREATED,
        )


@method_decorator(never_cache, name="dispatch")
class EmailAttachmentDeleteView(APIView):
    """Delete an attachment belonging strictly to the authenticated user."""

    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]

    @extend_schema(
        tags=["Email Workspace"],
        summary="Remove an attachment from a local draft",
        responses={
            200: StandardEnvelopeSerializer,
            404: OpenApiResponse(description="Attachment not found"),
        },
    )
    def delete(self, request, attachment_id):
        attachment = (
            EmailAttachment.objects.select_related("draft")
            .filter(id=attachment_id, user=request.user)
            .first()
        )
        if attachment is None:
            return error_response(
                message="Attachment not found.",
                errors={"code": "ATTACHMENT_NOT_FOUND"},
                status_code=status.HTTP_404_NOT_FOUND,
            )

        try:
            delete_user_attachment(user=request.user, attachment=attachment)
        except EmailServiceError as exc:
            return _email_error_response(exc)

        return success_response(
            data={"deleted_id": str(attachment_id)},
            message="Attachment removed successfully.",
        )


@method_decorator(never_cache, name="dispatch")
class EmailAttachmentDownloadView(APIView):
    """Stream an authenticated owner's private attachment safely with nosniff."""

    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]

    @extend_schema(
        tags=["Email Workspace"],
        summary="Download an authenticated user's draft attachment",
        responses={
            200: OpenApiResponse(description="Binary file download stream"),
            404: OpenApiResponse(description="Attachment not found"),
        },
    )
    def get(self, request, attachment_id):
        attachment = (
            EmailAttachment.objects.select_related("draft")
            .filter(id=attachment_id, user=request.user)
            .first()
        )
        if attachment is None:
            return error_response(
                message="Attachment not found.",
                errors={"code": "ATTACHMENT_NOT_FOUND"},
                status_code=status.HTTP_404_NOT_FOUND,
            )

        try:
            file_handle, content_type, display_name = open_user_attachment(
                user=request.user,
                attachment=attachment,
            )
        except EmailServiceError as exc:
            return _email_error_response(exc)

        encoded_name = urllib.parse.quote(display_name)
        response = FileResponse(file_handle, content_type=content_type)
        response["Content-Disposition"] = (
            f"attachment; filename=\"{display_name}\"; filename*=UTF-8''{encoded_name}"
        )
        response["X-Content-Type-Options"] = "nosniff"
        response["Cache-Control"] = "private, no-store, max-age=0"
        return response


@method_decorator(never_cache, name="dispatch")
class EmailSearchView(APIView):
    """Dedicated search endpoint across user's local drafts (subject, recipients, content)."""

    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]

    @extend_schema(
        tags=["Email Workspace"],
        summary="Search local email drafts by subject, recipient, or body content",
        parameters=[
            OpenApiParameter(name="q", type=str, description="Search term"),
            OpenApiParameter(name="status", type=str, description="all | draft | ready | archived"),
            OpenApiParameter(name="sort", type=str, description="Sort order"),
        ],
        responses={200: StandardEnvelopeSerializer},
    )
    def get(self, request):
        qs = get_user_drafts_queryset(
            request.user,
            query=request.query_params.get("q", ""),
            status_filter=request.query_params.get("status", ""),
            starred=_parse_optional_bool(request.query_params.get("starred")),
            has_attachments=_parse_optional_bool(request.query_params.get("has_attachments")),
            sort=request.query_params.get("sort", "updated_desc"),
        )
        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        serializer = EmailDraftSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)
