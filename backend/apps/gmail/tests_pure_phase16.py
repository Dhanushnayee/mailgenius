"""Pure-Python stdlib unit tests for Phase 16 Real Gmail Sending & Attachment Security.

Runnable directly without Django or PostgreSQL installed:
    PYTHONPATH=backend python3 -m unittest backend/apps/gmail/tests_pure_phase16.py

NEVER sends real network requests or real emails.
"""

from __future__ import annotations

import base64
import email
import logging
import unittest
import uuid
from email.policy import default as default_email_policy
from urllib.parse import parse_qs, urlparse

from apps.gmail.mime_builder import (
    GMAIL_DEFAULT_MAX_RAW_MESSAGE_BYTES,
    GmailMessageBuilder,
    OutgoingAttachmentPayload,
    build_safe_gmail_message_url,
    contains_header_injection,
    estimate_mime_size_bytes,
    generate_rfc_message_id,
    inspect_outgoing_file_signature,
    normalize_and_validate_email,
    sanitize_attachment_filename,
    validate_and_normalize_recipients,
    validate_base64url_payload,
    validate_idempotency_key,
)
from apps.integrations.helpers import (
    GMAIL_READONLY_SCOPE,
    GMAIL_SEND_SCOPE,
    PHASE_15_GMAIL_READONLY_SCOPES,
    PHASE_16_GMAIL_COMBINED_SCOPES,
    PHASE_16_GMAIL_SEND_SCOPES,
    build_frontend_callback_redirect_url,
    build_google_authorization_url,
    build_scope_details,
    has_gmail_readonly_scope,
    has_gmail_send_scope,
    normalize_and_validate_phase16_scopes,
)


def _decode_base64url(encoded: str) -> bytes:
    padding = "=" * ((4 - len(encoded) % 4) % 4)
    return base64.urlsafe_b64decode((encoded + padding).encode("ascii"))


class Phase16OAuthScopeHelperTests(unittest.TestCase):
    """Verify least-privilege incremental OAuth scope rules for Phase 16."""

    def test_accepts_gmail_send_and_combined_readonly_send(self):
        scopes_send = normalize_and_validate_phase16_scopes(
            "openid https://www.googleapis.com/auth/userinfo.email profile gmail.send"
        )
        self.assertEqual(scopes_send, list(PHASE_16_GMAIL_SEND_SCOPES))
        self.assertTrue(has_gmail_send_scope(scopes_send))
        self.assertFalse(has_gmail_readonly_scope(scopes_send))

        combined = normalize_and_validate_phase16_scopes(PHASE_16_GMAIL_COMBINED_SCOPES)
        self.assertIn(GMAIL_READONLY_SCOPE, combined)
        self.assertIn(GMAIL_SEND_SCOPE, combined)
        self.assertTrue(has_gmail_readonly_scope(combined))
        self.assertTrue(has_gmail_send_scope(combined))

    def test_rejects_overbroad_gmail_scopes_in_phase16(self):
        forbidden = [
            "https://www.googleapis.com/auth/gmail.modify",
            "https://www.googleapis.com/auth/gmail.compose",
            "https://mail.google.com/",
            "gmail.modify",
            "gmail.compose",
            "https://www.googleapis.com/auth/gmail.settings.basic",
        ]
        for bad_scope in forbidden:
            with self.subTest(scope=bad_scope):
                with self.assertRaises(ValueError):
                    normalize_and_validate_phase16_scopes(["openid", "email", bad_scope])

    def test_phase14_connect_and_phase15_authorize_still_reject_gmail_send(self):
        with self.assertRaises(ValueError):
            build_google_authorization_url(
                client_id="cid",
                redirect_uri="http://localhost:8000/callback",
                state="state-token-123",
                mode="connect",
                scopes=PHASE_16_GMAIL_SEND_SCOPES,
            )

        with self.assertRaises(ValueError):
            build_google_authorization_url(
                client_id="cid",
                redirect_uri="http://localhost:8000/callback",
                state="state-token-123",
                mode="authorize_gmail",
                scopes=PHASE_16_GMAIL_COMBINED_SCOPES,
            )

    def test_authorize_gmail_send_url_sets_incremental_params_and_login_hint(self):
        url = build_google_authorization_url(
            client_id="client-123.apps.googleusercontent.com",
            redirect_uri="http://localhost:8000/api/v1/integrations/google/callback/",
            state="secure-state-xyz",
            mode="authorize_gmail_send",
            login_hint="Alice@Example.com",
            scopes=PHASE_16_GMAIL_COMBINED_SCOPES,
        )
        parsed = urlparse(url)
        qs = parse_qs(parsed.query)
        self.assertEqual(parsed.netloc, "accounts.google.com")
        self.assertEqual(qs["include_granted_scopes"], ["true"])
        self.assertEqual(qs["access_type"], ["offline"])
        self.assertEqual(qs["login_hint"], ["alice@example.com"])
        self.assertEqual(qs["prompt"], ["consent"])
        requested_scopes = qs["scope"][0].split()
        self.assertIn(GMAIL_SEND_SCOPE, requested_scopes)
        self.assertIn(GMAIL_READONLY_SCOPE, requested_scopes)
        self.assertNotIn("https://www.googleapis.com/auth/gmail.modify", requested_scopes)
        self.assertNotIn("https://www.googleapis.com/auth/gmail.compose", requested_scopes)
        self.assertNotIn("https://mail.google.com/", requested_scopes)

    def test_build_scope_details_includes_gmail_send_metadata(self):
        details = build_scope_details(list(PHASE_16_GMAIL_COMBINED_SCOPES))
        categories = {item["category"] for item in details}
        self.assertIn("gmail_readonly", categories)
        self.assertIn("gmail_send", categories)

    def test_callback_redirect_url_preserves_valid_compose_draft_uuid_and_blocks_open_redirect(self):
        draft_uuid = str(uuid.uuid4())
        url = build_frontend_callback_redirect_url(
            frontend_base_url="http://localhost:3000",
            return_target="compose",
            oauth_status="gmail_send_authorized",
            draft_id=draft_uuid,
        )
        parsed = urlparse(url)
        qs = parse_qs(parsed.query)
        self.assertEqual(parsed.path, "/app/email/compose")
        self.assertEqual(qs["oauth_status"], ["gmail_send_authorized"])
        self.assertEqual(qs["draft"], [draft_uuid])

        # Invalid draft_id is silently dropped
        bad_draft_url = build_frontend_callback_redirect_url(
            frontend_base_url="http://localhost:3000",
            return_target="compose",
            oauth_status="cancelled",
            error_code="gmail_send_scope_not_granted",
            draft_id="../../evil?x=1",
        )
        qs_bad = parse_qs(urlparse(bad_draft_url).query)
        self.assertNotIn("draft", qs_bad)
        self.assertEqual(qs_bad["oauth_error"], ["gmail_send_scope_not_granted"])

        # Unknown return target falls back strictly to allowlisted settings path
        open_redirect_url = build_frontend_callback_redirect_url(
            frontend_base_url="http://localhost:3000",
            return_target="https://evil.example/phish",
            oauth_status="gmail_send_authorized",
            draft_id=draft_uuid,
        )
        parsed_safe = urlparse(open_redirect_url)
        self.assertEqual(parsed_safe.netloc, "localhost:3000")
        self.assertEqual(parsed_safe.path, "/app/settings/connected-accounts")
        self.assertNotIn("draft", parse_qs(parsed_safe.query))


class Phase16MimeBuilderTests(unittest.TestCase):
    """Verify RFC 5322 MIME generation, Unicode handling, XSS sanitization, and size limits."""

    def setUp(self):
        self.builder = GmailMessageBuilder()

    def test_plain_text_only_email_round_trip(self):
        built = self.builder.build(
            sender_email="alice@gmail.com",
            sender_name="Alice Rao",
            to_recipients=["Bob@Example.com"],
            subject="Quarterly Update",
            body_text="Hello Bob,\nHere is our Q4 update.",
        )
        self.assertEqual(built.content_type_top, "text/plain")
        self.assertFalse(built.has_html_body)
        self.assertFalse(built.has_attachments)
        self.assertTrue(validate_base64url_payload(built.raw_base64url))
        decoded = _decode_base64url(built.raw_base64url)
        self.assertEqual(decoded, built.raw_bytes)
        parsed = email.message_from_bytes(decoded, policy=default_email_policy)
        self.assertIn("alice@gmail.com", parsed["From"])
        self.assertEqual(parsed["To"], "bob@example.com")
        self.assertEqual(parsed["Subject"], "Quarterly Update")
        self.assertEqual(parsed["Message-ID"], built.rfc_message_id)
        self.assertIn("Here is our Q4 update.", parsed.get_content())

    def test_html_and_plain_multipart_alternative_with_xss_sanitization(self):
        dirty_html = (
            '<p>Hello <strong>Team</strong></p>'
            '<script>alert("xss")</script>'
            '<iframe src="https://evil.example"></iframe>'
            '<a href="javascript:alert(1)" onclick="steal()">Bad Link</a>'
            '<a href="https://example.com/docs">Safe Link</a>'
        )
        built = self.builder.build(
            sender_email="alice@gmail.com",
            to_recipients=["team@example.com"],
            cc_recipients=["lead@example.com"],
            bcc_recipients=["audit@example.com"],
            subject="Launch Readiness",
            body_html=dirty_html,
        )
        self.assertEqual(built.content_type_top, "multipart/alternative")
        self.assertTrue(built.has_html_body)
        self.assertNotIn("<script", built.body_html.lower())
        self.assertNotIn("<iframe", built.body_html.lower())
        self.assertNotIn("javascript:", built.body_html.lower())
        self.assertNotIn("onclick", built.body_html.lower())
        self.assertIn("https://example.com/docs", built.body_html)

        parsed = email.message_from_bytes(built.raw_bytes, policy=default_email_policy)
        self.assertEqual(parsed["Cc"], "lead@example.com")
        self.assertEqual(parsed["Bcc"], "audit@example.com")
        subtypes = [part.get_content_type() for part in parsed.walk()]
        self.assertIn("text/plain", subtypes)
        self.assertIn("text/html", subtypes)

    def test_unicode_multilingual_telugu_hindi_emoji_subject_body_and_filename(self):
        telugu_subject = "నమస్కారం — ప్రాజెక్ట్ నివేదిక 🚀 (नमस्ते)"
        multilingual_body = "<p>నమస్కారం! नमस्ते टीम! Café résumé naive 🌟</p>"
        pdf_bytes = b"%PDF-1.7\n1 0 obj\n<<>>\nendobj\n%%EOF\n"
        attachment = OutgoingAttachmentPayload(
            attachment_id="att-1",
            filename="నివేదిక_2026_résumé.pdf",
            content_type="application/pdf",
            content_bytes=pdf_bytes,
        )
        built = self.builder.build(
            sender_email="sender@gmail.com",
            to_recipients=["recipient@example.com"],
            subject=telugu_subject,
            body_html=multilingual_body,
            attachments=[attachment],
        )
        self.assertEqual(built.content_type_top, "multipart/mixed")
        self.assertTrue(built.has_attachments)
        # Raw MIME must be pure 7-bit ASCII wire encoding (RFC 2047 / base64 / SMTP policy)
        self.assertTrue(validate_base64url_payload(built.raw_base64url))

        parsed = email.message_from_bytes(built.raw_bytes, policy=default_email_policy)
        self.assertEqual(parsed["Subject"], telugu_subject)
        attachments_found = list(parsed.iter_attachments())
        self.assertEqual(len(attachments_found), 1)
        self.assertEqual(attachments_found[0].get_filename(), "నివేదిక_2026_résumé.pdf")
        self.assertEqual(attachments_found[0].get_payload(decode=True), pdf_bytes)

        plain_part = parsed.get_body(preferencelist=("plain",))
        html_part = parsed.get_body(preferencelist=("html",))
        self.assertIn("నమస్కారం", plain_part.get_content())
        self.assertIn("नमस्ते", html_part.get_content())

    def test_cross_field_recipient_deduplication_to_over_cc_over_bcc(self):
        res = validate_and_normalize_recipients(
            to_list=["Alice@Example.com", "alice@example.com"],
            cc_list=["alice@example.com", "bob@example.com"],
            bcc_list=["alice@example.com", "bob@example.com", "carol@example.com"],
        )
        self.assertEqual(res["to_recipients"], ["alice@example.com"])
        self.assertEqual(res["cc_recipients"], ["bob@example.com"])
        self.assertEqual(res["bcc_recipients"], ["carol@example.com"])
        self.assertEqual(res["recipient_count"], 3)
        self.assertEqual(len(res["duplicate_notices"]), 3)
        self.assertEqual(res["duplicate_notices"][0]["kept_in"], "to")
        self.assertEqual(res["duplicate_notices"][0]["removed_from"], "cc")

    def test_header_injection_rejected_in_subject_and_addresses(self):
        self.assertTrue(contains_header_injection("Hello\r\nBcc: evil@example.com"))
        with self.assertRaises(ValueError):
            self.builder.build(
                sender_email="alice@gmail.com",
                to_recipients=["bob@example.com"],
                subject="Hi\r\nBcc: attacker@evil.com",
                body_text="hello",
            )
        with self.assertRaises(ValueError):
            normalize_and_validate_email("bob@example.com\nCc: evil@example.com")

    def test_enforces_25mb_mime_encoded_size_limit(self):
        small_builder = GmailMessageBuilder(
            max_raw_message_bytes=1024,
            max_file_size_bytes=2048,
        )
        pdf_payload = b"%PDF-1.4\n" + (b"A" * 900)
        with self.assertRaises(ValueError) as ctx:
            small_builder.build(
                sender_email="alice@gmail.com",
                to_recipients=["bob@example.com"],
                subject="Oversized after base64",
                body_text="Body",
                attachments=[
                    OutgoingAttachmentPayload(
                        attachment_id="att-big",
                        filename="big.pdf",
                        content_type="application/pdf",
                        content_bytes=pdf_payload,
                    )
                ],
            )
        self.assertIn("exceeds", str(ctx.exception).lower())

        est = estimate_mime_size_bytes(
            body_text_bytes=100,
            attachment_sizes=[20 * 1024 * 1024],
        )
        # 20 MB raw expands > 25 MB after base64 (4/3) encoding
        self.assertGreater(est["estimated_mime_bytes"], GMAIL_DEFAULT_MAX_RAW_MESSAGE_BYTES)

    def test_requires_body_or_attachment(self):
        with self.assertRaises(ValueError):
            self.builder.build(
                sender_email="alice@gmail.com",
                to_recipients=["bob@example.com"],
                subject="Empty email",
                body_text="   ",
                body_html="",
            )


class Phase16AttachmentSecurityTests(unittest.TestCase):
    """Verify filename sanitization, double-extension rejection, and magic-byte scanning."""

    def test_valid_filenames_and_magic_signatures(self):
        samples = [
            ("report.pdf", b"%PDF-1.7\ncontent", "application/pdf"),
            ("chart.png", b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR", "image/png"),
            ("photo.jpg", b"\xff\xd8\xff\xe0\x00\x10JFIF", "image/jpeg"),
            ("anim.gif", b"GIF89a\x01\x00\x01\x00", "image/gif"),
            ("pic.webp", b"RIFF\x24\x00\x00\x00WEBP", "image/webp"),
            ("archive.zip", b"PK\x03\x04\x14\x00\x00\x00", "application/zip"),
            (
                "resume.docx",
                b"PK\x03\x04\x14\x00\x06\x00",
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            ),
            ("legacy.doc", b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1rest", "application/msword"),
            ("notes.txt", "Hello UTF-8 నమస్కారం\n".encode("utf-8"), "text/plain"),
            ("data.csv", b"name,email\nalice,alice@example.com\n", "text/csv"),
        ]
        for filename, content, expected_mime in samples:
            with self.subTest(filename=filename):
                safe_name, ext = sanitize_attachment_filename(filename)
                self.assertEqual(safe_name, filename)
                detected = inspect_outgoing_file_signature(
                    content, ext, declared_mime="application/octet-stream"
                )
                self.assertEqual(detected, expected_mime)

    def test_blocks_path_traversal_double_extensions_and_null_bytes(self):
        bad_names = [
            "../../etc/passwd.txt",
            "..\\..\\windows\\system32\\cmd.pdf",
            "invoice.exe.pdf",
            "resume.js.docx",
            "payload.ps1.zip",
            "evil.svg",
            "page.html",
            "macro.docm",
            "null\x00byte.pdf",
            "crlf\r\nheader.pdf",
            "noextension",
        ]
        for bad in bad_names:
            with self.subTest(filename=bad):
                with self.assertRaises(ValueError):
                    sanitize_attachment_filename(bad)

    def test_blocks_disguised_executables_scripts_html_svg_and_corrupted_headers(self):
        bad_payloads = [
            (".pdf", b"MZ\x90\x00disguised pe executable"),
            (".png", b"\x7fELF\x02\x01\x01disguised elf"),
            (".txt", b"\xca\xfe\xba\xbejava class"),
            (".csv", b"#!/bin/bash\nrm -rf /"),
            (".pdf", b"<html><script>alert(1)</script></html>"),
            (".png", b"<svg xmlns='http://www.w3.org/2000/svg'><script></script></svg>"),
            (".pdf", b"NOT A REAL PDF HEADER"),
            (".png", b"NOT A PNG"),
            (".pdf", b""),
        ]
        for ext, payload in bad_payloads:
            with self.subTest(ext=ext, head=payload[:12]):
                with self.assertRaises(ValueError):
                    inspect_outgoing_file_signature(payload, ext)


class Phase16IdentifierUrlAndLoggingTests(unittest.TestCase):
    """Verify idempotency key validation, safe Gmail URL builder, and log redaction."""

    def test_idempotency_key_validation(self):
        self.assertEqual(
            validate_idempotency_key("mg-12345678-abcd-ef01"),
            "mg-12345678-abcd-ef01",
        )
        for bad in ["", "short", "has spaces here!", "bad\nkey1234", "a" * 129, None]:
            with self.assertRaises(ValueError):
                validate_idempotency_key(bad)

    def test_safe_gmail_message_url_validation(self):
        self.assertEqual(
            build_safe_gmail_message_url("18c9a1f0b2e3d456"),
            "https://mail.google.com/mail/u/0/#sent/18c9a1f0b2e3d456",
        )
        for bad in [
            None,
            "",
            "ab",
            "javascript:alert(1)",
            "18c9a1f0/../../evil",
            "18c9?x=1#y",
            "has space 1234",
        ]:
            self.assertIsNone(build_safe_gmail_message_url(bad))

    def test_rfc_message_id_generation(self):
        mid = generate_rfc_message_id("550e8400-e29b-41d4-a716-446655440000", sender_email="a@gmail.com")
        self.assertTrue(mid.startswith("<mg-550e8400-e29b-41d4-a716-446655440000@gmail.com>"))
        self.assertFalse(contains_header_injection(mid))

    def test_sensitive_data_filter_redacts_phase16_fields(self):
        from core.logging import SensitiveDataFilter, redact_sensitive_text

        sample = (
            "send failed raw_mime=RnJvbTogYSxC base64_raw=YWJjZGVm "
            "attachment_bytes=JVBERi0 bcc_recipients=secret@corp.com "
            "access_token=ya29.supersecret Bearer ya29.token123"
        )
        redacted = redact_sensitive_text(sample)
        self.assertNotIn("RnJvbTogYSxC", redacted)
        self.assertNotIn("YWJjZGVm", redacted)
        self.assertNotIn("JVBERi0", redacted)
        self.assertNotIn("secret@corp.com", redacted)
        self.assertNotIn("ya29.supersecret", redacted)
        self.assertNotIn("ya29.token123", redacted)

        record = logging.LogRecord(
            name="mailgenius.gmail.send",
            level=logging.INFO,
            pathname=__file__,
            lineno=1,
            msg="raw_mime=%s bcc_recipients=%s",
            args=("SECRET_MIME", "hidden@example.com"),
            exc_info=None,
        )
        flt = SensitiveDataFilter()
        self.assertTrue(flt.filter(record))
        self.assertNotIn("SECRET_MIME", record.msg)
        self.assertNotIn("hidden@example.com", record.msg)


if __name__ == "__main__":
    unittest.main()
