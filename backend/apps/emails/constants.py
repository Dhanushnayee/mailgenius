"""Constants, enums, and allowlists for Phase 08 local email drafts and attachments."""

from django.db import models


class DraftStatus(models.TextChoices):
    DRAFT = "draft", "Draft"
    READY = "ready", "Ready to review"
    ARCHIVED = "archived", "Archived"
    SENT = "sent", "Sent (Accepted by Gmail)"


USER_EDITABLE_DRAFT_STATUSES = (
    (DraftStatus.DRAFT, "Draft"),
    (DraftStatus.READY, "Ready to review"),
    (DraftStatus.ARCHIVED, "Archived"),
)


class DraftSourceType(models.TextChoices):
    MANUAL = "manual", "Manual"
    TEMPLATE = "template", "From Template"
    AI_GENERATED = "ai_generated", "AI Generated"
    AI_IMPROVED = "ai_improved", "AI Improved"
    SMART_REPLY = "smart_reply", "Smart Reply"
    SUMMARIZED = "summarized", "AI Summarized"
    TRANSLATED = "translated", "AI Translated"
    DUPLICATED = "duplicated", "Duplicated"


class VersionChangeSource(models.TextChoices):
    INITIAL = "initial", "Initial Draft"
    MANUAL_CHECKPOINT = "manual_checkpoint", "Manual Checkpoint"
    MANUAL_SIGNIFICANT_EDIT = "manual_significant_edit", "Significant Edit"
    BEFORE_TEMPLATE_APPLY = "before_template_apply", "Before Template Apply"
    BEFORE_AI_REPLACE = "before_ai_replace", "Before AI Replacement"
    BEFORE_RESTORE = "before_restore", "Before Version Restore"
    RESTORED = "restored", "Restored Version"
    SENT_SNAPSHOT = "sent_snapshot", "Accepted by Gmail Snapshot"


ALLOWED_ATTACHMENT_EXTENSIONS = frozenset(
    {
        ".pdf",
        ".doc",
        ".docx",
        ".xls",
        ".xlsx",
        ".ppt",
        ".pptx",
        ".txt",
        ".csv",
        ".png",
        ".jpg",
        ".jpeg",
        ".webp",
        ".gif",
        ".zip",
    }
)

BLOCKED_EXECUTABLE_EXTENSIONS = frozenset(
    {
        ".exe",
        ".bat",
        ".cmd",
        ".com",
        ".scr",
        ".msi",
        ".dll",
        ".sh",
        ".bash",
        ".zsh",
        ".ps1",
        ".psm1",
        ".vbs",
        ".vbe",
        ".js",
        ".mjs",
        ".cjs",
        ".jar",
        ".war",
        ".php",
        ".phtml",
        ".py",
        ".pyc",
        ".rb",
        ".pl",
        ".html",
        ".htm",
        ".xhtml",
        ".svg",
        ".hta",
        ".app",
        ".dmg",
        ".pkg",
        ".deb",
        ".rpm",
    }
)

ALLOWED_ATTACHMENT_CONTENT_TYPES = frozenset(
    {
        "application/pdf",
        "application/msword",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/vnd.ms-excel",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "application/vnd.ms-powerpoint",
        "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        "text/plain",
        "text/csv",
        "application/csv",
        "image/png",
        "image/jpeg",
        "image/webp",
        "image/gif",
        "application/zip",
        "application/x-zip-compressed",
        "application/octet-stream",
    }
)

MAX_RECIPIENTS_PER_FIELD = 50
MAX_TOTAL_RECIPIENTS = 100
MAX_SUBJECT_LENGTH = 255
MAX_BODY_HTML_BYTES = 512 * 1024  # 512 KB sanitized HTML safety cap

# Phase 13 exports from pure-Python helper module
from apps.emails.services.phase13_helpers import (  # noqa: E402, F401
    MAX_SEARCH_QUERY_LENGTH,
    MAX_SEARCH_TERMS,
    MAX_TEMPLATE_DESCRIPTION_LENGTH,
    MAX_TEMPLATE_NAME_LENGTH,
    MAX_TEMPLATE_TAG_LENGTH,
    MAX_TEMPLATE_TAGS,
    MAX_TEMPLATE_VARIABLES,
    MAX_VARIABLE_NAME_LENGTH,
    MAX_VARIABLE_VALUE_LENGTH,
    MAX_VERSION_DESCRIPTION_LENGTH,
    MAX_VERSIONS_PER_DRAFT,
    SIGNIFICANT_EDIT_CHAR_DELTA,
    SIGNIFICANT_EDIT_COOLDOWN_SECONDS,
    STANDARD_TEMPLATE_VARIABLES,
    TEMPLATE_CATEGORY_CHOICES,
    TEMPLATE_CATEGORY_GROUPS,
    TEMPLATE_CATEGORY_LOOKUP,
    TEMPLATE_GROUP_CHOICES,
)

