# Phase 15 API Reference — Read-Only Gmail Inbox, Threads, Drafts & Synchronization

Base prefix: `/api/v1/gmail/`

All endpoints require an authenticated, email-verified, active user (`IsVerifiedActiveUser`, HttpOnly JWT cookies + CSRF token for `POST`). All mailbox endpoints additionally verify an active `GoogleAccountConnection` belonging strictly to `request.user` with `https://www.googleapis.com/auth/gmail.readonly` granted.

All responses follow the standard MailGenius AI envelope:
```json
{
  "success": true,
  "message": "...",
  "data": { ... },
  "request_id": "..."
}
```

---

## 1. Endpoints Summary

| Method | Path | Throttle | Description |
|---|---|---|---|
| `GET` | `/api/v1/gmail/inbox/` | `gmail_read` (60/min) | Paginated synchronized Gmail messages with local search operators, filters, and sort. |
| `GET` | `/api/v1/gmail/messages/<message_id>/` | `gmail_read` | Single owner-scoped Gmail message detail (headers, labels, attachment metadata, sanitized HTML & plain text). |
| `GET` | `/api/v1/gmail/messages/<message_id>/body/` | `gmail_read` | Lazy body retrieval (`body_text`, `body_html`, `blocked_remote_images_count`) for a single message. |
| `GET` | `/api/v1/gmail/threads/` | `gmail_read` | Paginated synchronized Gmail conversation threads. |
| `GET` | `/api/v1/gmail/threads/<thread_id>/` | `gmail_read` | Single thread detail with chronologically ordered, paginated messages. |
| `GET` | `/api/v1/gmail/labels/` | `gmail_read` | Synchronized system, category, and user Gmail labels with message/unread counts. |
| `GET` | `/api/v1/gmail/labels/<label_id>/messages/` | `gmail_read` | Paginated messages belonging to a specific Gmail label. |
| `GET` | `/api/v1/gmail/drafts/` | `gmail_read` | Paginated read-only synchronized Gmail drafts (`source: "gmail"`, `is_read_only: true`). |
| `GET` | `/api/v1/gmail/drafts/<draft_id>/` | `gmail_read` | Single read-only synchronized Gmail draft detail with sanitized body. |
| `GET` | `/api/v1/gmail/sync/status/` | `gmail_read` | Connection, authorization, selective sync config, counts, and honest sync status (`ui_state`). |
| `POST` | `/api/v1/gmail/sync/start/` | `gmail_sync` (10/min) | Validate selective sync config and start initial/selective synchronization. |
| `POST` | `/api/v1/gmail/sync/refresh/` | `gmail_sync` | Trigger incremental synchronization (or initial sync if never completed). |
| `POST` | `/api/v1/gmail/sync/pause/` | `gmail_sync` | Pause automatic Gmail synchronization. |
| `POST` | `/api/v1/gmail/sync/resume/` | `gmail_sync` | Resume automatic Gmail synchronization. |
| `GET` | `/api/v1/gmail/sync/history/` | `gmail_read` | Recent synchronization runs (`limit` 1–50, default 20). |
| `GET` | `/api/v1/gmail/profile/` | `gmail_read` | Safe Gmail profile summary metadata (email address, totals, synced counts). |

> **Strictly Read-Only**: No `POST`/`PUT`/`PATCH`/`DELETE` endpoints exist for sending mail, replying, forwarding, deleting messages, modifying labels, or editing Gmail drafts in Phase 15.

---

## 2. Query Parameters (`GET /api/v1/gmail/inbox/` and `/labels/<label_id>/messages/`)

- `page` (int, default `1`, min `1`)
- `page_size` (int, default `20`, range `1–50`)
- `q` (string, max 300 chars — supports `from:`, `to:`, `subject:`, `label:`, `is:unread`, `is:read`, `is:starred`, `is:important`, `has:attachment`, plus multi-word free text)
- `label` (string, inbox endpoint only, default `INBOX`; supports `ALL_MAIL`, `STARRED`, `IMPORTANT`, `SENT`, `DRAFT`, `SPAM`, `TRASH`, categories, or user label IDs)
- `sender` (string, substring filter on sender name/email)
- `date_from` / `date_to` (`YYYY-MM-DD` UTC bounds)
- `unread` (`true` | `false`)
- `starred` (`true` | `false`)
- `important` (`true` | `false`)
- `has_attachments` (`true` | `false`)
- `sort` (`newest` | `oldest` | `sender` | `subject`)

---

## 3. Selective Sync Request (`POST /api/v1/gmail/sync/start/`)

```json
{
  "scope_preset": "inbox_only",
  "selected_label_ids": [],
  "recent_days": 30,
  "max_messages": 100,
  "include_drafts": true,
  "include_spam_trash": false
}
```

- `scope_preset`: `"inbox_only"` | `"inbox_and_starred"` | `"selected_labels"`
- `selected_label_ids`: up to 20 valid Gmail label IDs (used when `scope_preset == "selected_labels"`)
- `recent_days`: integer `1..365` (default `30`)
- `max_messages`: integer `10..500` (default `100`)
- `include_drafts`: boolean (default `true`)
- `include_spam_trash`: boolean (default `false`)

---

## 4. `GET /api/v1/gmail/sync/status/` `ui_state` Values

- `not_connected` — no active Google account linked
- `permission_required` — Google account linked (Phase 14) but `gmail.readonly` not granted yet
- `reauthorization_required` — OAuth token or Gmail scope expired/revoked
- `not_synchronized` — `gmail.readonly` granted, awaiting user's initial selective sync
- `syncing` — synchronization currently queued or running (`progress_percent` populated only here)
- `completed` — synchronized in read-only mode
- `paused` — automatic synchronization paused by user
- `failed` — last sync attempt failed (`last_error_code`, `last_error_message` populated with safe messages)

---

## 5. Normalized Error Codes

| HTTP Status | `errors.code` | Meaning |
|---|---|---|
| `401` | `authentication_failed` | Missing/expired MailGenius AI session cookie. |
| `403` | `gmail_connection_required` | No active Google account connected. |
| `403` | `gmail_scope_required` | Connected Google account lacks `gmail.readonly` scope. |
| `403` | `gmail_reauthorization_required` | Token revoked/expired or insufficient permissions returned by Google. |
| `404` | `gmail_not_found` | Requested message, thread, label, or draft does not exist for this user. |
| `409` | `gmail_sync_in_progress` | Another synchronization run holds the per-account lock. |
| `429` | `gmail_rate_limited` / DRF throttle | Gmail API quota limit or endpoint rate limit exceeded. |
| `502` / `503` | `gmail_api_error` / `gmail_sync_disabled` | Upstream Gmail failure or sync feature flag disabled. |
