"""Authentication-specific DRF permission classes."""

from rest_framework.permissions import BasePermission


class IsVerifiedActiveUser(BasePermission):
    """Allow access strictly to authenticated, active, unsuspended, email-verified users."""

    message = "An active, email-verified account is required to access this resource."

    def has_permission(self, request, view):
        user = getattr(request, "user", None)
        return bool(
            user
            and user.is_authenticated
            and user.is_active
            and getattr(user, "suspended_at", None) is None
            and getattr(user, "is_email_verified", False)
        )


class HasRequiredRole(BasePermission):
    """Enforce backend-controlled RBAC roles defined on the target view's `allowed_roles`."""

    message = "You do not have permission to access this resource."

    def has_permission(self, request, view):
        user = getattr(request, "user", None)
        if not (
            user
            and user.is_authenticated
            and user.is_active
            and getattr(user, "suspended_at", None) is None
            and getattr(user, "is_email_verified", False)
        ):
            return False

        allowed_roles = getattr(view, "allowed_roles", None)
        if not allowed_roles:
            return True

        return bool(user.is_staff or user.role in allowed_roles)

