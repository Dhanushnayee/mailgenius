"""URL patterns for /api/v1/admin/* (Phase 19 Module B)."""

from django.urls import path

from apps.analytics.views import (
    AdminAuditLogListView,
    AdminDashboardView,
    AdminSystemHealthView,
    AdminUsageAnalyticsView,
    AdminUserDetailView,
    AdminUserListView,
    AdminUserReactivateView,
    AdminUserRoleUpdateView,
    AdminUserSuspendView,
)

urlpatterns = [
    path("dashboard/", AdminDashboardView.as_view(), name="admin-dashboard"),
    path("users/", AdminUserListView.as_view(), name="admin-user-list"),
    path("users/<uuid:user_id>/", AdminUserDetailView.as_view(), name="admin-user-detail"),
    path("users/<uuid:user_id>/suspend/", AdminUserSuspendView.as_view(), name="admin-user-suspend"),
    path("users/<uuid:user_id>/reactivate/", AdminUserReactivateView.as_view(), name="admin-user-reactivate"),
    path("users/<uuid:user_id>/role/", AdminUserRoleUpdateView.as_view(), name="admin-user-role"),
    path("usage/", AdminUsageAnalyticsView.as_view(), name="admin-usage"),
    path("audit-logs/", AdminAuditLogListView.as_view(), name="admin-audit-logs"),
    path("system-health/", AdminSystemHealthView.as_view(), name="admin-system-health"),
]
