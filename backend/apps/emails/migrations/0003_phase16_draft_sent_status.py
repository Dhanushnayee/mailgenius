"""Additive Phase 16 migration allowing server-verified 'sent' draft status and sent_snapshot versions."""

from django.db import migrations, models
from django.db.models import Q


class Migration(migrations.Migration):
    dependencies = [
        ("emails", "0002_phase13_templates_versions_history"),
    ]

    operations = [
        migrations.RemoveConstraint(
            model_name="emaildraft",
            name="ck_emails_draft_valid_status",
        ),
        migrations.AlterField(
            model_name="emaildraft",
            name="status",
            field=models.CharField(
                choices=[
                    ("draft", "Draft"),
                    ("ready", "Ready to review"),
                    ("archived", "Archived"),
                    ("sent", "Sent (Accepted by Gmail)"),
                ],
                db_index=True,
                default="draft",
                max_length=20,
            ),
        ),
        migrations.AddConstraint(
            model_name="emaildraft",
            constraint=models.CheckConstraint(
                condition=Q(status__in=["draft", "ready", "archived", "sent"]),
                name="ck_emails_draft_valid_status",
            ),
        ),
        migrations.RemoveConstraint(
            model_name="emaildraftversion",
            name="ck_emails_draftver_valid_src",
        ),
        migrations.AlterField(
            model_name="emaildraftversion",
            name="change_source",
            field=models.CharField(
                choices=[
                    ("initial", "Initial Draft"),
                    ("manual_checkpoint", "Manual Checkpoint"),
                    ("manual_significant_edit", "Significant Edit"),
                    ("before_template_apply", "Before Template Apply"),
                    ("before_ai_replace", "Before AI Replacement"),
                    ("before_restore", "Before Version Restore"),
                    ("restored", "Restored Version"),
                    ("sent_snapshot", "Accepted by Gmail Snapshot"),
                ],
                db_index=True,
                default="manual_checkpoint",
                max_length=32,
            ),
        ),
        migrations.AddConstraint(
            model_name="emaildraftversion",
            constraint=models.CheckConstraint(
                condition=Q(
                    change_source__in=[
                        "initial",
                        "manual_checkpoint",
                        "manual_significant_edit",
                        "before_template_apply",
                        "before_ai_replace",
                        "before_restore",
                        "restored",
                        "sent_snapshot",
                    ]
                ),
                name="ck_emails_draftver_valid_src",
            ),
        ),
    ]
