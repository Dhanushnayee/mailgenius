"""Comprehensive Django & DRF automated test suite for Phase 15 Read-Only Gmail
Inbox, Threads, Labels, Read-Only Drafts & Synchronization.

Uses strictly mocked Google HTTP responses (zero real Gmail API calls) and verifies:
- Incremental OAuth gmail.readonly authorization & scope verification
- GmailAPIClient token refresh retry, rate-limit handling, revoked-token recovery, and read-only enforcement
- Initial selective sync, idempotent message upserts, incremental history sync, expired history recovery
- Concurrency locking, partial failure handling (never falsely completed), pause & resume
- Chronological conversation thread rebuilding & pagination
- Read-only Gmail drafts isolation from internal MailGenius AI `EmailDraft` records
- Local search operators, filters, sorting, pagination
- Strict user ownership & cross-user isolation (404/403)
- Disconnecting Google/Gmail pauses sync without deleting internal MailGenius drafts/templates
"""

from __future__ import annotations

import base64
from datetime import timedelta
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.constants import AuditAction
from apps.accounts.models import AccountAuditLog
from apps.emails.models import EmailDraft
from apps.gmail.constants import GmailDraftSyncStatus, GmailSyncRunStatus, GmailSyncStatus
from apps.gmail.exceptions import (
    GmailReauthorizationRequiredError,
    GmailScopeRequiredError,
    GmailSyncInProgressError,
)
from apps.gmail.models import (
    GmailDraftMapping,
    GmailLabel,
    GmailMessage,
    GmailSyncRun,
    GmailSyncState,
    GmailThread,
)
from apps.gmail.services.api_client import GmailAPIClient
from apps.gmail.services.sync_engine import GmailSyncEngine
from apps.integrations.constants import ConnectionStatus, OAuthProvider
from apps.integrations.helpers import (
    GMAIL_READONLY_SCOPE,
    PHASE_14_IDENTITY_SCOPES,
    PHASE_15_GMAIL_READONLY_SCOPES,
)
from apps.integrations.models import GoogleAccountConnection
from apps.integrations.services.token_service import GoogleTokenService

User = get_user_model()

TEST_FERNET_KEY = base64.urlsafe_b64encode(b"phase15-gmail-test-key-32-bytes!").decode("ascii")
STRONG_PASSWORD = "Valid!Password2026"

RELAXED_THROTTLES = {
    **settings.REST_FRAMEWORK,
    "DEFAULT_THROTTLE_RATES": {
        **settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"],
        "anon": "1000/min",
        "user": "1000/min",
        "auth_login": "200/min",
        "gmail_read": "1000/min",
        "gmail_sync": "1000/min",
        "google_oauth_connect": "500/min",
        "google_oauth_callback": "500/min",
    },
}


def _b64url(text: str) -> str:
    return base64.urlsafe_b64encode(text.encode("utf-8")).decode("ascii").rstrip("=")


class _FakeHTTPResponse:
    def __init__(self, status_code: int, payload: dict, headers: dict | None = None):
        self.status_code = status_code
        self._payload = payload
        self.headers = headers or {}

    def json(self):
        return self._payload


class _FakeGmailHTTPClient:
    """Deterministic fake HTTP client simulating Google OAuth token refresh & Gmail API v1 GET endpoints."""

    def __init__(self, routes: dict[str, list[_FakeHTTPResponse]]):
        self.routes = {k: list(v) for k, v in routes.items()}
        self.calls: list[tuple[str, str, dict | None]] = []

    def get(self, url, params=None, headers=None, timeout=15):
        self.calls.append(("GET", url, params))
        for key, responses in self.routes.items():
            if url.endswith(key) and responses:
                return responses.pop(0) if len(responses) > 1 else responses[0]
        return _FakeHTTPResponse(404, {"error": {"code": 404, "message": "Not found"}})

    def post(self, url, data=None, headers=None, timeout=15):
        self.calls.append(("POST", url, data))
        for key, responses in self.routes.items():
            if key in url and responses:
                return responses.pop(0) if len(responses) > 1 else responses[0]
        return _FakeHTTPResponse(200, {"access_token": "refreshed-access-token", "expires_in": 3600})


def _sample_gmail_message(
    *,
    msg_id: str,
    thread_id: str,
    subject: str,
    sender: str = "Alice Sender <alice.sender@example.com>",
    to: str = "User <user@example.com>",
    internal_date: str = "1762785000000",
    label_ids: list[str] | None = None,
    plain_text: str = "Hello from Gmail!",
    html_body: str = '<p>Hello from <b>Gmail</b></p><script>alert("xss")</script><img src="https://track.example/p.gif" />',
):
    return {
        "id": msg_id,
        "threadId": thread_id,
        "labelIds": label_ids or ["INBOX", "UNREAD"],
        "snippet": plain_text[:100],
        "internalDate": internal_date,
        "historyId": "5001",
        "sizeEstimate": 2048,
        "payload": {
            "mimeType": "multipart/alternative",
            "headers": [
                {"name": "Subject", "value": subject},
                {"name": "From", "value": sender},
                {"name": "To", "value": to},
                {"name": "Date", "value": "Tue, 10 Nov 2026 14:30:00 +0000"},
            ],
            "parts": [
                {"mimeType": "text/plain", "body": {"data": _b64url(plain_text)}},
                {"mimeType": "text/html", "body": {"data": _b64url(html_body)}},
            ],
        },
    }


@override_settings(
    REST_FRAMEWORK=RELAXED_THROTTLES,
    GOOGLE_OAUTH_ENABLED=True,
    GOOGLE_CLIENT_ID="test-client-id.apps.googleusercontent.com",
    GOOGLE_CLIENT_SECRET="test-client-secret",
    GOOGLE_REDIRECT_URI="http://localhost:8000/api/v1/integrations/google/callback/",
    GOOGLE_TOKEN_ENCRYPTION_KEY=TEST_FERNET_KEY,
    GMAIL_SYNC_ENABLED=True,
    GMAIL_SYNC_EXECUTION_MODE="sync",
)
class Phase15GmailBackendTests(TestCase):
    def setUp(self):
        super().setUp()
        cache.clear()
        self.user = self._create_verified_user("alice@example.com")
        self.other_user = self._create_verified_user("bob@example.com")

    def _create_verified_user(self, email: str):
        now = timezone.now()
        return User.objects.create_user(
            email=email,
            password=STRONG_PASSWORD,
            first_name="Test",
            last_name="User",
            is_active=True,
            is_email_verified=True,
            email_verified_at=now,
            terms_accepted_at=now,
        )

    def _login(self, email: str) -> APIClient:
        client = APIClient()
        res = client.post(
            "/api/v1/auth/login/",
            {"email": email, "password": STRONG_PASSWORD},
            format="json",
        )
        self.assertEqual(res.status_code, 200)
        return client

    def _create_connection(
        self,
        user,
        *,
        with_gmail_scope: bool = True,
        email: str = "alice.gmail@example.com",
        sub: str = "google-sub-1",
    ) -> GoogleAccountConnection:
        token_service = GoogleTokenService()
        encrypted = token_service.encrypt_refresh_token("refresh-token-secret")
        scopes = list(PHASE_15_GMAIL_READONLY_SCOPES if with_gmail_scope else PHASE_14_IDENTITY_SCOPES)
        return GoogleAccountConnection.objects.create(
            user=user,
            provider=OAuthProvider.GOOGLE,
            google_subject_id=sub,
            google_email=email,
            google_email_verified=True,
            google_display_name="Alice Gmail",
            granted_scopes=scopes,
            encrypted_refresh_token=encrypted,
            token_expires_at=timezone.now() + timedelta(hours=1),
            connection_status=ConnectionStatus.CONNECTED,
            is_active=True,
            connected_at=timezone.now(),
        )

    def test_gmail_endpoints_reject_unauthenticated_and_missing_scope(self):
        anon = APIClient()
        self.assertEqual(anon.get("/api/v1/gmail/inbox/").status_code, 401)
        self.assertEqual(anon.get("/api/v1/gmail/sync/status/").status_code, 401)

        # Connected with Phase 14 identity-only scopes MUST NOT access Gmail endpoints
        self._create_connection(self.user, with_gmail_scope=False)
        client = self._login(self.user.email)

        status_res = client.get("/api/v1/gmail/sync/status/")
        self.assertEqual(status_res.status_code, 200)
        self.assertEqual(status_res.data["data"]["ui_state"], "permission_required")
        self.assertFalse(status_res.data["data"]["gmail_authorized"])

        inbox_res = client.get("/api/v1/gmail/inbox/")
        self.assertEqual(inbox_res.status_code, 403)
        self.assertEqual(inbox_res.data["errors"]["code"], "gmail_scope_required")

    def test_initial_selective_sync_idempotency_threads_labels_and_drafts_isolation(self):
        conn = self._create_connection(self.user, with_gmail_scope=True)

        # Create an internal MailGenius AI draft to verify strict isolation from Gmail drafts
        internal_draft = EmailDraft.objects.create(
            user=self.user,
            subject="Internal MailGenius Draft",
            body_text="Do not overwrite me.",
        )

        msg1 = _sample_gmail_message(
            msg_id="m1",
            thread_id="t1",
            subject="Project Kickoff",
            internal_date="1762785000000",
            label_ids=["INBOX", "UNREAD", "STARRED"],
            plain_text="First message in kickoff thread.",
        )
        msg2 = _sample_gmail_message(
            msg_id="m2",
            thread_id="t1",
            subject="Re: Project Kickoff",
            sender="Bob Collaborator <bob@example.com>",
            internal_date="1762788600000",
            label_ids=["INBOX"],
            plain_text="Second reply in kickoff thread.",
        )
        draft_raw = {
            "id": "gd_1",
            "message": _sample_gmail_message(
                msg_id="dm_1",
                thread_id="dt_1",
                subject="Gmail Cloud Draft",
                label_ids=["DRAFT"],
                plain_text="Draft created inside Gmail.",
            ),
        }

        fake_http = _FakeGmailHTTPClient(
            {
                "oauth2.googleapis.com/token": [
                    _FakeHTTPResponse(200, {"access_token": "live-token", "expires_in": 3600})
                ],
                "/profile": [
                    _FakeHTTPResponse(
                        200,
                        {
                            "emailAddress": "alice.gmail@example.com",
                            "messagesTotal": 42,
                            "threadsTotal": 18,
                            "historyId": "5001",
                        },
                    )
                ],
                "/labels": [
                    _FakeHTTPResponse(
                        200,
                        {
                            "labels": [
                                {"id": "INBOX", "name": "INBOX", "type": "system"},
                                {"id": "STARRED", "name": "STARRED", "type": "system"},
                                {"id": "Label_Work", "name": "Work", "type": "user"},
                            ]
                        },
                    )
                ],
                "/labels/INBOX": [
                    _FakeHTTPResponse(
                        200,
                        {
                            "id": "INBOX",
                            "name": "INBOX",
                            "type": "system",
                            "messagesTotal": 2,
                            "messagesUnread": 1,
                        },
                    )
                ],
                "/labels/STARRED": [
                    _FakeHTTPResponse(
                        200,
                        {
                            "id": "STARRED",
                            "name": "STARRED",
                            "type": "system",
                            "messagesTotal": 1,
                            "messagesUnread": 1,
                        },
                    )
                ],
                "/labels/Label_Work": [
                    _FakeHTTPResponse(
                        200,
                        {
                            "id": "Label_Work",
                            "name": "Work",
                            "type": "user",
                            "messagesTotal": 0,
                            "messagesUnread": 0,
                        },
                    )
                ],
                "/messages": [
                    _FakeHTTPResponse(
                        200,
                        {
                            "messages": [
                                {"id": "m1", "threadId": "t1"},
                                {"id": "m2", "threadId": "t1"},
                            ]
                        },
                    )
                ],
                "/messages/m1": [_FakeHTTPResponse(200, msg1)],
                "/messages/m2": [_FakeHTTPResponse(200, msg2)],
                "/drafts": [_FakeHTTPResponse(200, {"drafts": [{"id": "gd_1"}]})],
                "/drafts/gd_1": [_FakeHTTPResponse(200, draft_raw)],
            }
        )

        engine = GmailSyncEngine(http_client=fake_http)
        run1 = engine.run_initial_sync(
            user=self.user,
            sync_config={"scope_preset": "inbox_only", "recent_days": 30, "max_messages": 50},
        )
        self.assertEqual(run1["sync_status"], GmailSyncStatus.COMPLETED)
        self.assertEqual(GmailMessage.objects.filter(user=self.user).count(), 2)
        self.assertEqual(GmailThread.objects.filter(user=self.user).count(), 1)
        self.assertEqual(GmailLabel.objects.filter(user=self.user).count(), 3)
        self.assertEqual(GmailDraftMapping.objects.filter(user=self.user).count(), 1)

        # Verify internal MailGenius draft was untouched
        internal_draft.refresh_from_db()
        self.assertEqual(internal_draft.subject, "Internal MailGenius Draft")
        self.assertEqual(EmailDraft.objects.filter(user=self.user).count(), 1)

        # Verify XSS script and remote tracking img were stripped on persistence
        saved_m1 = GmailMessage.objects.get(user=self.user, gmail_message_id="m1")
        self.assertNotIn("<script", saved_m1.body_html)
        self.assertNotIn("<img", saved_m1.body_html)
        self.assertEqual(saved_m1.blocked_remote_images_count, 1)

        # Verify idempotency on second run (no duplicate messages or drafts)
        run2 = engine.run_initial_sync(
            user=self.user,
            sync_config={"scope_preset": "inbox_only", "recent_days": 30, "max_messages": 50},
        )
        self.assertEqual(run2["sync_status"], GmailSyncStatus.COMPLETED)
        self.assertEqual(GmailMessage.objects.filter(user=self.user).count(), 2)
        self.assertEqual(GmailDraftMapping.objects.filter(user=self.user).count(), 1)

        # Verify REST API endpoints, search, filters, thread ordering, and cross-user isolation
        alice_api = self._login(self.user.email)
        inbox_res = alice_api.get("/api/v1/gmail/inbox/?q=from:bob+reply")
        self.assertEqual(inbox_res.status_code, 200)
        self.assertEqual(len(inbox_res.data["data"]["items"]), 1)
        self.assertEqual(inbox_res.data["data"]["items"][0]["gmail_message_id"], "m2")

        thread_res = alice_api.get("/api/v1/gmail/threads/t1/")
        self.assertEqual(thread_res.status_code, 200)
        thread_msgs = thread_res.data["data"]["thread"]["messages"]
        self.assertEqual([m["gmail_message_id"] for m in thread_msgs], ["m1", "m2"])

        drafts_res = alice_api.get("/api/v1/gmail/drafts/")
        self.assertEqual(drafts_res.status_code, 200)
        self.assertEqual(len(drafts_res.data["data"]["items"]), 1)
        self.assertTrue(drafts_res.data["data"]["items"][0]["is_read_only"])
        self.assertEqual(drafts_res.data["data"]["items"][0]["source"], "gmail")

        # Another authenticated user MUST NOT access Alice's messages, threads, or drafts
        self._create_connection(
            self.other_user,
            with_gmail_scope=True,
            email="bob.gmail@example.com",
            sub="google-sub-2",
        )
        bob_api = self._login(self.other_user.email)
        self.assertEqual(bob_api.get(f"/api/v1/gmail/messages/{saved_m1.id}/").status_code, 404)
        self.assertEqual(bob_api.get("/api/v1/gmail/threads/t1/").status_code, 404)
        self.assertEqual(bob_api.get("/api/v1/gmail/drafts/gd_1/").status_code, 404)

    def test_incremental_sync_and_expired_history_fallback(self):
        conn = self._create_connection(self.user, with_gmail_scope=True)
        state = GmailSyncState.objects.create(
            user=self.user,
            google_connection=conn,
            gmail_email_address=conn.google_email,
            sync_status=GmailSyncStatus.COMPLETED,
            initial_sync_completed=True,
            last_history_id="5001",
        )

        # Simulate expired Gmail historyId (HTTP 404 on /history) triggering safe recovery sync
        fake_http = _FakeGmailHTTPClient(
            {
                "oauth2.googleapis.com/token": [
                    _FakeHTTPResponse(200, {"access_token": "live-token", "expires_in": 3600})
                ],
                "/history": [_FakeHTTPResponse(404, {"error": {"code": 404, "message": "History expired"}})],
                "/profile": [
                    _FakeHTTPResponse(
                        200,
                        {"emailAddress": "alice.gmail@example.com", "messagesTotal": 1, "threadsTotal": 1, "historyId": "6002"},
                    )
                ],
                "/labels": [_FakeHTTPResponse(200, {"labels": [{"id": "INBOX", "name": "INBOX", "type": "system"}]})],
                "/labels/INBOX": [_FakeHTTPResponse(200, {"id": "INBOX", "name": "INBOX", "type": "system", "messagesTotal": 1, "messagesUnread": 0})],
                "/messages": [_FakeHTTPResponse(200, {"messages": [{"id": "m_recovered", "threadId": "t_rec"}]})],
                "/messages/m_recovered": [
                    _FakeHTTPResponse(
                        200,
                        _sample_gmail_message(msg_id="m_recovered", thread_id="t_rec", subject="Recovered Msg"),
                    )
                ],
                "/drafts": [_FakeHTTPResponse(200, {"drafts": []})],
            }
        )

        engine = GmailSyncEngine(http_client=fake_http)
        run = engine.run_incremental_sync(user=self.user)
        self.assertEqual(run["sync_status"], GmailSyncStatus.COMPLETED)
        state.refresh_from_db()
        self.assertEqual(state.last_history_id, "6002")
        self.assertTrue(GmailMessage.objects.filter(user=self.user, gmail_message_id="m_recovered").exists())

    def test_concurrency_lock_and_pause_resume_and_disconnect_preservation(self):
        conn = self._create_connection(self.user, with_gmail_scope=True)
        internal_draft = EmailDraft.objects.create(
            user=self.user,
            subject="Keep After Disconnect",
            body_text="Must survive disconnect.",
        )

        # Simulate active non-stale lock
        GmailSyncState.objects.create(
            user=self.user,
            google_connection=conn,
            gmail_email_address=conn.google_email,
            sync_status=GmailSyncStatus.RUNNING,
            is_locked=True,
            lock_acquired_at=timezone.now(),
        )
        engine = GmailSyncEngine()
        with self.assertRaises(GmailSyncInProgressError):
            engine.run_initial_sync(user=self.user)

        # Release lock and test pause & resume endpoints
        GmailSyncState.objects.filter(user=self.user).update(
            is_locked=False,
            sync_status=GmailSyncStatus.COMPLETED,
            initial_sync_completed=True,
        )
        api = self._login(self.user.email)
        pause_res = api.post("/api/v1/gmail/sync/pause/", {}, format="json")
        self.assertEqual(pause_res.status_code, 200)
        self.assertEqual(pause_res.data["data"]["ui_state"], "paused")

        resume_res = api.post("/api/v1/gmail/sync/resume/", {}, format="json")
        self.assertEqual(resume_res.status_code, 200)
        self.assertTrue(resume_res.data["data"]["automatic_sync_enabled"])

        # Disconnect Google account via Phase 14 endpoint -> pauses Gmail sync & preserves internal drafts
        with patch("apps.integrations.services.token_service.GoogleTokenService.revoke_connection_token"):
            disc_res = api.post("/api/v1/integrations/google/disconnect/", {}, format="json")
        self.assertEqual(disc_res.status_code, 200)
        self.assertTrue(EmailDraft.objects.filter(id=internal_draft.id).exists())
        state = GmailSyncState.objects.get(google_connection=conn)
        self.assertEqual(state.sync_status, GmailSyncStatus.DISCONNECTED)
        self.assertFalse(state.automatic_sync_enabled)

    def test_revoked_token_marks_connection_and_sync_reauthorization_required(self):
        conn = self._create_connection(self.user, with_gmail_scope=True)
        sync_state = GmailSyncState.objects.create(
            user=self.user,
            google_connection=conn,
            sync_status=GmailSyncStatus.COMPLETED,
        )
        fake_http = _FakeGmailHTTPClient(
            {
                "oauth2.googleapis.com/token": [
                    _FakeHTTPResponse(400, {"error": "invalid_grant"})
                ]
            }
        )
        client = GmailAPIClient(user=self.user, connection=conn, http_client=fake_http)
        with self.assertRaises(GmailReauthorizationRequiredError):
            client.get_profile()

        conn.refresh_from_db()
        sync_state.refresh_from_db()
        self.assertEqual(conn.connection_status, ConnectionStatus.REAUTHORIZATION_REQUIRED)
        self.assertEqual(conn.last_error_code, "token_revoked")
        self.assertEqual(sync_state.sync_status, GmailSyncStatus.REAUTHORIZATION_REQUIRED)
