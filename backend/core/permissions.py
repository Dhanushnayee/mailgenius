"""Reusable foundational DRF permission classes (deny-by-default)."""

from rest_framework.permissions import SAFE_METHODS, BasePermission


class IsActiveUser(BasePermission):
    """Allow access only to authenticated users marked active."""

    def has_permission(self, request, view):
        user = getattr(request, "user", None)
        return bool(user and user.is_authenticated and user.is_active)


class IsOwner(BasePermission):
    """Object-level check ensuring request.user strictly owns the record."""

    owner_field = "user_id"

    def has_object_permission(self, request, view, obj):
        user = getattr(request, "user", None)
        if not (user and user.is_authenticated and user.is_active):
            return False
        return getattr(obj, self.owner_field, None) == user.id


class IsStaffOrReadOnly(BasePermission):
    """Allow safe reads to authenticated active users; writes to staff only."""

    def has_permission(self, request, view):
        user = getattr(request, "user", None)
        if not (user and user.is_authenticated and user.is_active):
            return False
        if request.method in SAFE_METHODS:
            return True
        return bool(user.is_staff)
