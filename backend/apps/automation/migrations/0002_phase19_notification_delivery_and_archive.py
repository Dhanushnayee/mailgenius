"""Additive Phase 19 migration extending WorkspaceNotification for archive, delete & email delivery tracking."""

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("automation", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="workspacenotification",
            name="is_archived",
            field=models.BooleanField(db_index=True, default=False),
        ),
        migrations.AddField(
            model_name="workspacenotification",
            name="archived_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="workspacenotification",
            name="deleted_at",
            field=models.DateTimeField(blank=True, db_index=True, null=True),
        ),
        migrations.AddField(
            model_name="workspacenotification",
            name="is_mandatory",
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name="workspacenotification",
            name="email_delivery_status",
            field=models.CharField(
                db_index=True,
                default="not_requested",
                help_text="not_requested, pending_config, queued, sent, failed, or skipped",
                max_length=24,
            ),
        ),
        migrations.AddField(
            model_name="workspacenotification",
            name="email_attempt_count",
            field=models.PositiveSmallIntegerField(default=0),
        ),
        migrations.AddField(
            model_name="workspacenotification",
            name="email_last_error_code",
            field=models.CharField(blank=True, default="", max_length=64),
        ),
        migrations.AddField(
            model_name="workspacenotification",
            name="email_sent_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddIndex(
            model_name="workspacenotification",
            index=models.Index(
                fields=["user", "is_archived", "deleted_at", "-created_at"],
                name="ix_ws_notif_user_arch_del",
            ),
        ),
    ]
