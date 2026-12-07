"""Django app configuration for Phase 18 automation module."""

from django.apps import AppConfig


class AutomationConfig(AppConfig):
    """Scheduling, follow-up reminders, controlled automation, and workspace notifications."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.automation"
    verbose_name = "Scheduling, Follow-ups & Automation"
