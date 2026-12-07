# MailGenius AI — Phase 19: Analytics, Admin Dashboard, Subscriptions & Notifications

**Status:** `[PARTIALLY COMPLETED — BACKEND MIGRATIONS, LIVE PAYMENT & LIVE EMAIL DELIVERY PENDING EXTERNAL CONFIG/RUNTIME]`  
**Scope:** Strictly Phase 19 (Modules A, B, C, D). Phases 1–18 preserved intact; Phase 20 intentionally excluded.

---

## 1. Architecture Overview & Reuse Principles

Phase 19 transforms MailGenius AI into a measurable, governable, subscription-ready SaaS application without duplicating existing infrastructure:

- **Module A — User Analytics (`apps.analytics`):** Strictly user-isolated aggregations over existing PostgreSQL tables (`AIEmailGenerationRecord`, `EmailDraft`, `EmailSendAttempt`, `ScheduledEmail`, `FollowUp`, `EmailAutomation`, `AutomationExecution`, `AIRequest`, `AIUsage`). Never counts drafts or scheduled emails as sent; never performs invasive open/click tracking.
- **Module B — Admin Dashboard (`apps.analytics` + `/admin`):** Backend RBAC-enforced (`IsPlatformAdmin`) platform overview, user governance, subscription & plan administration, usage analytics, read-only audit monitoring, and truthful component health checks.
- **Module C — Subscriptions & Billing (`apps.billing`):** Configurable database-backed plans (`SubscriptionPlan`), subscription lifecycle (`Subscription`, `SubscriptionEvent`), payment tracking (`PaymentTransaction`, `PaymentWebhookEvent`), verified invoices (`Invoice`), isolated Stripe adapter (`StripePaymentProvider`), and centralized `EntitlementService` wired directly into Phase 9 `AIUsageTracker` and Phase 18 scheduling/automation limits without duplicating counters.
- **Module D — Notifications (Extending Phase 18 `WorkspaceNotification` + Phase 6 `UserPreferences` + `apps.workspace`):** Zero duplicate notification tables or systems. Adds archive, soft-delete, mark-unread, pagination, mandatory security/billing delivery overrides, and optional email delivery reusing Phase 5 `send_transactional_email` with honest `pending_config` / `retryable` / `permanent` tracking.

---

## 2. Module A — User Analytics

### Routes & Pages
- Frontend: `/app/analytics` (Overview) and `/app/analytics/usage` (Usage & Quotas)
- Backend: `/api/v1/analytics/{overview,email,ai-usage,productivity,automation,export}/`

### Date Filtering & Timezone Boundaries
- Presets: `7d`, `30d`, `90d`, `this_month`, `previous_month`, `custom` (bounded to max 366 days).
- Timestamps are persisted in UTC and bucketed using the user's IANA timezone (`zoneinfo.ZoneInfo`) into exact `[start_utc, end_utc)` half-open intervals.

### Documented Derived Metric Formulas (Zero-Denominator Safe)
All derived rates return `null` (rendered as `N/A`) when their denominator is `0`:
- `followup_completion_rate = completed_followups / eligible_followups * 100` (excludes cancelled follow-ups)
- `scheduled_email_success_rate = scheduled_sent / (scheduled_sent + scheduled_failed) * 100`
- `gmail_send_acceptance_rate = gmail_accepted_sends / (gmail_accepted_sends + gmail_failed_sends) * 100`
- `ai_request_success_rate = successful_ai_requests / total_ai_requests * 100`
- `automation_success_rate = succeeded_executions / (succeeded_executions + failed_executions) * 100`

### CSV Export Security
- Formula injection neutralization prefixes cells starting with `=`, `+`, `-`, `@`, `\t`, `\r` with `'`.
- Every CSV export is recorded in `AccountAuditLog` (`analytics_exported`).

---

## 3. Module B — Platform Admin Dashboard

### Routes & RBAC
- Frontend: `/admin` (`AdminLayout` + `AdminDashboardPage`) protected by `<ProtectedRoute allowedRoles={['admin']}>`.
- Backend: `/api/v1/admin/*` independently enforced with `IsPlatformAdmin` (requires authenticated, active, verified user with `role == "admin"`, `is_staff=True`, or `is_superuser=True`).

### Governance Safeguards
- **Suspend / Reactivate:** Requires explicit confirmation (`confirmed: true`) and documented reason (`>= 5` characters); revokes active SimpleJWT refresh tokens; preserves all user data (never deletes on suspend); blocks self-suspension and suspension of the last active admin (`HTTP 409`).
- **Role Management:** Requires explicit confirmation; blocks self-demotion and demotion of the last active admin (`HTTP 409`); emits mandatory security notification and audit record.
- **Audit Logs:** Strictly read-only, searchable/paginated, with secret-key metadata redaction.
- **System Health:** Reports truthful statuses (`healthy`, `configured`, `not_configured`, `unknown`, `degraded`, `unhealthy`) across Django API, PostgreSQL, background worker, Gemini AI, Google/Gmail OAuth, email notifications, and payment provider without exposing secrets.

---

## 4. Module C — Subscriptions, Entitlements & Billing

### Database Models (`apps.billing`, migration `0001_initial`)
- `SubscriptionPlan` (seeded with 5 configurable templates: `free`, `starter`, `professional`, `business`, `enterprise`, flagged `is_initial_seed_config=True` until commercial pricing is finalized by an admin)
- `Subscription` (`trialing`, `active`, `past_due`, `cancelled`, `expired`, `paused`, `pending_payment`)
- `SubscriptionEvent` (immutable lifecycle log)
- `PaymentTransaction` (verified provider payment attempts)
- `PaymentWebhookEvent` (unique `(provider, event_id)` deduplication & out-of-order guard)
- `Invoice` (issued strictly after verified payment webhook confirmation)

### Payment Provider & Webhook Security
- Isolated behind `BasePaymentProvider` + `StripePaymentProvider`.
- **Fail-closed:** When `PAYMENT_PROVIDER` / `STRIPE_SECRET_KEY` / `STRIPE_WEBHOOK_SECRET` are unset, paid checkout returns `HTTP 503` and never activates paid plans or fabricates invoices.
- **Webhook Verification:** Constant-time HMAC-SHA256 `Stripe-Signature` verification with `300s` replay tolerance, event deduplication, amount verification, and stale timestamp guard.
- **Downgrades:** Schedule at period end and preserve all historical drafts, emails, templates, and automation rules while preventing new creations above lower plan caps.

---

## 5. Module D — Extended Notifications

Extends Phase 18 `WorkspaceNotification` (`automation.0002_phase19_notification_delivery_and_archive`) and Phase 6 `UserPreferences` (`accounts.0010_phase19_analytics_admin_billing_notifications`):
- In-app Notification Center at `/app/notifications` with status filters (`all`, `unread`, `read`, `archived`), category filter, pagination, mark read/unread, archive, soft-delete, and mark-all-read.
- Mandatory security and billing notifications override opt-out toggles so critical alerts are never silently dropped.
- Optional email notification delivery reuses Phase 5 `send_transactional_email` and retries transient failures via `retry_notification_emails_task` inside `run_automation_tick`.

---

## 6. Database Migrations & Commands (Local / CI Execution)

```bash
cd backend
python manage.py migrate
python manage.py seed_subscription_plans
python manage.py test apps.billing apps.analytics apps.workspace apps.automation apps.accounts
```
