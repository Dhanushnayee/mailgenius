# MailGenius AI — Operations Runbook

**Audience:** SRE, DevOps, Backend Engineers, Platform Admins  
**Last Updated:** 2026-12-06

---

## 1. Health Monitoring & Alerting

| Probe | Endpoint | Auth | Healthy Response | Action on Failure |
|---|---|---|---|---|
| **Process Liveness** | `GET /health/` | None | `200 {"status": "ok"}` | Restart web service container / inspect Gunicorn logs |
| **Database Readiness** | `GET /health/ready/` | None | `200` (live `SELECT 1` on PostgreSQL) | Check managed PostgreSQL status, `DATABASE_URL`, TLS cert, and connection pool saturation |
| **Platform Diagnostics** | `GET /api/v1/admin/system-health/` | `IsPlatformAdmin` | `200` with `database`, `storage`, `scheduler`, `ai_engine`, `email_provider`, `google_oauth`, `billing` components | Inspect degraded component, verify env config, review worker heartbeat / backlog |

### Request Correlation
Every API response includes an `X-Request-ID` header (echoed into structured logs and error envelopes under `error.request_id`). Always grep backend logs by `request_id` when triaging user-reported errors.

---

## 2. Database Operations & Recovery

- **Backups:** Enable automated daily managed PostgreSQL snapshots + Write-Ahead Log (WAL) Point-in-Time Recovery (PITR) with ≥ 14 days retention.
- **Pre-Deploy Migration Safety:** Always run `python manage.py makemigrations --check --dry-run` in CI before merging, take a snapshot prior to release, then apply `python manage.py migrate --noinput`.
- **Re-seeding Default Plans (Idempotent):** Safe to re-run anytime without overwriting admin-customized pricing:
  ```bash
  python manage.py seed_subscription_plans
  ```

---

## 3. Automation Worker Operations (`run_automation_worker`)

- **Run Single Diagnostic Pass:**
  ```bash
  python manage.py run_automation_worker --once --batch-size 25
  ```
- **Stuck / Stale Claims:** If a worker crashes mid-dispatch, `ScheduledEmail` claims automatically expire after `SCHEDULER_CLAIM_TTL_SECONDS` (default `300s`).
- **Uncertain Gmail Send Outcomes (`status=unknown`):** The worker intentionally **never** auto-resends after a network timeout to prevent duplicate recipient emails. Users or admins trigger read-only reconciliation (`POST /api/v1/gmail/sent/<id>/reconcile/` or scheduled reconcile) which checks Gmail via `rfc822msgid:` before deciding next steps.
- **Database Connection Resilience:** `run_automation_worker` calls Django `close_old_connections()` before and after each tick to prevent stale PostgreSQL TCP socket errors during long uptimes.

---

## 4. Secret & Encryption Key Rotation

### Zero-Downtime Google OAuth Fernet Key Rotation (`GOOGLE_TOKEN_ENCRYPTION_KEY`)
`GoogleTokenService` uses `cryptography.fernet.MultiFernet`:
1. Generate a new Fernet key:
   ```bash
   python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
   ```
2. Prepend the new key to the existing key separated by a comma:
   `GOOGLE_TOKEN_ENCRYPTION_KEY=<NEW_KEY>,<OLD_KEY>`
3. Deploy web + worker services (new tokens encrypt with `<NEW_KEY>`, existing tokens still decrypt with `<OLD_KEY>`).
4. Once all active tokens have been re-encrypted or rotated, remove `<OLD_KEY>`.

### JWT Signing Key / Django Secret Key Rotation
Rotate `JWT_SIGNING_KEY` during a planned maintenance window (existing JWT cookies will require users to re-authenticate cleanly).

### Stripe Webhook Secret Rotation
Update `STRIPE_WEBHOOK_SECRET` immediately when rolling the webhook signing secret in Stripe Dashboard. Webhook deliveries are deduplicated by `PaymentWebhookEvent.provider_event_id`, so replaying missed events from Stripe Dashboard is safe and idempotent.

---

## 5. Incident Response Playbooks

1. **Compromised User Account:**
   - Suspend user immediately from `/admin/users` (or `POST /api/v1/admin/users/<id>/suspend/`).
   - Suspension immediately blocks active JWT cookies (`CookieJWTAuthentication` + DRF permissions + frontend `ProtectedRoute`) and revokes plan entitlements.
   - Review `/admin/audit` filtered by target user and `date_from`/`date_to` (all sensitive metadata keys are recursively redacted).
2. **Gemini API Outage / Quota Spike:**
   - AI endpoints automatically perform bounded exponential backoff on `429`/`5xx` and fail cleanly with structured JSON errors without crashing non-AI workspace features (Drafts, Templates, Gmail Inbox/Send).
   - Check `/admin/usage` for abnormal user token consumption and adjust plan limits if needed.
3. **Stripe Webhook Failure:**
   - Verify `STRIPE_WEBHOOK_SECRET` matches Stripe Dashboard and system clock skew is within `STRIPE_WEBHOOK_TOLERANCE_SECONDS` (`300s`).
   - Use Stripe Dashboard **Resend** after fixing configuration; idempotency prevents double-crediting or duplicate invoices.
