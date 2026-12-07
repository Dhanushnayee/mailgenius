"""PostgreSQL models for Phase 08 local email drafts and secure attachments.

Note: These represent MailGenius AI's local application drafts only.
Gmail draft synchronization is deferred to Phase 15; Gmail sending is Phase 16.
"""

from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.emails.constants import (
    DraftSourceType,
    DraftStatus,
    MAX_SUBJECT_LENGTH,
    MAX_TEMPLATE_DESCRIPTION_LENGTH,
    MAX_TEMPLATE_NAME_LENGTH,
    MAX_VARIABLE_NAME_LENGTH,
    MAX_VARIABLE_VALUE_LENGTH,
    MAX_VERSION_DESCRIPTION_LENGTH,
    TEMPLATE_CATEGORY_CHOICES,
    TEMPLATE_GROUP_CHOICES,
    VersionChangeSource,
)
from core.models import BaseModel


class EmailDraft(BaseModel):
    """User-owned local email draft with sanitized HTML and plain-text projection."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="email_drafts",
    )
    from_email = models.EmailField(max_length=254)
    to_recipients = models.JSONField(default=list, blank=True)
    cc_recipients = models.JSONField(default=list, blank=True)
    bcc_recipients = models.JSONField(default=list, blank=True)
    subject = models.CharField(max_length=MAX_SUBJECT_LENGTH, blank=True, default="")
    body_html = models.TextField(blank=True, default="")
    body_text = models.TextField(blank=True, default="")
    status = models.CharField(
        max_length=20,
        choices=DraftStatus.choices,
        default=DraftStatus.DRAFT,
        db_index=True,
    )
    word_count = models.PositiveIntegerField(default=0)
    character_count = models.PositiveIntegerField(default=0)
    is_starred = models.BooleanField(default=False)
    version = models.PositiveIntegerField(default=1)

    # Phase 13 additive metadata for history, template attribution, and soft-delete/trash
    source_type = models.CharField(
        max_length=32,
        choices=DraftSourceType.choices,
        default=DraftSourceType.MANUAL,
        db_index=True,
    )
    ai_operation = models.CharField(max_length=64, blank=True, default="")
    source_template = models.ForeignKey(
        "EmailTemplate",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="derived_drafts",
    )
    deleted_at = models.DateTimeField(null=True, blank=True, db_index=True)

    class Meta:
        db_table = "emails_draft"
        ordering = ["-updated_at"]
        indexes = [
            models.Index(fields=["user", "-updated_at"], name="idx_draft_user_updated"),
            models.Index(
                fields=["user", "status", "-updated_at"], name="idx_draft_user_status_upd"
            ),
            models.Index(
                fields=["user", "is_starred", "-updated_at"], name="idx_draft_user_star_upd"
            ),
            models.Index(
                fields=["user", "deleted_at", "-updated_at"], name="idx_draft_user_del_upd"
            ),
            models.Index(
                fields=["user", "source_type", "-updated_at"], name="idx_draft_user_src_upd"
            ),
            models.Index(
                fields=["user", "-created_at"], name="idx_draft_user_created"
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(status__in=[choice[0] for choice in DraftStatus.choices]),
                name="ck_emails_draft_valid_status",
            ),
            models.CheckConstraint(
                condition=Q(version__gte=1),
                name="ck_emails_draft_version_positive",
            ),
            models.CheckConstraint(
                condition=Q(source_type__in=[choice[0] for choice in DraftSourceType.choices]),
                name="ck_emails_draft_valid_source",
            ),
        ]

    def __str__(self):
        title = self.subject.strip() or "(No subject)"
        return f"EmailDraft<{self.id}> {title[:40]}"


class EmailAttachment(BaseModel):
    """User-owned local file attachment linked to a specific EmailDraft."""

    draft = models.ForeignKey(
        EmailDraft,
        on_delete=models.CASCADE,
        related_name="attachments",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="email_attachments",
    )
    original_filename = models.CharField(max_length=255)
    stored_filename = models.CharField(max_length=255, unique=True)
    storage_key = models.CharField(max_length=512, unique=True)
    content_type = models.CharField(max_length=127)
    file_size = models.PositiveBigIntegerField()
    uploaded_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "emails_attachment"
        ordering = ["uploaded_at"]
        indexes = [
            models.Index(fields=["draft", "uploaded_at"], name="idx_attach_draft_uploaded"),
            models.Index(fields=["user", "-uploaded_at"], name="idx_attach_user_uploaded"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(file_size__gt=0),
                name="ck_emails_attachment_size_positive",
            ),
        ]

    def __str__(self):
        return f"EmailAttachment<{self.id}> {self.original_filename}"


class EmailTemplate(BaseModel):
    """User-owned reusable email template with categories, tags, and dynamic variables."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="email_templates",
    )
    name = models.CharField(max_length=MAX_TEMPLATE_NAME_LENGTH)
    description = models.CharField(
        max_length=MAX_TEMPLATE_DESCRIPTION_LENGTH,
        blank=True,
        default="",
    )
    category = models.CharField(
        max_length=48,
        choices=TEMPLATE_CATEGORY_CHOICES,
        default="custom",
        db_index=True,
    )
    category_group = models.CharField(
        max_length=32,
        choices=TEMPLATE_GROUP_CHOICES,
        default="custom",
        db_index=True,
    )
    subject = models.CharField(max_length=MAX_SUBJECT_LENGTH, blank=True, default="")
    body_html = models.TextField(blank=True, default="")
    body_text = models.TextField(blank=True, default="")
    tags = models.JSONField(default=list, blank=True)
    is_favorite = models.BooleanField(default=False, db_index=True)
    is_archived = models.BooleanField(default=False, db_index=True)
    usage_count = models.PositiveIntegerField(default=0)
    word_count = models.PositiveIntegerField(default=0)
    character_count = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = "emails_template"
        ordering = ["-updated_at"]
        indexes = [
            models.Index(fields=["user", "-updated_at"], name="idx_tpl_user_updated"),
            models.Index(fields=["user", "category", "-updated_at"], name="idx_tpl_user_cat_upd"),
            models.Index(
                fields=["user", "is_favorite", "-updated_at"], name="idx_tpl_user_fav_upd"
            ),
            models.Index(
                fields=["user", "is_archived", "-updated_at"], name="idx_tpl_user_arch_upd"
            ),
            models.Index(fields=["user", "name"], name="idx_tpl_user_name"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(category__in=[choice[0] for choice in TEMPLATE_CATEGORY_CHOICES]),
                name="ck_emails_tpl_valid_category",
            ),
            models.CheckConstraint(
                condition=Q(category_group__in=[choice[0] for choice in TEMPLATE_GROUP_CHOICES]),
                name="ck_emails_tpl_valid_group",
            ),
        ]

    def __str__(self):
        return f"EmailTemplate<{self.id}> {self.name[:40]}"


class EmailTemplateVariable(BaseModel):
    """Variable metadata for a specific EmailTemplate placeholder ({{variable_name}})."""

    template = models.ForeignKey(
        EmailTemplate,
        on_delete=models.CASCADE,
        related_name="variables",
    )
    variable_name = models.CharField(max_length=MAX_VARIABLE_NAME_LENGTH)
    display_label = models.CharField(max_length=80)
    required = models.BooleanField(default=False)
    default_value = models.CharField(
        max_length=MAX_VARIABLE_VALUE_LENGTH,
        blank=True,
        default="",
    )
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = "emails_template_variable"
        ordering = ["sort_order", "variable_name"]
        indexes = [
            models.Index(fields=["template", "sort_order"], name="idx_tplvar_tpl_order"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["template", "variable_name"],
                name="uq_emails_tplvar_template_name",
            ),
        ]

    def __str__(self):
        return f"EmailTemplateVariable<{self.variable_name}>"


class EmailDraftVersion(BaseModel):
    """Immutable snapshot of an EmailDraft at a meaningful revision checkpoint."""

    draft = models.ForeignKey(
        EmailDraft,
        on_delete=models.CASCADE,
        related_name="versions",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="created_draft_versions",
    )
    version_number = models.PositiveIntegerField()
    subject_snapshot = models.CharField(max_length=MAX_SUBJECT_LENGTH, blank=True, default="")
    body_html_snapshot = models.TextField(blank=True, default="")
    body_text_snapshot = models.TextField(blank=True, default="")
    word_count = models.PositiveIntegerField(default=0)
    character_count = models.PositiveIntegerField(default=0)
    change_description = models.CharField(
        max_length=MAX_VERSION_DESCRIPTION_LENGTH,
        blank=True,
        default="",
    )
    change_source = models.CharField(
        max_length=32,
        choices=VersionChangeSource.choices,
        default=VersionChangeSource.MANUAL_CHECKPOINT,
        db_index=True,
    )

    class Meta:
        db_table = "emails_draft_version"
        ordering = ["-version_number", "-created_at"]
        indexes = [
            models.Index(
                fields=["draft", "-version_number"], name="idx_draftver_draft_vernum"
            ),
            models.Index(
                fields=["created_by", "-created_at"], name="idx_draftver_user_created"
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["draft", "version_number"],
                name="uq_emails_draftver_draft_num",
            ),
            models.CheckConstraint(
                condition=Q(version_number__gte=1),
                name="ck_emails_draftver_num_positive",
            ),
            models.CheckConstraint(
                condition=Q(
                    change_source__in=[choice[0] for choice in VersionChangeSource.choices]
                ),
                name="ck_emails_draftver_valid_src",
            ),
        ]

    def __str__(self):
        return f"EmailDraftVersion<{self.draft_id} v{self.version_number}>"

