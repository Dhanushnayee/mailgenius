"""Django AppConfig for Phase 15 Read-Only Gmail Inbox & Synchronization."""

from django.apps import AppConfig


class GmailConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.gmail"
    verbose_name = "Gmail Inbox & Synchronization"
