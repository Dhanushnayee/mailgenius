# Phase 18 REST API Reference — Scheduling, Follow-ups, Automation & Notifications

**Base URL:** `/api/v1/`  
**Authentication:** `CookieJWTAuthentication` + `IsVerifiedActiveUser` (verified active owner only; cross-user lookups return `404`).  
**CSRF:** Required (`X-CSRFToken`) on all `POST`, `PATCH`, and `DELETE` endpoints.  
**Response Envelope:** Standard MailGenius `{ success, message, data }` / `{ success: false, message, code, errors }` with `Cache-Control: no-store`.

---

## 1. Throttling Scopes (`backend/config/settings/base.py`)

| Scope | Default Rate | Applied To |
|---|---|---|
| `scheduled_write` | Configured in DRF `DEFAULT_THROTTLE_RATES` | `POST/PATCH` scheduled email mutations & reconcile |
| `followup_write` | Configured in DRF `DEFAULT_THROTTLE_RATES` | `POST/PATCH` follow-up mutations |
| `followup_ai` | Configured in DRF `DEFAULT_THROTTLE_RATES` | `POST /follow-ups/<uuid>/generate-draft/` |
| `automation_write` | Configured in DRF `DEFAULT_THROTTLE_RATES` | `POST/PATCH/DELETE` automation rule mutations |
| `automation_run` | Configured in DRF `DEFAULT_THROTTLE_RATES` | `POST /automations/<uuid>/run/` |

---

## 2. Scheduled Emails (`/api/v1/scheduled-emails/`)

| Method | Endpoint | Purpose | Status Codes |
|---|---|---|---|
| `GET` | `/scheduled-emails/` | List caller's scheduled emails (`?status=`, `?search=`, `?date_from=`, `?date_to=`, `?limit=`) + `status_counts` | `200` |
| `POST` | `/scheduled-emails/` | Create a confirmed scheduled email (`confirmed: true` required) | `201`, `400`, `412`, `429`, `503` |
| `GET` | `/scheduled-emails/upcoming/` | Next upcoming scheduled emails (`?limit=20`) | `200` |
| `GET` | `/scheduled-emails/<uuid>/` | Retrieve scheduled email detail + attempt history | `200`, `404` |
| `PATCH` | `/scheduled-emails/<uuid>/` | Edit subject, body, recipients, attachments, or schedule while in editable status (`scheduled`, `failed`, `needs_reauthorization`) | `200`, `400`, `404`, `409` |
| `POST` | `/scheduled-emails/<uuid>/reschedule/` | Reschedule future date/time/IANA timezone preserving original `idempotency_key` | `200`, `400`, `404`, `409` |
| `POST` | `/scheduled-emails/<uuid>/cancel/` | Atomically cancel pending/failed/reauth schedule (`{ "reason": "" }`). Rejects `processing`, `sent`, `outcome_unknown`. | `200`, `404`, `409` |
| `GET` | `/scheduled-emails/<uuid>/history/` | Retrieve `ScheduledEmailAttempt` history | `200`, `404` |
| `POST` | `/scheduled-emails/<uuid>/reconcile/` | **Read-only** Gmail Sent reconciliation via Phase 16 `GmailSendService.reconcile_send_attempt()` (never resends) | `200`, `404`, `409`, `412` |

### DST Validation Error Shapes (`HTTP 400`)

**Spring-Forward Nonexistent Time (`dst_nonexistent_time`):**
```json
{
  "success": false,
  "code": "dst_nonexistent_time",
  "message": "The local time 2026-03-08 02:30 does not exist in America/New_York...",
  "errors": {
    "local_time": ["Does not exist in America/New_York (DST spring-forward gap). Try 03:30."],
    "details": {
      "timezone": "America/New_York",
      "requested_local": "2026-03-08 02:30",
      "suggested_before_gap": "2026-03-08 01:59",
      "suggested_after_gap": "2026-03-08 03:30"
    }
  }
}
```

**Fall-Back Ambiguous Time (`dst_ambiguous_time`):**
```json
{
  "success": false,
  "code": "dst_ambiguous_time",
  "message": "The local time 2026-11-01 01:30 occurs twice in America/New_York...",
  "errors": {
    "dst_fold": ["Select either the first occurrence (dst_fold=0) or second occurrence (dst_fold=1)."],
    "details": {
      "timezone": "America/New_York",
      "requested_local": "2026-11-01 01:30",
      "candidates": [
        { "dst_fold": 0, "label": "First occurrence: 2026-11-01 01:30 EDT (UTC-04:00)", "utc_iso": "2026-11-01T05:30:00+00:00", "utc_offset": "UTC-04:00" },
        { "dst_fold": 1, "label": "Second occurrence: 2026-11-01 01:30 EST (UTC-05:00)", "utc_iso": "2026-11-01T06:30:00+00:00", "utc_offset": "UTC-05:00" }
      ]
    }
  }
}
```

---

## 3. Follow-ups (`/api/v1/follow-ups/`)

| Method | Endpoint | Purpose | Status Codes |
|---|---|---|---|
| `GET` | `/follow-ups/` | List follow-up reminders (`?section=all\|overdue\|today\|upcoming\|snoozed\|completed`, `?status=`, `?priority=`, `?search=`, `?limit=`) + `counts` | `200` |
| `POST` | `/follow-ups/` | Create reminder from manual input, `send_attempt_id` (`mailgenius_sent`), or `gmail_message_id` (`gmail_imported_sent` if `SENT` label else `gmail_received`) | `201`, `400`, `404`, `429` |
| `GET` | `/follow-ups/<uuid>/` | Retrieve single follow-up reminder | `200`, `404` |
| `PATCH` | `/follow-ups/<uuid>/` | Update reminder fields, time, priority, notes, or linked `scheduled_email_id` | `200`, `400`, `404` |
| `POST` | `/follow-ups/<uuid>/complete/` | Mark reminder completed | `200`, `404`, `409` |
| `POST` | `/follow-ups/<uuid>/snooze/` | Snooze via `snooze_hours` OR explicit `local_date` + `local_time` + `timezone`; preserves `original_remind_at_utc` & increments `snooze_count` | `200`, `400`, `404`, `409` |
| `POST` | `/follow-ups/<uuid>/cancel/` | Cancel reminder | `200`, `404`, `409` |
| `POST` | `/follow-ups/<uuid>/generate-draft/` | Generate 1–3 grounded AI follow-up variations via Phase 9 `AIService` (`followup_generate` `1.0.0`). Always returns `auto_sent: false`. | `200`, `400`, `404`, `429`, `502`, `503` |

---

## 4. Controlled Email Automations (`/api/v1/automations/`)

| Method | Endpoint | Purpose | Status Codes |
|---|---|---|---|
| `GET` | `/automations/` | List caller's automation rules (`?status=all\|active\|paused\|needs_approval`, `?search=`) + `counts` | `200` |
| `POST` | `/automations/` | Create validated allowlisted rule (`create_scheduled_email` rules always start `paused` & unapproved) | `201`, `400`, `429` |
| `GET` | `/automations/templates/` | Return 6 editable starter templates (all `explicit_send_authorized: false`) + trigger capability matrix (`gmail_realtime_push.available: false`) | `200` |
| `GET` | `/automations/<uuid>/` | Retrieve single automation rule | `200`, `404` |
| `PATCH` | `/automations/<uuid>/` | Update rule. **Any material edit to a send-capable rule automatically revokes `explicit_send_authorized` and pauses the rule.** | `200`, `400`, `404` |
| `DELETE` | `/automations/<uuid>/` | Permanently delete rule and its execution logs | `200`, `404` |
| `POST` | `/automations/<uuid>/pause/` | Pause rule | `200`, `404` |
| `POST` | `/automations/<uuid>/resume/` | Resume rule (returns `409 send_approval_required` if send-capable rule lacks valid approval hash) | `200`, `404`, `409` |
| `POST` | `/automations/<uuid>/approve-send/` | Explicitly authorize a send-capable rule (`{ "confirmed": true, "sender_connection_id": "<uuid>" }`) and store SHA-256 snapshot hash | `200`, `400`, `404` |
| `POST` | `/automations/<uuid>/run/` | Execute rule manually (`{ "event_context": {}, "idempotency_key": "" }`); enforces approval, conditions, loop prevention & daily quota | `200`, `404`, `429` |
| `GET` | `/automations/<uuid>/executions/` | List recent `AutomationExecution` records (`?limit=50`) with sanitized `safe_message` | `200`, `404` |

---

## 5. Persistent Workspace Notifications (`/api/v1/notifications/`)

| Method | Endpoint | Purpose | Status Codes |
|---|---|---|---|
| `GET` | `/notifications/` | List caller's persisted deduplicated notifications (`mark_as_read_supported: true`, `delivery_status: "active_phase_18"`) | `200` |
| `GET` | `/notifications/unread-count/` | Return real unread notification count | `200` |
| `POST` | `/notifications/<uuid>/read/` | Mark a single owned notification as read | `200`, `404` |
| `POST` | `/notifications/mark-all-read/` | Mark all unread caller notifications as read | `200` |
