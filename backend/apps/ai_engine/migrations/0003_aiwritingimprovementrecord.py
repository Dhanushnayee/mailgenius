# Generated for Phase 11 — Email Writing Improvement Toolkit

import uuid

from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


AI_FEATURE_CHOICES = [
    ("connectivity_test", "Connectivity Test"),
    ("core_generation", "Core Generation"),
    ("email_generation", "Email Generation"),
    ("email_rewrite", "Email Rewrite"),
    ("grammar_check", "Grammar Check"),
    ("tone_change", "Tone Change"),
    ("email_shorten", "Email Shorten"),
    ("email_expand", "Email Expand"),
    ("writing_improve", "Writing Improve"),
    ("smart_reply", "Smart Reply"),
    ("email_summarize", "Email Summarize"),
    ("email_translate", "Email Translate"),
    ("subject_generation", "Subject Generation"),
    ("document_ai", "Document Ai"),
    ("voice_ai", "Voice Ai"),
]

WRITING_OPERATION_CHOICES = [
    ("rewrite", "Rewrite"),
    ("grammar", "Grammar"),
    ("tone", "Tone"),
    ("shorten", "Shorten"),
    ("expand", "Expand"),
    ("improve_professionalism", "Improve Professionalism"),
    ("improve_clarity", "Improve Clarity"),
    ("improve_readability", "Improve Readability"),
    ("simplify_language", "Simplify Language"),
    ("improve_sentence_structure", "Improve Sentence Structure"),
]


class Migration(migrations.Migration):
    dependencies = [
        ("ai_engine", "0002_aiemailgenerationrecord"),
        ("emails", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AlterField(
            model_name="airequest",
            name="feature",
            field=models.CharField(
                choices=AI_FEATURE_CHOICES,
                db_index=True,
                default="core_generation",
                max_length=64,
            ),
        ),
        migrations.AlterField(
            model_name="aiusage",
            name="feature",
            field=models.CharField(
                choices=AI_FEATURE_CHOICES,
                default="core_generation",
                max_length=64,
            ),
        ),
        migrations.AlterField(
            model_name="aiprompttemplate",
            name="category",
            field=models.CharField(
                choices=AI_FEATURE_CHOICES,
                db_index=True,
                default="core_generation",
                max_length=64,
            ),
        ),
        migrations.CreateModel(
            name="AIWritingImprovementRecord",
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
                        choices=WRITING_OPERATION_CHOICES,
                        db_index=True,
                        max_length=48,
                    ),
                ),
                ("selected_mode", models.CharField(blank=True, default="", max_length=64)),
                ("selected_tone", models.CharField(blank=True, default="", max_length=48)),
                ("tone_intensity", models.CharField(blank=True, default="", max_length=24)),
                ("original_word_count", models.PositiveIntegerField(default=0)),
                ("improved_word_count", models.PositiveIntegerField(default=0)),
                ("original_char_count", models.PositiveIntegerField(default=0)),
                ("improved_char_count", models.PositiveIntegerField(default=0)),
                ("changes_count", models.PositiveSmallIntegerField(default=0)),
                ("warnings_count", models.PositiveSmallIntegerField(default=0)),
                ("missing_information_count", models.PositiveSmallIntegerField(default=0)),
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
                        related_name="writing_improvements",
                        to="ai_engine.airequest",
                    ),
                ),
                (
                    "draft",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="ai_writing_improvements",
                        to="emails.emaildraft",
                    ),
                ),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="ai_writing_improvements",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "db_table": "ai_engine_writing_improvement",
                "ordering": ["-created_at"],
            },
        ),
        migrations.AddIndex(
            model_name="aiwritingimprovementrecord",
            index=models.Index(
                fields=["user", "-created_at"],
                name="idx_ai_writ_user_created",
            ),
        ),
        migrations.AddIndex(
            model_name="aiwritingimprovementrecord",
            index=models.Index(
                fields=["user", "operation", "-created_at"],
                name="idx_ai_writ_user_op_cr",
            ),
        ),
        migrations.AddConstraint(
            model_name="aiwritingimprovementrecord",
            constraint=models.UniqueConstraint(
                condition=models.Q(("idempotency_key", ""), _negated=True),
                fields=("user", "idempotency_key"),
                name="uq_ai_writ_user_idempotency",
            ),
        ),
    ]
