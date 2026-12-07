"""Additive Phase 19 migration for User suspension fields, UserPreferences channels, and AuditAction choices."""

from django.db import migrations, models

import apps.accounts.constants
import core.validators


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0009_phase18_automation_audit_actions"),
    ]

    operations = [
        migrations.AddField(
            model_name="user",
            name="suspended_at",
            field=models.DateTimeField(
                blank=True,
                db_index=True,
                help_text="Set when an administrator suspends the account without deleting user data.",
                null=True,
                verbose_name="suspended at",
            ),
        ),
        migrations.AddField(
            model_name="user",
            name="suspension_reason",
            field=models.CharField(
                blank=True,
                default="",
                max_length=300,
                validators=[core.validators.validate_no_crlf],
                verbose_name="suspension reason",
            ),
        ),
        migrations.AddField(
            model_name="userpreferences",
            name="in_app_notifications",
            field=models.BooleanField(default=True, verbose_name="in-app notifications"),
        ),
        migrations.AddField(
            model_name="userpreferences",
            name="billing_notifications",
            field=models.BooleanField(default=True, verbose_name="billing notifications"),
        ),
        migrations.AddField(
            model_name="userpreferences",
            name="automation_notifications",
            field=models.BooleanField(default=True, verbose_name="automation notifications"),
        ),
        migrations.AddField(
            model_name="userpreferences",
            name="gmail_notifications",
            field=models.BooleanField(default=True, verbose_name="gmail integration notifications"),
        ),
        migrations.AlterField(
            model_name="accountauditlog",
            name="action",
            field=models.CharField(
                choices=apps.accounts.constants.AuditAction.choices,
                db_index=True,
                max_length=64,
                verbose_name="audit action",
            ),
        ),
    ]
