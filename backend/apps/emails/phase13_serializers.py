"""DRF serializers for Phase 13 Templates, Email History, Draft Versions, and Advanced Search."""

from rest_framework import serializers

from apps.emails.constants import (
    MAX_SUBJECT_LENGTH,
    MAX_TEMPLATE_DESCRIPTION_LENGTH,
    MAX_TEMPLATE_NAME_LENGTH,
    MAX_VARIABLE_NAME_LENGTH,
    MAX_VARIABLE_VALUE_LENGTH,
    MAX_VERSION_DESCRIPTION_LENGTH,
    TEMPLATE_CATEGORY_LOOKUP,
    VersionChangeSource,
)
from apps.emails.models import (
    EmailDraft,
    EmailDraftVersion,
    EmailTemplate,
    EmailTemplateVariable,
)
from apps.emails.serializers import EmailAttachmentSerializer
from apps.emails.services.history_service import AI_SOURCE_TYPES
from apps.emails.services.phase13_helpers import (
    get_category_info,
    is_valid_variable_name,
)


# ---------------------------------------------------------------------------
# Template Serializers
# ---------------------------------------------------------------------------


class EmailTemplateVariableSerializer(serializers.ModelSerializer):
    class Meta:
        model = EmailTemplateVariable
        fields = [
            "id",
            "variable_name",
            "display_label",
            "required",
            "default_value",
            "sort_order",
        ]
        read_only_fields = ["id"]


class TemplateVariableInputSerializer(serializers.Serializer):
    variable_name = serializers.CharField(max_length=MAX_VARIABLE_NAME_LENGTH)
    display_label = serializers.CharField(max_length=80, required=False, allow_blank=True, default="")
    required = serializers.BooleanField(required=False, default=False)
    default_value = serializers.CharField(
        max_length=MAX_VARIABLE_VALUE_LENGTH,
        required=False,
        allow_blank=True,
        default="",
    )

    def validate_variable_name(self, value: str) -> str:
        cleaned = (value or "").strip()
        if not is_valid_variable_name(cleaned):
            raise serializers.ValidationError(
                "Variable names must start with a letter and contain only letters, numbers, and underscores."
            )
        return cleaned


class EmailTemplateSerializer(serializers.ModelSerializer):
    variables = EmailTemplateVariableSerializer(many=True, read_only=True)
    category_label = serializers.SerializerMethodField()
    category_group_label = serializers.SerializerMethodField()
    snippet = serializers.SerializerMethodField()

    class Meta:
        model = EmailTemplate
        fields = [
            "id",
            "name",
            "description",
            "category",
            "category_label",
            "category_group",
            "category_group_label",
            "subject",
            "body_html",
            "body_text",
            "snippet",
            "tags",
            "variables",
            "is_favorite",
            "is_archived",
            "usage_count",
            "word_count",
            "character_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "category_label",
            "category_group",
            "category_group_label",
            "body_text",
            "snippet",
            "variables",
            "usage_count",
            "word_count",
            "character_count",
            "created_at",
            "updated_at",
        ]

    def get_category_label(self, obj: EmailTemplate) -> str:
        info = TEMPLATE_CATEGORY_LOOKUP.get(obj.category)
        return info["label"] if info else obj.category

    def get_category_group_label(self, obj: EmailTemplate) -> str:
        info = TEMPLATE_CATEGORY_LOOKUP.get(obj.category)
        return info["group_label"] if info else obj.category_group

    def get_snippet(self, obj: EmailTemplate) -> str:
        text = " ".join((obj.body_text or "").split())
        if len(text) <= 150:
            return text
        return f"{text[:147]}..."


class EmailTemplateCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=MAX_TEMPLATE_NAME_LENGTH)
    description = serializers.CharField(
        max_length=MAX_TEMPLATE_DESCRIPTION_LENGTH,
        required=False,
        allow_blank=True,
        default="",
    )
    category = serializers.CharField(max_length=48, required=False, default="custom")
    subject = serializers.CharField(
        max_length=MAX_SUBJECT_LENGTH,
        required=False,
        allow_blank=True,
        default="",
    )
    body_html = serializers.CharField(required=False, allow_blank=True, default="")
    tags = serializers.ListField(
        child=serializers.CharField(max_length=40),
        required=False,
        default=list,
    )
    variables = TemplateVariableInputSerializer(many=True, required=False)
    is_favorite = serializers.BooleanField(required=False, default=False)
    is_archived = serializers.BooleanField(required=False, default=False)

    def validate_category(self, value: str) -> str:
        info = get_category_info(value)
        if not info:
            raise serializers.ValidationError("Select a valid template category.")
        return info["id"]


class EmailTemplateUpdateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=MAX_TEMPLATE_NAME_LENGTH, required=False)
    description = serializers.CharField(
        max_length=MAX_TEMPLATE_DESCRIPTION_LENGTH,
        required=False,
        allow_blank=True,
    )
    category = serializers.CharField(max_length=48, required=False)
    subject = serializers.CharField(
        max_length=MAX_SUBJECT_LENGTH,
        required=False,
        allow_blank=True,
    )
    body_html = serializers.CharField(required=False, allow_blank=True)
    tags = serializers.ListField(
        child=serializers.CharField(max_length=40),
        required=False,
    )
    variables = TemplateVariableInputSerializer(many=True, required=False)
    is_favorite = serializers.BooleanField(required=False)
    is_archived = serializers.BooleanField(required=False)

    def validate_category(self, value: str) -> str:
        info = get_category_info(value)
        if not info:
            raise serializers.ValidationError("Select a valid template category.")
        return info["id"]


class EmailTemplatePreviewSerializer(serializers.Serializer):
    variables = serializers.DictField(
        child=serializers.CharField(allow_blank=True, allow_null=True),
        required=False,
        default=dict,
    )
    strict_required = serializers.BooleanField(required=False, default=False)
    record_usage = serializers.BooleanField(required=False, default=False)


# ---------------------------------------------------------------------------
# Draft Version Serializers
# ---------------------------------------------------------------------------


class EmailDraftVersionSerializer(serializers.ModelSerializer):
    change_source_label = serializers.SerializerMethodField()
    snippet = serializers.SerializerMethodField()

    class Meta:
        model = EmailDraftVersion
        fields = [
            "id",
            "draft_id",
            "version_number",
            "subject_snapshot",
            "body_html_snapshot",
            "body_text_snapshot",
            "snippet",
            "word_count",
            "character_count",
            "change_description",
            "change_source",
            "change_source_label",
            "created_at",
        ]
        read_only_fields = fields

    def get_change_source_label(self, obj: EmailDraftVersion) -> str:
        return obj.get_change_source_display()

    def get_snippet(self, obj: EmailDraftVersion) -> str:
        text = " ".join((obj.body_text_snapshot or "").split())
        if len(text) <= 140:
            return text
        return f"{text[:137]}..."


class EmailDraftVersionCreateSerializer(serializers.Serializer):
    change_description = serializers.CharField(
        max_length=MAX_VERSION_DESCRIPTION_LENGTH,
        required=False,
        allow_blank=True,
        default="",
    )
    change_source = serializers.ChoiceField(
        choices=VersionChangeSource.choices,
        required=False,
        default=VersionChangeSource.MANUAL_CHECKPOINT,
    )


# ---------------------------------------------------------------------------
# Email History Serializers
# ---------------------------------------------------------------------------


class EmailHistoryListItemSerializer(serializers.ModelSerializer):
    snippet = serializers.SerializerMethodField()
    attachment_count = serializers.IntegerField(read_only=True)
    version_count = serializers.IntegerField(read_only=True)
    is_favorite = serializers.BooleanField(source="is_starred", read_only=True)
    is_archived = serializers.SerializerMethodField()
    is_deleted = serializers.SerializerMethodField()
    ai_generated = serializers.SerializerMethodField()
    source_template_id = serializers.UUIDField(read_only=True)
    source_template_name = serializers.SerializerMethodField()
    source_template_category = serializers.SerializerMethodField()
    ai_metadata = serializers.SerializerMethodField()

    class Meta:
        model = EmailDraft
        fields = [
            "id",
            "from_email",
            "to_recipients",
            "cc_recipients",
            "bcc_recipients",
            "subject",
            "snippet",
            "status",
            "source_type",
            "ai_operation",
            "ai_generated",
            "word_count",
            "character_count",
            "is_starred",
            "is_favorite",
            "is_archived",
            "is_deleted",
            "deleted_at",
            "version",
            "attachment_count",
            "version_count",
            "source_template_id",
            "source_template_name",
            "source_template_category",
            "ai_metadata",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_snippet(self, obj: EmailDraft) -> str:
        text = " ".join((obj.body_text or "").split())
        if len(text) <= 150:
            return text
        return f"{text[:147]}..."

    def get_is_archived(self, obj: EmailDraft) -> bool:
        return obj.status == "archived"

    def get_is_deleted(self, obj: EmailDraft) -> bool:
        return obj.deleted_at is not None

    def get_ai_generated(self, obj: EmailDraft) -> bool:
        ai_map = self.context.get("ai_metadata_map") or {}
        meta = ai_map.get(str(obj.id)) or {}
        return (
            obj.source_type in AI_SOURCE_TYPES
            or bool(obj.ai_operation)
            or bool(meta.get("has_ai_activity"))
        )

    def get_source_template_name(self, obj: EmailDraft) -> str | None:
        return obj.source_template.name if obj.source_template else None

    def get_source_template_category(self, obj: EmailDraft) -> str | None:
        return obj.source_template.category if obj.source_template else None

    def get_ai_metadata(self, obj: EmailDraft) -> dict:
        ai_map = self.context.get("ai_metadata_map") or {}
        return ai_map.get(
            str(obj.id),
            {
                "has_ai_activity": False,
                "generation_count": 0,
                "improvement_count": 0,
                "intelligence_count": 0,
                "operations": [],
            },
        )


class EmailHistoryDetailSerializer(EmailHistoryListItemSerializer):
    attachments = EmailAttachmentSerializer(many=True, read_only=True)

    class Meta(EmailHistoryListItemSerializer.Meta):
        fields = EmailHistoryListItemSerializer.Meta.fields + [
            "body_html",
            "body_text",
            "attachments",
        ]
        read_only_fields = fields
