"""App configuration for the Phase 07 workspace API module."""

from django.apps import AppConfig


class WorkspaceConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.workspace"
    verbose_name = "Workspace & Dashboard"
