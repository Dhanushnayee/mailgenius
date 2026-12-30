"""Thin DRF APIView layer for Phase 07 dashboard, navigation, and notifications endpoints."""

import logging

from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.views import APIView

from apps.accounts.authentication import CookieJWTAuthentication
from apps.accounts.constants import UserRole
from apps.accounts.permissions import HasRequiredRole, IsVerifiedActiveUser
from apps.accounts.serializers import StandardEnvelopeSerializer
from apps.workspace.services import (
    build_dashboard_activity,
    build_dashboard_overview,
    build_dashboard_productivity,
    build_getting_started,
    build_navigation_tree,
    build_notifications_payload,
)
from core.responses import error_response, success_response

logger = logging.getLogger("mailgenius.workspace.views")


def _apply_no_store_headers(response):
    response["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response["Pragma"] = "no-cache"
    return response


@method_decorator(never_cache, name="dispatch")
class DashboardOverviewView(APIView):
    """Return user-scoped dashboard overview metrics and profile summary."""

    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]

    @extend_schema(
        tags=["Dashboard"],
        summary="Get dashboard overview metrics for the authenticated user",
        responses={
            200: StandardEnvelopeSerializer,
            401: OpenApiResponse(description="Authentication required"),
            403: OpenApiResponse(description="Verified active account required"),
        },
    )
    def get(self, request):
        data = build_dashboard_overview(request.user)
        return _apply_no_store_headers(
            success_response(
                data=data,
                message="Dashboard overview retrieved successfully.",
                status_code=status.HTTP_200_OK,
            )
        )


@method_decorator(never_cache, name="dispatch")
class DashboardActivityView(APIView):
    """Return real persisted user activity scoped strictly to request.user."""

    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]

    @extend_schema(
        tags=["Dashboard"],
        summary="Get recent activity for the authenticated user",
        parameters=[
            OpenApiParameter(
                name="category",
                type=str,
                required=False,
                description="Filter activity by category (e.g. all, account, profile, security).",
            ),
            OpenApiParameter(
                name="limit",
                type=int,
                required=False,
                description="Maximum number of activity items to return (1–50, default 10).",
            ),
        ],
        responses={
            200: StandardEnvelopeSerializer,
            401: OpenApiResponse(description="Authentication required"),
        },
    )
    def get(self, request):
        category = request.query_params.get("category", "all")
        raw_limit = request.query_params.get("limit", "10")
        try:
            limit = int(raw_limit)
        except (TypeError, ValueError):
            limit = 10

        data = build_dashboard_activity(request.user, category=category, limit=limit)
        return _apply_no_store_headers(
            success_response(
                data=data,
                message="Dashboard activity retrieved successfully.",
                status_code=status.HTTP_200_OK,
            )
        )


@method_decorator(never_cache, name="dispatch")
class DashboardProductivityView(APIView):
    """Return workspace readiness and honest productivity trend states."""

    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]

    @extend_schema(
        tags=["Dashboard"],
        summary="Get productivity overview and workspace readiness metrics",
        responses={
            200: StandardEnvelopeSerializer,
            401: OpenApiResponse(description="Authentication required"),
        },
    )
    def get(self, request):
        data = build_dashboard_productivity(request.user)
        return _apply_no_store_headers(
            success_response(
                data=data,
                message="Dashboard productivity overview retrieved successfully.",
                status_code=status.HTTP_200_OK,
            )
        )


@method_decorator(never_cache, name="dispatch")
class DashboardGettingStartedView(APIView):
    """Return real database-tracked getting started checklist steps."""

    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]

    @extend_schema(
        tags=["Dashboard"],
        summary="Get getting-started checklist progress",
        responses={
            200: StandardEnvelopeSerializer,
            401: OpenApiResponse(description="Authentication required"),
        },
    )
    def get(self, request):
        data = build_getting_started(request.user)
        return _apply_no_store_headers(
            success_response(
                data=data,
                message="Getting started progress retrieved successfully.",
                status_code=status.HTTP_200_OK,
            )
        )


@method_decorator(never_cache, name="dispatch")
class NavigationTreeView(APIView):
    """Return role-aware sidebar navigation structure for the authenticated user."""

    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]

    @extend_schema(
        tags=["Navigation"],
        summary="Get role-aware workspace navigation structure",
        responses={
            200: StandardEnvelopeSerializer,
            401: OpenApiResponse(description="Authentication required"),
        },
    )
    def get(self, request):
        data = build_navigation_tree(request.user)
        return _apply_no_store_headers(
            success_response(
                data=data,
                message="Workspace navigation retrieved successfully.",
                status_code=status.HTTP_200_OK,
            )
        )


@method_decorator(never_cache, name="dispatch")
class NotificationListView(APIView):
    """Return user notifications with Phase 19 filtering, pagination, and unread counts."""

    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]

    @extend_schema(
        tags=["Notifications"],
        summary="List notifications for the authenticated user",
        parameters=[
            OpenApiParameter(name="category", type=str, required=False),
            OpenApiParameter(name="status", type=str, required=False),
            OpenApiParameter(name="date_from", type=str, required=False),
            OpenApiParameter(name="date_to", type=str, required=False),
            OpenApiParameter(name="page", type=int, required=False),
            OpenApiParameter(name="limit", type=int, required=False),
        ],
        responses={
            200: StandardEnvelopeSerializer,
            401: OpenApiResponse(description="Authentication required"),
        },
    )
    def get(self, request):
        category = request.query_params.get("category")
        status_filter = request.query_params.get("status")
        date_from = request.query_params.get("date_from")
        date_to = request.query_params.get("date_to")
        try:
            page = int(request.query_params.get("page", 1))
        except (TypeError, ValueError):
            page = 1
        try:
            limit = int(request.query_params.get("limit", 50))
        except (TypeError, ValueError):
            limit = 50

        data = build_notifications_payload(
            request.user,
            category=category,
            status_filter=status_filter,
            date_from=date_from,
            date_to=date_to,
            page=page,
            limit=limit,
        )
        return _apply_no_store_headers(
            success_response(
                data=data,
                message="Notifications retrieved successfully.",
                status_code=status.HTTP_200_OK,
            )
        )


@method_decorator(never_cache, name="dispatch")
class NotificationUnreadCountView(APIView):
    """Return real unread notification count for the authenticated user."""

    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]

    @extend_schema(
        tags=["Notifications"],
        summary="Get unread notification count for the authenticated user",
        responses={
            200: StandardEnvelopeSerializer,
            401: OpenApiResponse(description="Authentication required"),
        },
    )
    def get(self, request):
        try:
            from apps.automation.services.notification_service import count_unread_notifications

            unread_count = count_unread_notifications(request.user)
            delivery_status = "active_phase_19"
        except Exception as exc:
            logger.warning("Failed to fetch unread notification count (%s)", type(exc).__name__)
            unread_count = 0
            delivery_status = "unavailable"
        data = {
            "unread_count": unread_count,
            "delivery_status": delivery_status,
        }
        return _apply_no_store_headers(
            success_response(
                data=data,
                message="Unread notification count retrieved successfully.",
                status_code=status.HTTP_200_OK,
            )
        )


@method_decorator(never_cache, name="dispatch")
class NotificationMarkReadView(APIView):
    """Mark a single owned notification as read (POST or PATCH)."""

    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]

    def _handle(self, request, notification_id):
        from apps.automation.exceptions import ResourceNotFoundError
        from apps.automation.services.notification_service import mark_notification_read

        try:
            item = mark_notification_read(user=request.user, notification_id=notification_id)
        except ResourceNotFoundError as exc:
            return _apply_no_store_headers(
                error_response(
                    message=exc.message,
                    errors={"code": exc.code},
                    status_code=status.HTTP_404_NOT_FOUND,
                )
            )
        return _apply_no_store_headers(
            success_response(
                data={"notification": item},
                message="Notification marked as read.",
                status_code=status.HTTP_200_OK,
            )
        )

    def post(self, request, notification_id):
        return self._handle(request, notification_id)

    def patch(self, request, notification_id):
        return self._handle(request, notification_id)


@method_decorator(never_cache, name="dispatch")
class NotificationMarkUnreadView(APIView):
    """Mark a single owned notification as unread (POST or PATCH)."""

    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]

    def _handle(self, request, notification_id):
        from apps.automation.exceptions import ResourceNotFoundError
        from apps.automation.services.notification_service import mark_notification_unread

        try:
            item = mark_notification_unread(user=request.user, notification_id=notification_id)
        except ResourceNotFoundError as exc:
            return _apply_no_store_headers(
                error_response(
                    message=exc.message,
                    errors={"code": exc.code},
                    status_code=status.HTTP_404_NOT_FOUND,
                )
            )
        return _apply_no_store_headers(
            success_response(
                data={"notification": item},
                message="Notification marked as unread.",
                status_code=status.HTTP_200_OK,
            )
        )

    def post(self, request, notification_id):
        return self._handle(request, notification_id)

    def patch(self, request, notification_id):
        return self._handle(request, notification_id)


@method_decorator(never_cache, name="dispatch")
class NotificationArchiveView(APIView):
    """Archive or unarchive an owned notification."""

    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]

    def _handle(self, request, notification_id):
        from apps.automation.exceptions import ResourceNotFoundError
        from apps.automation.services.notification_service import archive_notification

        archived = bool(request.data.get("archived", True))
        try:
            item = archive_notification(
                user=request.user, notification_id=notification_id, archived=archived
            )
        except ResourceNotFoundError as exc:
            return _apply_no_store_headers(
                error_response(
                    message=exc.message,
                    errors={"code": exc.code},
                    status_code=status.HTTP_404_NOT_FOUND,
                )
            )
        return _apply_no_store_headers(
            success_response(
                data={"notification": item},
                message="Notification archive state updated.",
                status_code=status.HTTP_200_OK,
            )
        )

    def post(self, request, notification_id):
        return self._handle(request, notification_id)

    def patch(self, request, notification_id):
        return self._handle(request, notification_id)


@method_decorator(never_cache, name="dispatch")
class NotificationDeleteView(APIView):
    """Soft-delete a single owned notification."""

    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]

    def delete(self, request, notification_id):
        from apps.automation.exceptions import ResourceNotFoundError
        from apps.automation.services.notification_service import delete_notification

        try:
            delete_notification(user=request.user, notification_id=notification_id)
        except ResourceNotFoundError as exc:
            return _apply_no_store_headers(
                error_response(
                    message=exc.message,
                    errors={"code": exc.code},
                    status_code=status.HTTP_404_NOT_FOUND,
                )
            )
        return _apply_no_store_headers(
            success_response(
                data={"deleted": True, "id": str(notification_id)},
                message="Notification deleted.",
                status_code=status.HTTP_200_OK,
            )
        )


@method_decorator(never_cache, name="dispatch")
class NotificationMarkAllReadView(APIView):
    """Mark all unread notifications for the authenticated user as read."""

    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]

    @extend_schema(
        tags=["Notifications"],
        summary="Mark all notifications as read for the authenticated user",
        responses={200: StandardEnvelopeSerializer},
    )
    def post(self, request):
        from apps.automation.services.notification_service import mark_all_notifications_read

        updated = mark_all_notifications_read(user=request.user)
        return _apply_no_store_headers(
            success_response(
                data={"updated_count": updated, "unread_count": 0},
                message="All notifications marked as read.",
                status_code=status.HTTP_200_OK,
            )
        )


@method_decorator(never_cache, name="dispatch")
class NotificationPreferencesView(APIView):
    """GET/PATCH /api/v1/notifications/preferences/ reusing Phase 6 UserPreferences."""

    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]

    def get(self, request):
        from apps.automation.services.notification_service import (
            get_notification_preferences_summary,
        )

        data = get_notification_preferences_summary(request.user)
        return _apply_no_store_headers(
            success_response(
                data=data,
                message="Notification preferences retrieved successfully.",
                status_code=status.HTTP_200_OK,
            )
        )

    def patch(self, request):
        from apps.automation.services.notification_service import (
            update_notification_preferences,
        )

        if not isinstance(request.data, dict):
            return _apply_no_store_headers(
                error_response(
                    message="Notification preferences payload must be a JSON object.",
                    errors={"code": "invalid_payload"},
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            )
        data = update_notification_preferences(request.user, request.data, request=request)
        return _apply_no_store_headers(
            success_response(
                data=data,
                message="Notification preferences updated successfully.",
                status_code=status.HTTP_200_OK,
            )
        )


@method_decorator(never_cache, name="dispatch")
class AdminWorkspaceSummaryView(APIView):
    """RBAC-protected admin summary endpoint verifying role enforcement."""

    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser, HasRequiredRole]
    allowed_roles = (UserRole.ADMIN,)

    @extend_schema(
        tags=["Dashboard"],
        summary="Admin-only workspace summary (RBAC verified)",
        responses={
            200: StandardEnvelopeSerializer,
            401: OpenApiResponse(description="Authentication required"),
            403: OpenApiResponse(description="Administrator role required"),
        },
    )
    def get(self, request):
        return _apply_no_store_headers(
            success_response(
                data={
                    "role": request.user.role,
                    "admin_console_status": "active_phase_19",
                },
                message="Administrator access verified.",
                status_code=status.HTTP_200_OK,
            )
        )
