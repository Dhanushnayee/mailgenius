"""Pure-Python stdlib unit tests for Phase 15 Gmail MIME parsing, HTML sanitization,
selective sync configuration, local search query parsing, error classification,
backoff math, and incremental read-only scope validation.

Runnable without Django or PostgreSQL via:
    PYTHONPATH=backend python3 -m unittest backend/apps/gmail/tests_pure_phase15.py -v
"""

from __future__ import annotations

import base64
import unittest

from apps.gmail.helpers import (
    build_gmail_list_params_for_sync,
    clamp_pagination,
    classify_gmail_api_error,
    compute_backoff_seconds,
    normalize_sort_option,
    normalize_system_label_name,
    parse_internal_date_ms,
    parse_local_gmail_search_query,
    validate_selective_sync_config,
)
from apps.gmail.mime_parser import (
    decode_base64url_bytes,
    decode_mime_text,
    decode_rfc_header_value,
    parse_address_header,
    parse_email_date_header,
    parse_gmail_message_payload,
    sanitize_gmail_html,
)
from apps.integrations.helpers import (
    FORBIDDEN_PHASE_15_SCOPES,
    GMAIL_READONLY_SCOPE,
    PHASE_15_GMAIL_READONLY_SCOPES,
    build_frontend_callback_redirect_url,
    build_google_authorization_url,
    has_gmail_readonly_scope,
    normalize_and_validate_phase15_scopes,
)


def _b64url(text: str, encoding: str = "utf-8") -> str:
    return base64.urlsafe_b64encode(text.encode(encoding)).decode("ascii").rstrip("=")


class Phase15ScopeAndRedirectTests(unittest.TestCase):
    def test_phase15_allows_gmail_readonly_and_identity_scopes(self):
        scopes = normalize_and_validate_phase15_scopes(
            f"openid email profile {GMAIL_READONLY_SCOPE}"
        )
        self.assertEqual(scopes, list(PHASE_15_GMAIL_READONLY_SCOPES))
        self.assertTrue(has_gmail_readonly_scope(scopes))
        self.assertFalse(has_gmail_readonly_scope(["openid", "email", "profile"]))

    def test_phase15_rejects_all_write_modify_compose_send_scopes(self):
        for forbidden in sorted(FORBIDDEN_PHASE_15_SCOPES):
            with self.assertRaises(ValueError, msg=f"Should reject scope {forbidden}"):
                normalize_and_validate_phase15_scopes(["openid", "email", forbidden])

    def test_authorization_url_authorize_gmail_requests_only_readonly_scope(self):
        url = build_google_authorization_url(
            client_id="client-123.apps.googleusercontent.com",
            redirect_uri="http://localhost:8000/api/v1/integrations/google/callback/",
            state="secure-state-token",
            mode="authorize_gmail",
            login_hint="alice@example.com",
            scopes=PHASE_15_GMAIL_READONLY_SCOPES,
        )
        self.assertIn("gmail.readonly", url)
        self.assertIn("include_granted_scopes=true", url)
        self.assertIn("login_hint=alice%40example.com", url)
        self.assertNotIn("gmail.modify", url)
        self.assertNotIn("gmail.compose", url)
        self.assertNotIn("gmail.send", url)
        self.assertNotIn("mail.google.com", url)

    def test_callback_redirect_supports_inbox_targets_and_blocks_open_redirects(self):
        url = build_frontend_callback_redirect_url(
            frontend_base_url="http://localhost:3000",
            return_target="inbox",
            oauth_status="gmail_authorized",
        )
        self.assertEqual(url, "http://localhost:3000/app/inbox?oauth_status=gmail_authorized")

        fallback = build_frontend_callback_redirect_url(
            frontend_base_url="http://localhost:3000",
            return_target="https://evil.example/phish",
            oauth_status="connected",
        )
        self.assertEqual(
            fallback,
            "http://localhost:3000/app/settings/connected-accounts?oauth_status=connected",
        )


class Phase15MimeParsingAndSanitizationTests(unittest.TestCase):
    def test_decode_base64url_and_quoted_printable(self):
        encoded = _b64url("Hello MailGenius =3D Café")
        self.assertEqual(decode_base64url_bytes(encoded).decode("utf-8"), "Hello MailGenius =3D Café")
        qp_decoded = decode_mime_text(encoded, charset="utf-8", transfer_encoding="quoted-printable")
        self.assertIn("Hello MailGenius = Caf", qp_decoded)

    def test_decode_rfc2047_headers_and_addresses(self):
        encoded_subject = "=?UTF-8?B?SW52b2ljZSBSZWFkeTogIzQy?="
        self.assertEqual(decode_rfc_header_value(encoded_subject), "Invoice Ready: #42")

        addrs = parse_address_header('Alice Smith <ALICE@Example.com>, "Bob Jones" <bob@example.com>')
        self.assertEqual(
            addrs,
            [
                {"name": "Alice Smith", "email": "alice@example.com"},
                {"name": "Bob Jones", "email": "bob@example.com"},
            ],
        )

        dt = parse_email_date_header("Tue, 10 Nov 2026 14:30:00 +0000")
        self.assertIsNotNone(dt)
        self.assertEqual(dt.year, 2026)

    def test_html_sanitizer_blocks_xss_forms_iframes_and_remote_tracking_images(self):
        malicious_html = (
            '<div><p>Hello <b>World</b></p>'
            '<script>alert("xss")</script>'
            '<iframe src="https://evil.example/frame"></iframe>'
            '<form action="https://evil.example/steal"><input name="pwd" /></form>'
            '<svg onload="alert(1)"><circle /></svg>'
            '<img src="https://tracker.example/pixel.gif" />'
            '<img src="http://tracker.example/open.png" />'
            '<a href="javascript:alert(1)" onclick="steal()">Bad Link</a>'
            '<a href="https://example.com/docs" onmouseover="evil()">Safe Link</a>'
            '<p style="background-image:url(https://evil.example/bg); color:#112233">Styled</p>'
            '</div>'
        )
        clean_html, plain_text, blocked_images = sanitize_gmail_html(malicious_html)

        self.assertEqual(blocked_images, 2)
        self.assertNotIn("<script", clean_html.lower())
        self.assertNotIn("alert(", clean_html.lower())
        self.assertNotIn("<iframe", clean_html.lower())
        self.assertNotIn("<form", clean_html.lower())
        self.assertNotIn("<svg", clean_html.lower())
        self.assertNotIn("<img", clean_html.lower())
        self.assertNotIn("javascript:", clean_html.lower())
        self.assertNotIn("onclick", clean_html.lower())
        self.assertNotIn("onmouseover", clean_html.lower())
        self.assertNotIn("background-image", clean_html.lower())
        self.assertIn('href="https://example.com/docs"', clean_html)
        self.assertIn('rel="noopener noreferrer"', clean_html)
        self.assertIn('target="_blank"', clean_html)
        self.assertIn("Hello World", plain_text)
        self.assertIn("Safe Link", plain_text)

    def test_parse_multipart_gmail_message_with_attachments(self):
        raw_message = {
            "id": "msg_1001",
            "threadId": "thr_2001",
            "labelIds": ["INBOX", "UNREAD", "STARRED"],
            "snippet": "Quarterly report attached &amp; ready",
            "internalDate": "1762785000000",
            "historyId": "987654",
            "sizeEstimate": 4096,
            "payload": {
                "mimeType": "multipart/mixed",
                "headers": [
                    {"name": "Subject", "value": "Q4 Financial Review"},
                    {"name": "From", "value": "Finance Team <finance@acme.test>"},
                    {"name": "To", "value": "Alice <alice@acme.test>"},
                    {"name": "Cc", "value": "CFO <cfo@acme.test>"},
                    {"name": "Date", "value": "Tue, 10 Nov 2026 14:30:00 +0000"},
                ],
                "parts": [
                    {
                        "mimeType": "multipart/alternative",
                        "parts": [
                            {
                                "mimeType": "text/plain",
                                "body": {"data": _b64url("Plain text summary of Q4.")},
                            },
                            {
                                "mimeType": "text/html",
                                "body": {
                                    "data": _b64url(
                                        '<p>HTML summary of Q4.</p><img src="https://track.test/p.gif"><script>bad()</script>'
                                    )
                                },
                            },
                        ],
                    },
                    {
                        "mimeType": "application/pdf",
                        "filename": "Q4-Report.pdf",
                        "headers": [
                            {"name": "Content-Disposition", "value": 'attachment; filename="Q4-Report.pdf"'}
                        ],
                        "body": {"attachmentId": "att_abc", "size": 524288},
                    },
                ],
            },
        }
        parsed = parse_gmail_message_payload(raw_message)
        self.assertEqual(parsed["gmail_message_id"], "msg_1001")
        self.assertEqual(parsed["gmail_thread_id"], "thr_2001")
        self.assertEqual(parsed["subject"], "Q4 Financial Review")
        self.assertEqual(parsed["sender_name"], "Finance Team")
        self.assertEqual(parsed["sender_email"], "finance@acme.test")
        self.assertEqual(len(parsed["recipient_metadata"]), 1)
        self.assertEqual(len(parsed["cc_metadata"]), 1)
        self.assertTrue(parsed["is_unread"])
        self.assertTrue(parsed["is_starred"])
        self.assertFalse(parsed["is_important"])
        self.assertEqual(parsed["blocked_remote_images_count"], 1)
        self.assertNotIn("<script", parsed["body_html"])
        self.assertEqual(parsed["body_text"], "Plain text summary of Q4.")
        self.assertTrue(parsed["has_attachments"])
        self.assertEqual(parsed["attachment_metadata"][0]["filename"], "Q4-Report.pdf")
        self.assertEqual(parsed["attachment_metadata"][0]["size_bytes"], 524288)
        self.assertEqual(parsed["snippet"], "Quarterly report attached & ready")


class Phase15SelectiveSyncAndSearchTests(unittest.TestCase):
    def test_selective_sync_validation_and_query_builder(self):
        cfg = validate_selective_sync_config(
            {
                "scope_preset": "inbox_and_starred",
                "recent_days": 14,
                "max_messages": 150,
                "include_drafts": True,
                "include_spam_trash": False,
            }
        )
        params = build_gmail_list_params_for_sync(cfg)
        self.assertEqual(params["q"], "newer_than:14d (in:inbox OR is:starred)")
        self.assertEqual(params["includeSpamTrash"], "false")

        with self.assertRaises(ValueError):
            validate_selective_sync_config({"scope_preset": "everything_forever"})
        with self.assertRaises(ValueError):
            validate_selective_sync_config({"max_messages": 5000})
        with self.assertRaises(ValueError):
            validate_selective_sync_config({"recent_days": 0})
        with self.assertRaises(ValueError):
            validate_selective_sync_config(
                {"scope_preset": "selected_labels", "selected_label_ids": ["bad label; DROP TABLE"]}
            )

    def test_local_search_operator_parser(self):
        parsed = parse_local_gmail_search_query(
            'from:alice@acme.test subject:"Q4 Budget" label:INBOX is:unread has:attachment quarterly review'
        )
        self.assertEqual(parsed["from_filter"], "alice@acme.test")
        self.assertEqual(parsed["subject_filter"], "Q4 Budget")
        self.assertEqual(parsed["label_filter"], "INBOX")
        self.assertTrue(parsed["is_unread"])
        self.assertTrue(parsed["has_attachment"])
        self.assertEqual(parsed["terms"], ["quarterly", "review"])

    def test_error_classification_backoff_and_utilities(self):
        self.assertEqual(classify_gmail_api_error(401)["category"], "unauthorized")
        self.assertTrue(classify_gmail_api_error(429)["retryable"])
        self.assertTrue(
            classify_gmail_api_error(
                403, {"error": {"errors": [{"reason": "userRateLimitExceeded"}]}}
            )["retryable"]
        )
        self.assertEqual(
            classify_gmail_api_error(
                403, {"error": {"errors": [{"reason": "insufficientPermissions"}]}}
            )["category"],
            "permission_denied",
        )
        self.assertEqual(classify_gmail_api_error(404)["category"], "not_found")
        self.assertTrue(classify_gmail_api_error(503)["retryable"])

        self.assertAlmostEqual(compute_backoff_seconds(0, base_seconds=1.0), 1.0)
        self.assertAlmostEqual(compute_backoff_seconds(3, base_seconds=1.0), 8.0)
        self.assertAlmostEqual(compute_backoff_seconds(10, base_seconds=1.0), 10.0)
        self.assertAlmostEqual(compute_backoff_seconds(0, retry_after=25), 10.0)

        ms, dt = parse_internal_date_ms("1762785000000")
        self.assertEqual(ms, 1762785000000)
        self.assertIsNotNone(dt)
        self.assertEqual(normalize_system_label_name("CATEGORY_PROMOTIONS"), "Promotions")
        self.assertEqual(clamp_pagination(-5, 999), (1, 50))
        self.assertEqual(normalize_sort_option("invalid"), "newest")


if __name__ == "__main__":
    unittest.main()
