"""DRF serializers for Phase 08 local EmailDraft and EmailAttachment APIs."""

from rest_framework import serializers

from apps.emails.constants import (
    DraftSourceType,
    DraftStatus,
    MAX_RECIPIENTS_PER_FIELD,
    MAX_SUBJECT_LENGTH,
    MAX_TOTAL_RECIPIENTS,
    MAX_VERSION_DESCRIPTION_LENGTH,
    USER_EDITABLE_DRAFT_STATUSES,
    VersionChangeSource,
)
from apps.emails.models import EmailAttachment, EmailDraft
from core.validators import normalize_email_address, validate_no_crlf


def _validate_recipient_list(value, field_label):
    if value is None:
        return []
    if not isinstance(value, list):
        raise serializers.ValidationError(f"{field_label} must be a list of email addresses.")
    if len(value) > MAX_RECIPIENTS_PER_FIELD:
        raise serializers.ValidationError(
            f"You can add at most {MAX_RECIPIENTS_PER_FIELD} recipients in {field_label}."
        )

    deduped = []
    seen = set()
    invalid = []
    for raw in value:
        if not isinstance(raw, str):
            invalid.append(str(raw))
            continue
        cleaned = raw.strip()
        if not cleaned:
            continue
        try:
            validate_no_crlf(cleaned)
            normalized = normalize_email_address(cleaned)
        except Exception:
            invalid.append(cleaned)
            continue
        if normalized not in seen:
            seen.add(normalized)
            deduped.append(normalized)

    if invalid:
        sample = ", ".join(invalid[:3])
        raise serializers.ValidationError(
            f"Invalid email address(es) in {field_label}: {sample}."
        )

    return deduped


class EmailAttachmentSerializer(serializers.ModelSerializer):
    """Safe public representation of a user-owned email attachment (never exposes storage paths)."""

    download_url = serializers.SerializerMethodField()

    class Meta:
        model = EmailAttachment
        fields = [
            "id",
            "draft_id",
            "original_filename",
            "content_type",
            "file_size",
            "uploaded_at",
            "download_url",
        ]
        read_only_fields = fields

    def get_download_url(self, obj):
        return f"/api/v1/emails/attachments/{obj.id}/download/"


class EmailDraftSerializer(serializers.ModelSerializer):
    """Full representation of a local EmailDraft with attachments, version count, and preview snippet."""

    attachments = EmailAttachmentSerializer(many=True, read_only=True)
    attachment_count = serializers.SerializerMethodField()
    version_count = serializers.SerializerMethodField()
    snippet = serializers.SerializerMethodField()
    source_template_id = serializers.UUIDField(read_only=True)
    source_template_name = serializers.SerializerMethodField()

    class Meta:
        model = EmailDraft
        fields = [
            "id",
            "from_email",
            "to_recipients",
            "cc_recipients",
            "bcc_recipients",
            "subject",
            "body_html",
            "body_text",
            "snippet",
            "status",
            "source_type",
            "ai_operation",
            "source_template_id",
            "source_template_name",
            "word_count",
            "character_count",
            "is_starred",
            "version",
            "version_count",
            "attachment_count",
            "attachments",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "body_text",
            "snippet",
            "word_count",
            "character_count",
            "version",
            "version_count",
            "source_template_id",
            "source_template_name",
            "attachment_count",
            "attachments",
            "created_at",
            "updated_at",
        ]

    def get_attachment_count(self, obj):
        annotated = getattr(obj, "attachment_count_db", None)
        if annotated is not None:
            return annotated
        return obj.attachments.count()

    def get_version_count(self, obj):
        annotated = getattr(obj, "version_count_db", None)
        if annotated is not None:
            return annotated
        return obj.versions.count()

    def get_source_template_name(self, obj):
        return obj.source_template.name if obj.source_template_id and obj.source_template else None

    def get_snippet(self, obj):
        text = (obj.body_text or "").strip().replace("\n", " ")
        if len(text) <= 160:
            return text
        return f"{text[:157].rstrip()}..."


class EmailDraftWriteSerializer(serializers.Serializer):
    """Validated input payload for creating or updating local drafts."""

    from_email = serializers.EmailField(required=False, allow_blank=True, max_length=254)
    to_recipients = serializers.ListField(
        child=serializers.CharField(max_length=254),
        required=False,
        default=list,
    )
    cc_recipients = serializers.ListField(
        child=serializers.CharField(max_length=254),
        required=False,
        default=list,
    )
    bcc_recipients = serializers.ListField(
        child=serializers.CharField(max_length=254),
        required=False,
        default=list,
    )
    subject = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=MAX_SUBJECT_LENGTH,
        validators=[validate_no_crlf],
    )
    body_html = serializers.CharField(required=False, allow_blank=True)
    status = serializers.ChoiceField(
        choices=USER_EDITABLE_DRAFT_STATUSES,
        required=False,
        default=DraftStatus.DRAFT,
    )
    is_starred = serializers.BooleanField(required=False)
    source_type = serializers.ChoiceField(
        choices=DraftSourceType.choices,
        required=False,
    )
    ai_operation = serializers.CharField(required=False, allow_blank=True, max_length=64)
    source_template_id = serializers.UUIDField(required=False, allow_null=True)
    create_snapshot = serializers.BooleanField(required=False, default=False)
    change_source = serializers.ChoiceField(
        choices=VersionChangeSource.choices,
        required=False,
    )
    change_description = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=MAX_VERSION_DESCRIPTION_LENGTH,
    )

    def validate_from_email(self, value):
        if not value:
            return ""
        validate_no_crlf(value)
        try:
            return normalize_email_address(value)
        except ValueError as exc:
            raise serializers.ValidationError("Enter a valid sender email address.") from exc

    def validate_to_recipients(self, value):
        return _validate_recipient_list(value, "To")

    def validate_cc_recipients(self, value):
        return _validate_recipient_list(value, "CC")

    def validate_bcc_recipients(self, value):
        return _validate_recipient_list(value, "BCC")

    def validate(self, attrs):
        total = (
            len(attrs.get("to_recipients", []))
            + len(attrs.get("cc_recipients", []))
            + len(attrs.get("bcc_recipients", []))
        )
        if total > MAX_TOTAL_RECIPIENTS:
            raise serializers.ValidationError(
                {
                    "to_recipients": [
                        f"Combined To, CC, and BCC recipients cannot exceed {MAX_TOTAL_RECIPIENTS}."
                    ]
                }
            )
        return attrs


class AttachmentUploadSerializer(serializers.Serializer):
    """Multipart file upload schema for OpenAPI documentation."""

    file = serializers.FileField(required=True)
