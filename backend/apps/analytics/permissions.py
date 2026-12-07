"""Strict backend RBAC permissions for Phase 19 Platform Admin Dashboard."""

from __future__ import annotations

from rest_framework.permissions import BasePermission

from apps.accounts.constants import UserRole


class IsPlatformAdmin(BasePermission):
    """Allow access strictly to authenticated, active, verified platform administrators."""

    message = "Administrator privileges are required to access this endpoint."

    def has_permission(self, request, view) -> bool:
        user = getattr(request, "user", None)
        if user is None or not getattr(user, "is_authenticated", False):
            return False
        if not getattr(user, "is_active", False):
            return False
        if getattr(user, "suspended_at", None) is not None:
            return False
        if not getattr(user, "is_email_verified", False):
            return False
        return bool(
            getattr(user, "role", None) == UserRole.ADMIN.value
            or getattr(user, "is_staff", False)
            or getattr(user, "is_superuser", False)
        )
