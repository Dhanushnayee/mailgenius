"""DRF permission classes for AI engine endpoints."""

from apps.accounts.permissions import HasRequiredRole, IsVerifiedActiveUser


class CanUseAIEngine(IsVerifiedActiveUser):
    """Allow AI engine access strictly to active, email-verified authenticated users."""

    message = "An active, email-verified account is required to access AI engine endpoints."


class CanViewAIAdminConfig(HasRequiredRole):
    """Restrict AI engine configuration diagnostics strictly to admin/staff accounts."""

    message = "Administrator permissions are required to view AI engine configuration."
