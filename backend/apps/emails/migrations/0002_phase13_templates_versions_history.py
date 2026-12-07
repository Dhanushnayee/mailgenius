"""Additive Phase 13 migration for EmailTemplate, EmailTemplateVariable, EmailDraftVersion & EmailDraft metadata."""

import uuid

from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion

from apps.emails.constants import (
    DraftSourceType,
    TEMPLATE_CATEGORY_CHOICES,
    TEMPLATE_GROUP_CHOICES,
    VersionChangeSource,
)


class Migration(migrations.Migration):

    dependencies = [
        ("emails", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="EmailTemplate",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("name", models.CharField(max_length=140)),
                ("description", models.CharField(blank=True, default="", max_length=500)),
                (
                    "category",
                    models.CharField(
                        choices=TEMPLATE_CATEGORY_CHOICES,
                        db_index=True,
                        default="custom",
                        max_length=48,
                    ),
                ),
                (
                    "category_group",
                    models.CharField(
                        choices=TEMPLATE_GROUP_CHOICES,
                        db_index=True,
                        default="custom",
                        max_length=32,
                    ),
                ),
                ("subject", models.CharField(blank=True, default="", max_length=255)),
                ("body_html", models.TextField(blank=True, default="")),
                ("body_text", models.TextField(blank=True, default="")),
                ("tags", models.JSONField(blank=True, default=list)),
                ("is_favorite", models.BooleanField(db_index=True, default=False)),
                ("is_archived", models.BooleanField(db_index=True, default=False)),
                ("usage_count", models.PositiveIntegerField(default=0)),
                ("word_count", models.PositiveIntegerField(default=0)),
                ("character_count", models.PositiveIntegerField(default=0)),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="email_templates",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "db_table": "emails_template",
                "ordering": ["-updated_at"],
            },
        ),
        migrations.CreateModel(
            name="EmailTemplateVariable",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("variable_name", models.CharField(max_length=64)),
                ("display_label", models.CharField(max_length=80)),
                ("required", models.BooleanField(default=False)),
                ("default_value", models.CharField(blank=True, default="", max_length=500)),
                ("sort_order", models.PositiveIntegerField(default=0)),
                (
                    "template",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="variables",
                        to="emails.emailtemplate",
                    ),
                ),
            ],
            options={
                "db_table": "emails_template_variable",
                "ordering": ["sort_order", "variable_name"],
            },
        ),
        migrations.CreateModel(
            name="EmailDraftVersion",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("version_number", models.PositiveIntegerField()),
                ("subject_snapshot", models.CharField(blank=True, default="", max_length=255)),
                ("body_html_snapshot", models.TextField(blank=True, default="")),
                ("body_text_snapshot", models.TextField(blank=True, default="")),
                ("word_count", models.PositiveIntegerField(default=0)),
                ("character_count", models.PositiveIntegerField(default=0)),
                ("change_description", models.CharField(blank=True, default="", max_length=240)),
                (
                    "change_source",
                    models.CharField(
                        choices=VersionChangeSource.choices,
                        db_index=True,
                        default=VersionChangeSource.MANUAL_CHECKPOINT,
                        max_length=32,
                    ),
                ),
                (
                    "created_by",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="created_draft_versions",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "draft",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="versions",
                        to="emails.emaildraft",
                    ),
                ),
            ],
            options={
                "db_table": "emails_draft_version",
                "ordering": ["-version_number", "-created_at"],
            },
        ),
        migrations.AddField(
            model_name="emaildraft",
            name="source_type",
            field=models.CharField(
                choices=DraftSourceType.choices,
                db_index=True,
                default=DraftSourceType.MANUAL,
                max_length=32,
            ),
        ),
        migrations.AddField(
            model_name="emaildraft",
            name="ai_operation",
            field=models.CharField(blank=True, default="", max_length=64),
        ),
        migrations.AddField(
            model_name="emaildraft",
            name="source_template",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="derived_drafts",
                to="emails.emailtemplate",
            ),
        ),
        migrations.AddField(
            model_name="emaildraft",
            name="deleted_at",
            field=models.DateTimeField(blank=True, db_index=True, null=True),
        ),
        migrations.AddIndex(
            model_name="emaildraft",
            index=models.Index(
                fields=["user", "deleted_at", "-updated_at"], name="idx_draft_user_del_upd"
            ),
        ),
        migrations.AddIndex(
            model_name="emaildraft",
            index=models.Index(
                fields=["user", "source_type", "-updated_at"], name="idx_draft_user_src_upd"
            ),
        ),
        migrations.AddIndex(
            model_name="emaildraft",
            index=models.Index(fields=["user", "-created_at"], name="idx_draft_user_created"),
        ),
        migrations.AddConstraint(
            model_name="emaildraft",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    source_type__in=[choice[0] for choice in DraftSourceType.choices]
                ),
                name="ck_emails_draft_valid_source",
            ),
        ),
        migrations.AddIndex(
            model_name="emailtemplate",
            index=models.Index(fields=["user", "-updated_at"], name="idx_tpl_user_updated"),
        ),
        migrations.AddIndex(
            model_name="emailtemplate",
            index=models.Index(
                fields=["user", "category", "-updated_at"], name="idx_tpl_user_cat_upd"
            ),
        ),
        migrations.AddIndex(
            model_name="emailtemplate",
            index=models.Index(
                fields=["user", "is_favorite", "-updated_at"], name="idx_tpl_user_fav_upd"
            ),
        ),
        migrations.AddIndex(
            model_name="emailtemplate",
            index=models.Index(
                fields=["user", "is_archived", "-updated_at"], name="idx_tpl_user_arch_upd"
            ),
        ),
        migrations.AddIndex(
            model_name="emailtemplate",
            index=models.Index(fields=["user", "name"], name="idx_tpl_user_name"),
        ),
        migrations.AddConstraint(
            model_name="emailtemplate",
            constraint=models.CheckConstraint(
                condition=models.Q(category__in=[choice[0] for choice in TEMPLATE_CATEGORY_CHOICES]),
                name="ck_emails_tpl_valid_category",
            ),
        ),
        migrations.AddConstraint(
            model_name="emailtemplate",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    category_group__in=[choice[0] for choice in TEMPLATE_GROUP_CHOICES]
                ),
                name="ck_emails_tpl_valid_group",
            ),
        ),
        migrations.AddIndex(
            model_name="emailtemplatevariable",
            index=models.Index(fields=["template", "sort_order"], name="idx_tplvar_tpl_order"),
        ),
        migrations.AddConstraint(
            model_name="emailtemplatevariable",
            constraint=models.UniqueConstraint(
                fields=("template", "variable_name"),
                name="uq_emails_tplvar_template_name",
            ),
        ),
        migrations.AddIndex(
            model_name="emaildraftversion",
            index=models.Index(
                fields=["draft", "-version_number"], name="idx_draftver_draft_vernum"
            ),
        ),
        migrations.AddIndex(
            model_name="emaildraftversion",
            index=models.Index(
                fields=["created_by", "-created_at"], name="idx_draftver_user_created"
            ),
        ),
        migrations.AddConstraint(
            model_name="emaildraftversion",
            constraint=models.UniqueConstraint(
                fields=("draft", "version_number"),
                name="uq_emails_draftver_draft_num",
            ),
        ),
        migrations.AddConstraint(
            model_name="emaildraftversion",
            constraint=models.CheckConstraint(
                condition=models.Q(version_number__gte=1),
                name="ck_emails_draftver_num_positive",
            ),
        ),
        migrations.AddConstraint(
            model_name="emaildraftversion",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    change_source__in=[choice[0] for choice in VersionChangeSource.choices]
                ),
                name="ck_emails_draftver_valid_src",
            ),
        ),
    ]
