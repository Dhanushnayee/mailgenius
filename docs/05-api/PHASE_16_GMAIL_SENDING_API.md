# MailGenius AI — Phase 16 Gmail Sending API Specification

**Base Path:** `/api/v1/gmail/`  
**Authentication:** HttpOnly JWT cookie (`IsVerifiedActiveUser`) + CSRF header (`X-CSRFToken`) for state-changing requests.  
**Envelope:** Standard MailGenius AI JSON envelope (`{ success, message, data, errors, meta }`).  
**Last Updated:** 2026-12-05

---

## Endpoint Summary

| Method | Endpoint | Throttle Scope | Description |
|---|---|---|---|
| `GET` | `/api/v1/gmail/send/readiness/` | `gmail_read` | Returns Google connection status, `gmail.send` / `gmail.readonly` grant booleans, verified sender email, and size/recipient limits. |
| `POST` | `/api/v1/gmail/send/preview/` | `gmail_send_preview` | Validates recipients, sender, subject, sanitized HTML body, attachments, cross-field duplicate notices, and estimated MIME/base64 size with **zero side effects**. |
| `POST` | `/api/v1/gmail/send/` | `gmail_send` | Builds RFC 5322 MIME server-side and submits to Gmail API v1 `messages.send`. Requires `idempotency_key` and `confirmed_by_user: true`. |
| `GET` | `/api/v1/gmail/send/status/<attempt_id>/` | `gmail_read` | Owner-scoped send attempt status lookup. |
| `POST` | `/api/v1/gmail/send/reconcile/<attempt_id>/` | `gmail_read` | Strictly **read-only** reconciliation for `unknown`/`pending_confirmation`/`sending` attempts using embedded RFC `Message-ID`. Never re-sends. |
| `POST` | `/api/v1/gmail/attachments/upload/` | `gmail_attachment` | Uploads and magic-byte-validates a private outgoing attachment (multipart/form-data: `file`, optional `draft_id`). |
| `GET` | `/api/v1/gmail/attachments/<attachment_id>/` | `gmail_read` | Owner-scoped outgoing attachment metadata. |
| `DELETE` | `/api/v1/gmail/attachments/<attachment_id>/` | `gmail_attachment` | Deletes an owner-scoped attachment (`409 Conflict` if referenced by an in-flight send). |
| `GET` | `/api/v1/gmail/sent/` | `gmail_read` | Paginated sent/attempted email history with `status`, `date_from`, `date_to`, `page`, `page_size`. Omits raw `bcc_recipients` array. |
| `GET` | `/api/v1/gmail/sent/search/` | `gmail_read` | Search sent/attempted records by `q` (subject, sender, recipient, snippet, provider message ID) plus filters. |
| `GET` | `/api/v1/gmail/sent/<attempt_id>/` | `gmail_read` | Owner-scoped detail including segregated sender-only `bcc_recipients` and `bcc_visibility_note`. |

### Related OAuth Endpoint Extension (Phase 14/15 Reuse)
- `POST /api/v1/integrations/google/connect/` accepts:
  - `mode: "authorize_gmail_send"` (incremental least-privilege `https://www.googleapis.com/auth/gmail.send`)
  - `return_target: "compose"` or `"sent"`
  - `draft_id: "<uuid>"` (optional; preserved across Google redirect so Compose reopens the exact draft)

---

## Key Contracts

### `POST /api/v1/gmail/send/`
**Request Body:**
```json
{
  "draft_id": "550e8400-e29b-41d4-a716-446655440000",
  "from_email": "alice@gmail.com",
  "to_recipients": ["bob@example.com"],
  "cc_recipients": ["carol@example.com"],
  "bcc_recipients": ["hidden@example.com"],
  "subject": "Quarterly Update",
  "body_html": "<p>Hello Bob</p>",
  "body_text": "Hello Bob",
  "attachment_ids": ["att-uuid-1"],
  "idempotency_key": "mg-550e8400-1c4f-4d22-a910-9a8b7c6d5e4f",
  "expected_draft_version": 2,
  "retried_from_attempt_id": null,
  "confirmed_by_user": true
}
```

**Status Codes:**
- `200 OK` — Gmail accepted the message (`message: "Email accepted by Gmail successfully."`, `attempt.status: "sent"`, `attempt.status_label: "Accepted by Gmail"`, `attempt.provider_message_id`, `attempt.gmail_message_url`). Also returned on idempotent replay with `attempt.idempotent_replay: true` without invoking Gmail API again.
- `202 Accepted` — Ambiguous timeout / network drop (`attempt.status: "unknown"`, `attempt.status_label: "Outcome Uncertain"`). **No automatic resend is performed.**
- `400 Bad Request` — Validation failure, `sender_mismatch`, header injection, unsupported/oversized MIME (>25 MB), missing confirmation.
- `401 Unauthorized` — Unauthenticated session or revoked/expired Google token (`gmail_reauthorization_required`).
- `403 Forbidden` — Missing Google connection (`gmail_connection_required`) or missing `gmail.send` scope (`gmail_send_scope_required`).
- `404 Not Found` — Draft or attachment does not exist / belongs to another user.
- `409 Conflict` — Draft changed since preview (`draft_changed_during_send`) or concurrent send in progress.
- `429 Too Many Requests` — DRF throttle, Gmail rate limit (`gmail_rate_limited`), or Gmail daily sending quota exceeded (`gmail_quota_exceeded`).
- `502 Bad Gateway` / `503 Service Unavailable` — Upstream Gmail failure or `GMAIL_SEND_ENABLED=False` (`gmail_send_disabled`).

### Delivery Status Values (Honest Terminology)
| Status | UI Label | Meaning |
|---|---|---|
| `draft` | `Draft` | Saved locally; not submitted. |
| `queued` | `Queued` | Queued for submission. |
| `sending` | `Sending` | Actively calling Gmail API. |
| `sent` | `Accepted by Gmail` | Gmail API returned HTTP 200 acceptance (does **not** claim inbox placement, open, or read). |
| `failed` | `Send Failed` | Gmail did not accept; draft preserved untouched. |
| `unknown` | `Outcome Uncertain` | Timeout/connection drop before confirmation; use read-only reconcile before retrying. |
| `pending_confirmation` | `Pending Confirmation` | Awaiting read-only verification. |
| `cancelled` | `Cancelled` | Cancelled before submission. |
