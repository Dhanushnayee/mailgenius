"""DRF input serializers for Phase 18 REST APIs (strict validation, zero secrets)."""

from rest_framework import serializers


class ScheduledEmailCreateSerializer(serializers.Serializer):
    draft_id = serializers.UUIDField(required=False, allow_null=True)
    sender_connection_id = serializers.UUIDField(required=False, allow_null=True)
    from_email = serializers.EmailField(required=False, allow_blank=True)
    to_emails = serializers.ListField(
        child=serializers.EmailField(), min_length=1, max_length=100
    )
    cc_emails = serializers.ListField(
        child=serializers.EmailField(), required=False, default=list, max_length=100
    )
    bcc_emails = serializers.ListField(
        child=serializers.EmailField(), required=False, default=list, max_length=100
    )
    subject = serializers.CharField(max_length=255, allow_blank=False, trim_whitespace=True)
    body_html = serializers.CharField(required=False, allow_blank=True, default="")
    body_text = serializers.CharField(required=False, allow_blank=True, default="")
    attachment_ids = serializers.ListField(
        child=serializers.UUIDField(), required=False, default=list, max_length=20
    )
    local_date = serializers.CharField(required=False, allow_blank=True, max_length=16)
    local_time = serializers.CharField(required=False, allow_blank=True, max_length=16)
    scheduled_for = serializers.CharField(required=False, allow_blank=True, max_length=64)
    timezone = serializers.CharField(required=False, default="UTC", max_length=64)
    dst_fold = serializers.IntegerField(required=False, allow_null=True, min_value=0, max_value=1)
    confirmed = serializers.BooleanField(default=False)


class ScheduledEmailUpdateSerializer(serializers.Serializer):
    sender_connection_id = serializers.UUIDField(required=False, allow_null=True)
    to_emails = serializers.ListField(
        child=serializers.EmailField(), required=False, min_length=1, max_length=100
    )
    cc_emails = serializers.ListField(
        child=serializers.EmailField(), required=False, max_length=100
    )
    bcc_emails = serializers.ListField(
        child=serializers.EmailField(), required=False, max_length=100
    )
    subject = serializers.CharField(required=False, max_length=255, trim_whitespace=True)
    body_html = serializers.CharField(required=False, allow_blank=True)
    body_text = serializers.CharField(required=False, allow_blank=True)
    attachment_ids = serializers.ListField(
        child=serializers.UUIDField(), required=False, max_length=20
    )
    local_date = serializers.CharField(required=False, allow_blank=True, max_length=16)
    local_time = serializers.CharField(required=False, allow_blank=True, max_length=16)
    scheduled_for = serializers.CharField(required=False, allow_blank=True, max_length=64)
    timezone = serializers.CharField(required=False, max_length=64)
    dst_fold = serializers.IntegerField(required=False, allow_null=True, min_value=0, max_value=1)
    requeue = serializers.BooleanField(required=False, default=False)


class ScheduledEmailRescheduleSerializer(serializers.Serializer):
    local_date = serializers.CharField(required=False, allow_blank=True, max_length=16)
    local_time = serializers.CharField(required=False, allow_blank=True, max_length=16)
    scheduled_for = serializers.CharField(required=False, allow_blank=True, max_length=64)
    timezone = serializers.CharField(required=False, max_length=64)
    dst_fold = serializers.IntegerField(required=False, allow_null=True, min_value=0, max_value=1)


class ScheduledEmailCancelSerializer(serializers.Serializer):
    reason = serializers.CharField(required=False, allow_blank=True, default="", max_length=200)


class FollowUpCreateSerializer(serializers.Serializer):
    send_attempt_id = serializers.UUIDField(required=False, allow_null=True)
    gmail_message_id = serializers.UUIDField(required=False, allow_null=True)
    gmail_thread_id = serializers.CharField(required=False, allow_blank=True, max_length=160)
    recipient_email = serializers.EmailField(required=False, allow_blank=True)
    recipient_name = serializers.CharField(required=False, allow_blank=True, max_length=160)
    subject = serializers.CharField(required=False, allow_blank=True, max_length=255)
    snippet_preview = serializers.CharField(required=False, allow_blank=True, max_length=320)
    local_date = serializers.CharField(required=False, allow_blank=True, max_length=16)
    local_time = serializers.CharField(required=False, allow_blank=True, max_length=16)
    remind_at = serializers.CharField(required=False, allow_blank=True, max_length=64)
    timezone = serializers.CharField(required=False, default="UTC", max_length=64)
    dst_fold = serializers.IntegerField(required=False, allow_null=True, min_value=0, max_value=1)
    purpose = serializers.CharField(required=False, allow_blank=True, max_length=220)
    priority = serializers.ChoiceField(
        choices=["low", "medium", "high", "urgent"], required=False, default="medium"
    )
    notes = serializers.CharField(required=False, allow_blank=True, max_length=2000)


class FollowUpUpdateSerializer(serializers.Serializer):
    recipient_email = serializers.EmailField(required=False, allow_blank=True)
    recipient_name = serializers.CharField(required=False, allow_blank=True, max_length=160)
    subject = serializers.CharField(required=False, max_length=255)
    local_date = serializers.CharField(required=False, allow_blank=True, max_length=16)
    local_time = serializers.CharField(required=False, allow_blank=True, max_length=16)
    remind_at = serializers.CharField(required=False, allow_blank=True, max_length=64)
    timezone = serializers.CharField(required=False, max_length=64)
    dst_fold = serializers.IntegerField(required=False, allow_null=True, min_value=0, max_value=1)
    purpose = serializers.CharField(required=False, allow_blank=True, max_length=220)
    priority = serializers.ChoiceField(choices=["low", "medium", "high", "urgent"], required=False)
    notes = serializers.CharField(required=False, allow_blank=True, max_length=2000)
    scheduled_email_id = serializers.UUIDField(required=False, allow_null=True)


class FollowUpSnoozeSerializer(serializers.Serializer):
    snooze_hours = serializers.IntegerField(required=False, allow_null=True, min_value=1, max_value=1440)
    local_date = serializers.CharField(required=False, allow_blank=True, max_length=16)
    local_time = serializers.CharField(required=False, allow_blank=True, max_length=16)
    remind_at = serializers.CharField(required=False, allow_blank=True, max_length=64)
    timezone = serializers.CharField(required=False, max_length=64)
    dst_fold = serializers.IntegerField(required=False, allow_null=True, min_value=0, max_value=1)


class FollowUpGenerateDraftSerializer(serializers.Serializer):
    objective = serializers.ChoiceField(
        choices=[
            "polite_reminder",
            "professional_followup",
            "meeting_followup",
            "proposal_followup",
            "no_response",
            "thank_you",
            "custom",
        ],
        required=False,
        default="professional_followup",
    )
    tone = serializers.ChoiceField(
        choices=["professional", "friendly", "concise", "formal", "warm", "direct"],
        required=False,
        default="professional",
    )
    length = serializers.ChoiceField(
        choices=["short", "medium", "detailed"], required=False, default="short"
    )
    variation_count = serializers.IntegerField(required=False, default=2, min_value=1, max_value=3)
    additional_instructions = serializers.CharField(
        required=False, allow_blank=True, default="", max_length=500
    )
    save_as_draft = serializers.BooleanField(required=False, default=False)


class AutomationCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=140, trim_whitespace=True)
    description = serializers.CharField(required=False, allow_blank=True, default="", max_length=400)
    template_key = serializers.CharField(required=False, allow_blank=True, default="", max_length=64)
    is_enabled = serializers.BooleanField(required=False, default=True)
    is_paused = serializers.BooleanField(required=False, default=False)
    trigger_type = serializers.CharField(max_length=48)
    trigger_config = serializers.DictField(required=False, default=dict)
    condition_logic = serializers.ChoiceField(choices=["AND", "OR"], required=False, default="AND")
    conditions = serializers.ListField(child=serializers.DictField(), required=False, default=list)
    action_type = serializers.CharField(max_length=48)
    action_config = serializers.DictField(required=False, default=dict)
    timezone = serializers.CharField(required=False, default="UTC", max_length=64)
    sender_connection_id = serializers.UUIDField(required=False, allow_null=True)
    max_executions_per_day = serializers.IntegerField(
        required=False, default=20, min_value=1, max_value=100
    )


class AutomationUpdateSerializer(serializers.Serializer):
    name = serializers.CharField(required=False, max_length=140, trim_whitespace=True)
    description = serializers.CharField(required=False, allow_blank=True, max_length=400)
    trigger_type = serializers.CharField(required=False, max_length=48)
    trigger_config = serializers.DictField(required=False)
    condition_logic = serializers.ChoiceField(choices=["AND", "OR"], required=False)
    conditions = serializers.ListField(child=serializers.DictField(), required=False)
    action_type = serializers.CharField(required=False, max_length=48)
    action_config = serializers.DictField(required=False)
    timezone = serializers.CharField(required=False, max_length=64)
    sender_connection_id = serializers.UUIDField(required=False, allow_null=True)
    max_executions_per_day = serializers.IntegerField(required=False, min_value=1, max_value=100)


class AutomationApproveSendSerializer(serializers.Serializer):
    confirmed = serializers.BooleanField(required=True)
    sender_connection_id = serializers.UUIDField(required=False, allow_null=True)


class AutomationManualRunSerializer(serializers.Serializer):
    event_context = serializers.DictField(required=False, default=dict)
    idempotency_key = serializers.CharField(required=False, allow_blank=True, max_length=140)
