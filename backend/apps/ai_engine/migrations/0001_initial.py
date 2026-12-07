# Generated for MailGenius AI Phase 09 (AIRequest, AIUsage, AIPromptTemplate)

import uuid

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="AIPromptTemplate",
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
                ("name", models.CharField(max_length=120)),
                (
                    "category",
                    models.CharField(
                        choices=[
                            ("connectivity_test", "Connectivity Test"),
                            ("core_generation", "Core Generation"),
                            ("email_generation", "Email Generation"),
                            ("email_rewrite", "Email Rewrite"),
                            ("grammar_check", "Grammar Check"),
                            ("tone_change", "Tone Change"),
                            ("smart_reply", "Smart Reply"),
                            ("email_summarize", "Email Summarize"),
                            ("email_translate", "Email Translate"),
                            ("subject_generation", "Subject Generation"),
                            ("document_ai", "Document Ai"),
                            ("voice_ai", "Voice Ai"),
                        ],
                        db_index=True,
                        default="core_generation",
                        max_length=64,
                    ),
                ),
                ("version", models.CharField(default="1.0.0", max_length=32)),
                ("system_instruction", models.TextField(blank=True, default="")),
                ("template_content", models.TextField()),
                ("required_variables", models.JSONField(blank=True, default=list)),
                ("is_active", models.BooleanField(db_index=True, default=True)),
            ],
            options={
                "db_table": "ai_engine_prompt_template",
                "ordering": ["name", "-version"],
            },
        ),
        migrations.CreateModel(
            name="AIRequest",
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
                    "provider",
                    models.CharField(
                        choices=[("gemini", "Gemini")],
                        db_index=True,
                        default="gemini",
                        max_length=32,
                    ),
                ),
                ("model", models.CharField(db_index=True, max_length=120)),
                (
                    "feature",
                    models.CharField(
                        choices=[
                            ("connectivity_test", "Connectivity Test"),
                            ("core_generation", "Core Generation"),
                            ("email_generation", "Email Generation"),
                            ("email_rewrite", "Email Rewrite"),
                            ("grammar_check", "Grammar Check"),
                            ("tone_change", "Tone Change"),
                            ("smart_reply", "Smart Reply"),
                            ("email_summarize", "Email Summarize"),
                            ("email_translate", "Email Translate"),
                            ("subject_generation", "Subject Generation"),
                            ("document_ai", "Document Ai"),
                            ("voice_ai", "Voice Ai"),
                        ],
                        db_index=True,
                        default="core_generation",
                        max_length=64,
                    ),
                ),
                (
                    "request_status",
                    models.CharField(
                        choices=[
                            ("pending", "Pending"),
                            ("succeeded", "Succeeded"),
                            ("failed", "Failed"),
                            ("timed_out", "Timed Out"),
                            ("rate_limited", "Rate Limited"),
                            ("quota_exceeded", "Quota Exceeded"),
                            ("validation_error", "Validation Error"),
                        ],
                        db_index=True,
                        default="pending",
                        max_length=32,
                    ),
                ),
                ("prompt_name", models.CharField(blank=True, default="", max_length=120)),
                ("prompt_version", models.CharField(blank=True, default="", max_length=32)),
                ("input_token_count", models.PositiveIntegerField(blank=True, null=True)),
                ("output_token_count", models.PositiveIntegerField(blank=True, null=True)),
                ("total_token_count", models.PositiveIntegerField(blank=True, null=True)),
                ("request_duration_ms", models.PositiveIntegerField(blank=True, null=True)),
                ("error_code", models.CharField(blank=True, default="", max_length=64)),
                ("completed_at", models.DateTimeField(blank=True, null=True)),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="ai_requests",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "db_table": "ai_engine_request",
                "ordering": ["-created_at"],
            },
        ),
        migrations.CreateModel(
            name="AIUsage",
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
                    "provider",
                    models.CharField(
                        choices=[("gemini", "Gemini")],
                        default="gemini",
                        max_length=32,
                    ),
                ),
                ("model", models.CharField(max_length=120)),
                (
                    "feature",
                    models.CharField(
                        choices=[
                            ("connectivity_test", "Connectivity Test"),
                            ("core_generation", "Core Generation"),
                            ("email_generation", "Email Generation"),
                            ("email_rewrite", "Email Rewrite"),
                            ("grammar_check", "Grammar Check"),
                            ("tone_change", "Tone Change"),
                            ("smart_reply", "Smart Reply"),
                            ("email_summarize", "Email Summarize"),
                            ("email_translate", "Email Translate"),
                            ("subject_generation", "Subject Generation"),
                            ("document_ai", "Document Ai"),
                            ("voice_ai", "Voice Ai"),
                        ],
                        default="core_generation",
                        max_length=64,
                    ),
                ),
                ("usage_date", models.DateField(db_index=True)),
                ("request_count", models.PositiveIntegerField(default=0)),
                ("successful_request_count", models.PositiveIntegerField(default=0)),
                ("failed_request_count", models.PositiveIntegerField(default=0)),
                ("input_tokens", models.PositiveBigIntegerField(blank=True, null=True)),
                ("output_tokens", models.PositiveBigIntegerField(blank=True, null=True)),
                ("total_tokens", models.PositiveBigIntegerField(blank=True, null=True)),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="ai_usage_records",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "db_table": "ai_engine_usage",
                "ordering": ["-usage_date", "-updated_at"],
            },
        ),
        migrations.AddIndex(
            model_name="aiprompttemplate",
            index=models.Index(
                fields=["category", "is_active"], name="idx_ai_prompt_cat_active"
            ),
        ),
        migrations.AddConstraint(
            model_name="aiprompttemplate",
            constraint=models.UniqueConstraint(
                fields=("name", "version"), name="uq_ai_prompt_name_version"
            ),
        ),
        migrations.AddIndex(
            model_name="airequest",
            index=models.Index(
                fields=["user", "-created_at"], name="idx_ai_req_user_created"
            ),
        ),
        migrations.AddIndex(
            model_name="airequest",
            index=models.Index(
                fields=["user", "feature", "-created_at"], name="idx_ai_req_user_feat_cr"
            ),
        ),
        migrations.AddIndex(
            model_name="airequest",
            index=models.Index(
                fields=["user", "request_status", "-created_at"],
                name="idx_ai_req_user_stat_cr",
            ),
        ),
        migrations.AddIndex(
            model_name="airequest",
            index=models.Index(
                fields=["provider", "model", "-created_at"],
                name="idx_ai_req_prov_mod_cr",
            ),
        ),
        migrations.AddConstraint(
            model_name="airequest",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    (
                        "request_status__in",
                        [
                            "pending",
                            "succeeded",
                            "failed",
                            "timed_out",
                            "rate_limited",
                            "quota_exceeded",
                            "validation_error",
                        ],
                    )
                ),
                name="ck_ai_request_valid_status",
            ),
        ),
        migrations.AddIndex(
            model_name="aiusage",
            index=models.Index(
                fields=["user", "-usage_date"], name="idx_ai_usage_user_date"
            ),
        ),
        migrations.AddIndex(
            model_name="aiusage",
            index=models.Index(
                fields=["usage_date", "provider", "model"],
                name="idx_ai_usage_date_prov_mod",
            ),
        ),
        migrations.AddConstraint(
            model_name="aiusage",
            constraint=models.UniqueConstraint(
                fields=("user", "provider", "model", "feature", "usage_date"),
                name="uq_ai_usage_user_dim_date",
            ),
        ),
    ]
