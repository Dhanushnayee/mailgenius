# Generated for MailGenius AI Phase 08 (EmailDraft & EmailAttachment)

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
            name="EmailDraft",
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
                ("from_email", models.EmailField(max_length=254)),
                ("to_recipients", models.JSONField(blank=True, default=list)),
                ("cc_recipients", models.JSONField(blank=True, default=list)),
                ("bcc_recipients", models.JSONField(blank=True, default=list)),
                ("subject", models.CharField(blank=True, default="", max_length=255)),
                ("body_html", models.TextField(blank=True, default="")),
                ("body_text", models.TextField(blank=True, default="")),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("draft", "Draft"),
                            ("ready", "Ready to review"),
                            ("archived", "Archived"),
                        ],
                        db_index=True,
                        default="draft",
                        max_length=20,
                    ),
                ),
                ("word_count", models.PositiveIntegerField(default=0)),
                ("character_count", models.PositiveIntegerField(default=0)),
                ("is_starred", models.BooleanField(default=False)),
                ("version", models.PositiveIntegerField(default=1)),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="email_drafts",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "db_table": "emails_draft",
                "ordering": ["-updated_at"],
            },
        ),
        migrations.CreateModel(
            name="EmailAttachment",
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
                ("original_filename", models.CharField(max_length=255)),
                ("stored_filename", models.CharField(max_length=255, unique=True)),
                ("storage_key", models.CharField(max_length=512, unique=True)),
                ("content_type", models.CharField(max_length=127)),
                ("file_size", models.PositiveBigIntegerField()),
                ("uploaded_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                (
                    "draft",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="attachments",
                        to="emails.emaildraft",
                    ),
                ),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="email_attachments",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "db_table": "emails_attachment",
                "ordering": ["uploaded_at"],
            },
        ),
        migrations.AddIndex(
            model_name="emaildraft",
            index=models.Index(
                fields=["user", "-updated_at"], name="idx_draft_user_updated"
            ),
        ),
        migrations.AddIndex(
            model_name="emaildraft",
            index=models.Index(
                fields=["user", "status", "-updated_at"], name="idx_draft_user_status_upd"
            ),
        ),
        migrations.AddIndex(
            model_name="emaildraft",
            index=models.Index(
                fields=["user", "is_starred", "-updated_at"],
                name="idx_draft_user_star_upd",
            ),
        ),
        migrations.AddConstraint(
            model_name="emaildraft",
            constraint=models.CheckConstraint(
                condition=models.Q(("status__in", ["draft", "ready", "archived"])),
                name="ck_emails_draft_valid_status",
            ),
        ),
        migrations.AddConstraint(
            model_name="emaildraft",
            constraint=models.CheckConstraint(
                condition=models.Q(("version__gte", 1)),
                name="ck_emails_draft_version_positive",
            ),
        ),
        migrations.AddIndex(
            model_name="emailattachment",
            index=models.Index(
                fields=["draft", "uploaded_at"], name="idx_attach_draft_uploaded"
            ),
        ),
        migrations.AddIndex(
            model_name="emailattachment",
            index=models.Index(
                fields=["user", "-uploaded_at"], name="idx_attach_user_uploaded"
            ),
        ),
        migrations.AddConstraint(
            model_name="emailattachment",
            constraint=models.CheckConstraint(
                condition=models.Q(("file_size__gt", 0)),
                name="ck_emails_attachment_size_positive",
            ),
        ),
    ]
