"""Phase 12 additive migration: create privacy-minimized AIEmailIntelligenceRecord."""

import uuid

from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("ai_engine", "0003_aiwritingimprovementrecord"),
        ("emails", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="AIEmailIntelligenceRecord",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "operation",
                    models.CharField(
                        choices=[
                            ("smart_reply", "Smart Reply"),
                            ("email_summarize", "Email Summarize"),
                            ("email_translate", "Email Translate"),
                            ("subject_generation", "Subject Generation"),
                        ],
                        db_index=True,
                        max_length=48,
                    ),
                ),
                ("subtype", models.CharField(blank=True, default="", max_length=64)),
                ("secondary_option", models.CharField(blank=True, default="", max_length=64)),
                ("source_language", models.CharField(blank=True, default="", max_length=48)),
                ("target_language", models.CharField(blank=True, default="", max_length=48)),
                ("result_count", models.PositiveSmallIntegerField(default=1)),
                ("input_word_count", models.PositiveIntegerField(default=0)),
                ("output_word_count", models.PositiveIntegerField(default=0)),
                ("warnings_count", models.PositiveSmallIntegerField(default=0)),
                ("missing_information_count", models.PositiveSmallIntegerField(default=0)),
                ("personalization_fields_used", models.JSONField(blank=True, default=list)),
                ("prompt_name", models.CharField(blank=True, default="", max_length=120)),
                ("prompt_version", models.CharField(blank=True, default="", max_length=32)),
                ("model", models.CharField(blank=True, default="", max_length=120)),
                (
                    "idempotency_key",
                    models.CharField(blank=True, db_index=True, default="", max_length=128),
                ),
                (
                    "ai_request",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="intelligence_records",
                        to="ai_engine.airequest",
                    ),
                ),
                (
                    "draft",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="ai_intelligence_records",
                        to="emails.emaildraft",
                    ),
                ),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="ai_intelligence_records",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "db_table": "ai_engine_intelligence_record",
                "ordering": ["-created_at"],
            },
        ),
        migrations.AddIndex(
            model_name="aiemailintelligencerecord",
            index=models.Index(
                fields=["user", "-created_at"],
                name="idx_ai_p12_user_created",
            ),
        ),
        migrations.AddIndex(
            model_name="aiemailintelligencerecord",
            index=models.Index(
                fields=["user", "operation", "-created_at"],
                name="idx_ai_p12_user_op_cr",
            ),
        ),
        migrations.AddConstraint(
            model_name="aiemailintelligencerecord",
            constraint=models.UniqueConstraint(
                condition=models.Q(("idempotency_key", ""), _negated=True),
                fields=("user", "idempotency_key"),
                name="uq_ai_p12_user_idempotency",
            ),
        ),
    ]
