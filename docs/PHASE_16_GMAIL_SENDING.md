# MailGenius AI — Phase 16: Real Gmail Sending, Attachments & Delivery Management

**Phase:** PHASE 16 (Real Gmail Sending, Attachments & Delivery Management)  
**Status:** `[PARTIALLY COMPLETED — LIVE GOOGLE/GMAIL & DJANGO/POSTGRES RUNTIME PENDING EXTERNAL CONFIG]`  
**Last Updated:** 2026-12-05  
**API Reference:** [`05-api/PHASE_16_GMAIL_SENDING_API.md`](./05-api/PHASE_16_GMAIL_SENDING_API.md)

---

## 1. Overview & Scope Boundaries

Phase 16 extends the existing MailGenius AI platform (without creating a second OAuth client, duplicate draft model, or replacement composer) to allow verified users to send real emails directly through their own connected Gmail account via Gmail API v1 (`POST /users/me/messages/send`).

### Included in Phase 16
- **Incremental Least-Privilege Google OAuth (`gmail.send`):** Reuses Phase 14 `GoogleAccountConnection` / `GoogleTokenService` and Phase 15 incremental authorization architecture (`mode: "authorize_gmail_send"`). Preserves previously granted scopes (`openid`, `email`, `profile`, `gmail.readonly`).
- **RFC 5322 / MIME Builder (`backend/apps/gmail/mime_builder.py`):** Uses Python stdlib `email.message.EmailMessage` + `email.policy.SMTP` for UTF-8 / multilingual Unicode encoding (including Telugu, Hindi, accented scripts, and emoji), RFC 2047 headers, RFC 2231 filenames, `multipart/alternative` plain text + sanitized HTML, `multipart/mixed` attachments, URL-safe base64 encoding, and 25 MB MIME/base64 size enforcement.
- **Secure Outgoing Attachments:** Private UUID-named local storage (path-confinement enforced via `Path.resolve()` + `os.sep`), positive magic-byte inspection, executable/HTML/SVG/macro/double-extension blocking, SHA-256 checksum, temporary expiry cleanup, in-flight delete protection (`409 Conflict`), and dual ownership lookup supporting both Phase 8 `EmailAttachment` and Phase 16 `GmailOutgoingAttachment`.
- **Reliable Sending & Idempotency:** `EmailSendAttempt` with PostgreSQL `UniqueConstraint(fields=["user", "idempotency_key"])`, zero open DB transactions during external Gmail API calls, single 401 token refresh retry, and **zero automatic resend** on network timeouts or ambiguous HTTP 502/503/504 responses.
- **Safe Read-Only Reconciliation:** Embeds a unique RFC 5322 `Message-ID` (`<mg-<uuid>@<domain>>`). Ambiguous sends transition to `unknown` and can be checked safely via `POST /api/v1/gmail/send/reconcile/<attempt_id>/` using strictly read-only `rfc822msgid:` lookup when `gmail.readonly` is granted (or honest manual check instructions if not).
- **Honest Delivery Terminology:** HTTP 200 from Gmail confirms only submission acceptance (`sent` → **"Accepted by Gmail"**). The confirmed success text is **`Email accepted by Gmail successfully.`**. False `"Delivered"`, `"Opened"`, or `"Read by recipient"` claims are never displayed.
- **Sent History & Sync Reconciliation:** `/app/email/sent` (`SentEmailsPage.jsx`) and `/api/v1/gmail/sent/*` with search, status filter, date range filter, pagination, sender-only BCC visibility, safe `https://mail.google.com/mail/u/0/#sent/<id>` links, and automatic linkage to Phase 15 synced `GmailMessage` rows via `provider_message_id` (no duplicates).
- **Lightweight Background Tasks (`backend/apps/gmail/tasks.py`):** `process_email_attachments`, `reconcile_uncertain_send`, `cleanup_temporary_attachments`, and `reconcile_sent_gmail_message` (no Celery/Redis introduced in Phase 16).

### Explicitly Excluded / Deferred
- **Existing Read-Only Gmail Draft Sending (`gmail.compose`):** Phase 15 synced Gmail drafts remain strictly read-only. Because sending existing Gmail drafts directly is not enabled in Phase 16, `https://www.googleapis.com/auth/gmail.compose` is **not** requested.
- **Broad Mailbox Scopes:** `https://www.googleapis.com/auth/gmail.modify` and `https://mail.google.com/` are strictly blocked.
- **Phases 17–20:** Resume parsing, document AI, voice-to-email, AI attachment analysis, scheduled sending, automated follow-ups, recurring automation, bulk campaigns, analytics dashboards, subscription billing, and incoming attachment binary downloads are intentionally excluded.

---

## 2. Google OAuth Permission Workflow

1. User composes an email in `/app/email/compose` and clicks **Send**.
2. Backend checks active `GoogleAccountConnection` and `granted_scopes`.
3. If Google is disconnected, requires reauthorization, or lacks `https://www.googleapis.com/auth/gmail.send`, `SendAuthorizationDialog` explains why the scope is needed and shows the exact scope URI.
4. Clicking authorize auto-saves the active local draft (preserving its UUID), calls `POST /api/v1/integrations/google/connect/` with `mode: "authorize_gmail_send"`, `return_target: "compose"`, and `draft_id: "<uuid>"`.
5. Backend stores `return_draft_id` on single-use HMAC-hashed `GoogleOAuthState` and builds Google OAuth URL with `include_granted_scopes=true`, `access_type=offline`, and `login_hint` (when already connected).
6. On callback, backend preserves previously granted scopes (including `gmail.readonly` for the same `google_subject_id`), verifies `gmail.send`, records `GMAIL_SEND_SCOPE_AUTHORIZED`, and redirects to `/app/email/compose?draft=<uuid>&oauth_status=gmail_send_authorized`.
7. **No automatic sending:** Compose shows a confirmation banner with the draft fully restored; the user must explicitly click **Send** again and confirm in `SendConfirmationDialog`.
8. If consent is cancelled or `gmail.send` is unchecked, the existing Google connection and local draft are preserved, and Compose displays a clear warning banner (`oauth_error=gmail_send_scope_not_granted`).

---

## 3. Data Model & Additive Migrations

| Migration | Summary |
|---|---|
| `accounts.0007_phase16_gmail_send_audit_actions` | Adds 8 `AuditAction` enum values (`GMAIL_SEND_SCOPE_AUTHORIZED`, `GMAIL_SEND_REQUESTED`, `GMAIL_SEND_ACCEPTED`, `GMAIL_SEND_FAILED`, `GMAIL_SEND_UNCERTAIN`, `GMAIL_SEND_RECONCILED`, `GMAIL_ATTACHMENT_UPLOADED`, `GMAIL_ATTACHMENT_DELETED`). |
| `emails.0003_phase16_draft_sent_status` | Adds `DraftStatus.SENT` and `VersionChangeSource.SENT_SNAPSHOT`. `EmailDraftWriteSerializer` restricts client-writable statuses to `USER_EDITABLE_DRAFT_STATUSES` (`draft`, `ready`, `archived`) so clients cannot forge `status="sent"`. |
| `integrations.0003_phase16_gmail_send_oauth_mode` | Expands `GoogleOAuthState.action_mode` to `max_length=32` (`authorize_gmail_send`) and adds nullable `return_draft_id = UUIDField`. |
| `gmail.0002_phase16_gmail_sending_and_attachments` | Adds `EmailSendAttempt` (with `uq_gmail_send_user_idem_key`, `ck_gmail_send_valid_status`, 5 indexes, segregated sender-only `bcc_recipients`) and `GmailOutgoingAttachment`. |

---

## 4. Security & Privacy Controls

- **Sender Verification:** `From` is derived strictly from the authenticated user's verified `connection.google_email`. Any mismatched client `from_email` is rejected with `400 Bad Request` (`sender_mismatch`).
- **Token & Body Redaction:** OAuth tokens remain encrypted at rest (`Fernet`/`MultiFernet`) and are never serialized to the frontend. `backend/core/logging.py` redacts `raw_mime`, `base64_raw`, `attachment_bytes`, `bcc_recipients`, `bcc_metadata`, `body_html`, `body_text`, and all tokens.
- **BCC Privacy Segregation:** `bcc_recipients` is excluded from Django admin display and sent-history list responses, and returned only on owner-scoped detail responses with a clear sender-only visibility notice.
- **Dual-Layer HTML XSS Sanitization:** Client DOMPurify (`sanitizeEmailHtml`) and server allowlist HTML sanitizer run before preview and MIME assembly.
- **Header Injection Prevention:** Any CR (`\r`), LF (`\n`), NUL (`\x00`), or unsafe control character in headers/subjects/emails raises a validation error.
- **Cross-Field Recipient Deduplication:** Deterministic precedence `To > CC > BCC` removes duplicate addresses from lower-visibility fields and reports transparent `duplicate_notices` in Compose and `SendConfirmationDialog`.
- **Attachment Safety:** Private UUID storage outside public web routes, `Path.resolve()` + `os.sep` confinement, magic-byte inspection ignoring untrusted browser `Content-Type`, double-extension blocking (e.g. `invoice.exe.pdf`), 0-byte rejection, 10 MB per-file cap, 10 files max, and 25 MB total MIME/base64 cap.

---

## 5. Configuration & Google Cloud Setup

1. Ensure `GOOGLE_OAUTH_ENABLED=True`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI`, and `GOOGLE_TOKEN_ENCRYPTION_KEY` are configured in `backend/.env` (see [`PHASE_14_GOOGLE_OAUTH.md`](./PHASE_14_GOOGLE_OAUTH.md)).
2. In Google Cloud Console, enable **Gmail API** and add `https://www.googleapis.com/auth/gmail.send` to the OAuth consent screen scopes (keep `openid`, `email`, `profile`, and optional `gmail.readonly`).
3. Configure optional Phase 16 limits in `backend/.env` (see `backend/.env.example`):
   - `GMAIL_SEND_ENABLED=True`
   - `GMAIL_SEND_TIMEOUT_SECONDS=30`
   - `GMAIL_SEND_MAX_RECIPIENTS=100`
   - `GMAIL_SEND_MAX_RECIPIENTS_PER_FIELD=50`
   - `GMAIL_SEND_MAX_RAW_MESSAGE_MB=25`
   - `GMAIL_ATTACHMENT_MAX_FILE_SIZE_MB=10`
   - `GMAIL_ATTACHMENT_MAX_COUNT=10`
   - `GMAIL_ATTACHMENT_TEMP_EXPIRY_HOURS=24`
   - `GMAIL_ATTACHMENT_STORAGE_SUBDIR=gmail_outgoing_attachments`
4. Run migrations and backend tests in your local/CI Python virtualenv with PostgreSQL active:
   ```bash
   python manage.py migrate
   python manage.py test apps.gmail apps.integrations apps.emails apps.accounts apps.workspace
   ```
