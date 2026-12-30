"""Django AppConfig for the MailGenius AI local email workspace module."""

from django.apps import AppConfig


class EmailsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.emails"
    verbose_name = "Email Workspace & Local Drafts"
