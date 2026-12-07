"""Django TextChoices enums for Phase 15 Read-Only Gmail models."""

from django.db import models


class GmailLabelType(models.TextChoices):
    SYSTEM = "system", "System"
    USER = "user", "User"


class GmailSyncStatus(models.TextChoices):
    NOT_STARTED = "not_started", "Not Synchronized"
    QUEUED = "queued", "Queued"
    RUNNING = "running", "Running"
    COMPLETED = "completed", "Completed"
    PAUSED = "paused", "Paused"
    FAILED = "failed", "Failed"
    REAUTHORIZATION_REQUIRED = "reauthorization_required", "Reauthorization Required"
    DISCONNECTED = "disconnected", "Disconnected"


class GmailSyncRunType(models.TextChoices):
    INITIAL = "initial", "Initial Sync"
    INCREMENTAL = "incremental", "Incremental Sync"
    LABELS = "labels", "Labels Sync"
    DRAFTS = "drafts", "Drafts Sync"
    RECOVERY = "recovery", "Recovery Sync"


class GmailSyncRunStatus(models.TextChoices):
    RUNNING = "running", "Running"
    COMPLETED = "completed", "Completed"
    FAILED = "failed", "Failed"
    CANCELLED = "cancelled", "Cancelled"


class GmailDraftSyncStatus(models.TextChoices):
    SYNCED = "synced", "Synced"
    UPDATED = "updated", "Updated"
    DELETED_ON_PROVIDER = "deleted_on_provider", "Deleted in Gmail"


class EmailSendStatus(models.TextChoices):
    """Accurate send lifecycle statuses (never claims recipient inbox delivery/open/read)."""

    DRAFT = "draft", "Draft"
    QUEUED = "queued", "Queued"
    SENDING = "sending", "Sending"
    SENT = "sent", "Accepted by Gmail"
    FAILED = "failed", "Send Failed"
    UNKNOWN = "unknown", "Outcome Uncertain"
    PENDING_CONFIRMATION = "pending_confirmation", "Pending Confirmation"
    CANCELLED = "cancelled", "Cancelled"


class OutgoingAttachmentStatus(models.TextChoices):
    UPLOADED = "uploaded", "Uploaded"
    ATTACHED = "attached", "Attached"
    SENT = "sent", "Sent"
    EXPIRED = "expired", "Expired"
    DELETED = "deleted", "Deleted"

