"""Service layer for Phase 13 Email Draft Version Management & Visual Comparison."""

from __future__ import annotations

from django.db import transaction
from django.db.models import Max
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError

from apps.emails.constants import (
    MAX_VERSION_DESCRIPTION_LENGTH,
    MAX_VERSIONS_PER_DRAFT,
    VersionChangeSource,
)
from apps.emails.models import EmailDraft, EmailDraftVersion
from apps.emails.services.phase13_helpers import (
    compute_version_diff,
    should_auto_snapshot,
)


@transaction.atomic
def create_draft_version(
    draft: EmailDraft,
    user,
    *,
    change_description: str = "",
    change_source: str = VersionChangeSource.MANUAL_CHECKPOINT,
    subject_override: str | None = None,
    body_html_override: str | None = None,
    body_text_override: str | None = None,
    word_count_override: int | None = None,
    character_count_override: int | None = None,
) -> EmailDraftVersion:
    """Create an immutable version snapshot with atomic incrementing version_number."""
    locked_draft = EmailDraft.objects.select_for_update().get(pk=draft.pk)
    agg = EmailDraftVersion.objects.filter(draft=locked_draft).aggregate(
        max_num=Max("version_number")
    )
    next_number = int(agg["max_num"] or 0) + 1

    valid_sources = {choice[0] for choice in VersionChangeSource.choices}
    normalized_source = (
        change_source if change_source in valid_sources else VersionChangeSource.MANUAL_CHECKPOINT
    )

    version = EmailDraftVersion.objects.create(
        draft=locked_draft,
        created_by=user,
        version_number=next_number,
        subject_snapshot=(
            locked_draft.subject if subject_override is None else subject_override
        ),
        body_html_snapshot=(
            locked_draft.body_html if body_html_override is None else body_html_override
        ),
        body_text_snapshot=(
            locked_draft.body_text if body_text_override is None else body_text_override
        ),
        word_count=(
            locked_draft.word_count if word_count_override is None else int(word_count_override)
        ),
        character_count=(
            locked_draft.character_count
            if character_count_override is None
            else int(character_count_override)
        ),
        change_description=(change_description or "").strip()[:MAX_VERSION_DESCRIPTION_LENGTH],
        change_source=normalized_source,
    )

    # Bound stored snapshots cleanly while retaining the newest MAX_VERSIONS_PER_DRAFT
    version_ids = list(
        EmailDraftVersion.objects.filter(draft=locked_draft)
        .order_by("-version_number")
        .values_list("id", flat=True)
    )
    if len(version_ids) > MAX_VERSIONS_PER_DRAFT:
        stale_ids = version_ids[MAX_VERSIONS_PER_DRAFT:]
        EmailDraftVersion.objects.filter(id__in=stale_ids).delete()

    return version


def maybe_auto_snapshot_on_update(
    draft: EmailDraft,
    user,
    *,
    next_subject: str,
    next_body_text: str,
) -> EmailDraftVersion | None:
    """Snapshot the previous draft content only when a meaningful edit threshold is met.

    Avoids spamming version snapshots during ordinary TipTap autosave keystrokes.
    """
    latest = (
        EmailDraftVersion.objects.filter(draft=draft)
        .order_by("-version_number")
        .only("created_at", "subject_snapshot", "body_text_snapshot")
        .first()
    )

    seconds_since_last = None
    if latest is not None:
        seconds_since_last = max(0.0, (timezone.now() - latest.created_at).total_seconds())
        # Do not duplicate identical snapshot content
        if (
            latest.subject_snapshot == draft.subject
            and latest.body_text_snapshot == draft.body_text
        ):
            return None

    if not should_auto_snapshot(
        draft.subject,
        draft.body_text,
        next_subject,
        next_body_text,
        seconds_since_last,
    ):
        return None

    return create_draft_version(
        draft,
        user,
        change_description="Automatic checkpoint before significant edit",
        change_source=VersionChangeSource.MANUAL_SIGNIFICANT_EDIT,
    )


def list_draft_versions(draft: EmailDraft):
    """Return all versions for a draft newest-first."""
    return EmailDraftVersion.objects.filter(draft=draft).order_by("-version_number", "-created_at")


def get_draft_version(draft: EmailDraft, version_id) -> EmailDraftVersion:
    """Fetch a single version strictly belonging to the given draft."""
    version = EmailDraftVersion.objects.filter(draft=draft, id=version_id).first()
    if version is None:
        raise NotFound("Draft version not found.")
    return version


@transaction.atomic
def restore_draft_version(
    draft: EmailDraft,
    target_version: EmailDraftVersion,
    user,
) -> tuple[EmailDraft, EmailDraftVersion]:
    """Restore a historical version non-destructively by creating a new current version.

    Preserves draft UUID, recipients, attachments, and full prior version history.
    """
    locked_draft = EmailDraft.objects.select_for_update().get(pk=draft.pk)

    latest = (
        EmailDraftVersion.objects.filter(draft=locked_draft)
        .order_by("-version_number")
        .first()
    )
    # Save unsaved current draft state before overwriting if it differs from latest snapshot
    if latest is None or (
        latest.subject_snapshot != locked_draft.subject
        or latest.body_html_snapshot != locked_draft.body_html
    ):
        create_draft_version(
            locked_draft,
            user,
            change_description="Saved automatically before restoring an earlier version",
            change_source=VersionChangeSource.BEFORE_RESTORE,
        )

    locked_draft.subject = target_version.subject_snapshot
    locked_draft.body_html = target_version.body_html_snapshot
    locked_draft.body_text = target_version.body_text_snapshot
    locked_draft.word_count = target_version.word_count
    locked_draft.character_count = target_version.character_count
    locked_draft.version += 1
    locked_draft.save(
        update_fields=[
            "subject",
            "body_html",
            "body_text",
            "word_count",
            "character_count",
            "version",
            "updated_at",
        ]
    )

    restored_snapshot = create_draft_version(
        locked_draft,
        user,
        change_description=f"Restored from version {target_version.version_number}",
        change_source=VersionChangeSource.RESTORED,
    )
    return locked_draft, restored_snapshot


def compare_draft_versions(
    draft: EmailDraft,
    *,
    from_version_id: str | None = None,
    to_version_id: str | None = None,
) -> dict:
    """Compare two stored snapshots (or one snapshot against the current live draft)."""
    versions = list(EmailDraftVersion.objects.filter(draft=draft).order_by("-version_number"))

    def _snapshot_meta(v: EmailDraftVersion) -> dict:
        return {
            "id": str(v.id),
            "version_number": v.version_number,
            "label": f"Version {v.version_number}",
            "subject": v.subject_snapshot,
            "word_count": v.word_count,
            "character_count": v.character_count,
            "change_source": v.change_source,
            "change_description": v.change_description,
            "created_at": v.created_at.isoformat(),
            "is_current_draft": False,
        }

    def _current_meta() -> dict:
        return {
            "id": "current",
            "version_number": None,
            "label": "Current Draft",
            "subject": draft.subject,
            "word_count": draft.word_count,
            "character_count": draft.character_count,
            "change_source": "current_draft",
            "change_description": "Active editor content",
            "created_at": draft.updated_at.isoformat(),
            "is_current_draft": True,
        }

    if from_version_id and to_version_id:
        prev_v = get_draft_version(draft, from_version_id)
        if to_version_id == "current":
            prev_meta = _snapshot_meta(prev_v)
            curr_meta = _current_meta()
            diff = compute_version_diff(
                prev_v.subject_snapshot,
                prev_v.body_text_snapshot,
                draft.subject,
                draft.body_text,
            )
        else:
            curr_v = get_draft_version(draft, to_version_id)
            prev_meta = _snapshot_meta(prev_v)
            curr_meta = _snapshot_meta(curr_v)
            diff = compute_version_diff(
                prev_v.subject_snapshot,
                prev_v.body_text_snapshot,
                curr_v.subject_snapshot,
                curr_v.body_text_snapshot,
            )
    elif from_version_id:
        prev_v = get_draft_version(draft, from_version_id)
        prev_meta = _snapshot_meta(prev_v)
        curr_meta = _current_meta()
        diff = compute_version_diff(
            prev_v.subject_snapshot,
            prev_v.body_text_snapshot,
            draft.subject,
            draft.body_text,
        )
    else:
        if len(versions) >= 2:
            curr_v = versions[0]
            prev_v = versions[1]
            prev_meta = _snapshot_meta(prev_v)
            curr_meta = _snapshot_meta(curr_v)
            diff = compute_version_diff(
                prev_v.subject_snapshot,
                prev_v.body_text_snapshot,
                curr_v.subject_snapshot,
                curr_v.body_text_snapshot,
            )
        elif len(versions) == 1:
            prev_v = versions[0]
            prev_meta = _snapshot_meta(prev_v)
            curr_meta = _current_meta()
            diff = compute_version_diff(
                prev_v.subject_snapshot,
                prev_v.body_text_snapshot,
                draft.subject,
                draft.body_text,
            )
        else:
            raise ValidationError(
                {"detail": "At least one saved version is required to compare revisions."}
            )

    return {
        "draft_id": str(draft.id),
        "previous": prev_meta,
        "current": curr_meta,
        "comparison": diff,
    }


def delete_draft_version(draft: EmailDraft, version: EmailDraftVersion) -> None:
    """Delete an older version snapshot while protecting the latest version."""
    latest = (
        EmailDraftVersion.objects.filter(draft=draft)
        .order_by("-version_number")
        .only("id")
        .first()
    )
    if latest and latest.id == version.id:
        raise ValidationError(
            {"detail": "The most recent version cannot be deleted. Create a newer checkpoint first."}
        )
    version.delete()
