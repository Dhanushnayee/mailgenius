"""Automated backend tests for Phase 08 local email drafts, sanitization, attachments & demo login."""

import tempfile

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.services.token_service import issue_tokens_for_user
from apps.emails.models import EmailAttachment, EmailDraft
from apps.emails.sanitizer import sanitize_email_html

User = get_user_model()


class Phase8EmailWorkspaceAPITests(TestCase):
    """Verify draft CRUD, user isolation, HTML sanitization, attachments, search & demo login."""

    def setUp(self):
        cache.clear()
        self.temp_media = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_media.cleanup)
        self.media_override = override_settings(MEDIA_ROOT=self.temp_media.name)
        self.media_override.enable()
        self.addCleanup(self.media_override.disable)

        now = timezone.now()
        self.user_a = User.objects.create_user(
            email="alice@example.com",
            password="StrongPassword!123",
            first_name="Alice",
            last_name="Morgan",
            is_active=True,
            is_email_verified=True,
            email_verified_at=now,
            terms_accepted_at=now,
        )
        self.user_b = User.objects.create_user(
            email="bob@example.com",
            password="StrongPassword!456",
            first_name="Bob",
            last_name="Chen",
            is_active=True,
            is_email_verified=True,
            email_verified_at=now,
            terms_accepted_at=now,
        )

    def _auth_client(self, user):
        client = APIClient()
        tokens = issue_tokens_for_user(user, remember_me=False)
        client.cookies["mg_access_token"] = tokens["access_token"]
        return client

    def test_unauthenticated_access_blocked(self):
        client = APIClient()
        res = client.get("/api/v1/emails/drafts/")
        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_draft_crud_sanitization_and_user_isolation(self):
        client_a = self._auth_client(self.user_a)
        client_b = self._auth_client(self.user_b)

        # Create draft containing malicious XSS payload + valid formatting
        create_res = client_a.post(
            "/api/v1/emails/drafts/",
            {
                "to_recipients": ["Partner@Example.com", "partner@example.com"],
                "cc_recipients": ["team@example.com"],
                "subject": "Quarterly Planning",
                "body_html": (
                    "<p>Hello <strong>Team</strong></p>"
                    "<script>alert('xss')</script>"
                    "<a href=\"javascript:alert(1)\">Bad Link</a>"
                    "<a href=\"https://mailgenius.ai\">Safe Link</a>"
                ),
            },
            format="json",
        )
        self.assertEqual(create_res.status_code, status.HTTP_201_CREATED)
        draft_data = create_res.data["data"]["draft"]
        draft_id = draft_data["id"]

        # Recipients deduplicated & normalized
        self.assertEqual(draft_data["to_recipients"], ["partner@example.com"])
        self.assertEqual(draft_data["cc_recipients"], ["team@example.com"])

        # Script tag & javascript: URL stripped; safe formatting preserved
        self.assertNotIn("<script", draft_data["body_html"].lower())
        self.assertNotIn("javascript:", draft_data["body_html"].lower())
        self.assertIn("<strong>Team</strong>", draft_data["body_html"])
        self.assertIn('href="https://mailgenius.ai"', draft_data["body_html"])
        self.assertGreater(draft_data["word_count"], 0)

        # User B cannot read, update, or delete User A's draft
        self.assertEqual(
            client_b.get(f"/api/v1/emails/drafts/{draft_id}/").status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            client_b.patch(
                f"/api/v1/emails/drafts/{draft_id}/",
                {"subject": "Hijacked"},
                format="json",
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            client_b.delete(f"/api/v1/emails/drafts/{draft_id}/").status_code,
            status.HTTP_404_NOT_FOUND,
        )

        # User A updates draft & searches
        patch_res = client_a.patch(
            f"/api/v1/emails/drafts/{draft_id}/",
            {"subject": "Q4 Planning Final", "status": "ready"},
            format="json",
        )
        self.assertEqual(patch_res.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_res.data["data"]["draft"]["status"], "ready")

        search_res = client_a.get("/api/v1/emails/search/?q=Q4+Planning")
        self.assertEqual(search_res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(search_res.data["data"]["items"]), 1)

        # User A deletes draft
        del_res = client_a.delete(f"/api/v1/emails/drafts/{draft_id}/")
        self.assertEqual(del_res.status_code, status.HTTP_200_OK)
        self.assertFalse(EmailDraft.objects.filter(id=draft_id).exists())

    def test_attachment_upload_download_delete_and_security_rejection(self):
        client_a = self._auth_client(self.user_a)
        client_b = self._auth_client(self.user_b)

        draft = EmailDraft.objects.create(
            user=self.user_a,
            from_email=self.user_a.email,
            subject="With Attachment",
        )

        # Executable upload rejected
        exe_file = SimpleUploadedFile(
            "payload.exe",
            b"MZ\x90\x00fake-binary",
            content_type="application/octet-stream",
        )
        bad_res = client_a.post(
            f"/api/v1/emails/drafts/{draft.id}/attachments/",
            {"file": exe_file},
            format="multipart",
        )
        self.assertEqual(bad_res.status_code, status.HTTP_400_BAD_REQUEST)

        # Disguised executable renamed to .pdf rejected by signature inspection
        fake_pdf = SimpleUploadedFile(
            "invoice.pdf",
            b"MZ\x90\x00disguised",
            content_type="application/pdf",
        )
        disguised_res = client_a.post(
            f"/api/v1/emails/drafts/{draft.id}/attachments/",
            {"file": fake_pdf},
            format="multipart",
        )
        self.assertEqual(disguised_res.status_code, status.HTTP_400_BAD_REQUEST)

        # Valid PDF with path-traversal filename safely sanitized & stored
        good_pdf = SimpleUploadedFile(
            "../../quarterly_report.pdf",
            b"%PDF-1.4\n%Valid test PDF body\n",
            content_type="application/pdf",
        )
        ok_res = client_a.post(
            f"/api/v1/emails/drafts/{draft.id}/attachments/",
            {"file": good_pdf},
            format="multipart",
        )
        self.assertEqual(ok_res.status_code, status.HTTP_201_CREATED)
        attachment_data = ok_res.data["data"]["attachment"]
        self.assertEqual(attachment_data["original_filename"], "quarterly_report.pdf")
        attachment_id = attachment_data["id"]

        # Cross-user download forbidden (404)
        cross_dl = client_b.get(f"/api/v1/emails/attachments/{attachment_id}/download/")
        self.assertEqual(cross_dl.status_code, status.HTTP_404_NOT_FOUND)

        # Owner download succeeds with nosniff & attachment disposition
        owner_dl = client_a.get(f"/api/v1/emails/attachments/{attachment_id}/download/")
        self.assertEqual(owner_dl.status_code, status.HTTP_200_OK)
        self.assertEqual(owner_dl["X-Content-Type-Options"], "nosniff")
        self.assertIn("attachment;", owner_dl["Content-Disposition"])

        # Owner deletes attachment
        del_att = client_a.delete(f"/api/v1/emails/attachments/{attachment_id}/")
        self.assertEqual(del_att.status_code, status.HTTP_200_OK)
        self.assertFalse(EmailAttachment.objects.filter(id=attachment_id).exists())

    def test_sanitizer_strips_event_handlers_and_unsafe_styles(self):
        dirty = (
            '<p style="color: #2563EB; background-image: url(javascript:evil())" '
            'onclick="alert(1)">Hello</p><iframe src="https://evil.test"></iframe>'
        )
        clean, text, words, chars = sanitize_email_html(dirty)
        self.assertNotIn("onclick", clean)
        self.assertNotIn("<iframe", clean)
        self.assertNotIn("javascript:", clean)
        self.assertIn("Hello", clean)
        self.assertEqual(text, "Hello")
        self.assertEqual(words, 1)
        self.assertEqual(chars, 5)

    @override_settings(
        DEMO_ACCOUNT_ENABLED=True,
        DEMO_LOGIN_ENABLED=True,
        DEMO_USER_EMAIL="demo.phase8@example.com",
        DEMO_USER_PASSWORD="DemoStrongPassword!2026",
    )
    def test_secure_demo_account_seed_and_demo_login_without_exposing_password(self):
        call_command("seed_demo_account")
        call_command("seed_demo_account")  # Idempotent

        self.assertEqual(User.objects.filter(email="demo.phase8@example.com").count(), 1)

        client = APIClient()
        cfg = client.get("/api/v1/auth/demo-config/")
        self.assertEqual(cfg.status_code, status.HTTP_200_OK)
        self.assertTrue(cfg.data["data"]["enabled"])
        self.assertTrue(cfg.data["data"]["account_ready"])
        # Security: public config endpoint must NEVER expose password
        self.assertNotIn("password", cfg.data["data"])

        login_res = client.post("/api/v1/auth/demo-login/", {}, format="json")
        self.assertEqual(login_res.status_code, status.HTTP_200_OK)
        self.assertEqual(login_res.data["data"]["user"]["email"], "demo.phase8@example.com")
        self.assertIn("mg_access_token", login_res.cookies)
        self.assertIn("mg_refresh_token", login_res.cookies)

    @override_settings(
        DEMO_ACCOUNT_ENABLED=False,
        DEMO_LOGIN_ENABLED=False,
    )
    def test_demo_login_rejected_when_disabled(self):
        client = APIClient()
        res = client.post("/api/v1/auth/demo-login/", {}, format="json")
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)
