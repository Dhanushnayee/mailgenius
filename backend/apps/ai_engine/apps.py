"""Django application configuration for the core AI engine."""

from django.apps import AppConfig


class AIEngineConfig(AppConfig):
    """Registers the reusable server-side AI engine and Gemini provider layer."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.ai_engine"
    verbose_name = "AI Engine"
