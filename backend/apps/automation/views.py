"""DRF API views for Phase 18: Scheduled Emails, Follow-ups & Controlled Automations.

Security:
- Requires `CookieJWTAuthentication` + `IsVerifiedActiveUser` on every endpoint.
- Applies `Cache-Control: no-store` headers on every response.
- Strict owner-scoped lookup (`404` for cross-user access).
- Scoped per-user rate throttling on write, AI, and manual execution endpoints.
"""

from __future__ import annotations

from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.views import APIView

from apps.accounts.authentication import CookieJWTAuthentication
from apps.accounts.permissions import IsVerifiedActiveUser
from apps.accounts.serializers import StandardEnvelopeSerializer
from apps.ai_engine.services.exceptions import AIEngineError
from apps.automation.exceptions import AutomationError
from apps.automation.serializers import (
    AutomationApproveSendSerializer,
    AutomationCreateSerializer,
    AutomationManualRunSerializer,
    AutomationUpdateSerializer,
    FollowUpCreateSerializer,
    FollowUpGenerateDraftSerializer,
    FollowUpSnoozeSerializer,
    FollowUpUpdateSerializer,
    ScheduledEmailCancelSerializer,
    ScheduledEmailCreateSerializer,
    ScheduledEmailRescheduleSerializer,
    ScheduledEmailUpdateSerializer,
)
from apps.automation.services.automation_service import EmailAutomationService
from apps.automation.services.followup_service import FollowUpService
from apps.automation.services.scheduling_service import ScheduledEmailService
from apps.automation.throttles import (
    AutomationRunThrottle,
    AutomationWriteThrottle,
    FollowUpAIThrottle,
    FollowUpWriteThrottle,
    ScheduledEmailWriteThrottle,
)
from apps.gmail.exceptions import GmailIntegrationError
from core.responses import error_response, success_response


def _no_store(response):
    response["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response["Pragma"] = "no-cache"
    return response


def _client_meta(request) -> tuple[str | None, str]:
    xff = request.META.get("HTTP_X_FORWARDED_FOR", "")
    ip = xff.split(",")[0].strip() if xff else request.META.get("REMOTE_ADDR")
    ua = (request.META.get("HTTP_USER_AGENT") or "")[:300]
    return ip, ua


def _handle_domain_error(exc: Exception):
    if isinstance(exc, AutomationError):
        errors = dict(exc.field_errors) if exc.field_errors else {}
        if exc.extra:
            errors["details"] = exc.extra
        errors.setdefault("code", exc.code)
        return _no_store(
            error_response(
                message=exc.message,
                errors=errors,
                status_code=exc.status_code,
            )
        )
    if isinstance(exc, GmailIntegrationError):
        return _no_store(
            error_response(
                message=getattr(exc, "message", str(exc)),
                errors={"code": getattr(exc, "code", "gmail_error")},
                status_code=getattr(exc, "status_code", 400),
            )
        )
    if isinstance(exc, AIEngineError):
        return _no_store(
            error_response(
                message=getattr(exc, "message", str(exc)),
                errors={"code": getattr(exc, "code", "ai_engine_error")},
                status_code=getattr(exc, "http_status", getattr(exc, "status_code", 502)),
            )
        )
    raise exc


def _validation_error_response(serializer):
    errors = dict(serializer.errors) if isinstance(serializer.errors, dict) else {"detail": serializer.errors}
    errors.setdefault("code", "validation_error")
    return _no_store(
        error_response(
            message="Please fix the highlighted validation errors.",
            errors=errors,
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    )


# ---------------------------------------------------------------------------
# Module A — Scheduled Emails
# ---------------------------------------------------------------------------


@method_decorator(never_cache, name="dispatch")
class ScheduledEmailListCreateView(APIView):
    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]

    def get_throttles(self):
        if self.request.method == "POST":
            return [ScheduledEmailWriteThrottle()]
        return super().get_throttles()

    @extend_schema(tags=["Scheduled Emails"], summary="List user's scheduled emails", responses={200: StandardEnvelopeSerializer})
    def get(self, request):
        svc = ScheduledEmailService()
        try:
            limit = int(request.query_params.get("limit", 50))
        except (TypeError, ValueError):
            limit = 50
        data = svc.list_scheduled_emails(
            user=request.user,
            status_filter=request.query_params.get("status"),
            search=request.query_params.get("search"),
            date_from=request.query_params.get("date_from"),
            date_to=request.query_params.get("date_to"),
            limit=limit,
        )
        return _no_store(success_response(data=data, message="Scheduled emails retrieved successfully."))

    @extend_schema(
        tags=["Scheduled Emails"],
        summary="Schedule a confirmed email for future Gmail sending",
        request=ScheduledEmailCreateSerializer,
        responses={201: StandardEnvelopeSerializer, 400: OpenApiResponse(description="Validation or DST error")},
    )
    def post(self, request):
        serializer = ScheduledEmailCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return _validation_error_response(serializer)
        ip, ua = _client_meta(request)
        try:
            item = ScheduledEmailService().create_scheduled_email(
                user=request.user,
                data=serializer.validated_data,
                ip_address=ip,
                user_agent=ua,
            )
        except (AutomationError, GmailIntegrationError) as exc:
            return _handle_domain_error(exc)
        return _no_store(
            success_response(
                data={"scheduled_email": item},
                message="Email scheduled successfully.",
                status_code=status.HTTP_201_CREATED,
            )
        )


@method_decorator(never_cache, name="dispatch")
class ScheduledEmailUpcomingView(APIView):
    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]

    @extend_schema(tags=["Scheduled Emails"], summary="List upcoming scheduled emails", responses={200: StandardEnvelopeSerializer})
    def get(self, request):
        try:
            limit = int(request.query_params.get("limit", 20))
        except (TypeError, ValueError):
            limit = 20
        data = ScheduledEmailService().list_upcoming(user=request.user, limit=limit)
        return _no_store(success_response(data=data, message="Upcoming scheduled emails retrieved."))


@method_decorator(never_cache, name="dispatch")
class ScheduledEmailDetailView(APIView):
    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]

    def get_throttles(self):
        if self.request.method in ("PATCH", "PUT"):
            return [ScheduledEmailWriteThrottle()]
        return super().get_throttles()

    @extend_schema(tags=["Scheduled Emails"], summary="Retrieve scheduled email detail", responses={200: StandardEnvelopeSerializer})
    def get(self, request, scheduled_id):
        try:
            item = ScheduledEmailService().get_scheduled_email(
                user=request.user, scheduled_id=scheduled_id
            )
        except AutomationError as exc:
            return _handle_domain_error(exc)
        return _no_store(success_response(data={"scheduled_email": item}, message="Scheduled email retrieved."))

    @extend_schema(
        tags=["Scheduled Emails"],
        summary="Update an editable scheduled email",
        request=ScheduledEmailUpdateSerializer,
        responses={200: StandardEnvelopeSerializer},
    )
    def patch(self, request, scheduled_id):
        serializer = ScheduledEmailUpdateSerializer(data=request.data, partial=True)
        if not serializer.is_valid():
            return _validation_error_response(serializer)
        ip, ua = _client_meta(request)
        try:
            item = ScheduledEmailService().update_scheduled_email(
                user=request.user,
                scheduled_id=scheduled_id,
                data=serializer.validated_data,
                ip_address=ip,
                user_agent=ua,
            )
        except (AutomationError, GmailIntegrationError) as exc:
            return _handle_domain_error(exc)
        return _no_store(success_response(data={"scheduled_email": item}, message="Scheduled email updated."))


@method_decorator(never_cache, name="dispatch")
class ScheduledEmailRescheduleView(APIView):
    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]
    throttle_classes = [ScheduledEmailWriteThrottle]

    @extend_schema(
        tags=["Scheduled Emails"],
        summary="Reschedule a pending, failed, or reauth-required email",
        request=ScheduledEmailRescheduleSerializer,
        responses={200: StandardEnvelopeSerializer},
    )
    def post(self, request, scheduled_id):
        serializer = ScheduledEmailRescheduleSerializer(data=request.data)
        if not serializer.is_valid():
            return _validation_error_response(serializer)
        ip, ua = _client_meta(request)
        try:
            item = ScheduledEmailService().reschedule_email(
                user=request.user,
                scheduled_id=scheduled_id,
                data=serializer.validated_data,
                ip_address=ip,
                user_agent=ua,
            )
        except (AutomationError, GmailIntegrationError) as exc:
            return _handle_domain_error(exc)
        return _no_store(success_response(data={"scheduled_email": item}, message="Email rescheduled successfully."))


@method_decorator(never_cache, name="dispatch")
class ScheduledEmailCancelView(APIView):
    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]
    throttle_classes = [ScheduledEmailWriteThrottle]

    @extend_schema(
        tags=["Scheduled Emails"],
        summary="Atomically cancel a scheduled email (returns 409 if already processing/sent/uncertain)",
        request=ScheduledEmailCancelSerializer,
        responses={200: StandardEnvelopeSerializer, 409: OpenApiResponse(description="Conflict")},
    )
    def post(self, request, scheduled_id):
        serializer = ScheduledEmailCancelSerializer(data=request.data or {})
        if not serializer.is_valid():
            return _validation_error_response(serializer)
        ip, ua = _client_meta(request)
        try:
            item = ScheduledEmailService().cancel_scheduled_email(
                user=request.user,
                scheduled_id=scheduled_id,
                reason=serializer.validated_data.get("reason", ""),
                ip_address=ip,
                user_agent=ua,
            )
        except AutomationError as exc:
            return _handle_domain_error(exc)
        return _no_store(success_response(data={"scheduled_email": item}, message="Scheduled email cancelled."))


@method_decorator(never_cache, name="dispatch")
class ScheduledEmailHistoryView(APIView):
    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]

    @extend_schema(tags=["Scheduled Emails"], summary="Get execution attempt history", responses={200: StandardEnvelopeSerializer})
    def get(self, request, scheduled_id):
        try:
            data = ScheduledEmailService().get_history(user=request.user, scheduled_id=scheduled_id)
        except AutomationError as exc:
            return _handle_domain_error(exc)
        return _no_store(success_response(data=data, message="Scheduled email history retrieved."))


@method_decorator(never_cache, name="dispatch")
class ScheduledEmailReconcileView(APIView):
    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]
    throttle_classes = [ScheduledEmailWriteThrottle]

    @extend_schema(
        tags=["Scheduled Emails"],
        summary="Read-only reconciliation for uncertain scheduled email outcomes via Phase 16",
        responses={200: StandardEnvelopeSerializer},
    )
    def post(self, request, scheduled_id):
        ip, ua = _client_meta(request)
        try:
            data = ScheduledEmailService().reconcile_scheduled_email(
                user=request.user,
                scheduled_id=scheduled_id,
                ip_address=ip,
                user_agent=ua,
            )
        except (AutomationError, GmailIntegrationError) as exc:
            return _handle_domain_error(exc)
        return _no_store(success_response(data=data, message="Reconciliation check finished."))


# ---------------------------------------------------------------------------
# Module B — Follow-up Management & AI Follow-up Suggestions
# ---------------------------------------------------------------------------


@method_decorator(never_cache, name="dispatch")
class FollowUpListCreateView(APIView):
    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]

    def get_throttles(self):
        if self.request.method == "POST":
            return [FollowUpWriteThrottle()]
        return super().get_throttles()

    @extend_schema(tags=["Follow-ups"], summary="List user's follow-up reminders with section counts", responses={200: StandardEnvelopeSerializer})
    def get(self, request):
        try:
            limit = int(request.query_params.get("limit", 100))
        except (TypeError, ValueError):
            limit = 100
        data = FollowUpService().list_followups(
            user=request.user,
            section=request.query_params.get("section"),
            status_filter=request.query_params.get("status"),
            priority_filter=request.query_params.get("priority"),
            search=request.query_params.get("search"),
            limit=limit,
        )
        return _no_store(success_response(data=data, message="Follow-up reminders retrieved."))

    @extend_schema(
        tags=["Follow-ups"],
        summary="Create a follow-up reminder (manual, sent email, or synced Gmail message)",
        request=FollowUpCreateSerializer,
        responses={201: StandardEnvelopeSerializer},
    )
    def post(self, request):
        serializer = FollowUpCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return _validation_error_response(serializer)
        ip, ua = _client_meta(request)
        try:
            item = FollowUpService().create_followup(
                user=request.user,
                data=serializer.validated_data,
                ip_address=ip,
                user_agent=ua,
            )
        except AutomationError as exc:
            return _handle_domain_error(exc)
        return _no_store(
            success_response(
                data={"followup": item},
                message="Follow-up reminder created.",
                status_code=status.HTTP_201_CREATED,
            )
        )


@method_decorator(never_cache, name="dispatch")
class FollowUpDetailView(APIView):
    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]

    def get_throttles(self):
        if self.request.method in ("PATCH", "PUT"):
            return [FollowUpWriteThrottle()]
        return super().get_throttles()

    @extend_schema(tags=["Follow-ups"], summary="Retrieve a follow-up reminder", responses={200: StandardEnvelopeSerializer})
    def get(self, request, followup_id):
        try:
            item = FollowUpService().get_followup(user=request.user, followup_id=followup_id)
        except AutomationError as exc:
            return _handle_domain_error(exc)
        return _no_store(success_response(data={"followup": item}, message="Follow-up retrieved."))

    @extend_schema(
        tags=["Follow-ups"],
        summary="Update or reschedule a follow-up reminder",
        request=FollowUpUpdateSerializer,
        responses={200: StandardEnvelopeSerializer},
    )
    def patch(self, request, followup_id):
        serializer = FollowUpUpdateSerializer(data=request.data, partial=True)
        if not serializer.is_valid():
            return _validation_error_response(serializer)
        ip, ua = _client_meta(request)
        try:
            item = FollowUpService().update_followup(
                user=request.user,
                followup_id=followup_id,
                data=serializer.validated_data,
                ip_address=ip,
                user_agent=ua,
            )
        except AutomationError as exc:
            return _handle_domain_error(exc)
        return _no_store(success_response(data={"followup": item}, message="Follow-up updated."))


@method_decorator(never_cache, name="dispatch")
class FollowUpCompleteView(APIView):
    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]
    throttle_classes = [FollowUpWriteThrottle]

    @extend_schema(tags=["Follow-ups"], summary="Mark follow-up reminder completed", responses={200: StandardEnvelopeSerializer})
    def post(self, request, followup_id):
        ip, ua = _client_meta(request)
        try:
            item = FollowUpService().complete_followup(
                user=request.user, followup_id=followup_id, ip_address=ip, user_agent=ua
            )
        except AutomationError as exc:
            return _handle_domain_error(exc)
        return _no_store(success_response(data={"followup": item}, message="Follow-up marked completed."))


@method_decorator(never_cache, name="dispatch")
class FollowUpSnoozeView(APIView):
    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]
    throttle_classes = [FollowUpWriteThrottle]

    @extend_schema(
        tags=["Follow-ups"],
        summary="Snooze a follow-up while preserving its original reminder timestamp",
        request=FollowUpSnoozeSerializer,
        responses={200: StandardEnvelopeSerializer},
    )
    def post(self, request, followup_id):
        serializer = FollowUpSnoozeSerializer(data=request.data or {})
        if not serializer.is_valid():
            return _validation_error_response(serializer)
        ip, ua = _client_meta(request)
        try:
            item = FollowUpService().snooze_followup(
                user=request.user,
                followup_id=followup_id,
                data=serializer.validated_data,
                ip_address=ip,
                user_agent=ua,
            )
        except AutomationError as exc:
            return _handle_domain_error(exc)
        return _no_store(success_response(data={"followup": item}, message="Follow-up snoozed."))


@method_decorator(never_cache, name="dispatch")
class FollowUpCancelView(APIView):
    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]
    throttle_classes = [FollowUpWriteThrottle]

    @extend_schema(tags=["Follow-ups"], summary="Cancel a follow-up reminder", responses={200: StandardEnvelopeSerializer})
    def post(self, request, followup_id):
        ip, ua = _client_meta(request)
        try:
            item = FollowUpService().cancel_followup(
                user=request.user, followup_id=followup_id, ip_address=ip, user_agent=ua
            )
        except AutomationError as exc:
            return _handle_domain_error(exc)
        return _no_store(success_response(data={"followup": item}, message="Follow-up cancelled."))


@method_decorator(never_cache, name="dispatch")
class FollowUpGenerateDraftView(APIView):
    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]
    throttle_classes = [FollowUpAIThrottle]

    @extend_schema(
        tags=["Follow-ups"],
        summary="Generate 1-3 truthful AI follow-up draft variations (never auto-sends)",
        request=FollowUpGenerateDraftSerializer,
        responses={200: StandardEnvelopeSerializer},
    )
    def post(self, request, followup_id):
        serializer = FollowUpGenerateDraftSerializer(data=request.data or {})
        if not serializer.is_valid():
            return _validation_error_response(serializer)
        ip, ua = _client_meta(request)
        try:
            data = FollowUpService().generate_followup_draft(
                user=request.user,
                followup_id=followup_id,
                data=serializer.validated_data,
                ip_address=ip,
                user_agent=ua,
            )
        except (AutomationError, AIEngineError) as exc:
            return _handle_domain_error(exc)
        return _no_store(
            success_response(
                data=data,
                message="AI follow-up draft suggestions generated for review.",
            )
        )


# ---------------------------------------------------------------------------
# Module C — Controlled Email Automation
# ---------------------------------------------------------------------------


@method_decorator(never_cache, name="dispatch")
class AutomationTemplatesView(APIView):
    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]

    @extend_schema(tags=["Automations"], summary="List editable starter automation templates and supported trigger capabilities", responses={200: StandardEnvelopeSerializer})
    def get(self, request):
        data = EmailAutomationService().get_templates_and_capabilities()
        return _no_store(success_response(data=data, message="Automation templates retrieved."))


@method_decorator(never_cache, name="dispatch")
class AutomationListCreateView(APIView):
    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]

    def get_throttles(self):
        if self.request.method == "POST":
            return [AutomationWriteThrottle()]
        return super().get_throttles()

    @extend_schema(tags=["Automations"], summary="List user's controlled email automation rules", responses={200: StandardEnvelopeSerializer})
    def get(self, request):
        data = EmailAutomationService().list_automations(
            user=request.user,
            status_filter=request.query_params.get("status"),
            search=request.query_params.get("search"),
        )
        return _no_store(success_response(data=data, message="Automation rules retrieved."))

    @extend_schema(
        tags=["Automations"],
        summary="Create a validated email automation rule",
        request=AutomationCreateSerializer,
        responses={201: StandardEnvelopeSerializer},
    )
    def post(self, request):
        serializer = AutomationCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return _validation_error_response(serializer)
        ip, ua = _client_meta(request)
        try:
            item = EmailAutomationService().create_automation(
                user=request.user,
                data=serializer.validated_data,
                ip_address=ip,
                user_agent=ua,
            )
        except AutomationError as exc:
            return _handle_domain_error(exc)
        return _no_store(
            success_response(
                data={"automation": item},
                message="Automation rule created.",
                status_code=status.HTTP_201_CREATED,
            )
        )


@method_decorator(never_cache, name="dispatch")
class AutomationDetailView(APIView):
    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]

    def get_throttles(self):
        if self.request.method in ("PATCH", "PUT", "DELETE"):
            return [AutomationWriteThrottle()]
        return super().get_throttles()

    @extend_schema(tags=["Automations"], summary="Retrieve automation rule detail", responses={200: StandardEnvelopeSerializer})
    def get(self, request, automation_id):
        try:
            item = EmailAutomationService().get_automation(
                user=request.user, automation_id=automation_id
            )
        except AutomationError as exc:
            return _handle_domain_error(exc)
        return _no_store(success_response(data={"automation": item}, message="Automation rule retrieved."))

    @extend_schema(
        tags=["Automations"],
        summary="Update automation rule (automatically revokes send approval on material send edits)",
        request=AutomationUpdateSerializer,
        responses={200: StandardEnvelopeSerializer},
    )
    def patch(self, request, automation_id):
        serializer = AutomationUpdateSerializer(data=request.data, partial=True)
        if not serializer.is_valid():
            return _validation_error_response(serializer)
        ip, ua = _client_meta(request)
        try:
            item = EmailAutomationService().update_automation(
                user=request.user,
                automation_id=automation_id,
                data=serializer.validated_data,
                ip_address=ip,
                user_agent=ua,
            )
        except AutomationError as exc:
            return _handle_domain_error(exc)
        return _no_store(success_response(data={"automation": item}, message="Automation rule updated."))

    @extend_schema(tags=["Automations"], summary="Delete an automation rule", responses={200: StandardEnvelopeSerializer})
    def delete(self, request, automation_id):
        ip, ua = _client_meta(request)
        try:
            EmailAutomationService().delete_automation(
                user=request.user,
                automation_id=automation_id,
                ip_address=ip,
                user_agent=ua,
            )
        except AutomationError as exc:
            return _handle_domain_error(exc)
        return _no_store(success_response(data={"deleted": True}, message="Automation rule deleted."))


@method_decorator(never_cache, name="dispatch")
class AutomationPauseView(APIView):
    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]
    throttle_classes = [AutomationWriteThrottle]

    @extend_schema(tags=["Automations"], summary="Pause an automation rule", responses={200: StandardEnvelopeSerializer})
    def post(self, request, automation_id):
        ip, ua = _client_meta(request)
        try:
            item = EmailAutomationService().pause_automation(
                user=request.user, automation_id=automation_id, ip_address=ip, user_agent=ua
            )
        except AutomationError as exc:
            return _handle_domain_error(exc)
        return _no_store(success_response(data={"automation": item}, message="Automation rule paused."))


@method_decorator(never_cache, name="dispatch")
class AutomationResumeView(APIView):
    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]
    throttle_classes = [AutomationWriteThrottle]

    @extend_schema(tags=["Automations"], summary="Resume an automation rule (blocked if send approval is missing)", responses={200: StandardEnvelopeSerializer})
    def post(self, request, automation_id):
        ip, ua = _client_meta(request)
        try:
            item = EmailAutomationService().resume_automation(
                user=request.user, automation_id=automation_id, ip_address=ip, user_agent=ua
            )
        except AutomationError as exc:
            return _handle_domain_error(exc)
        return _no_store(success_response(data={"automation": item}, message="Automation rule resumed."))


@method_decorator(never_cache, name="dispatch")
class AutomationApproveSendView(APIView):
    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]
    throttle_classes = [AutomationWriteThrottle]

    @extend_schema(
        tags=["Automations"],
        summary="Explicitly approve sending for a reviewed send-capable automation rule",
        request=AutomationApproveSendSerializer,
        responses={200: StandardEnvelopeSerializer},
    )
    def post(self, request, automation_id):
        serializer = AutomationApproveSendSerializer(data=request.data)
        if not serializer.is_valid():
            return _validation_error_response(serializer)
        ip, ua = _client_meta(request)
        try:
            item = EmailAutomationService().approve_automation_sending(
                user=request.user,
                automation_id=automation_id,
                confirmed=serializer.validated_data["confirmed"],
                sender_connection_id=serializer.validated_data.get("sender_connection_id"),
                ip_address=ip,
                user_agent=ua,
            )
        except AutomationError as exc:
            return _handle_domain_error(exc)
        return _no_store(
            success_response(
                data={"automation": item},
                message="Automation sending approved and snapshot hash locked.",
            )
        )


@method_decorator(never_cache, name="dispatch")
class AutomationManualRunView(APIView):
    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]
    throttle_classes = [AutomationRunThrottle]

    @extend_schema(
        tags=["Automations"],
        summary="Run an automation rule once manually (respects approval gate, conditions, and quotas)",
        request=AutomationManualRunSerializer,
        responses={200: StandardEnvelopeSerializer},
    )
    def post(self, request, automation_id):
        serializer = AutomationManualRunSerializer(data=request.data or {})
        if not serializer.is_valid():
            return _validation_error_response(serializer)
        ip, ua = _client_meta(request)
        try:
            execution = EmailAutomationService().run_automation_manually(
                user=request.user,
                automation_id=automation_id,
                event_context=serializer.validated_data.get("event_context") or {},
                idempotency_key=serializer.validated_data.get("idempotency_key") or None,
                ip_address=ip,
                user_agent=ua,
            )
        except AutomationError as exc:
            return _handle_domain_error(exc)
        return _no_store(
            success_response(
                data={"execution": execution},
                message="Manual automation execution recorded.",
            )
        )


@method_decorator(never_cache, name="dispatch")
class AutomationExecutionsView(APIView):
    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]

    @extend_schema(tags=["Automations"], summary="List execution history for an automation rule", responses={200: StandardEnvelopeSerializer})
    def get(self, request, automation_id):
        try:
            limit = int(request.query_params.get("limit", 50))
        except (TypeError, ValueError):
            limit = 50
        try:
            data = EmailAutomationService().list_executions(
                user=request.user, automation_id=automation_id, limit=limit
            )
        except AutomationError as exc:
            return _handle_domain_error(exc)
        return _no_store(success_response(data=data, message="Automation execution history retrieved."))
