"""AppConfig for Phase 17 Resume AI, Document Intelligence, and Voice-to-Email."""

from django.apps import AppConfig


class DocumentAIConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.document_ai"
    verbose_name = "Resume AI, Document Intelligence & Voice-to-Email"
