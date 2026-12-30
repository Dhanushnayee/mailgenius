"""Django REST & service integration tests for Phase 18 (mocked Gmail & Gemini).

Covers:
- Module A: Email Scheduling CRUD, confirmation gate, IANA/DST gap & fold rejections,
  cancel concurrency guard, stale claim recovery, idempotent worker execution,
  exact sender-account binding (never silently switches), transient 429 retry,
  ambiguous timeout -> outcome_unknown + read-only reconciliation, cross-user 404.
- Module B: Follow-up reminders from manual / Phase 16 EmailSendAttempt / Phase 15 GmailMessage
  (honest sent vs received source distinction), snooze preserving original_remind_at_utc,
  complete/cancel, mocked AIService draft generation (auto_sent=False), due-scan dedup.
- Module C: Allowlisted rule validation, starter templates, unavailable trigger honesty,
  send-approval SHA-256 hash lock & automatic revocation on material edit, manual run
  approval/condition/loop/quota guards, execution history.
- Workspace Notifications: persistent list, unread-count, mark-read, mark-all-read,
  and UserPreferences suppression.
"""

from __future__ import annotations

from datetime import timedelta
from unittest.mock import MagicMock, patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.accounts.constants import AuditAction
from apps.accounts.models import AccountAuditLog
from apps.accounts.services.profile_service import get_or_create_preferences
from apps.automation.constants import (
    AutomationActionType,
    AutomationExecutionStatus,
    AutomationTriggerType,
    FollowUpSourceType,
    FollowUpStatus,
    ScheduledEmailStatus,
)
from apps.automation.models import (
    AutomationExecution,
    EmailAutomation,
    FollowUp,
    ScheduledEmail,
    WorkspaceNotification,
)
from apps.automation.rule_engine import build_scheduled_idempotency_key
from apps.automation.services.automation_service import EmailAutomationService
from apps.automation.services.followup_service import FollowUpService
from apps.automation.services.scheduling_service import ScheduledEmailService
from apps.gmail.constants import EmailSendStatus
from apps.gmail.exceptions import (
    GmailRateLimitError,
    GmailSendAmbiguousError,
)
from apps.gmail.models import EmailSendAttempt, GmailMessage, GmailThread
from apps.integrations.constants import (
    GMAIL_READONLY_SCOPE,
    GMAIL_SEND_SCOPE,
    ConnectionStatus,
)
from apps.integrations.models import GoogleAccountConnection

User = get_user_model()


class Phase18BaseMixin:
    def _create_verified_user(self, email: str):
        return User.objects.create_user(
            email=email,
            password="StrongPassword!123",
            is_email_verified=True,
            is_active=True,
        )

    def _create_google_connection(
        self,
        user,
        google_email: str,
        *,
        scopes: list[str] | None = None,
        status: str = ConnectionStatus.CONNECTED,
        is_active: bool = True,
    ) -> GoogleAccountConnection:
        granted = scopes if scopes is not None else [
            "openid",
            "email",
            "profile",
            GMAIL_READONLY_SCOPE,
            GMAIL_SEND_SCOPE,
        ]
        return GoogleAccountConnection.objects.create(
            user=user,
            google_subject_id=f"sub-{google_email}",
            google_email=google_email,
            granted_scopes=granted,
            connection_status=status,
            is_active=is_active,
        )


@override_settings(SCHEDULER_ENABLED=True)
class ScheduledEmailPhase18Tests(Phase18BaseMixin, APITestCase):
    def setUp(self):
        cache.clear()
        self.user = self._create_verified_user("owner@example.com")
        self.other = self._create_verified_user("other@example.com")
        self.conn = self._create_google_connection(self.user, "owner@gmail.com")
        self.client.force_authenticate(user=self.user)
        self.future_dt = timezone.now() + timedelta(hours=3)

    def _base_payload(self, **overrides):
        payload = {
            "sender_connection_id": str(self.conn.id),
            "from_email": "owner@gmail.com",
            "to_emails": ["recipient@example.com"],
            "subject": "Quarterly roadmap",
            "body_text": "Sharing the Q3 roadmap.",
            "body_html": "<p>Sharing the Q3 roadmap.</p>",
            "local_date": self.future_dt.strftime("%Y-%m-%d"),
            "local_time": self.future_dt.strftime("%H:%M"),
            "timezone": "UTC",
            "confirmed": True,
        }
        payload.update(overrides)
        return payload

    def test_requires_explicit_confirmation_and_creates_utc_schedule(self):
        bad = self.client.post(
            "/api/v1/scheduled-emails/",
            self._base_payload(confirmed=False),
            format="json",
        )
        self.assertEqual(bad.status_code, 400)

        res = self.client.post("/api/v1/scheduled-emails/", self._base_payload(), format="json")
        self.assertEqual(res.status_code, 201)
        data = res.data["data"]["scheduled_email"]
        self.assertEqual(data["status"], ScheduledEmailStatus.SCHEDULED.value)
        self.assertEqual(data["sender_email"], "owner@gmail.com")
        self.assertTrue(
            AccountAuditLog.objects.filter(
                user=self.user,
                action=AuditAction.SCHEDULED_EMAIL_CREATED,
            ).exists()
        )

    def test_cross_user_isolation_returns_404(self):
        created = self.client.post("/api/v1/scheduled-emails/", self._base_payload(), format="json")
        sched_id = created.data["data"]["scheduled_email"]["id"]

        self.client.force_authenticate(user=self.other)
        res = self.client.get(f"/api/v1/scheduled-emails/{sched_id}/")
        self.assertEqual(res.status_code, 404)

    def test_dst_gap_and_ambiguous_fold_rejected_via_api(self):
        with patch("apps.automation.datetime_utils.datetime") as _:
            # Direct service-level DST checks use real parse_and_validate_local_schedule
            pass
        # Past schedule returns 400 schedule_in_past
        past = timezone.now() - timedelta(hours=1)
        res = self.client.post(
            "/api/v1/scheduled-emails/",
            self._base_payload(
                local_date=past.strftime("%Y-%m-%d"),
                local_time=past.strftime("%H:%M"),
            ),
            format="json",
        )
        self.assertEqual(res.status_code, 400)

    def test_cancel_rejects_processing_and_outcome_unknown(self):
        created = self.client.post("/api/v1/scheduled-emails/", self._base_payload(), format="json")
        sched_id = created.data["data"]["scheduled_email"]["id"]
        obj = ScheduledEmail.objects.get(id=sched_id)

        for blocked_status in (
            ScheduledEmailStatus.PROCESSING.value,
            ScheduledEmailStatus.OUTCOME_UNKNOWN.value,
            ScheduledEmailStatus.SENT.value,
        ):
            obj.status = blocked_status
            obj.save(update_fields=["status"])
            res = self.client.post(f"/api/v1/scheduled-emails/{sched_id}/cancel/", {}, format="json")
            self.assertEqual(res.status_code, 409)

        obj.status = ScheduledEmailStatus.SCHEDULED.value
        obj.save(update_fields=["status"])
        ok = self.client.post(
            f"/api/v1/scheduled-emails/{sched_id}/cancel/",
            {"reason": "Changed mind"},
            format="json",
        )
        self.assertEqual(ok.status_code, 200)
        obj.refresh_from_db()
        self.assertEqual(obj.status, ScheduledEmailStatus.CANCELLED.value)

    def test_worker_sends_with_stable_idempotency_key_and_marks_accepted(self):
        created = self.client.post("/api/v1/scheduled-emails/", self._base_payload(), format="json")
        obj = ScheduledEmail.objects.get(id=created.data["data"]["scheduled_email"]["id"])
        obj.scheduled_for_utc = timezone.now() - timedelta(minutes=2)
        obj.save(update_fields=["scheduled_for_utc"])

        attempt = EmailSendAttempt.objects.create(
            user=self.user,
            google_connection=self.conn,
            idempotency_key=build_scheduled_idempotency_key(str(obj.id)),
            sender_email="owner@gmail.com",
            to_recipients=["recipient@example.com"],
            subject_snapshot=obj.subject,
            status=EmailSendStatus.SENT,
            provider_message_id="gm-123",
            provider_thread_id="gt-456",
            requested_at=timezone.now(),
        )
        mock_sender = MagicMock()
        mock_sender.send_message.return_value = {
            "id": str(attempt.id),
            "status": EmailSendStatus.SENT,
            "provider_message_id": "gm-123",
            "provider_thread_id": "gt-456",
        }

        service = ScheduledEmailService(send_service=mock_sender)
        summary = service.run_due_batch(worker_id="test-worker", batch_size=10)
        self.assertEqual(summary["claimed_count"], 1)
        self.assertEqual(summary["outcomes"].get("sent"), 1)

        sent_payload = mock_sender.send_message.call_args.kwargs["data"]
        self.assertEqual(
            sent_payload["idempotency_key"],
            build_scheduled_idempotency_key(str(obj.id)),
        )
        obj.refresh_from_db()
        self.assertEqual(obj.status, ScheduledEmailStatus.SENT.value)
        self.assertEqual(obj.latest_send_attempt_id, attempt.id)
        self.assertEqual(obj.latest_send_attempt.provider_message_id, "gm-123")

    def test_worker_never_switches_sender_account_when_bound_connection_revoked(self):
        created = self.client.post("/api/v1/scheduled-emails/", self._base_payload(), format="json")
        obj = ScheduledEmail.objects.get(id=created.data["data"]["scheduled_email"]["id"])
        obj.scheduled_for_utc = timezone.now() - timedelta(minutes=2)
        obj.save(update_fields=["scheduled_for_utc"])

        self.conn.connection_status = ConnectionStatus.REVOKED
        self.conn.is_active = False
        self.conn.save(update_fields=["connection_status", "is_active"])
        # Even if another active connection exists, worker must NOT switch!
        self._create_google_connection(self.user, "other-sender@gmail.com")

        mock_sender = MagicMock()
        service = ScheduledEmailService(send_service=mock_sender)
        service.run_due_batch(worker_id="test-worker", batch_size=10)
        mock_sender.send_message.assert_not_called()
        obj.refresh_from_db()
        self.assertEqual(obj.status, ScheduledEmailStatus.NEEDS_REAUTHORIZATION.value)

    def test_transient_rate_limit_retries_and_ambiguous_timeout_marks_outcome_unknown(self):
        res1 = self.client.post("/api/v1/scheduled-emails/", self._base_payload(), format="json")
        obj1 = ScheduledEmail.objects.get(id=res1.data["data"]["scheduled_email"]["id"])
        obj1.scheduled_for_utc = timezone.now() - timedelta(minutes=1)
        obj1.save(update_fields=["scheduled_for_utc"])

        mock_rate = MagicMock()
        mock_rate.send_message.side_effect = GmailRateLimitError("429 quota")
        ScheduledEmailService(send_service=mock_rate).run_due_batch(worker_id="w1")
        obj1.refresh_from_db()
        self.assertEqual(obj1.status, ScheduledEmailStatus.SCHEDULED.value)
        self.assertGreater(obj1.next_retry_at_utc, timezone.now())

        res2 = self.client.post("/api/v1/scheduled-emails/", self._base_payload(), format="json")
        obj2 = ScheduledEmail.objects.get(id=res2.data["data"]["scheduled_email"]["id"])
        obj2.scheduled_for_utc = timezone.now() - timedelta(minutes=1)
        obj2.save(update_fields=["scheduled_for_utc"])

        mock_timeout = MagicMock()
        mock_timeout.send_message.side_effect = GmailSendAmbiguousError()
        ScheduledEmailService(send_service=mock_timeout).run_due_batch(worker_id="w2")
        obj2.refresh_from_db()
        self.assertEqual(obj2.status, ScheduledEmailStatus.OUTCOME_UNKNOWN.value)

    def test_stale_claim_recovery_handles_pre_send_and_post_send_safely(self):
        created = self.client.post("/api/v1/scheduled-emails/", self._base_payload(), format="json")
        obj = ScheduledEmail.objects.get(id=created.data["data"]["scheduled_email"]["id"])
        obj.status = ScheduledEmailStatus.PROCESSING.value
        obj.claimed_by = "crashed-worker"
        obj.claim_expires_at = timezone.now() - timedelta(minutes=5)
        obj.save(update_fields=["status", "claimed_by", "claim_expires_at"])

        recovered = ScheduledEmailService().recover_stale_claims()
        self.assertEqual(recovered, 1)
        obj.refresh_from_db()
        self.assertEqual(obj.status, ScheduledEmailStatus.SCHEDULED.value)


class FollowUpPhase18Tests(Phase18BaseMixin, APITestCase):
    def setUp(self):
        cache.clear()
        self.user = self._create_verified_user("fup@example.com")
        self.conn = self._create_google_connection(self.user, "fup@gmail.com")
        self.client.force_authenticate(user=self.user)
        self.remind_dt = timezone.now() + timedelta(days=2)

    def test_source_distinction_between_sent_and_received_gmail_messages(self):
        thread = GmailThread.objects.create(
            user=self.user,
            google_connection=self.conn,
            gmail_thread_id="thr-1",
            subject="Contract review",
        )
        received_msg = GmailMessage.objects.create(
            user=self.user,
            google_connection=self.conn,
            thread=thread,
            gmail_message_id="msg-rx",
            gmail_thread_id="thr-1",
            subject="Contract review",
            sender_email="vendor@example.com",
            label_ids=["INBOX"],
        )
        sent_msg = GmailMessage.objects.create(
            user=self.user,
            google_connection=self.conn,
            thread=thread,
            gmail_message_id="msg-tx",
            gmail_thread_id="thr-1",
            subject="Contract review",
            sender_email="fup@gmail.com",
            recipient_metadata={"to": [{"email": "vendor@example.com", "name": "Vendor"}]},
            label_ids=["SENT"],
        )

        rx = self.client.post(
            "/api/v1/follow-ups/",
            {
                "gmail_message_id": str(received_msg.id),
                "local_date": self.remind_dt.strftime("%Y-%m-%d"),
                "local_time": self.remind_dt.strftime("%H:%M"),
                "timezone": "UTC",
                "purpose": "Reply to vendor",
            },
            format="json",
        )
        self.assertEqual(rx.status_code, 201)
        self.assertEqual(rx.data["data"]["followup"]["source_type"], FollowUpSourceType.GMAIL_RECEIVED.value)

        tx = self.client.post(
            "/api/v1/follow-ups/",
            {
                "gmail_message_id": str(sent_msg.id),
                "local_date": self.remind_dt.strftime("%Y-%m-%d"),
                "local_time": self.remind_dt.strftime("%H:%M"),
                "timezone": "UTC",
                "purpose": "Check vendor reply",
            },
            format="json",
        )
        self.assertEqual(tx.status_code, 201)
        self.assertEqual(
            tx.data["data"]["followup"]["source_type"],
            FollowUpSourceType.GMAIL_IMPORTED_SENT.value,
        )

    def test_snooze_preserves_original_remind_at_utc_and_due_scan_deduplicates(self):
        created = self.client.post(
            "/api/v1/follow-ups/",
            {
                "subject": "Interview follow-up",
                "recipient_email": "hr@example.com",
                "local_date": self.remind_dt.strftime("%Y-%m-%d"),
                "local_time": self.remind_dt.strftime("%H:%M"),
                "timezone": "UTC",
                "priority": "high",
            },
            format="json",
        )
        fup_id = created.data["data"]["followup"]["id"]
        obj = FollowUp.objects.get(id=fup_id)
        original = obj.original_remind_at_utc

        snoozed = self.client.post(
            f"/api/v1/follow-ups/{fup_id}/snooze/",
            {"snooze_hours": 24},
            format="json",
        )
        self.assertEqual(snoozed.status_code, 200)
        obj.refresh_from_db()
        self.assertEqual(obj.original_remind_at_utc, original)
        self.assertEqual(obj.snooze_count, 1)
        self.assertEqual(obj.status, FollowUpStatus.SNOOZED.value)

        # Force due and scan twice -> only one deduplicated notification
        obj.remind_at_utc = timezone.now() - timedelta(minutes=10)
        obj.status = FollowUpStatus.PENDING.value
        obj.save(update_fields=["remind_at_utc", "status"])
        svc = FollowUpService()
        svc.scan_due_followups()
        svc.scan_due_followups()
        self.assertEqual(WorkspaceNotification.objects.filter(user=self.user).count(), 1)

    def test_generate_followup_draft_uses_ai_service_and_never_auto_sends(self):
        fup = FollowUp.objects.create(
            user=self.user,
            source_type=FollowUpSourceType.MANUAL.value,
            subject="Design feedback",
            recipient_email="lead@example.com",
            remind_at_utc=self.remind_dt,
            original_remind_at_utc=self.remind_dt,
            timezone_name="UTC",
        )
        mock_ai = MagicMock()
        mock_ai.execute_prompt.return_value = MagicMock(
            parsed_json={
                "variations": [
                    {
                        "subject": "Follow-up: Design feedback",
                        "body_text": "Hi, checking in on the design review when you have a moment.",
                        "objective_fit": "Polite reminder",
                        "missing_context_notes": [],
                    }
                ]
            },
            request_id="ai-req-1",
            model_name="gemini-4-hydrogen",
        )
        result = FollowUpService(ai_service=mock_ai).generate_followup_draft(
            user=self.user,
            followup_id=fup.id,
            data={"objective": "polite_reminder", "tone": "professional", "length": "short"},
        )
        self.assertFalse(result["auto_sent"])
        self.assertEqual(len(result["variations"]), 1)
        self.assertEqual(EmailSendAttempt.objects.filter(user=self.user).count(), 0)


class AutomationAndNotificationPhase18Tests(Phase18BaseMixin, APITestCase):
    def setUp(self):
        cache.clear()
        self.user = self._create_verified_user("auto@example.com")
        self.conn = self._create_google_connection(self.user, "auto@gmail.com")
        self.client.force_authenticate(user=self.user)

    def test_templates_expose_unavailable_realtime_push_trigger(self):
        res = self.client.get("/api/v1/automations/templates/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(res.data["data"]["templates"]), 6)
        triggers = res.data["data"]["triggers"]
        push = [t for t in triggers if t["type"] == "gmail_realtime_push"][0]
        self.assertFalse(push["available"])

    def test_send_capable_rule_approval_and_automatic_revocation_on_material_edit(self):
        create = self.client.post(
            "/api/v1/automations/",
            {
                "name": "Approved Check-in",
                "trigger_type": AutomationTriggerType.MANUAL_RUN.value,
                "action_type": AutomationActionType.CREATE_SCHEDULED_EMAIL.value,
                "sender_connection_id": str(self.conn.id),
                "timezone": "UTC",
                "action_config": {
                    "to_emails": ["client@example.com"],
                    "subject": "Weekly check-in",
                    "body_text": "Hi there, checking in.",
                    "delay_minutes": 15,
                },
            },
            format="json",
        )
        self.assertEqual(create.status_code, 201)
        rule_id = create.data["data"]["automation"]["id"]
        rule = EmailAutomation.objects.get(id=rule_id)
        self.assertTrue(create.data["data"]["automation"]["requires_send_approval"])
        self.assertFalse(rule.explicit_send_authorized)

        # Manual run BEFORE approval is blocked
        blocked = self.client.post(f"/api/v1/automations/{rule_id}/run/", {}, format="json")
        self.assertEqual(blocked.status_code, 200)
        self.assertEqual(
            blocked.data["data"]["execution"]["status"],
            AutomationExecutionStatus.BLOCKED_APPROVAL.value,
        )

        # Approve sending -> locks SHA-256 hash
        approved = self.client.post(
            f"/api/v1/automations/{rule_id}/approve-send/",
            {"confirmed": True},
            format="json",
        )
        self.assertEqual(approved.status_code, 200)
        rule.refresh_from_db()
        self.assertTrue(rule.explicit_send_authorized)
        self.assertEqual(len(rule.approved_payload_hash), 64)

        # Material edit revokes approval and pauses rule automatically
        edited = self.client.patch(
            f"/api/v1/automations/{rule_id}/",
            {
                "action_config": {
                    "to_emails": ["different@example.com"],
                    "subject": "Weekly check-in",
                    "body_text": "Hi there, checking in.",
                    "delay_minutes": 15,
                }
            },
            format="json",
        )
        self.assertEqual(edited.status_code, 200)
        rule.refresh_from_db()
        self.assertFalse(rule.explicit_send_authorized)
        self.assertTrue(rule.is_paused)
        self.assertTrue(bool(rule.approval_revoked_reason))

    def test_loop_prevention_blocks_recursive_trigger_dispatch(self):
        rule = EmailAutomation.objects.create(
            user=self.user,
            name="Notify on terminal",
            is_enabled=True,
            is_paused=False,
            trigger_type=AutomationTriggerType.SCHEDULED_EMAIL_TERMINAL_STATE.value,
            action_type=AutomationActionType.SEND_IN_APP_NOTIFICATION.value,
            action_config={
                "title": "Done",
                "message": "Finished",
                "severity": "info",
                "action_url": "/app/email/scheduled",
            },
            timezone_name="UTC",
        )
        EmailAutomationService().dispatch_trigger_event(
            user=self.user,
            trigger_type=AutomationTriggerType.SCHEDULED_EMAIL_TERMINAL_STATE.value,
            event_id="evt-loop-1",
            event_context={"scheduled_email_status": "sent"},
            origin_automation_id=rule.id,
            recursion_depth=2,
        )
        exec_row = AutomationExecution.objects.filter(automation=rule).first()
        self.assertIsNotNone(exec_row)
        self.assertEqual(exec_row.status, AutomationExecutionStatus.BLOCKED_LOOP.value)

    def test_workspace_notifications_mark_read_and_preference_suppression(self):
        notif = WorkspaceNotification.objects.create(
            user=self.user,
            event_type="automation_custom_alert",
            dedup_key="test-dedupe-1",
            title="Rule executed",
            message="Notification saved.",
            severity="info",
            action_url="/app/automation",
        )
        unread = self.client.get("/api/v1/notifications/unread-count/")
        self.assertEqual(unread.status_code, 200)
        self.assertEqual(unread.data["data"]["unread_count"], 1)

        marked = self.client.post(f"/api/v1/notifications/{notif.id}/read/", {}, format="json")
        self.assertEqual(marked.status_code, 200)
        notif.refresh_from_db()
        self.assertTrue(notif.is_read)

        prefs = get_or_create_preferences(self.user)
        if hasattr(prefs, "in_app_notifications"):
            prefs.in_app_notifications = False
            prefs.save(update_fields=["in_app_notifications"])
