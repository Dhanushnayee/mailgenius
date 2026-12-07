"""DRF API views for Phase 16 Real Gmail Sending, Outgoing Attachments & Sent History.

All endpoints enforce:
- Authentication (`IsVerifiedActiveUser` via CookieJWTAuthentication)
- CSRF verification on unsafe HTTP methods (`POST`, `DELETE`)
- Strict per-user ownership isolation
- Scoped rate limiting (`gmail_send`, `gmail_send_preview`, `gmail_attachment`, `gmail_read`)
- Standardized JSON envelopes via `core.responses`
- Zero token, secret, raw MIME, or full body leakage in errors or logs
"""

from __future__ import annotations

from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.views import APIView

from apps.accounts.permissions import IsVerifiedActiveUser
from apps.gmail.constants import EmailSendStatus
from apps.gmail.exceptions import GmailIntegrationError
from apps.gmail.send_serializers import (
    GmailOutgoingAttachmentSerializer,
    GmailOutgoingAttachmentUploadSerializer,
    GmailSendPreviewRequestSerializer,
    GmailSendRequestSerializer,
    GmailSentHistoryQuerySerializer,
)
from apps.gmail.services.attachment_service import GmailAttachmentService
from apps.gmail.services.send_service import GmailSendService
from apps.gmail.throttles import (
    GmailAttachmentThrottle,
    GmailReadThrottle,
    GmailSendPreviewThrottle,
    GmailSendThrottle,
)
from core.responses import error_response, success_response


def _client_ip(request) -> str | None:
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()[:64] or None
    return (request.META.get("REMOTE_ADDR") or "").strip()[:64] or None


def _user_agent(request) -> str:
    return (request.META.get("HTTP_USER_AGENT") or "")[:512]


def _gmail_error_response(exc: GmailIntegrationError):
    errors: dict = {"code": exc.code}
    field_errors = getattr(exc, "field_errors", None)
    if field_errors:
        errors.update(field_errors)
    retry_after = getattr(exc, "retry_after", None)
    if retry_after is not None:
        errors["retry_after"] = retry_after
    attempt_data = getattr(exc, "attempt_data", None)
    if attempt_data is not None:
        errors["attempt"] = attempt_data
    return error_response(
        message=exc.message,
        errors=errors,
        status_code=exc.status_code,
    )


class GmailSendReadinessView(APIView):
    """GET /api/v1/gmail/send/readiness/ — check Gmail send permission status & limits."""

    permission_classes = [IsVerifiedActiveUser]
    throttle_classes = [GmailReadThrottle]

    def get_send_service(self):
        return GmailSendService()

    @extend_schema(
        tags=["Gmail — Sending (Phase 16)"],
        summary="Get Gmail sending readiness and limits",
        responses={200: OpenApiResponse(description="Safe Gmail send readiness and limits payload")},
    )
    def get(self, request):
        data = self.get_send_service().get_send_readiness(request.user)
        return success_response(
            data=data,
            message="Gmail send readiness retrieved.",
            status_code=status.HTTP_200_OK,
        )


class GmailSendPreviewView(APIView):
    """POST /api/v1/gmail/send/preview/ — validate & preview an email prior to user confirmation."""

    permission_classes = [IsVerifiedActiveUser]
    throttle_classes = [GmailSendPreviewThrottle]

    def get_send_service(self):
        return GmailSendService()

    @extend_schema(
        tags=["Gmail — Sending (Phase 16)"],
        summary="Preview and validate an outgoing Gmail message",
        description=(
            "Validates recipients, cross-field duplicates, sanitized HTML/plain-text body, "
            "owned attachments, and estimated MIME/base64 size without sending or modifying data."
        ),
        request=GmailSendPreviewRequestSerializer,
        responses={
            200: OpenApiResponse(description="Validated email preview"),
            400: OpenApiResponse(description="Validation error"),
            404: OpenApiResponse(description="Draft or attachment not found"),
        },
    )
    def post(self, request):
        serializer = GmailSendPreviewRequestSerializer(data=request.data or {})
        serializer.is_valid(raise_exception=True)
        try:
            payload = self.get_send_service().preview_message(
                user=request.user,
                data=serializer.validated_data,
            )
        except GmailIntegrationError as exc:
            return _gmail_error_response(exc)

        return success_response(
            data=payload,
            message="Email preview validated successfully.",
            status_code=status.HTTP_200_OK,
        )


class GmailSendView(APIView):
    """POST /api/v1/gmail/send/ — idempotently send an email via user's connected Gmail account."""

    permission_classes = [IsVerifiedActiveUser]
    throttle_classes = [GmailSendThrottle]

    def get_send_service(self):
        return GmailSendService()

    @extend_schema(
        tags=["Gmail — Sending (Phase 16)"],
        summary="Send an email via Gmail API",
        description=(
            "Builds an RFC 5322 / MIME UTF-8 email server-side and submits it via the "
            "authenticated user's connected Gmail account (`gmail.send` scope required). "
            "Requires a unique `idempotency_key` to prevent duplicate sends. "
            "On ambiguous network timeouts, records status `unknown` and NEVER auto-resends."
        ),
        request=GmailSendRequestSerializer,
        responses={
            200: OpenApiResponse(description="Email accepted by Gmail (or idempotent replay)"),
            202: OpenApiResponse(description="Send outcome uncertain; safe reconciliation available"),
            400: OpenApiResponse(description="Validation error or sender spoofing rejected"),
            401: OpenApiResponse(description="Google authorization expired or revoked"),
            403: OpenApiResponse(description="Incremental gmail.send scope required"),
            404: OpenApiResponse(description="Draft or attachment not found"),
            409: OpenApiResponse(description="Draft changed concurrently before send"),
            412: OpenApiResponse(description="No active Google account connected"),
            429: OpenApiResponse(description="Gmail sending quota or rate limit reached"),
            502: OpenApiResponse(description="Upstream Gmail error"),
            503: OpenApiResponse(description="Gmail sending disabled"),
        },
    )
    def post(self, request):
        from apps.billing.services.entitlement_service import EntitlementService

        EntitlementService().enforce_feature_if_plans_seeded(request.user, "gmail_integration")
        serializer = GmailSendRequestSerializer(data=request.data or {})
        serializer.is_valid(raise_exception=True)
        try:
            attempt_data = self.get_send_service().send_message(
                user=request.user,
                data=serializer.validated_data,
                ip_address=_client_ip(request),
                user_agent=_user_agent(request),
            )
        except GmailIntegrationError as exc:
            return _gmail_error_response(exc)

        attempt_status = attempt_data.get("status")
        if attempt_status == EmailSendStatus.SENT:
            msg = (
                "Duplicate request ignored; returning confirmed Gmail send result."
                if attempt_data.get("idempotent_replay")
                else "Email accepted by Gmail successfully."
            )
            return success_response(
                data={"attempt": attempt_data, "idempotent_replay": attempt_data["idempotent_replay"]},
                message=msg,
                status_code=status.HTTP_200_OK,
            )

        if attempt_status in {EmailSendStatus.UNKNOWN, EmailSendStatus.PENDING_CONFIRMATION}:
            return success_response(
                data={"attempt": attempt_data, "idempotent_replay": attempt_data["idempotent_replay"]},
                message=(
                    "The send outcome is uncertain because Gmail did not return a timely confirmation. "
                    "MailGenius AI did not retry automatically to prevent duplicate emails."
                ),
                status_code=status.HTTP_202_ACCEPTED,
            )

        if attempt_status in {EmailSendStatus.QUEUED, EmailSendStatus.SENDING}:
            return success_response(
                data={"attempt": attempt_data, "idempotent_replay": attempt_data["idempotent_replay"]},
                message="This email send request is currently in progress.",
                status_code=status.HTTP_202_ACCEPTED,
            )

        return error_response(
            message=attempt_data.get("error_message") or "Email sending did not complete.",
            errors={
                "code": attempt_data.get("error_code") or "gmail_send_failed",
                "attempt": attempt_data,
            },
            status_code=status.HTTP_400_BAD_REQUEST,
        )


class GmailSendStatusView(APIView):
    """GET /api/v1/gmail/send/status/<attempt_id>/ — retrieve status of an owned send attempt."""

    permission_classes = [IsVerifiedActiveUser]
    throttle_classes = [GmailReadThrottle]

    def get_send_service(self):
        return GmailSendService()

    @extend_schema(
        tags=["Gmail — Sending (Phase 16)"],
        summary="Get status of a Gmail send attempt",
        responses={
            200: OpenApiResponse(description="Send attempt metadata and honest status"),
            404: OpenApiResponse(description="Send attempt not found"),
        },
    )
    def get(self, request, attempt_id):
        try:
            attempt_data = self.get_send_service().get_send_status(
                user=request.user,
                attempt_id=attempt_id,
            )
        except GmailIntegrationError as exc:
            return _gmail_error_response(exc)

        return success_response(
            data={"attempt": attempt_data},
            message="Send attempt status retrieved.",
            status_code=status.HTTP_200_OK,
        )


class GmailSendReconcileView(APIView):
    """POST /api/v1/gmail/send/reconcile/<attempt_id>/ — safe read-only reconciliation check."""

    permission_classes = [IsVerifiedActiveUser]
    throttle_classes = [GmailReadThrottle]

    def get_send_service(self):
        return GmailSendService()

    @extend_schema(
        tags=["Gmail — Sending (Phase 16)"],
        summary="Safely reconcile an uncertain send attempt (read-only)",
        description=(
            "Performs a strictly read-only check against synchronized records and, if `gmail.readonly` "
            "is granted, searches Gmail by RFC `Message-ID`. Never submits a second send request."
        ),
        request=None,
        responses={
            200: OpenApiResponse(description="Reconciliation result"),
            404: OpenApiResponse(description="Send attempt not found"),
        },
    )
    def post(self, request, attempt_id):
        try:
            result = self.get_send_service().reconcile_send_attempt(
                user=request.user,
                attempt_id=attempt_id,
                ip_address=_client_ip(request),
                user_agent=_user_agent(request),
            )
        except GmailIntegrationError as exc:
            return _gmail_error_response(exc)

        return success_response(
            data=result,
            message=result.get("message") or "Reconciliation check completed.",
            status_code=status.HTTP_200_OK,
        )


class GmailAttachmentUploadView(APIView):
    """POST /api/v1/gmail/attachments/upload/ — securely upload a private outgoing attachment."""

    permission_classes = [IsVerifiedActiveUser]
    throttle_classes = [GmailAttachmentThrottle]
    parser_classes = [MultiPartParser, FormParser]

    def get_attachment_service(self):
        return GmailAttachmentService()

    @extend_schema(
        tags=["Gmail — Attachments (Phase 16)"],
        summary="Upload an outgoing Gmail attachment",
        request=GmailOutgoingAttachmentUploadSerializer,
        responses={
            201: GmailOutgoingAttachmentSerializer,
            400: OpenApiResponse(description="Invalid file type, signature, filename, or size"),
            404: OpenApiResponse(description="Referenced draft not found"),
        },
    )
    def post(self, request):
        serializer = GmailOutgoingAttachmentUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        svc = self.get_attachment_service()
        try:
            attachment = svc.upload_attachment(
                user=request.user,
                uploaded_file=serializer.validated_data["file"],
                draft_id=serializer.validated_data.get("draft_id"),
                ip_address=_client_ip(request),
                user_agent=_user_agent(request),
            )
        except GmailIntegrationError as exc:
            return _gmail_error_response(exc)

        return success_response(
            data={"attachment": svc.serialize_attachment(attachment)},
            message="Attachment uploaded securely.",
            status_code=status.HTTP_201_CREATED,
        )


class GmailAttachmentDetailView(APIView):
    """GET/DELETE /api/v1/gmail/attachments/<attachment_id>/ — inspect or remove an owned attachment."""

    permission_classes = [IsVerifiedActiveUser]
    throttle_classes = [GmailAttachmentThrottle]

    def get_attachment_service(self):
        return GmailAttachmentService()

    @extend_schema(
        tags=["Gmail — Attachments (Phase 16)"],
        summary="Get outgoing attachment metadata",
        responses={
            200: GmailOutgoingAttachmentSerializer,
            404: OpenApiResponse(description="Attachment not found"),
        },
    )
    def get(self, request, attachment_id):
        svc = self.get_attachment_service()
        try:
            attachment = svc.get_owned_attachment(user=request.user, attachment_id=attachment_id)
        except GmailIntegrationError as exc:
            return _gmail_error_response(exc)

        return success_response(
            data={"attachment": svc.serialize_attachment(attachment)},
            message="Attachment metadata retrieved.",
            status_code=status.HTTP_200_OK,
        )

    @extend_schema(
        tags=["Gmail — Attachments (Phase 16)"],
        summary="Delete an owned outgoing attachment",
        responses={
            200: OpenApiResponse(description="Attachment deleted"),
            404: OpenApiResponse(description="Attachment not found"),
            409: OpenApiResponse(description="Attachment currently attached to an in-flight send"),
        },
    )
    def delete(self, request, attachment_id):
        svc = self.get_attachment_service()
        try:
            outcome = svc.delete_owned_attachment(
                user=request.user,
                attachment_id=attachment_id,
                ip_address=_client_ip(request),
                user_agent=_user_agent(request),
            )
        except GmailIntegrationError as exc:
            return _gmail_error_response(exc)

        return success_response(
            data=outcome,
            message="Attachment removed.",
            status_code=status.HTTP_200_OK,
        )


class GmailSentHistoryListView(APIView):
    """GET /api/v1/gmail/sent/ — paginated list of user's Gmail send attempts."""

    permission_classes = [IsVerifiedActiveUser]
    throttle_classes = [GmailReadThrottle]

    def get_send_service(self):
        return GmailSendService()

    @extend_schema(
        tags=["Gmail — Sent History (Phase 16)"],
        summary="List sent email history and send attempts",
        parameters=[
            OpenApiParameter(name="q", type=str, required=False, location=OpenApiParameter.QUERY),
            OpenApiParameter(name="status", type=str, required=False, location=OpenApiParameter.QUERY),
            OpenApiParameter(name="date_from", type=str, required=False, location=OpenApiParameter.QUERY),
            OpenApiParameter(name="date_to", type=str, required=False, location=OpenApiParameter.QUERY),
            OpenApiParameter(name="page", type=int, required=False, location=OpenApiParameter.QUERY),
            OpenApiParameter(name="page_size", type=int, required=False, location=OpenApiParameter.QUERY),
        ],
        responses={200: OpenApiResponse(description="Paginated sent email history")},
    )
    def get(self, request):
        query_ser = GmailSentHistoryQuerySerializer(data=request.query_params)
        query_ser.is_valid(raise_exception=True)
        qdata = query_ser.validated_data
        payload = self.get_send_service().list_sent_history(
            user=request.user,
            q=qdata.get("q", ""),
            status_filter=qdata.get("status", "all"),
            date_from=qdata.get("date_from", ""),
            date_to=qdata.get("date_to", ""),
            page=qdata.get("page", 1),
            page_size=qdata.get("page_size", 20),
        )
        return success_response(
            data=payload,
            message="Sent email history retrieved.",
            status_code=status.HTTP_200_OK,
        )


class GmailSentHistorySearchView(GmailSentHistoryListView):
    """GET /api/v1/gmail/sent/search/ — dedicated search & filter endpoint for sent history."""

    @extend_schema(
        tags=["Gmail — Sent History (Phase 16)"],
        summary="Search sent email history",
        parameters=[
            OpenApiParameter(name="q", type=str, required=False, location=OpenApiParameter.QUERY),
            OpenApiParameter(name="status", type=str, required=False, location=OpenApiParameter.QUERY),
            OpenApiParameter(name="date_from", type=str, required=False, location=OpenApiParameter.QUERY),
            OpenApiParameter(name="date_to", type=str, required=False, location=OpenApiParameter.QUERY),
            OpenApiParameter(name="page", type=int, required=False, location=OpenApiParameter.QUERY),
            OpenApiParameter(name="page_size", type=int, required=False, location=OpenApiParameter.QUERY),
        ],
        responses={200: OpenApiResponse(description="Filtered sent email history")},
    )
    def get(self, request):
        return super().get(request)


class GmailSentHistoryDetailView(APIView):
    """GET /api/v1/gmail/sent/<attempt_id>/ — detailed metadata for an owned sent email record."""

    permission_classes = [IsVerifiedActiveUser]
    throttle_classes = [GmailReadThrottle]

    def get_send_service(self):
        return GmailSendService()

    @extend_schema(
        tags=["Gmail — Sent History (Phase 16)"],
        summary="Get sent email attempt detail",
        responses={
            200: OpenApiResponse(description="Detailed sent email metadata (owner-only BCC)"),
            404: OpenApiResponse(description="Sent email record not found"),
        },
    )
    def get(self, request, attempt_id):
        try:
            detail = self.get_send_service().get_sent_detail(
                user=request.user,
                attempt_id=attempt_id,
            )
        except GmailIntegrationError as exc:
            return _gmail_error_response(exc)

        return success_response(
            data={"attempt": detail},
            message="Sent email details retrieved.",
            status_code=status.HTTP_200_OK,
        )
