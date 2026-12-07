# Phase 18 — Scheduling, Follow-ups & Email Automation

**Status:** `[IMPLEMENTED — RUNTIME VERIFICATION PENDING EXTERNAL POSTGRESQL / LIVE API CREDENTIALS]`  
**App Module:** `backend/apps/automation/` (PostgreSQL) & `src/{components,pages,hooks,services,constants}/*` (pure JavaScript/JSX — `0` `.ts`/`.tsx` files)  
**Reused Infrastructure:** Phase 5 Auth (`CookieJWTAuthentication`, `IsVerifiedActiveUser`), Phase 6 `UserPreferences` & audit logs, Phase 8 `EmailDraft` & `ComposeEmail`, Phase 9 `AIService` / `default_prompt_registry` (`gemini-4-hydrogen`), Phase 14 `GoogleAccountConnection`, Phase 15 `GmailMessage` / `GmailSyncEngine`, Phase 16 `GmailSendService` / `EmailSendAttempt` / `GmailOutgoingAttachment`.

---

## 1. Architecture Overview

Phase 18 adds three integrated productivity modules plus persistent deduplicated in-app notifications without duplicating OAuth flows, Gemini clients, email draft models, sending services, or Compose editors.

| Module | Backend Entry Points | Frontend Routes | Key Safety Guarantee |
|---|---|---|---|
| **A — Email Scheduling** | `ScheduledEmailService`, `/api/v1/scheduled-emails/*`, `run_automation_worker` | `ComposeEmail` **Schedule Send** modal, `/app/email/scheduled`, `/app/scheduled` (redirect) | Strict IANA + DST validation, atomic DB claim + lease, zero open DB tx during Gmail HTTP call, stable `sched-<hex>` idempotency key, exact sender binding, honest `Accepted by Gmail` status |
| **B — Follow-up Management** | `FollowUpService`, `/api/v1/follow-ups/*`, prompt `followup_generate` `1.0.0` | `/app/follow-ups` | Honest source labels (`mailgenius_sent`, `gmail_imported_sent`, `gmail_received`, `manual`), snooze preserves `original_remind_at_utc`, AI drafts never auto-send |
| **C — Controlled Automation** | `EmailAutomationService`, `rule_engine.py`, `/api/v1/automations/*` | `/app/automation`, `/app/automations` | Allowlisted JSON schema (zero arbitrary code/SQL/shell), SHA-256 send-approval snapshot hash automatically revoked & paused on any material edit, loop prevention, daily quotas |
| **In-App Notifications** | `notification_service.py`, `WorkspaceNotification`, `/api/v1/notifications/*` | Existing top-navbar `NotificationPanel` | Deduplicated per user/event key, respects `UserPreferences`, supports `mark-read` and `mark-all-read` |

---

## 2. Data Models (`automation.0001_initial`)

- **`ScheduledEmail` (`automation_scheduled_email`):** UTC schedule (`scheduled_for_utc`), explicit IANA `timezone_name`, `dst_fold`, exact bound `sender_connection` FK (`PROTECT`/`SET_NULL` safe lookup — never switches accounts), `sender_email_snapshot`, `to_emails`, `cc_emails`, `bcc_emails`, `subject`, `body_html`, `body_text`, `attachment_ids`, stable `idempotency_key` (`sched-<uuid_hex>`), `status` (`scheduled`, `processing`, `sent`, `failed`, `cancelled`, `needs_reauthorization`, `outcome_unknown`), lease fields (`claimed_by`, `claimed_at`, `claim_expires_at`), retry fields (`attempt_count`, `max_attempts`, `next_retry_at_utc`), `last_error_code`, sanitized `last_error_message`, `gmail_message_id`, `gmail_thread_id`, `send_attempt` FK, `origin_automation` FK, `recursion_depth`.
- **`ScheduledEmailAttempt` (`automation_scheduled_email_attempt`):** Append-only per-attempt execution log (`started`, `sent`, `failed`, `retry_scheduled`, `needs_reauthorization`, `outcome_unknown`, `reconciled_sent`, `reconciled_not_found`).
- **`FollowUp` (`automation_followup`):** Reminder with `source_type` (`mailgenius_sent`, `gmail_imported_sent`, `gmail_received`, `manual`), optional FKs to `EmailSendAttempt`, `GmailMessage`, `ScheduledEmail`, `remind_at_utc`, immutable `original_remind_at_utc`, `snooze_count`, `timezone_name`, `dst_fold`, `priority`, `status` (`pending`, `due`, `snoozed`, `completed`, `cancelled`), `purpose`, `notes`, `snippet_preview`.
- **`EmailAutomation` (`automation_email_automation`):** Allowlisted rule (`trigger_type`, `trigger_config`, `condition_logic`, `conditions`, `action_type`, `action_config`, `timezone_name`), `status` (`active`, `paused`), `requires_send_approval`, `explicit_send_authorized`, `approved_payload_hash` (SHA-256), `approved_at`, `approval_revoked_reason`, `sender_connection` FK, `max_executions_per_day`, `next_run_at_utc`, `total_executions`.
- **`AutomationExecution` (`automation_execution`):** Idempotent audit row (`running`, `succeeded`, `skipped`, `blocked_approval`, `blocked_loop`, `blocked_quota`, `failed`) with sanitized `safe_message` and `origin_automation_id` / `recursion_depth`.
- **`WorkspaceNotification` (`automation_workspace_notification`):** Deduplicated user-scoped notifications (`UniqueConstraint(user, dedupe_key)`), `event_type`, `severity`, `title`, `message`, `action_url` (relative `/app/*` only), `is_read`, `read_at`.

Audit actions are registered in additive migration `accounts.0009_phase18_automation_audit_actions` (23 `AuditAction` constants).

---

## 3. Timezone & Daylight Saving Time (DST) Rules

All schedule validation uses Python stdlib `zoneinfo.ZoneInfo` (`backend/apps/automation/datetime_utils.py`):

1. **IANA Validation:** Rejects empty, unknown, oversized (`>64` chars), control-character, or path-traversal (`..`, `\`) strings with `400 invalid_timezone`.
2. **Spring-Forward Gap (Nonexistent Local Time):** e.g. `America/New_York` `2026-03-08 02:30` raises `400 dst_nonexistent_time` with `details.suggested_before_gap` and `details.suggested_after_gap`. The UI offers a one-click button to pick the next valid local time.
3. **Fall-Back Fold (Ambiguous Local Time):** e.g. `America/New_York` `2026-11-01 01:30` raises `400 dst_ambiguous_time` with two explicit UTC `candidates` (`dst_fold=0` earlier vs `dst_fold=1` later). The UI renders radio choices and resubmits with the chosen `dst_fold`.
4. **Future Bounds:** Rejects past times (`schedule_in_past`), times below `SCHEDULER_MIN_LEAD_SECONDS` (`schedule_too_soon`, default `60s`), and times beyond `SCHEDULER_MAX_HORIZON_DAYS` (`schedule_too_far`, default `365d`).

---

## 4. Durable Worker & Optional Celery/Redis Execution

MailGenius does **not** run scheduled sends inside fragile browser timers or in-memory threads.

### Default Durable PostgreSQL Worker (Zero Extra Broker Required)
```bash
# Single deterministic tick (ideal for cron / Kubernetes CronJob / CI)
python manage.py run_automation_worker --once --batch-size 25

# Continuous polling loop
python manage.py run_automation_worker --poll-seconds 15 --batch-size 25
```

Each tick executes `run_automation_tick()`:
1. `ScheduledEmailService.recover_stale_claims()` — safely recovers expired `processing` leases (pre-send returns to `scheduled`; if a Phase 16 `EmailSendAttempt` already exists without terminal result, transitions to `outcome_unknown` to avoid duplicates).
2. `ScheduledEmailService.run_due_batch()` — claims rows atomically with `select_for_update(skip_locked=True)`, commits the claim transaction, and invokes Phase 16 `GmailSendService.send_message()` **outside any open DB transaction**.
3. `FollowUpService.scan_due_followups()` — marks due reminders, creates deduplicated in-app notifications, and dispatches `followup_due` automation triggers.
4. `EmailAutomationService.process_due_scheduled_automations()` — fires due `scheduled_datetime` rules with quota & approval guards.

### Optional Celery / Redis Adapters
`backend/apps/automation/tasks.py` provides optional `@shared_task` wrappers (`run_automation_tick_task`, `process_due_scheduled_emails_task`, `scan_due_followups_task`, `process_due_automations_task`, `recover_stale_scheduled_claims_task`). When `celery` is not installed or `CELERY_BROKER_URL` is unset, these gracefully import as plain Python callables without failing startup.

---

## 5. Honest Status Semantics & Error Handling

| Internal Status | UI Label | Meaning |
|---|---|---|
| `scheduled` | Scheduled | Queued in PostgreSQL waiting for `scheduled_for_utc` (or retry backoff). |
| `processing` | Sending via Gmail | Claimed by a worker lease; API cancel returns `409 Conflict`. |
| `sent` | **Accepted by Gmail** | Gmail API returned HTTP 200 acceptance. **Does not guarantee recipient inbox delivery, open, or read status.** |
| `failed` | Failed | Permanent rejection or exhausted transient retries; editable & reschedulable. |
| `needs_reauthorization` | Needs Reauthorization | Bound Gmail connection was disconnected, revoked, or lacks `gmail.send` scope. Never silently switches sender accounts. |
| `outcome_unknown` | Outcome Uncertain | Timeout/network drop occurred mid-send. **Never auto-retried as a fresh send.** Use read-only `POST /reconcile/` before deciding next steps. |
| `cancelled` | Cancelled | Explicitly cancelled prior to worker claim. |

---

## 6. Controlled Automation Security & Approval Snapshot

- **Strict Allowlist:** 5 active triggers (`manual_run`, `scheduled_datetime`, `followup_due`, `scheduled_email_terminal_state`, `gmail_sync_completed`). Real-time incoming Gmail webhooks (`gmail_realtime_push`) are explicitly listed with `available: false` and rejected with `400 unsupported_trigger`.
- **Forbidden Keys:** Rejects arbitrary code keys (`code`, `script`, `eval`, `exec`, `python`, `javascript`, `sql`, `query`, `command`, `shell`, `webhook_script`, `__proto__`, `constructor`, `prototype`).
- **Safe Notification URLs:** Only relative `/app/*` routes are permitted in `action_url`.
- **Explicit Send Authorization:** `create_scheduled_email` rules start **paused** with `explicit_send_authorized=False`. Approving via `POST /api/v1/automations/<uuid>/approve-send/` stores a SHA-256 `approved_payload_hash` of `sender_connection_id`, `to_emails`, `cc_emails`, `bcc_emails`, `subject`, `body_html`, `body_text`, `trigger_type`, `trigger_config`, `conditions`, `condition_logic`, and `delay_minutes`. Any subsequent edit affecting those fields automatically revokes approval, clears the hash, pauses the rule, and records `approval_revoked_reason`.
- **Loop Prevention & Quotas:** Tracks `origin_automation_id` and `recursion_depth` (`AUTOMATION_MAX_RECURSION_DEPTH`, default `1`) and enforces per-user daily execution caps (`AUTOMATION_MAX_EXECUTIONS_PER_DAY`, default `100`).
- **6 Starter Templates:** None silently authorize sending (`explicit_send_authorized: false` on all 6).

---

## 7. Environment Variables (`backend/.env.example`)

- `SCHEDULER_ENABLED=True`
- `SCHEDULER_MIN_LEAD_SECONDS=60`
- `SCHEDULER_MAX_HORIZON_DAYS=365`
- `SCHEDULER_MAX_PENDING_PER_USER=100`
- `SCHEDULER_CLAIM_TTL_SECONDS=300`
- `SCHEDULER_MAX_RETRY_ATTEMPTS=3`
- `SCHEDULER_WORKER_BATCH_SIZE=25`
- `AUTOMATION_MAX_ACTIVE_PER_USER=25`
- `AUTOMATION_MAX_EXECUTIONS_PER_DAY=100`
- `AUTOMATION_MAX_RECURSION_DEPTH=1`
- `FOLLOWUP_MAX_OPEN_PER_USER=250`
- Optional Celery: `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` (redacted in logs by `core/logging.py`)

---

## 8. Privacy, Redaction & Safe Rendering

- Django Admin (`apps/automation/admin.py`) excludes `body_html`, `body_text`, `bcc_emails`, `notes`, `snippet_preview`, and `action_config`.
- `core/logging.py` redacts `bcc_emails`, `celery_broker_url`, and `celery_result_backend` in addition to OAuth tokens and API keys.
- `sanitize_diagnostic_message()` strips `Bearer` tokens, `AIza...` keys, email addresses, UNIX paths, and stack-trace lines before saving `last_error_message` or `safe_message`.
- Frontend previews render plain text directly without `dangerouslySetInnerHTML`.
- All Phase 18 API responses set `Cache-Control: no-store`.
