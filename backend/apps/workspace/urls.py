"""URL routing registries for Phase 07 dashboard, navigation, and notifications endpoints."""

from django.urls import path

from apps.workspace.views import (
    AdminWorkspaceSummaryView,
    DashboardActivityView,
    DashboardGettingStartedView,
    DashboardOverviewView,
    DashboardProductivityView,
    NavigationTreeView,
    NotificationArchiveView,
    NotificationDeleteView,
    NotificationListView,
    NotificationMarkAllReadView,
    NotificationMarkReadView,
    NotificationMarkUnreadView,
    NotificationPreferencesView,
    NotificationUnreadCountView,
)

dashboard_urlpatterns = [
    path("overview/", DashboardOverviewView.as_view(), name="overview"),
    path("activity/", DashboardActivityView.as_view(), name="activity"),
    path("productivity/", DashboardProductivityView.as_view(), name="productivity"),
    path("getting-started/", DashboardGettingStartedView.as_view(), name="getting-started"),
    path("admin-summary/", AdminWorkspaceSummaryView.as_view(), name="admin-summary"),
]

navigation_urlpatterns = [
    path("", NavigationTreeView.as_view(), name="tree"),
]

notifications_urlpatterns = [
    path("", NotificationListView.as_view(), name="list"),
    path("unread-count/", NotificationUnreadCountView.as_view(), name="unread-count"),
    path("mark-all-read/", NotificationMarkAllReadView.as_view(), name="mark-all-read"),
    path("read-all/", NotificationMarkAllReadView.as_view(), name="read-all"),
    path("preferences/", NotificationPreferencesView.as_view(), name="preferences"),
    path("<uuid:notification_id>/read/", NotificationMarkReadView.as_view(), name="mark-read"),
    path("<uuid:notification_id>/unread/", NotificationMarkUnreadView.as_view(), name="mark-unread"),
    path("<uuid:notification_id>/archive/", NotificationArchiveView.as_view(), name="archive"),
    path("<uuid:notification_id>/", NotificationDeleteView.as_view(), name="delete"),
]
