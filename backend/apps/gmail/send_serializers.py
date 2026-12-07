"""DRF serializers for Phase 16 Real Gmail Sending, Outgoing Attachments & Sent History APIs."""

from __future__ import annotations

from rest_framework import serializers

from apps.gmail.constants import EmailSendStatus
from apps.gmail.mime_builder import MAX_SUBJECT_LENGTH


class GmailSendPreviewRequestSerializer(serializers.Serializer):
    """Input validator for POST /api/v1/gmail/send/preview/."""

    draft_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    from_email = serializers.CharField(
        required=False,
        allow_blank=True,
        allow_null=True,
        max_length=254,
        default="",
    )
    to_recipients = serializers.ListField(
        child=serializers.CharField(max_length=254, allow_blank=True),
        required=False,
        default=list,
    )
    cc_recipients = serializers.ListField(
        child=serializers.CharField(max_length=254, allow_blank=True),
        required=False,
        default=list,
    )
    bcc_recipients = serializers.ListField(
        child=serializers.CharField(max_length=254, allow_blank=True),
        required=False,
        default=list,
    )
    subject = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=MAX_SUBJECT_LENGTH,
        default="",
    )
    body_html = serializers.CharField(required=False, allow_blank=True, default="")
    body_text = serializers.CharField(required=False, allow_blank=True, default="")
    attachment_ids = serializers.ListField(
        child=serializers.UUIDField(),
        required=False,
        allow_null=True,
        default=None,
    )


class GmailSendRequestSerializer(GmailSendPreviewRequestSerializer):
    """Input validator for POST /api/v1/gmail/send/ requiring explicit idempotency_key."""

    idempotency_key = serializers.CharField(
        required=True,
        min_length=8,
        max_length=128,
        help_text="Unique client-generated key (8-128 safe ASCII chars) guaranteeing idempotent sending.",
    )
    expected_draft_version = serializers.IntegerField(
        required=False,
        allow_null=True,
        min_value=0,
        default=None,
    )
    expected_draft_updated_at = serializers.CharField(
        required=False,
        allow_blank=True,
        allow_null=True,
        max_length=64,
        default=None,
    )
    retried_from_attempt_id = serializers.UUIDField(
        required=False,
        allow_null=True,
        default=None,
    )
    confirmed_by_user = serializers.BooleanField(
        required=False,
        default=True,
        help_text="Explicit user confirmation flag (emails are never sent automatically).",
    )

    def validate_confirmed_by_user(self, value):
        if value is False:
            raise serializers.ValidationError(
                "Explicit user confirmation is required before sending an email."
            )
        return value


class GmailOutgoingAttachmentUploadSerializer(serializers.Serializer):
    """Input validator for POST /api/v1/gmail/attachments/upload/."""

    file = serializers.FileField(required=True)
    draft_id = serializers.UUIDField(required=False, allow_null=True, default=None)


class GmailOutgoingAttachmentSerializer(serializers.Serializer):
    id = serializers.UUIDField(read_only=True)
    source = serializers.CharField(read_only=True)
    draft_id = serializers.UUIDField(read_only=True, allow_null=True)
    send_attempt_id = serializers.UUIDField(read_only=True, allow_null=True)
    original_filename = serializers.CharField(read_only=True)
    content_type = serializers.CharField(read_only=True)
    file_size = serializers.IntegerField(read_only=True)
    status = serializers.CharField(read_only=True)
    is_temporary = serializers.BooleanField(read_only=True)
    expires_at = serializers.DateTimeField(read_only=True, allow_null=True)
    uploaded_at = serializers.DateTimeField(read_only=True, allow_null=True)


class GmailSentHistoryQuerySerializer(serializers.Serializer):
    """Query parameter validator for sent-email list and search endpoints."""

    q = serializers.CharField(required=False, allow_blank=True, max_length=200, default="")
    status = serializers.ChoiceField(
        choices=["all", *EmailSendStatus.values],
        required=False,
        default="all",
    )
    date_from = serializers.CharField(required=False, allow_blank=True, max_length=40, default="")
    date_to = serializers.CharField(required=False, allow_blank=True, max_length=40, default="")
    page = serializers.IntegerField(required=False, min_value=1, default=1)
    page_size = serializers.IntegerField(required=False, min_value=1, max_value=50, default=20)
