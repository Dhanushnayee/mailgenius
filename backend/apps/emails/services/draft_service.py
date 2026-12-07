"""User-scoped business logic for Phase 08 local email drafts, search, and filtering."""

from django.db import transaction
from django.db.models import Count, Q
from rest_framework import status

from apps.emails.constants import (
    DraftSourceType,
    DraftStatus,
    MAX_BODY_HTML_BYTES,
    VersionChangeSource,
)
from apps.emails.models import EmailDraft, EmailTemplate
from apps.emails.sanitizer import sanitize_email_html
from apps.emails.services.attachment_service import (
    EmailServiceError,
    delete_attachment_storage_safely,
)
from apps.emails.services.version_service import (
    create_draft_version,
    maybe_auto_snapshot_on_update,
)

SORT_MAPPING = {
    "updated_desc": "-updated_at",
    "updated_asc": "updated_at",
    "created_desc": "-created_at",
    "created_asc": "created_at",
    "subject_asc": "subject",
    "subject_desc": "-subject",
}


def get_user_drafts_queryset(
    user,
    *,
    query="",
    status_filter="",
    starred=None,
    has_attachments=None,
    sort="updated_desc",
):
    """Return a strictly user-scoped, active (non-deleted), filtered, and sorted EmailDraft queryset."""
    qs = (
        EmailDraft.objects.filter(user=user, deleted_at__isnull=True)
        .select_related("source_template")
        .prefetch_related("attachments")
        .annotate(
            attachment_count_db=Count("attachments", distinct=True),
            version_count_db=Count("versions", distinct=True),
        )
    )

    cleaned_status = str(status_filter or "").strip().lower()
    valid_statuses = {choice[0] for choice in DraftStatus.choices}
    if cleaned_status and cleaned_status != "all" and cleaned_status in valid_statuses:
        qs = qs.filter(status=cleaned_status)

    if starred is True:
        qs = qs.filter(is_starred=True)
    elif starred is False:
        qs = qs.filter(is_starred=False)

    if has_attachments is True:
        qs = qs.filter(attachment_count_db__gt=0)
    elif has_attachments is False:
        qs = qs.filter(attachment_count_db=0)

    cleaned_query = str(query or "").strip()
    if cleaned_query:
        # Parameterized ORM filters across subject, body_text, and JSON recipient arrays
        qs = qs.filter(
            Q(subject__icontains=cleaned_query)
            | Q(body_text__icontains=cleaned_query)
            | Q(from_email__icontains=cleaned_query)
            | Q(to_recipients__icontains=cleaned_query)
            | Q(cc_recipients__icontains=cleaned_query)
            | Q(bcc_recipients__icontains=cleaned_query)
        )

    order_field = SORT_MAPPING.get(str(sort or "").strip().lower(), "-updated_at")
    return qs.order_by(order_field, "-updated_at")


def _validate_and_sanitize_body(raw_html):
    raw_str = raw_html or ""
    if len(raw_str.encode("utf-8")) > MAX_BODY_HTML_BYTES:
        raise EmailServiceError(
            "Email body exceeds the maximum allowed size of 512 KB.",
            code="BODY_TOO_LARGE",
            status_code=status.HTTP_400_BAD_REQUEST,
            errors={"body_html": ["Email content is too large."]},
        )
    return sanitize_email_html(raw_str)


def _resolve_user_template(user, template_id):
    if not template_id:
        return None
    return EmailTemplate.objects.filter(user=user, id=template_id).first()


def create_draft(*, user, validated_data) -> EmailDraft:
    """Create a new user-owned local EmailDraft with server-sanitized HTML and initial snapshot."""
    clean_html, plain_text, word_count, char_count = _validate_and_sanitize_body(
        validated_data.get("body_html", "")
    )
    from_email = (validated_data.get("from_email") or user.email).strip().lower()
    source_type = validated_data.get("source_type") or DraftSourceType.MANUAL
    ai_operation = (validated_data.get("ai_operation") or "").strip()[:64]
    source_template = _resolve_user_template(user, validated_data.get("source_template_id"))

    draft = EmailDraft.objects.create(
        user=user,
        from_email=from_email,
        to_recipients=validated_data.get("to_recipients", []),
        cc_recipients=validated_data.get("cc_recipients", []),
        bcc_recipients=validated_data.get("bcc_recipients", []),
        subject=(validated_data.get("subject") or "").strip(),
        body_html=clean_html,
        body_text=plain_text,
        word_count=word_count,
        character_count=char_count,
        status=validated_data.get("status", DraftStatus.DRAFT),
        is_starred=bool(validated_data.get("is_starred", False)),
        source_type=source_type,
        ai_operation=ai_operation,
        source_template=source_template,
    )

    # Create initial v1 snapshot if the draft starts with meaningful content
    if draft.subject or draft.body_text:
        create_draft_version(
            draft,
            user,
            change_description=(
                f"Created from template '{source_template.name}'"
                if source_template
                else "Initial draft version"
            ),
            change_source=VersionChangeSource.INITIAL,
        )
    return draft


def update_draft(*, user, draft: EmailDraft, validated_data) -> EmailDraft:
    """Update an existing user-owned local EmailDraft safely with smart version snapshotting."""
    if draft.user_id != user.id:
        raise EmailServiceError(
            "Draft not found.",
            code="DRAFT_NOT_FOUND",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    next_subject = (
        (validated_data["subject"] or "").strip() if "subject" in validated_data else draft.subject
    )
    sanitized_body = None
    if "body_html" in validated_data:
        sanitized_body = _validate_and_sanitize_body(validated_data["body_html"])
        next_body_text = sanitized_body[1]
    else:
        next_body_text = draft.body_text

    # Explicit pre-replacement snapshot (e.g., before applying template or AI replacement)
    if validated_data.get("create_snapshot"):
        if draft.subject or draft.body_text:
            create_draft_version(
                draft,
                user,
                change_description=validated_data.get("change_description", ""),
                change_source=validated_data.get(
                    "change_source", VersionChangeSource.MANUAL_CHECKPOINT
                ),
            )
    elif "subject" in validated_data or "body_html" in validated_data:
        # Non-spam auto-snapshot only on significant edit or after cooldown
        maybe_auto_snapshot_on_update(
            draft,
            user,
            next_subject=next_subject,
            next_body_text=next_body_text,
        )

    update_fields = ["updated_at", "version"]

    if "from_email" in validated_data and validated_data["from_email"]:
        draft.from_email = validated_data["from_email"].strip().lower()
        update_fields.append("from_email")

    for recipient_field in ("to_recipients", "cc_recipients", "bcc_recipients"):
        if recipient_field in validated_data:
            setattr(draft, recipient_field, validated_data[recipient_field])
            update_fields.append(recipient_field)

    if "subject" in validated_data:
        draft.subject = next_subject
        update_fields.append("subject")

    if sanitized_body is not None:
        clean_html, plain_text, word_count, char_count = sanitized_body
        draft.body_html = clean_html
        draft.body_text = plain_text
        draft.word_count = word_count
        draft.character_count = char_count
        update_fields.extend(["body_html", "body_text", "word_count", "character_count"])

    if "status" in validated_data:
        draft.status = validated_data["status"]
        update_fields.append("status")

    if "is_starred" in validated_data:
        draft.is_starred = bool(validated_data["is_starred"])
        update_fields.append("is_starred")

    if "source_type" in validated_data and validated_data["source_type"]:
        draft.source_type = validated_data["source_type"]
        update_fields.append("source_type")

    if "ai_operation" in validated_data:
        draft.ai_operation = (validated_data["ai_operation"] or "").strip()[:64]
        update_fields.append("ai_operation")

    if "source_template_id" in validated_data:
        draft.source_template = _resolve_user_template(
            user, validated_data.get("source_template_id")
        )
        update_fields.append("source_template")

    draft.version += 1
    draft.save(update_fields=list(dict.fromkeys(update_fields)))
    return draft


def delete_draft(*, user, draft: EmailDraft):
    """Delete a user-owned draft and safely clean up all linked attachment objects on commit."""
    if draft.user_id != user.id:
        raise EmailServiceError(
            "Draft not found.",
            code="DRAFT_NOT_FOUND",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    storage_keys = list(draft.attachments.values_list("storage_key", flat=True))
    with transaction.atomic():
        draft.delete()
        if storage_keys:
            transaction.on_commit(
                lambda: [
                    delete_attachment_storage_safely(key, expected_user_id=user.id)
                    for key in storage_keys
                ]
            )
