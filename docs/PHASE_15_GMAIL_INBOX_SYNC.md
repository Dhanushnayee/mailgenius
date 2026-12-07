# Phase 15 — Gmail Inbox, Threads, Drafts & Synchronization (Read-Only)

## 1. Overview & Strict Phase 15 Scope

Phase 15 extends MailGenius AI's Phase 14 Google OAuth 2.0 foundation with **strictly read-only Gmail mailbox integration**. Authenticated, email-verified users with a connected Google account can opt in to incremental read-only Gmail authorization and:

- Synchronize Gmail labels, recent messages, conversation threads, and read-only Gmail drafts.
- Browse their Gmail Inbox (`/app/inbox`), Gmail system folders, categories, and user labels (`/app/inbox/labels/:labelId`).
- Inspect individual messages (`/app/inbox/:messageId`) and full chronological conversation threads (`/app/inbox/threads/:threadId`).
- View read-only Gmail drafts (`/app/inbox/drafts`), strictly isolated from editable internal MailGenius AI drafts (`/app/email/drafts`).
- Search and filter synchronized messages locally with debounced queries and Gmail-style local operators.
- Manage selective synchronization settings, trigger refreshes, pause/resume automatic sync, and review sync run history (`/app/inbox/sync`).

### Out of Scope (Deferred to Phases 16–20)
- Sending emails, replying, or forwarding via Gmail (`gmail.send`)
- Modifying Gmail labels, marking read/unread/starred in Gmail, archiving, or trashing (`gmail.modify`)
- Creating, editing, or deleting drafts inside Gmail (`gmail.compose`)
- Binary attachment downloading or antivirus scanning
- Automatic AI processing of incoming Gmail messages or automated follow-ups
- Real-time Gmail push webhooks / Google Cloud Pub/Sub

---

## 2. Incremental Gmail Authorization Flow

Phase 15 reuses Phase 14's `GoogleAccountConnection`, `GoogleOAuthState`, `GoogleOAuthService`, and Fernet-encrypted `GoogleTokenService`:

1. A connected Phase 14 Google identity (`openid`, `email`, `profile`) **does not** automatically unlock Gmail mailbox access.
2. When the user navigates to `/app/inbox` (or `/app/inbox/sync` / `/app/inbox/drafts`), the UI inspects `GET /api/v1/gmail/sync/status/` and displays an explicit incremental consent screen explaining:
   - Requested scope: `https://www.googleapis.com/auth/gmail.readonly` (and **never** `gmail.modify`, `gmail.compose`, `gmail.send`, or `mail.google.com`).
   - Strictly read-only access boundaries.
3. Clicking **Authorize Read-Only Gmail Access** invokes `POST /api/v1/integrations/google/connect/` with `mode: "authorize_gmail"` and an allowlisted `return_target` (`inbox`, `inbox_sync`, `inbox_drafts`).
4. Google redirects back to `/api/v1/integrations/google/callback/`. `GoogleOAuthService` verifies the cryptographic HMAC state bound to the authenticated user, exchanges the authorization code server-side, verifies the ID token, validates that no forbidden write/send scopes exist, persists the updated `granted_scopes` on `GoogleAccountConnection`, and logs `AuditAction.GMAIL_SCOPE_AUTHORIZED`.
5. If the user denies or cancels consent, their existing Phase 14 Google account connection remains intact.

---

## 3. Database Schema (6 Tables in `apps.gmail`)

Migration `backend/apps/gmail/migrations/0001_initial.py` creates:

| Model | Table | Purpose |
|---|---|---|
| `GmailLabel` | `gmail_labels` | Synchronized system, category, and user-created Gmail labels with unread/total counts and color metadata. |
| `GmailThread` | `gmail_threads` | Normalized conversation threads with deduplicated participants, message/unread counts, labels, and latest timestamp. |
| `GmailMessage` | `gmail_messages` | Synchronized messages with headers, snippet, server-sanitized `body_html`, `body_text`, `blocked_remote_images_count`, attachment metadata, and composite inbox indexes. |
| `GmailSyncState` | `gmail_sync_states` | Per-connection sync lifecycle state, selective sync config, `last_history_id`, DB concurrency lock (`is_locked`, `lock_acquired_at`, `lock_owner`), counts, and failure tracking. |
| `GmailSyncRun` | `gmail_sync_runs` | Immutable audit log of initial, incremental, recovery, label, and draft synchronization runs. |
| `GmailDraftMapping` | `gmail_draft_mappings` | Strictly isolated read-only Gmail drafts (`is_read_only=True`, optional nullable link to `apps.emails.EmailDraft`, never overwriting internal MailGenius drafts). |

---

## 4. Synchronization Architecture & Reliability

- **Selective Initial Sync**: Supports presets `inbox_only` (default), `inbox_and_starred`, and `selected_labels`, bounded by `recent_days` (1–365, default 30) and `max_messages` (10–500, default 100), with optional `include_drafts` (default `true`) and `include_spam_trash` (default `false`).
- **Incremental Sync**: Uses `users.history.list(startHistoryId=...)` to fetch only message additions, deletions, and label changes since the last completed sync.
- **Expired History Recovery**: If Gmail returns HTTP 404 for an expired `historyId`, `GmailAPIClient` raises `GmailHistoryExpiredError` and `GmailSyncEngine` automatically falls back to a controlled selective resync to refresh `last_history_id` without failing silently.
- **Per-Account Concurrency Locking**: Acquires an atomic row lock via `select_for_update()` on `GmailSyncState`, preventing overlapping syncs per account while never holding DB transactions open across outbound Gmail HTTP calls. Stale locks automatically recover after `GMAIL_SYNC_LOCK_TIMEOUT_SECONDS` (default 900s).
- **Rate Limits & Retries**: Bounded exponential backoff (max 3 retries, capped at 10s) on HTTP 429, 403 rate-limit reasons, and 5xx errors; single transparent token refresh on HTTP 401; immediate transition to `reauthorization_required` on revoked tokens (`invalid_grant` or `insufficientPermissions`).
- **Honest Failure Handling**: Runs with item fetch failures record `partial_failed` or `failed` and never mark `initial_sync_completed = True` falsely. Progress percentages are reported only while actively running (`progress_percent = null` otherwise).
- **Background Execution**: `apps/gmail/tasks.py` provides 6 task entry points (`initial_gmail_sync`, `incremental_gmail_sync`, `sync_gmail_labels`, `sync_gmail_drafts`, `refresh_gmail_connection`, `recover_failed_gmail_sync`) dispatched via `GMAIL_SYNC_EXECUTION_MODE` (`thread` using bounded `ThreadPoolExecutor`, or `sync` for deterministic test/dev execution).

---

## 5. MIME Parsing, HTML Sanitization & Privacy Protections

- **Server-Side (`apps/gmail/mime_parser.py`)**: Decodes Gmail base64url payloads, quoted-printable transfer encodings, UTF-8/charset fallbacks, and RFC 2047 headers; walks nested multipart MIME trees up to depth 12; extracts safe attachment metadata (`filename`, `mime_type`, `size_bytes`, `is_inline`) without storing raw payloads or binaries.
- **Strict HTML Sanitization**: Server-side `_GmailHTMLSanitizer` AND client-side `DOMPurify` in `GmailMessageViewer.jsx` block `<script>`, `<style>`, `<iframe>`, `<form>`, `<input>`, `<svg>`, `<object>`, `<embed>`, event handlers (`on*`), `javascript:`/`data:` URLs, and strip all `<img>` tags by default while incrementing `blocked_remote_images_count`.
- **Link Safety**: All external links are enforced to `http:`, `https:`, or `mailto:` with `target="_blank" rel="noopener noreferrer"`.
- **Logging Hygiene**: Neither OAuth tokens nor email bodies/headers are ever logged.

---

## 6. Local Search vs. Full Gmail Search

Search in `/app/inbox` queries **locally synchronized PostgreSQL records** using parameterized Django ORM queries — it does not hit Google's live search API on every keystroke.

Supported local operators:
- `from:<text>` — matches sender name or email
- `to:<text>` — matches recipient metadata
- `subject:<text>` — matches message subject
- `label:<label_id_or_name>` — filters by Gmail label
- `is:unread`, `is:read`, `is:starred`, `is:important`
- `has:attachment`
- Free-text multi-word terms (up to 8 tokens) matching subject, sender, recipients, snippet, and plain-text body.

Unsupported Gmail server-only operators (such as `before:`, `after:`, `larger:`, `filename:`, complex nested `OR` trees) are not interpreted locally; use the structured Date From/To and Attachment filters in the Filter Panel instead.

---

## 7. Data Retention & Disconnecting Gmail

- Users can **Pause** automatic synchronization at any time from `/app/inbox` or `/app/inbox/sync`.
- Disconnecting the Google account via `/app/settings/connected-accounts` revokes Google OAuth access, marks `GmailSyncState` as `disconnected` with `automatic_sync_enabled = False`, and stops all future Gmail API calls.
- All unrelated MailGenius AI data — including internal `EmailDraft` records, `EmailTemplate` records, version history, and AI usage history — remains completely untouched.

---

## 8. Environment Variables

Configure in `backend/.env` (see `backend/.env.example`):
- `GMAIL_SYNC_ENABLED=True`
- `GMAIL_SYNC_EXECUTION_MODE=thread` (`sync` for synchronous execution/tests)
- `GMAIL_SYNC_MAX_WORKERS=2`
- `GMAIL_SYNC_DEFAULT_WINDOW_DAYS=30`
- `GMAIL_SYNC_DEFAULT_MAX_MESSAGES=100`
- `GMAIL_SYNC_MAX_MESSAGES_LIMIT=500`
- `GMAIL_SYNC_BATCH_SIZE=25`
- `GMAIL_SYNC_LOCK_TIMEOUT_SECONDS=900`
- `GMAIL_API_TIMEOUT_SECONDS=20`
- `GMAIL_API_MAX_RETRIES=3`
- `THROTTLE_GMAIL_READ=60/min`
- `THROTTLE_GMAIL_SYNC=10/min`

Plus Phase 14 Google OAuth variables (`GOOGLE_OAUTH_ENABLED`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI`, `GOOGLE_TOKEN_ENCRYPTION_KEY`), with the **Gmail API enabled** in Google Cloud Console and `https://www.googleapis.com/auth/gmail.readonly` added to your OAuth consent screen.

---

## 9. Handoff Notes for Phase 16

Phase 16 (Sending, Replying, Forwarding & Write Gmail Integration) can build directly on Phase 15 by:
- Introducing an explicit Phase 16 incremental OAuth mode for send/compose scopes when the user opts into sending through Gmail.
- Linking sent replies to `GmailThread.gmail_thread_id` and `GmailMessage.provider_payload_metadata.rfc_message_id` (`In-Reply-To` / `References`).
- Optionally adding explicit one-way/two-way promotion between `GmailDraftMapping` and internal `apps.emails.EmailDraft` (`application_draft` FK is already modeled cleanly as a nullable FK).
