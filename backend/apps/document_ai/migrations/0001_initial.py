"""Initial additive migration for Phase 17 Resume AI & Document Intelligence tables."""

import uuid

from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion

from apps.document_ai.constants import ATS_ESTIMATE_DISCLAIMER


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="ResumeDocument",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("title", models.CharField(max_length=200)),
                ("original_filename", models.CharField(max_length=255)),
                ("private_storage_path", models.CharField(max_length=512)),
                ("mime_type", models.CharField(max_length=128)),
                ("file_size", models.PositiveBigIntegerField()),
                ("file_checksum", models.CharField(db_index=True, max_length=64)),
                (
                    "processing_status",
                    models.CharField(
                        choices=[
                            ("pending", "Pending"),
                            ("processing", "Processing"),
                            ("completed", "Completed"),
                            ("ocr_required", "Ocr Required"),
                            ("password_protected", "Password Protected"),
                            ("extraction_insufficient", "Extraction Insufficient"),
                            ("failed", "Failed"),
                        ],
                        db_index=True,
                        default="pending",
                        max_length=32,
                    ),
                ),
                ("page_count", models.PositiveIntegerField(default=0)),
                ("extracted_text", models.TextField(blank=True, default="")),
                ("extracted_text_length", models.PositiveIntegerField(default=0)),
                ("structured_data", models.JSONField(blank=True, default=dict)),
                ("user_corrected_data", models.JSONField(blank=True, default=dict)),
                ("uncertain_fields", models.JSONField(blank=True, default=list)),
                ("extraction_warnings", models.JSONField(blank=True, default=list)),
                ("extraction_metadata", models.JSONField(blank=True, default=dict)),
                ("error_code", models.CharField(blank=True, default="", max_length=64)),
                ("safe_error_message", models.CharField(blank=True, default="", max_length=500)),
                ("version_number", models.PositiveIntegerField(default=1)),
                ("retention_expires_at", models.DateTimeField(blank=True, db_index=True, null=True)),
                ("uploaded_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("processed_at", models.DateTimeField(blank=True, null=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "parent_resume",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="child_versions",
                        to="document_ai.resumedocument",
                    ),
                ),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="resume_documents",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "db_table": "document_ai_resume_documents",
                "ordering": ["-uploaded_at"],
            },
        ),
        migrations.CreateModel(
            name="ResumeAnalysis",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("analysis_version", models.PositiveIntegerField(default=1)),
                (
                    "analysis_type",
                    models.CharField(
                        choices=[
                            ("quality_ats", "Quality Ats"),
                            ("job_match", "Job Match"),
                            ("improvement", "Improvement"),
                        ],
                        db_index=True,
                        default="quality_ats",
                        max_length=32,
                    ),
                ),
                ("target_role", models.CharField(blank=True, default="", max_length=160)),
                ("structured_resume_data", models.JSONField(blank=True, default=dict)),
                ("quality_score", models.PositiveSmallIntegerField(blank=True, null=True)),
                ("ats_estimated_score", models.PositiveSmallIntegerField(blank=True, null=True)),
                ("score_breakdown", models.JSONField(blank=True, default=dict)),
                ("extracted_skills", models.JSONField(blank=True, default=list)),
                ("strengths", models.JSONField(blank=True, default=list)),
                ("missing_information", models.JSONField(blank=True, default=list)),
                ("weak_sections", models.JSONField(blank=True, default=list)),
                ("recommendations", models.JSONField(blank=True, default=list)),
                ("improved_content", models.JSONField(blank=True, default=dict)),
                ("job_title", models.CharField(blank=True, default="", max_length=200)),
                ("job_description_hash", models.CharField(blank=True, db_index=True, default="", max_length=64)),
                ("job_description_excerpt", models.CharField(blank=True, default="", max_length=400)),
                ("match_details", models.JSONField(blank=True, default=dict)),
                ("overall_assessment", models.TextField(blank=True, default="")),
                ("ats_disclaimer", models.TextField(default=ATS_ESTIMATE_DISCLAIMER)),
                ("cache_key", models.CharField(blank=True, db_index=True, default="", max_length=64)),
                ("prompt_version", models.CharField(blank=True, default="1.0.0", max_length=32)),
                ("model_used", models.CharField(blank=True, default="", max_length=100)),
                ("ai_request_id", models.CharField(blank=True, default="", max_length=64)),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                (
                    "resume_document",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="analyses",
                        to="document_ai.resumedocument",
                    ),
                ),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="resume_analyses",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "db_table": "document_ai_resume_analyses",
                "ordering": ["-created_at"],
            },
        ),
        migrations.CreateModel(
            name="AIDocument",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("title", models.CharField(max_length=200)),
                ("original_filename", models.CharField(max_length=255)),
                ("private_storage_path", models.CharField(max_length=512)),
                ("mime_type", models.CharField(max_length=128)),
                ("file_size", models.PositiveBigIntegerField()),
                ("checksum", models.CharField(db_index=True, max_length=64)),
                (
                    "document_type",
                    models.CharField(
                        choices=[
                            ("pdf", "PDF"),
                            ("docx", "DOCX"),
                            ("txt", "TXT"),
                            ("csv", "CSV"),
                            ("xlsx", "XLSX"),
                        ],
                        db_index=True,
                        max_length=16,
                    ),
                ),
                (
                    "processing_status",
                    models.CharField(
                        choices=[
                            ("pending", "Pending"),
                            ("processing", "Processing"),
                            ("completed", "Completed"),
                            ("ocr_required", "Ocr Required"),
                            ("password_protected", "Password Protected"),
                            ("extraction_insufficient", "Extraction Insufficient"),
                            ("failed", "Failed"),
                        ],
                        db_index=True,
                        default="pending",
                        max_length=32,
                    ),
                ),
                ("page_count", models.PositiveIntegerField(default=0)),
                ("chunk_count", models.PositiveIntegerField(default=0)),
                ("extracted_text", models.TextField(blank=True, default="")),
                ("extracted_text_length", models.PositiveIntegerField(default=0)),
                ("extraction_warnings", models.JSONField(blank=True, default=list)),
                ("extraction_metadata", models.JSONField(blank=True, default=dict)),
                ("error_code", models.CharField(blank=True, default="", max_length=64)),
                ("safe_error_message", models.CharField(blank=True, default="", max_length=500)),
                ("retention_expires_at", models.DateTimeField(blank=True, db_index=True, null=True)),
                ("uploaded_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("processed_at", models.DateTimeField(blank=True, null=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="ai_documents",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "db_table": "document_ai_documents",
                "ordering": ["-uploaded_at"],
            },
        ),
        migrations.CreateModel(
            name="DocumentChunk",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("chunk_index", models.PositiveIntegerField()),
                ("content", models.TextField()),
                ("page_number", models.PositiveIntegerField(blank=True, null=True)),
                ("section_title", models.CharField(blank=True, default="", max_length=160)),
                ("char_start", models.PositiveIntegerField(default=0)),
                ("char_end", models.PositiveIntegerField(default=0)),
                ("token_estimate", models.PositiveIntegerField(default=0)),
                ("metadata", models.JSONField(blank=True, default=dict)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "document",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="chunks",
                        to="document_ai.aidocument",
                    ),
                ),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="document_chunks",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "db_table": "document_ai_chunks",
                "ordering": ["chunk_index"],
            },
        ),
        migrations.CreateModel(
            name="DocumentAIInteraction",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                (
                    "operation_type",
                    models.CharField(
                        choices=[
                            ("summarize", "Summarize"),
                            ("ask", "Ask"),
                            ("extract", "Extract"),
                            ("compare", "Compare"),
                        ],
                        db_index=True,
                        max_length=32,
                    ),
                ),
                ("prompt_version", models.CharField(blank=True, default="1.0.0", max_length=32)),
                ("model_used", models.CharField(blank=True, default="", max_length=100)),
                ("cache_key", models.CharField(blank=True, db_index=True, default="", max_length=64)),
                ("safe_request_metadata", models.JSONField(blank=True, default=dict)),
                ("result_payload", models.JSONField(blank=True, default=dict)),
                ("result_metadata", models.JSONField(blank=True, default=dict)),
                ("ai_request_id", models.CharField(blank=True, default="", max_length=64)),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                (
                    "document",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="interactions",
                        to="document_ai.aidocument",
                    ),
                ),
                (
                    "secondary_document",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="secondary_comparisons",
                        to="document_ai.aidocument",
                    ),
                ),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="document_ai_interactions",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "db_table": "document_ai_interactions",
                "ordering": ["-created_at"],
            },
        ),
        migrations.AddIndex(
            model_name="resumedocument",
            index=models.Index(fields=["user", "-uploaded_at"], name="idx_resume_user_uploaded"),
        ),
        migrations.AddIndex(
            model_name="resumedocument",
            index=models.Index(fields=["user", "file_checksum"], name="idx_resume_user_checksum"),
        ),
        migrations.AddIndex(
            model_name="resumedocument",
            index=models.Index(fields=["user", "processing_status"], name="idx_resume_user_status"),
        ),
        migrations.AddConstraint(
            model_name="resumeanalysis",
            constraint=models.UniqueConstraint(
                fields=("resume_document", "analysis_version"),
                name="uniq_resume_analysis_version",
            ),
        ),
        migrations.AddIndex(
            model_name="resumeanalysis",
            index=models.Index(fields=["resume_document", "-analysis_version"], name="idx_resume_analysis_ver"),
        ),
        migrations.AddIndex(
            model_name="resumeanalysis",
            index=models.Index(fields=["user", "cache_key"], name="idx_resume_analysis_cache"),
        ),
        migrations.AddIndex(
            model_name="aidocument",
            index=models.Index(fields=["user", "-uploaded_at"], name="idx_aidoc_user_uploaded"),
        ),
        migrations.AddIndex(
            model_name="aidocument",
            index=models.Index(fields=["user", "document_type"], name="idx_aidoc_user_type"),
        ),
        migrations.AddIndex(
            model_name="aidocument",
            index=models.Index(fields=["user", "processing_status"], name="idx_aidoc_user_status"),
        ),
        migrations.AddIndex(
            model_name="aidocument",
            index=models.Index(fields=["user", "checksum"], name="idx_aidoc_user_checksum"),
        ),
        migrations.AddConstraint(
            model_name="documentchunk",
            constraint=models.UniqueConstraint(
                fields=("document", "chunk_index"),
                name="uniq_document_chunk_index",
            ),
        ),
        migrations.AddIndex(
            model_name="documentchunk",
            index=models.Index(fields=["document", "chunk_index"], name="idx_docchunk_doc_idx"),
        ),
        migrations.AddIndex(
            model_name="documentchunk",
            index=models.Index(fields=["user", "document"], name="idx_docchunk_user_doc"),
        ),
        migrations.AddIndex(
            model_name="documentaiinteraction",
            index=models.Index(fields=["document", "operation_type", "-created_at"], name="idx_docinter_doc_op"),
        ),
        migrations.AddIndex(
            model_name="documentaiinteraction",
            index=models.Index(fields=["user", "cache_key"], name="idx_docinter_user_cache"),
        ),
    ]
