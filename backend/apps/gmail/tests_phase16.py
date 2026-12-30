"""Full Django DRF APITestCase suite for Phase 16 Real Gmail Sending, Attachments & Delivery.

All Gmail API HTTP interactions are strictly mocked — NEVER sends real emails in tests.
Run inside a configured Django + PostgreSQL environment with:
    python manage.py test apps.gmail.tests_phase16
"""

from __future__ import annotations

import shutil
import tempfile
import uuid
from datetime import timedelta
from unittest.mock import MagicMock, patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.constants import AuditAction
from apps.accounts.models import AccountAuditLog
from apps.emails.constants import DraftStatus, VersionChangeSource
from apps.emails.models import EmailDraft, EmailDraftVersion
from apps.gmail.constants import EmailSendStatus, OutgoingAttachmentStatus
from apps.gmail.exceptions import (
    GmailReauthorizationRequiredError,
    GmailSendAmbiguousError,
    GmailSendQuotaError,
)
from apps.gmail.models import EmailSendAttempt, GmailMessage, GmailOutgoingAttachment
from apps.integrations.constants import (
    ConnectionStatus,
    GMAIL_READONLY_SCOPE,
    GMAIL_SEND_SCOPE,
)
from apps.integrations.models import GoogleAccountConnection

User = get_user_model()

VALID_PDF_BYTES = b"%PDF-1.7\n1 0 obj\n<< /Type /Catalog >>\nendobj\n%%EOF\n"
DISGUISED_EXE_BYTES = b"MZ\x90\x00\x03\x00\x00\x00not a pdf"


class Phase16GmailSendingAPITests(APITestCase):
    """End-to-end API tests with mocked Google/Gmail HTTP responses."""

    def setUp(self):
        cache.clear()
        self.temp_media = tempfile.mkdtemp(prefix="mg_phase16_test_")
        self.media_override = override_settings(
            MEDIA_ROOT=self.temp_media,
            GMAIL_SEND_ENABLED=True,
            GOOGLE_OAUTH_ENABLED=True,
            GOOGLE_CLIENT_ID="test-client-id.apps.googleusercontent.com",
            GOOGLE_CLIENT_SECRET="test-client-secret",
            GOOGLE_REDIRECT_URI="http://localhost:8000/api/v1/integrations/google/callback/",
        )
        self.media_override.enable()

        self.user = User.objects.create_user(
            email="owner@example.com",
            password="StrongPassword!123",
            first_name="Alice",
            last_name="Rao",
            is_active=True,
            is_email_verified=True,
        )
        self.other_user = User.objects.create_user(
            email="other@example.com",
            password="StrongPassword!123",
            first_name="Bob",
            last_name="Other",
            is_active=True,
            is_email_verified=True,
        )
        self.client.force_authenticate(user=self.user)

        self.connection = GoogleAccountConnection.objects.create(
            user=self.user,
            google_subject_id="google-sub-alice-123",
            google_email="alice.verified@gmail.com",
            google_email_verified=True,
            google_display_name="Alice Rao",
            connection_status=ConnectionStatus.CONNECTED,
            granted_scopes=["openid", "email", "profile", GMAIL_READONLY_SCOPE, GMAIL_SEND_SCOPE],
            encrypted_refresh_token="enc-refresh-secret-value",
            token_expires_at=timezone.now() + timedelta(hours=1),
        )

        self.draft = EmailDraft.objects.create(
            user=self.user,
            from_email="alice.verified@gmail.com",
            to_recipients=["recipient@example.com"],
            cc_recipients=["cc@example.com"],
            bcc_recipients=["secret-bcc@example.com"],
            subject="Phase 16 Test Subject",
            body_html="<p>Hello <strong>Recipient</strong>!</p>",
            body_text="Hello Recipient!",
            status=DraftStatus.DRAFT,
        )

    def tearDown(self):
        self.media_override.disable()
        shutil.rmtree(self.temp_media, ignore_errors=True)

    # ------------------------------------------------------------------
    # Readiness & Incremental OAuth Scope Checks
    # ------------------------------------------------------------------
    def test_readiness_requires_gmail_send_scope_even_when_readonly_granted(self):
        self.connection.granted_scopes = ["openid", "email", "profile", GMAIL_READONLY_SCOPE]
        self.connection.save(update_fields=["granted_scopes"])

        resp = self.client.get("/api/v1/gmail/send/readiness/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        data = resp.data["data"]
        self.assertTrue(data["connected"])
        self.assertTrue(data["gmail_readonly_authorized"])
        self.assertFalse(data["gmail_send_authorized"])
        self.assertFalse(data["can_send"])
        self.assertEqual(data["reason_code"], "gmail_send_scope_required")
        # Never expose tokens
        self.assertNotIn("enc-access-secret-value", str(resp.data))
        self.assertNotIn("enc-refresh-secret-value", str(resp.data))

    def test_send_blocked_when_gmail_send_scope_missing(self):
        self.connection.granted_scopes = ["openid", "email", "profile", GMAIL_READONLY_SCOPE]
        self.connection.save(update_fields=["granted_scopes"])

        resp = self.client.post(
            "/api/v1/gmail/send/",
            {
                "draft_id": str(self.draft.id),
                "to_recipients": ["recipient@example.com"],
                "subject": "No send scope",
                "body_text": "Should fail",
                "idempotency_key": f"idem-{uuid.uuid4().hex[:16]}",
                "confirmed_by_user": True,
            },
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(EmailSendAttempt.objects.filter(user=self.user).count(), 0)

    def test_manual_patch_draft_status_sent_rejected(self):
        resp = self.client.patch(
            f"/api/v1/emails/drafts/{self.draft.id}/",
            {"status": DraftStatus.SENT},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.status, DraftStatus.DRAFT)

    # ------------------------------------------------------------------
    # Outgoing Attachment Security & Isolation
    # ------------------------------------------------------------------
    def test_attachment_upload_get_delete_and_cross_user_isolation(self):
        pdf_file = SimpleUploadedFile(
            "proposal.pdf", VALID_PDF_BYTES, content_type="application/octet-stream"
        )
        upload_resp = self.client.post(
            "/api/v1/gmail/attachments/upload/",
            {"file": pdf_file, "draft_id": str(self.draft.id)},
            format="multipart",
        )
        self.assertEqual(upload_resp.status_code, status.HTTP_201_CREATED)
        att_data = upload_resp.data["data"]["attachment"]
        self.assertEqual(att_data["content_type"], "application/pdf")
        att_id = att_data["id"]

        # Other user cannot inspect or delete
        self.client.force_authenticate(user=self.other_user)
        self.assertEqual(
            self.client.get(f"/api/v1/gmail/attachments/{att_id}/").status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.delete(f"/api/v1/gmail/attachments/{att_id}/").status_code,
            status.HTTP_404_NOT_FOUND,
        )

        # Owner can inspect and delete
        self.client.force_authenticate(user=self.user)
        self.assertEqual(
            self.client.get(f"/api/v1/gmail/attachments/{att_id}/").status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.delete(f"/api/v1/gmail/attachments/{att_id}/").status_code,
            status.HTTP_200_OK,
        )

    def test_attachment_upload_blocks_disguised_executable(self):
        fake_pdf = SimpleUploadedFile(
            "invoice.pdf", DISGUISED_EXE_BYTES, content_type="application/pdf"
        )
        resp = self.client.post(
            "/api/v1/gmail/attachments/upload/",
            {"file": fake_pdf},
            format="multipart",
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(GmailOutgoingAttachment.objects.count(), 0)

    def test_attachment_delete_blocked_while_send_in_flight(self):
        pdf_file = SimpleUploadedFile("doc.pdf", VALID_PDF_BYTES, content_type="application/pdf")
        upload_resp = self.client.post(
            "/api/v1/gmail/attachments/upload/",
            {"file": pdf_file},
            format="multipart",
        )
        att_id = upload_resp.data["data"]["attachment"]["id"]
        attempt = EmailSendAttempt.objects.create(
            user=self.user,
            google_connection=self.connection,
            idempotency_key=f"inflight-{uuid.uuid4().hex[:12]}",
            sender_email="alice.verified@gmail.com",
            status=EmailSendStatus.SENDING,
            requested_at=timezone.now(),
        )
        GmailOutgoingAttachment.objects.filter(id=att_id).update(
            send_attempt=attempt, status=OutgoingAttachmentStatus.ATTACHED
        )

        resp = self.client.delete(f"/api/v1/gmail/attachments/{att_id}/")
        self.assertEqual(resp.status_code, status.HTTP_409_CONFLICT)

    # ------------------------------------------------------------------
    # Preview (No Side Effects)
    # ------------------------------------------------------------------
    def test_preview_validates_without_creating_attempt_or_sending(self):
        resp = self.client.post(
            "/api/v1/gmail/send/preview/",
            {
                "draft_id": str(self.draft.id),
                "to_recipients": ["recipient@example.com"],
                "cc_recipients": ["recipient@example.com", "cc@example.com"],
                "bcc_recipients": ["secret-bcc@example.com"],
                "subject": "Preview Check",
                "body_html": "<p>Hi</p><script>alert(1)</script>",
            },
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        data = resp.data["data"]
        self.assertTrue(data["can_send"])
        self.assertEqual(data["preview"]["from_email"], "alice.verified@gmail.com")
        self.assertEqual(data["preview"]["cc_recipients"], ["cc@example.com"])
        self.assertEqual(len(data["preview"]["duplicate_notices"]), 1)
        self.assertNotIn("<script", data["preview"]["body_html"].lower())
        self.assertEqual(EmailSendAttempt.objects.count(), 0)

    # ------------------------------------------------------------------
    # Real Send Flow (Mocked Gmail API), Spoofing, Idempotency & Conflicts
    # ------------------------------------------------------------------
    @patch("apps.gmail.services.api_client.GmailAPIClient.send_raw_message")
    def test_confirmed_send_success_updates_draft_creates_snapshot_and_replays_idempotently(
        self, mock_send_raw
    ):
        mock_send_raw.return_value = {
            "id": "18f1234abcd5678",
            "threadId": "18f1234abcd0000",
            "labelIds": ["SENT"],
        }
        idem_key = f"mg-send-{uuid.uuid4().hex[:16]}"
        payload = {
            "draft_id": str(self.draft.id),
            "from_email": "alice.verified@gmail.com",
            "to_recipients": ["recipient@example.com"],
            "cc_recipients": ["cc@example.com"],
            "bcc_recipients": ["secret-bcc@example.com"],
            "subject": "Launch Announcement",
            "body_html": "<p>Welcome aboard!</p>",
            "idempotency_key": idem_key,
            "confirmed_by_user": True,
        }
        resp = self.client.post("/api/v1/gmail/send/", payload, format="json")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["message"], "Email accepted by Gmail successfully.")
        attempt_data = resp.data["data"]["attempt"]
        self.assertEqual(attempt_data["status"], EmailSendStatus.SENT)
        self.assertEqual(attempt_data["status_label"], "Accepted by Gmail")
        self.assertEqual(attempt_data["provider_message_id"], "18f1234abcd5678")
        self.assertEqual(
            attempt_data["gmail_message_url"],
            "https://mail.google.com/mail/u/0/#sent/18f1234abcd5678",
        )
        self.assertEqual(mock_send_raw.call_count, 1)

        self.draft.refresh_from_db()
        self.assertEqual(self.draft.status, DraftStatus.SENT)
        self.assertTrue(
            EmailDraftVersion.objects.filter(
                draft=self.draft, change_source=VersionChangeSource.SENT_SNAPSHOT
            ).exists()
        )
        self.assertTrue(
            AccountAuditLog.objects.filter(
                user=self.user, action=AuditAction.GMAIL_SEND_ACCEPTED
            ).exists()
        )

        # Idempotent replay with same key must NOT call Gmail API a second time
        replay = self.client.post("/api/v1/gmail/send/", payload, format="json")
        self.assertEqual(replay.status_code, status.HTTP_200_OK)
        self.assertTrue(replay.data["data"]["attempt"]["idempotent_replay"])
        self.assertEqual(mock_send_raw.call_count, 1)

    def test_sender_spoofing_rejected(self):
        resp = self.client.post(
            "/api/v1/gmail/send/",
            {
                "from_email": "ceo@spoofed-company.com",
                "to_recipients": ["recipient@example.com"],
                "subject": "Wire transfer",
                "body_text": "Spoof attempt",
                "idempotency_key": f"spoof-{uuid.uuid4().hex[:16]}",
                "confirmed_by_user": True,
            },
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(EmailSendAttempt.objects.count(), 0)

    def test_draft_version_conflict_returns_409(self):
        EmailDraftVersion.objects.create(
            draft=self.draft,
            created_by=self.user,
            version_number=3,
            subject_snapshot=self.draft.subject,
            body_html_snapshot=self.draft.body_html,
            body_text_snapshot=self.draft.body_text,
            change_source=VersionChangeSource.MANUAL_CHECKPOINT,
        )
        resp = self.client.post(
            "/api/v1/gmail/send/",
            {
                "draft_id": str(self.draft.id),
                "to_recipients": ["recipient@example.com"],
                "subject": "Stale preview",
                "body_text": "Stale body",
                "expected_draft_version": 1,
                "idempotency_key": f"stale-{uuid.uuid4().hex[:16]}",
                "confirmed_by_user": True,
            },
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_409_CONFLICT)

    # ------------------------------------------------------------------
    # Failure Preservation, Quota 429, Revoked Token & Timeout Reconciliation
    # ------------------------------------------------------------------
    @patch("apps.gmail.services.api_client.GmailAPIClient.send_raw_message")
    def test_quota_429_marks_failed_and_preserves_draft(self, mock_send_raw):
        mock_send_raw.side_effect = GmailSendQuotaError(
            "Daily Gmail quota exceeded.", code="gmail_quota_exceeded"
        )
        resp = self.client.post(
            "/api/v1/gmail/send/",
            {
                "draft_id": str(self.draft.id),
                "to_recipients": ["recipient@example.com"],
                "subject": "Quota Test",
                "body_text": "Preserved body",
                "idempotency_key": f"quota-{uuid.uuid4().hex[:16]}",
                "confirmed_by_user": True,
            },
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.status, DraftStatus.DRAFT)
        self.assertEqual(self.draft.body_text, "Hello Recipient!")
        attempt = EmailSendAttempt.objects.get(user=self.user)
        self.assertEqual(attempt.status, EmailSendStatus.FAILED)

    @patch("apps.gmail.services.api_client.GmailAPIClient.send_raw_message")
    def test_revoked_token_returns_reauthorization_required(self, mock_send_raw):
        mock_send_raw.side_effect = GmailReauthorizationRequiredError(
            "Authorization revoked.", code="gmail_reauthorization_required"
        )
        resp = self.client.post(
            "/api/v1/gmail/send/",
            {
                "draft_id": str(self.draft.id),
                "to_recipients": ["recipient@example.com"],
                "subject": "Revoked Token Test",
                "body_text": "Body",
                "idempotency_key": f"revoked-{uuid.uuid4().hex[:16]}",
                "confirmed_by_user": True,
            },
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.status, DraftStatus.DRAFT)

    @patch("apps.gmail.services.api_client.GmailAPIClient.list_messages")
    @patch("apps.gmail.services.api_client.GmailAPIClient.send_raw_message")
    def test_timeout_marks_unknown_never_auto_resends_and_readonly_reconciles(
        self, mock_send_raw, mock_list_messages
    ):
        mock_send_raw.side_effect = GmailSendAmbiguousError(
            "Timed out waiting for Gmail confirmation."
        )
        resp = self.client.post(
            "/api/v1/gmail/send/",
            {
                "draft_id": str(self.draft.id),
                "to_recipients": ["recipient@example.com"],
                "subject": "Timeout Test",
                "body_text": "Do not duplicate me",
                "idempotency_key": f"timeout-{uuid.uuid4().hex[:16]}",
                "confirmed_by_user": True,
            },
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_202_ACCEPTED)
        # Strictly ZERO automatic retries on timeout!
        self.assertEqual(mock_send_raw.call_count, 1)
        attempt = EmailSendAttempt.objects.get(user=self.user)
        self.assertEqual(attempt.status, EmailSendStatus.UNKNOWN)
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.status, DraftStatus.DRAFT)

        # Read-only reconciliation locates the sent message by rfc822msgid
        mock_list_messages.return_value = {
            "messages": [{"id": "18f9999reconciled", "threadId": "18f9999thread"}]
        }
        rec_resp = self.client.post(f"/api/v1/gmail/send/reconcile/{attempt.id}/")
        self.assertEqual(rec_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(mock_send_raw.call_count, 1)
        attempt.refresh_from_db()
        self.assertEqual(attempt.status, EmailSendStatus.SENT)
        self.assertEqual(attempt.provider_message_id, "18f9999reconciled")

    @patch("apps.gmail.services.api_client.GmailAPIClient.list_messages")
    def test_reconcile_without_readonly_scope_gives_honest_manual_check_message(
        self, mock_list_messages
    ):
        self.connection.granted_scopes = ["openid", "email", "profile", GMAIL_SEND_SCOPE]
        self.connection.save(update_fields=["granted_scopes"])
        attempt = EmailSendAttempt.objects.create(
            user=self.user,
            google_connection=self.connection,
            idempotency_key=f"noread-{uuid.uuid4().hex[:12]}",
            sender_email="alice.verified@gmail.com",
            rfc_message_id="<mg-noread@gmail.com>",
            status=EmailSendStatus.UNKNOWN,
            requested_at=timezone.now(),
        )
        rec_resp = self.client.post(f"/api/v1/gmail/send/reconcile/{attempt.id}/")
        self.assertEqual(rec_resp.status_code, status.HTTP_200_OK)
        mock_list_messages.assert_not_called()
        self.assertFalse(rec_resp.data["data"]["reconciled"])
        attempt.refresh_from_db()
        self.assertEqual(attempt.status, EmailSendStatus.UNKNOWN)

    # ------------------------------------------------------------------
    # Sent History, Filters, Synced Message Link & Cross-User Isolation
    # ------------------------------------------------------------------
    def test_sent_history_list_search_detail_and_isolation(self):
        synced_msg = GmailMessage.objects.create(
            user=self.user,
            google_connection=self.connection,
            gmail_message_id="18f7777linked",
            gmail_thread_id="18f7777thread",
            subject="Synced Report",
            snippet="Synced snippet",
            sender_email="alice.verified@gmail.com",
        )
        sent_attempt = EmailSendAttempt.objects.create(
            user=self.user,
            google_connection=self.connection,
            synced_gmail_message=synced_msg,
            idempotency_key=f"hist-1-{uuid.uuid4().hex[:12]}",
            sender_email="alice.verified@gmail.com",
            to_recipients=["exec@example.com"],
            bcc_recipients=["private-bcc@example.com"],
            bcc_count=1,
            recipient_count=2,
            subject_snapshot="Board Synced Report",
            body_preview_snippet="Quarterly numbers attached.",
            provider_message_id="18f7777linked",
            provider_thread_id="18f7777thread",
            status=EmailSendStatus.SENT,
            requested_at=timezone.now(),
            provider_accepted_at=timezone.now(),
        )
        EmailSendAttempt.objects.create(
            user=self.other_user,
            idempotency_key=f"hist-other-{uuid.uuid4().hex[:12]}",
            sender_email="other@gmail.com",
            to_recipients=["someone@example.com"],
            subject_snapshot="Other User Secret",
            status=EmailSendStatus.SENT,
            requested_at=timezone.now(),
        )

        list_resp = self.client.get("/api/v1/gmail/sent/?status=sent")
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        items = list_resp.data["data"]["items"]
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["id"], str(sent_attempt.id))
        self.assertTrue(items[0]["is_reconciled_with_gmail_sync"])
        # BCC array omitted from list endpoint
        self.assertNotIn("bcc_recipients", items[0])

        search_resp = self.client.get("/api/v1/gmail/sent/search/?q=Board")
        self.assertEqual(search_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(search_resp.data["data"]["items"]), 1)

        # Owner detail includes segregated sender-only BCC
        detail_resp = self.client.get(f"/api/v1/gmail/sent/{sent_attempt.id}/")
        self.assertEqual(detail_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(
            detail_resp.data["data"]["attempt"]["bcc_recipients"], ["private-bcc@example.com"]
        )

        # Other user cannot read owner's sent record
        self.client.force_authenticate(user=self.other_user)
        self.assertEqual(
            self.client.get(f"/api/v1/gmail/sent/{sent_attempt.id}/").status_code,
            status.HTTP_404_NOT_FOUND,
        )
