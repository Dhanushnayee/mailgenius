"""DRF API views for Phase 15 Read-Only Gmail Inbox, Threads, Labels, Drafts & Sync.

Security & isolation guarantees:
- All endpoints require verified active authentication (`IsVerifiedActiveUser`).
- All mailbox reads verify active `GoogleAccountConnection` ownership AND `gmail.readonly` scope.
- Strictly read-only mailbox operations: zero send, reply, forward, draft-write, or label-modify endpoints.
- Standardized JSON envelopes via `success_response` / `error_response`.
- Scoped rate limits via `GmailReadThrottle` and `GmailSyncThrottle`.
"""

from __future__ import annotations

from django.conf import settings
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.views import APIView

from apps.accounts.permissions import IsVerifiedActiveUser
from apps.gmail.exceptions import GmailIntegrationError
from apps.gmail.helpers import validate_selective_sync_config
from apps.gmail.models import GmailLabel
from apps.gmail.serializers import (
    GmailLabelItemSerializer,
    GmailMessageDetailSerializer,
    GmailMessageSummarySerializer,
    GmailSyncStartRequestSerializer,
    GmailSyncStatusSerializer,
)
from apps.gmail.services.draft_sync_service import GmailDraftSyncService
from apps.gmail.services.label_service import GmailLabelService
from apps.gmail.services.message_service import GmailMessageService
from apps.gmail.services.sync_engine import GmailSyncEngine
from apps.gmail.services.thread_service import GmailThreadService
from apps.gmail.tasks import dispatch_gmail_task, incremental_gmail_sync, initial_gmail_sync
from apps.gmail.throttles import GmailReadThrottle, GmailSyncThrottle
from core.responses import error_response, success_response


def _get_client_ip(request) -> str | None:
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()[:64] or None
    return (request.META.get("REMOTE_ADDR") or "").strip()[:64] or None


def _gmail_error_response(exc: GmailIntegrationError):
    return error_response(
        message=exc.message,
        errors={"code": exc.code, "retryable": bool(exc.retryable)},
        status_code=exc.status_code,
    )


class _BaseGmailAPIView(APIView):
    permission_classes = [IsVerifiedActiveUser]
    throttle_classes = [GmailReadThrottle]

    def get_sync_engine(self) -> GmailSyncEngine:
        return GmailSyncEngine()

    def get_message_service(self) -> GmailMessageService:
        return GmailMessageService()

    def get_thread_service(self) -> GmailThreadService:
        return GmailThreadService()

    def get_label_service(self) -> GmailLabelService:
        return GmailLabelService()

    def get_draft_service(self) -> GmailDraftSyncService:
        return GmailDraftSyncService()

    def _require_gmail_connection(self, user):
        return self.get_sync_engine().require_authorized_connection(user)


class GmailInboxView(_BaseGmailAPIView):
    """GET /api/v1/gmail/inbox/ — paginated, searchable, filterable synchronized Gmail messages."""

    @extend_schema(
        tags=["Gmail Inbox (Read-Only)"],
        summary="List synchronized Gmail inbox messages",
        parameters=[
            OpenApiParameter(name="page", type=int, required=False, location=OpenApiParameter.QUERY),
            OpenApiParameter(name="page_size", type=int, required=False, location=OpenApiParameter.QUERY),
            OpenApiParameter(name="q", type=str, required=False, location=OpenApiParameter.QUERY),
            OpenApiParameter(name="label", type=str, required=False, location=OpenApiParameter.QUERY),
            OpenApiParameter(name="sender", type=str, required=False, location=OpenApiParameter.QUERY),
            OpenApiParameter(name="date_from", type=str, required=False, location=OpenApiParameter.QUERY),
            OpenApiParameter(name="date_to", type=str, required=False, location=OpenApiParameter.QUERY),
            OpenApiParameter(name="unread", type=bool, required=False, location=OpenApiParameter.QUERY),
            OpenApiParameter(name="starred", type=bool, required=False, location=OpenApiParameter.QUERY),
            OpenApiParameter(name="important", type=bool, required=False, location=OpenApiParameter.QUERY),
            OpenApiParameter(name="has_attachments", type=bool, required=False, location=OpenApiParameter.QUERY),
            OpenApiParameter(name="sort", type=str, required=False, location=OpenApiParameter.QUERY),
        ],
        responses={
            200: GmailMessageSummarySerializer(many=True),
            403: OpenApiResponse(description="Gmail read-only permission required"),
            412: OpenApiResponse(description="Google account connection required"),
        },
    )
    def get(self, request):
        try:
            connection = self._require_gmail_connection(request.user)
        except GmailIntegrationError as exc:
            return _gmail_error_response(exc)

        qp = request.query_params
        result = self.get_message_service().query_inbox_messages(
            user=request.user,
            connection=connection,
            page=qp.get("page", 1),
            page_size=qp.get("page_size", 20),
            q=qp.get("q", ""),
            label=qp.get("label", ""),
            sender=qp.get("sender", ""),
            date_from=qp.get("date_from", ""),
            date_to=qp.get("date_to", ""),
            unread=qp.get("unread"),
            starred=qp.get("starred"),
            important=qp.get("important"),
            has_attachments=qp.get("has_attachments"),
            sort=qp.get("sort", "newest"),
        )
        return success_response(
            data=result,
            message="Synchronized Gmail inbox messages retrieved.",
            status_code=status.HTTP_200_OK,
        )


class GmailMessageDetailView(_BaseGmailAPIView):
    """GET /api/v1/gmail/messages/<message_id>/ — retrieve a specific synchronized message."""

    @extend_schema(
        tags=["Gmail Inbox (Read-Only)"],
        summary="Get synchronized Gmail message details",
        parameters=[
            OpenApiParameter(
                name="include_body",
                type=bool,
                required=False,
                location=OpenApiParameter.QUERY,
            ),
        ],
        responses={
            200: GmailMessageDetailSerializer,
            404: OpenApiResponse(description="Message not found"),
        },
    )
    def get(self, request, message_id: str):
        try:
            connection = self._require_gmail_connection(request.user)
            msg_svc = self.get_message_service()
            msg = msg_svc.get_user_message(
                user=request.user,
                connection=connection,
                message_identifier=message_id,
            )
        except GmailIntegrationError as exc:
            return _gmail_error_response(exc)

        include_body = str(request.query_params.get("include_body", "true")).lower() != "false"
        label_lookup = {
            lbl.gmail_label_id: {
                "gmail_label_id": lbl.gmail_label_id,
                "name": lbl.name,
                "label_type": lbl.label_type,
                "color_background": lbl.color_background,
                "color_text": lbl.color_text,
            }
            for lbl in GmailLabel.objects.filter(
                user=request.user,
                google_connection=connection,
                is_deleted=False,
            )
        }
        return success_response(
            data={
                "message": msg_svc.serialize_message_detail(
                    msg,
                    include_body=include_body,
                    label_lookup=label_lookup,
                )
            },
            message="Gmail message retrieved.",
            status_code=status.HTTP_200_OK,
        )


class GmailMessageBodyView(_BaseGmailAPIView):
    """GET /api/v1/gmail/messages/<message_id>/body/ — retrieve sanitized message body separately."""

    @extend_schema(
        tags=["Gmail Inbox (Read-Only)"],
        summary="Get sanitized Gmail message body",
        responses={200: OpenApiResponse(description="Sanitized message text and HTML body")},
    )
    def get(self, request, message_id: str):
        try:
            connection = self._require_gmail_connection(request.user)
            msg_svc = self.get_message_service()
            msg = msg_svc.get_user_message(
                user=request.user,
                connection=connection,
                message_identifier=message_id,
            )
        except GmailIntegrationError as exc:
            return _gmail_error_response(exc)

        return success_response(
            data=msg_svc.serialize_message_body(msg),
            message="Sanitized Gmail message body retrieved.",
            status_code=status.HTTP_200_OK,
        )


class GmailThreadsListView(_BaseGmailAPIView):
    """GET /api/v1/gmail/threads/ — list paginated synchronized Gmail conversation threads."""

    @extend_schema(
        tags=["Gmail Inbox (Read-Only)"],
        summary="List synchronized Gmail conversation threads",
        responses={200: OpenApiResponse(description="Paginated list of Gmail threads")},
    )
    def get(self, request):
        try:
            connection = self._require_gmail_connection(request.user)
        except GmailIntegrationError as exc:
            return _gmail_error_response(exc)

        qp = request.query_params
        result = self.get_thread_service().list_threads(
            user=request.user,
            connection=connection,
            page=qp.get("page", 1),
            page_size=qp.get("page_size", 20),
            label=qp.get("label", ""),
            unread=qp.get("unread"),
        )
        return success_response(
            data=result,
            message="Synchronized Gmail threads retrieved.",
            status_code=status.HTTP_200_OK,
        )


class GmailThreadDetailView(_BaseGmailAPIView):
    """GET /api/v1/gmail/threads/<thread_id>/ — retrieve conversation thread and ordered messages."""

    @extend_schema(
        tags=["Gmail Inbox (Read-Only)"],
        summary="Get Gmail conversation thread details and messages",
        responses={
            200: OpenApiResponse(description="Conversation thread with chronological messages"),
            404: OpenApiResponse(description="Thread not found"),
        },
    )
    def get(self, request, thread_id: str):
        try:
            connection = self._require_gmail_connection(request.user)
            qp = request.query_params
            data = self.get_thread_service().get_thread_detail(
                user=request.user,
                connection=connection,
                thread_identifier=thread_id,
                page=qp.get("page", 1),
                page_size=qp.get("page_size", 25),
            )
        except GmailIntegrationError as exc:
            return _gmail_error_response(exc)

        return success_response(
            data={"thread": data},
            message="Gmail conversation thread retrieved.",
            status_code=status.HTTP_200_OK,
        )


class GmailLabelsListView(_BaseGmailAPIView):
    """GET /api/v1/gmail/labels/ — list synchronized system and user-created Gmail labels."""

    @extend_schema(
        tags=["Gmail Inbox (Read-Only)"],
        summary="List synchronized Gmail labels",
        responses={200: GmailLabelItemSerializer(many=True)},
    )
    def get(self, request):
        try:
            connection = self._require_gmail_connection(request.user)
        except GmailIntegrationError as exc:
            return _gmail_error_response(exc)

        labels = self.get_label_service().list_user_labels(
            user=request.user,
            connection=connection,
        )
        return success_response(
            data={"items": labels, "total_count": len(labels)},
            message="Synchronized Gmail labels retrieved.",
            status_code=status.HTTP_200_OK,
        )


class GmailLabelMessagesView(_BaseGmailAPIView):
    """GET /api/v1/gmail/labels/<label_id>/messages/ — list messages carrying a specific label."""

    @extend_schema(
        tags=["Gmail Inbox (Read-Only)"],
        summary="List synchronized Gmail messages for a specific label",
        responses={200: GmailMessageSummarySerializer(many=True)},
    )
    def get(self, request, label_id: str):
        try:
            connection = self._require_gmail_connection(request.user)
        except GmailIntegrationError as exc:
            return _gmail_error_response(exc)

        qp = request.query_params
        result = self.get_message_service().query_inbox_messages(
            user=request.user,
            connection=connection,
            page=qp.get("page", 1),
            page_size=qp.get("page_size", 20),
            q=qp.get("q", ""),
            label=label_id,
            sender=qp.get("sender", ""),
            date_from=qp.get("date_from", ""),
            date_to=qp.get("date_to", ""),
            unread=qp.get("unread"),
            starred=qp.get("starred"),
            sort=qp.get("sort", "newest"),
        )
        return success_response(
            data=result,
            message="Label messages retrieved.",
            status_code=status.HTTP_200_OK,
        )


class GmailDraftsListView(_BaseGmailAPIView):
    """GET /api/v1/gmail/drafts/ — read-only list of synchronized Gmail drafts."""

    @extend_schema(
        tags=["Gmail Inbox (Read-Only)"],
        summary="List read-only synchronized Gmail drafts",
        responses={200: OpenApiResponse(description="Paginated read-only Gmail drafts")},
    )
    def get(self, request):
        try:
            connection = self._require_gmail_connection(request.user)
        except GmailIntegrationError as exc:
            return _gmail_error_response(exc)

        qp = request.query_params
        include_deleted = str(qp.get("include_deleted", "false")).lower() in {"true", "1", "yes"}
        result = self.get_draft_service().list_drafts(
            user=request.user,
            connection=connection,
            page=qp.get("page", 1),
            page_size=qp.get("page_size", 20),
            q=qp.get("q", ""),
            include_deleted=include_deleted,
        )
        return success_response(
            data=result,
            message="Synchronized Gmail drafts retrieved.",
            status_code=status.HTTP_200_OK,
        )


class GmailDraftDetailView(_BaseGmailAPIView):
    """GET /api/v1/gmail/drafts/<draft_id>/ — read-only detail of a synchronized Gmail draft."""

    @extend_schema(
        tags=["Gmail Inbox (Read-Only)"],
        summary="Get read-only synchronized Gmail draft details",
        responses={
            200: OpenApiResponse(description="Read-only Gmail draft details"),
            404: OpenApiResponse(description="Gmail draft not found"),
        },
    )
    def get(self, request, draft_id: str):
        try:
            connection = self._require_gmail_connection(request.user)
            draft = self.get_draft_service().get_draft_detail(
                user=request.user,
                connection=connection,
                draft_identifier=draft_id,
            )
        except GmailIntegrationError as exc:
            return _gmail_error_response(exc)

        return success_response(
            data={"draft": draft},
            message="Synchronized Gmail draft retrieved.",
            status_code=status.HTTP_200_OK,
        )


class GmailSyncStatusView(_BaseGmailAPIView):
    """GET /api/v1/gmail/sync/status/ — return honest connection & synchronization status."""

    @extend_schema(
        tags=["Gmail Synchronization"],
        summary="Get Gmail synchronization status",
        responses={200: GmailSyncStatusSerializer},
    )
    def get(self, request):
        payload = self.get_sync_engine().build_sync_status_payload(request.user)
        return success_response(
            data=payload,
            message="Gmail synchronization status retrieved.",
            status_code=status.HTTP_200_OK,
        )


class GmailSyncStartView(_BaseGmailAPIView):
    """POST /api/v1/gmail/sync/start/ — start controlled selective initial Gmail sync."""

    throttle_classes = [GmailSyncThrottle]

    @extend_schema(
        tags=["Gmail Synchronization"],
        summary="Start selective initial Gmail synchronization",
        request=GmailSyncStartRequestSerializer,
        responses={
            202: GmailSyncStatusSerializer,
            403: OpenApiResponse(description="Gmail read-only permission required"),
            409: OpenApiResponse(description="Synchronization already in progress"),
            412: OpenApiResponse(description="Google account connection required"),
        },
    )
    def post(self, request):
        from apps.billing.services.entitlement_service import EntitlementService

        EntitlementService().enforce_feature_if_plans_seeded(request.user, "gmail_integration")
        if not bool(getattr(settings, "GMAIL_SYNC_ENABLED", True)):
            return error_response(
                message="Gmail synchronization is currently disabled on this server.",
                errors={"code": "gmail_sync_disabled"},
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        serializer = GmailSyncStartRequestSerializer(data=request.data or {})
        serializer.is_valid(raise_exception=True)

        engine = self.get_sync_engine()
        try:
            engine.require_authorized_connection(request.user)
            validated_cfg = validate_selective_sync_config(
                serializer.validated_data,
                default_window_days=getattr(settings, "GMAIL_SYNC_DEFAULT_WINDOW_DAYS", 30),
                default_max_messages=getattr(settings, "GMAIL_SYNC_DEFAULT_MAX_MESSAGES", 100),
                max_messages_limit=getattr(settings, "GMAIL_SYNC_MAX_MESSAGES_LIMIT", 500),
            )
            dispatch_result = dispatch_gmail_task(
                initial_gmail_sync,
                user_id=request.user.id,
                task_name="initial_gmail_sync",
                sync_config=validated_cfg,
                triggered_by="user",
                ip_address=_get_client_ip(request),
            )
        except ValueError as exc:
            return error_response(
                message=str(exc),
                errors={"code": "invalid_sync_config"},
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        except GmailIntegrationError as exc:
            return _gmail_error_response(exc)

        status_payload = engine.build_sync_status_payload(request.user)
        return success_response(
            data={**status_payload, "dispatch": {"mode": dispatch_result["mode"]}},
            message="Gmail synchronization started.",
            status_code=(
                status.HTTP_200_OK
                if dispatch_result["mode"] == "sync"
                else status.HTTP_202_ACCEPTED
            ),
        )


class GmailSyncRefreshView(_BaseGmailAPIView):
    """POST /api/v1/gmail/sync/refresh/ — trigger incremental Gmail sync (or initial if needed)."""

    throttle_classes = [GmailSyncThrottle]

    @extend_schema(
        tags=["Gmail Synchronization"],
        summary="Refresh Gmail synchronization incrementally",
        request=None,
        responses={202: GmailSyncStatusSerializer},
    )
    def post(self, request):
        if not bool(getattr(settings, "GMAIL_SYNC_ENABLED", True)):
            return error_response(
                message="Gmail synchronization is currently disabled on this server.",
                errors={"code": "gmail_sync_disabled"},
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        engine = self.get_sync_engine()
        try:
            engine.require_authorized_connection(request.user)
            dispatch_result = dispatch_gmail_task(
                incremental_gmail_sync,
                user_id=request.user.id,
                task_name="incremental_gmail_sync",
                triggered_by="user",
                ip_address=_get_client_ip(request),
            )
        except GmailIntegrationError as exc:
            return _gmail_error_response(exc)

        status_payload = engine.build_sync_status_payload(request.user)
        return success_response(
            data={**status_payload, "dispatch": {"mode": dispatch_result["mode"]}},
            message="Gmail synchronization refresh triggered.",
            status_code=(
                status.HTTP_200_OK
                if dispatch_result["mode"] == "sync"
                else status.HTTP_202_ACCEPTED
            ),
        )


class GmailSyncPauseView(_BaseGmailAPIView):
    """POST /api/v1/gmail/sync/pause/ — pause automatic Gmail synchronization."""

    throttle_classes = [GmailSyncThrottle]

    @extend_schema(
        tags=["Gmail Synchronization"],
        summary="Pause automatic Gmail synchronization",
        request=None,
        responses={200: GmailSyncStatusSerializer},
    )
    def post(self, request):
        engine = self.get_sync_engine()
        try:
            payload = engine.pause_sync(
                user=request.user,
                ip_address=_get_client_ip(request),
            )
        except GmailIntegrationError as exc:
            return _gmail_error_response(exc)

        return success_response(
            data=payload,
            message="Gmail automatic synchronization paused.",
            status_code=status.HTTP_200_OK,
        )


class GmailSyncResumeView(_BaseGmailAPIView):
    """POST /api/v1/gmail/sync/resume/ — resume automatic Gmail synchronization."""

    throttle_classes = [GmailSyncThrottle]

    @extend_schema(
        tags=["Gmail Synchronization"],
        summary="Resume automatic Gmail synchronization",
        request=None,
        responses={200: GmailSyncStatusSerializer},
    )
    def post(self, request):
        engine = self.get_sync_engine()
        try:
            payload = engine.resume_sync(
                user=request.user,
                ip_address=_get_client_ip(request),
            )
        except GmailIntegrationError as exc:
            return _gmail_error_response(exc)

        return success_response(
            data=payload,
            message="Gmail automatic synchronization resumed.",
            status_code=status.HTTP_200_OK,
        )


class GmailSyncHistoryView(_BaseGmailAPIView):
    """GET /api/v1/gmail/sync/history/ — inspect recent synchronization runs for this account."""

    @extend_schema(
        tags=["Gmail Synchronization"],
        summary="Get Gmail synchronization run history",
        responses={200: OpenApiResponse(description="Recent Gmail synchronization runs")},
    )
    def get(self, request):
        limit_raw = request.query_params.get("limit", 20)
        try:
            limit = int(limit_raw)
        except (TypeError, ValueError):
            limit = 20
        runs = self.get_sync_engine().list_sync_history(user=request.user, limit=limit)
        return success_response(
            data={"items": runs, "total_count": len(runs)},
            message="Gmail synchronization history retrieved.",
            status_code=status.HTTP_200_OK,
        )


class GmailProfileView(_BaseGmailAPIView):
    """GET /api/v1/gmail/profile/ — minimum Gmail profile metadata required by the UI."""

    @extend_schema(
        tags=["Gmail Inbox (Read-Only)"],
        summary="Get Gmail mailbox profile summary",
        responses={200: OpenApiResponse(description="Minimal Gmail profile metadata")},
    )
    def get(self, request):
        try:
            profile = self.get_sync_engine().get_gmail_profile_metadata(user=request.user)
        except GmailIntegrationError as exc:
            return _gmail_error_response(exc)

        return success_response(
            data={"profile": profile},
            message="Gmail profile metadata retrieved.",
            status_code=status.HTTP_200_OK,
        )
