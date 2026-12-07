"""API views for Phase 19 User Analytics (/api/v1/analytics/*) and Admin Dashboard (/api/v1/admin/*)."""

from __future__ import annotations

from django.http import HttpResponse
from rest_framework import status
from rest_framework.views import APIView

from apps.accounts.permissions import IsVerifiedActiveUser
from apps.analytics.calculations import AnalyticsValidationError, resolve_date_range
from apps.analytics.permissions import IsPlatformAdmin
from apps.analytics.serializers import (
    AdminChangeRoleSerializer,
    AdminPlanUpsertSerializer,
    AdminReactivateUserSerializer,
    AdminSuspendUserSerializer,
)
from apps.analytics.services.admin_service import AdminActionError, AdminPlatformService
from apps.analytics.services.user_analytics_service import UserAnalyticsService
from apps.analytics.throttles import (
    AdminReadThrottle,
    AdminWriteThrottle,
    AnalyticsExportThrottle,
    AnalyticsReadThrottle,
)
from apps.billing.serializers import SubscriptionPlanSerializer
from core.responses import error_response, success_response


def _resolve_request_date_range(request, default_tz: str = "UTC"):
    user_tz = default_tz
    profile = getattr(request.user, "profile", None) if getattr(request.user, "is_authenticated", False) else None
    if profile is not None and getattr(profile, "timezone", None):
        user_tz = profile.timezone
    tz_param = request.query_params.get("timezone") or user_tz
    return resolve_date_range(
        preset=request.query_params.get("preset"),
        date_from=request.query_params.get("date_from"),
        date_to=request.query_params.get("date_to"),
        timezone_name=tz_param,
    )


def _analytics_validation_error(exc: AnalyticsValidationError):
    return error_response(
        message=exc.message,
        errors={"code": exc.code},
        status_code=status.HTTP_400_BAD_REQUEST,
    )


def _admin_error_response(exc: AdminActionError):
    return error_response(
        message=exc.message,
        errors={"code": exc.code},
        status_code=exc.status_code,
    )


# ======================================================================
# Module A — User Analytics Views (/api/v1/analytics/*)
# ======================================================================


class AnalyticsOverviewView(APIView):
    permission_classes = [IsVerifiedActiveUser]
    throttle_classes = [AnalyticsReadThrottle]

    def get(self, request):
        try:
            date_range = _resolve_request_date_range(request)
        except AnalyticsValidationError as exc:
            return _analytics_validation_error(exc)
        data = UserAnalyticsService().get_overview(request.user, date_range)
        return success_response(data=data, message="Personal analytics overview loaded.")


class AnalyticsEmailView(APIView):
    permission_classes = [IsVerifiedActiveUser]
    throttle_classes = [AnalyticsReadThrottle]

    def get(self, request):
        try:
            date_range = _resolve_request_date_range(request)
        except AnalyticsValidationError as exc:
            return _analytics_validation_error(exc)
        data = UserAnalyticsService().get_email_analytics(request.user, date_range)
        return success_response(data=data, message="Email analytics loaded.")


class AnalyticsAIUsageView(APIView):
    permission_classes = [IsVerifiedActiveUser]
    throttle_classes = [AnalyticsReadThrottle]

    def get(self, request):
        try:
            date_range = _resolve_request_date_range(request)
        except AnalyticsValidationError as exc:
            return _analytics_validation_error(exc)
        data = UserAnalyticsService().get_ai_usage_analytics(request.user, date_range)
        return success_response(data=data, message="AI usage analytics loaded.")


class AnalyticsProductivityView(APIView):
    permission_classes = [IsVerifiedActiveUser]
    throttle_classes = [AnalyticsReadThrottle]

    def get(self, request):
        try:
            date_range = _resolve_request_date_range(request)
        except AnalyticsValidationError as exc:
            return _analytics_validation_error(exc)
        data = UserAnalyticsService().get_productivity_analytics(request.user, date_range)
        return success_response(data=data, message="Productivity insights loaded.")


class AnalyticsAutomationView(APIView):
    permission_classes = [IsVerifiedActiveUser]
    throttle_classes = [AnalyticsReadThrottle]

    def get(self, request):
        try:
            date_range = _resolve_request_date_range(request)
        except AnalyticsValidationError as exc:
            return _analytics_validation_error(exc)
        data = UserAnalyticsService().get_automation_analytics(request.user, date_range)
        return success_response(data=data, message="Automation analytics loaded.")


class AnalyticsExportView(APIView):
    permission_classes = [IsVerifiedActiveUser]
    throttle_classes = [AnalyticsExportThrottle]

    def get(self, request):
        from apps.billing.services.entitlement_service import EntitlementService

        EntitlementService().enforce_feature_if_plans_seeded(request.user, "analytics_export")
        try:
            date_range = _resolve_request_date_range(request)
        except AnalyticsValidationError as exc:
            return _analytics_validation_error(exc)
        csv_body = UserAnalyticsService().export_csv(request.user, date_range, request=request)
        filename = f"mailgenius-analytics-{date_range.start_local_date.isoformat()}-to-{date_range.end_local_date.isoformat()}.csv"
        response = HttpResponse(csv_body, content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response


# ======================================================================
# Module B — Platform Admin Dashboard Views (/api/v1/admin/*)
# ======================================================================


class AdminDashboardView(APIView):
    permission_classes = [IsPlatformAdmin]
    throttle_classes = [AdminReadThrottle]

    def get(self, request):
        try:
            date_range = _resolve_request_date_range(request)
        except AnalyticsValidationError as exc:
            return _analytics_validation_error(exc)
        data = AdminPlatformService().get_dashboard_overview(date_range)
        return success_response(data=data, message="Admin platform overview loaded.")


class AdminUserListView(APIView):
    permission_classes = [IsPlatformAdmin]
    throttle_classes = [AdminReadThrottle]

    def get(self, request):
        data = AdminPlatformService().list_users(
            search=request.query_params.get("search", ""),
            role=request.query_params.get("role", ""),
            status_filter=request.query_params.get("status", ""),
            verified=request.query_params.get("verified", ""),
            plan_code=request.query_params.get("plan", ""),
            page=request.query_params.get("page", 1),
            page_size=request.query_params.get("page_size", 20),
        )
        return success_response(data=data, message="Admin user directory loaded.")


class AdminUserDetailView(APIView):
    permission_classes = [IsPlatformAdmin]
    throttle_classes = [AdminReadThrottle]

    def get(self, request, user_id):
        try:
            data = AdminPlatformService().get_user_detail(user_id)
        except AdminActionError as exc:
            return _admin_error_response(exc)
        return success_response(data=data, message="User detail loaded.")


class AdminUserSuspendView(APIView):
    permission_classes = [IsPlatformAdmin]
    throttle_classes = [AdminWriteThrottle]

    def post(self, request, user_id):
        serializer = AdminSuspendUserSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response(
                message="Invalid suspension payload.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        try:
            data = AdminPlatformService().suspend_user(
                actor=request.user,
                user_id=user_id,
                reason=serializer.validated_data["reason"],
                confirmed=serializer.validated_data["confirmed"],
                request=request,
            )
        except AdminActionError as exc:
            return _admin_error_response(exc)
        return success_response(data=data, message="User account suspended.")


class AdminUserReactivateView(APIView):
    permission_classes = [IsPlatformAdmin]
    throttle_classes = [AdminWriteThrottle]

    def post(self, request, user_id):
        serializer = AdminReactivateUserSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response(
                message="Invalid reactivation payload.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        try:
            data = AdminPlatformService().reactivate_user(
                actor=request.user,
                user_id=user_id,
                reason=serializer.validated_data.get("reason", ""),
                request=request,
            )
        except AdminActionError as exc:
            return _admin_error_response(exc)
        return success_response(data=data, message="User account reactivated.")


class AdminUserRoleUpdateView(APIView):
    permission_classes = [IsPlatformAdmin]
    throttle_classes = [AdminWriteThrottle]

    def patch(self, request, user_id):
        serializer = AdminChangeRoleSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response(
                message="Invalid role change payload.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        try:
            data = AdminPlatformService().change_user_role(
                actor=request.user,
                user_id=user_id,
                new_role=serializer.validated_data["role"],
                reason=serializer.validated_data.get("reason", ""),
                confirmed=serializer.validated_data["confirmed"],
                request=request,
            )
        except AdminActionError as exc:
            return _admin_error_response(exc)
        return success_response(data=data, message="User role updated.")


class AdminSubscriptionListView(APIView):
    permission_classes = [IsPlatformAdmin]
    throttle_classes = [AdminReadThrottle]

    def get(self, request):
        data = AdminPlatformService().list_subscriptions(
            status_filter=request.query_params.get("status", ""),
            plan_code=request.query_params.get("plan", ""),
            page=request.query_params.get("page", 1),
            page_size=request.query_params.get("page_size", 25),
        )
        return success_response(data=data, message="Admin subscriptions loaded.")


class AdminPlanListCreateView(APIView):
    permission_classes = [IsPlatformAdmin]

    def get_throttles(self):
        return [AdminReadThrottle()] if self.request.method == "GET" else [AdminWriteThrottle()]

    def get(self, request):
        plans = AdminPlatformService().list_all_plans()
        return success_response(
            data={"plans": SubscriptionPlanSerializer(plans, many=True).data},
            message="All configurable plans loaded.",
        )

    def post(self, request):
        serializer = AdminPlanUpsertSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response(
                message="Invalid plan configuration.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        try:
            plan = AdminPlatformService().upsert_plan(
                actor=request.user,
                data=serializer.validated_data,
                request=request,
            )
        except AdminActionError as exc:
            return _admin_error_response(exc)
        return success_response(
            data={"plan": SubscriptionPlanSerializer(plan).data},
            message="Subscription plan created.",
            status_code=status.HTTP_201_CREATED,
        )


class AdminPlanDetailUpdateView(APIView):
    permission_classes = [IsPlatformAdmin]
    throttle_classes = [AdminWriteThrottle]

    def patch(self, request, plan_id):
        serializer = AdminPlanUpsertSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response(
                message="Invalid plan update payload.",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        try:
            plan = AdminPlatformService().upsert_plan(
                actor=request.user,
                data=serializer.validated_data,
                plan_id=plan_id,
                request=request,
            )
        except AdminActionError as exc:
            return _admin_error_response(exc)
        return success_response(
            data={"plan": SubscriptionPlanSerializer(plan).data},
            message="Subscription plan updated.",
        )


class AdminUsageAnalyticsView(APIView):
    permission_classes = [IsPlatformAdmin]
    throttle_classes = [AdminReadThrottle]

    def get(self, request):
        try:
            date_range = _resolve_request_date_range(request)
        except AnalyticsValidationError as exc:
            return _analytics_validation_error(exc)
        data = AdminPlatformService().get_platform_usage(date_range)
        return success_response(data=data, message="Platform usage analytics loaded.")


class AdminAuditLogListView(APIView):
    permission_classes = [IsPlatformAdmin]
    throttle_classes = [AdminReadThrottle]

    def get(self, request):
        data = AdminPlatformService().list_audit_logs(
            actor_email=request.query_params.get("actor", ""),
            action=request.query_params.get("action", ""),
            search=request.query_params.get("search", ""),
            date_from=request.query_params.get("date_from", ""),
            date_to=request.query_params.get("date_to", ""),
            page=request.query_params.get("page", 1),
            page_size=request.query_params.get("page_size", 30),
        )
        return success_response(data=data, message="Audit logs loaded.")


class AdminSystemHealthView(APIView):
    permission_classes = [IsPlatformAdmin]
    throttle_classes = [AdminReadThrottle]

    def get(self, request):
        data = AdminPlatformService().get_system_health()
        return success_response(data=data, message="System health status loaded.")
