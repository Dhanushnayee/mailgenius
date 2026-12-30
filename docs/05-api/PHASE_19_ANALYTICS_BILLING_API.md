# MailGenius AI — Phase 19 API Reference (Analytics, Admin, Billing & Notifications)

**Base Path:** `/api/v1/`  
**Authentication:** HttpOnly JWT cookie (`IsVerifiedActiveUser`), plus `IsPlatformAdmin` on `/api/v1/admin/*`, and cryptographic HMAC-SHA256 webhook verification on `/api/v1/billing/webhooks/<provider>/`.

---

## 1. User Analytics Endpoints (`/api/v1/analytics/*`)

All endpoints accept query parameters: `preset` (`7d` | `30d` | `90d` | `this_month` | `previous_month` | `custom`), `date_from` (`YYYY-MM-DD`), `date_to` (`YYYY-MM-DD`), and `timezone` (IANA timezone name).

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/v1/analytics/overview/` | Unified user email productivity, AI usage, follow-ups, automation, rates, quota snapshot, daily series, formulas, and disclosures. |
| `GET` | `/api/v1/analytics/email/` | Email generation, Gmail acceptance, draft, scheduled, failed, and cancelled counts + daily series. |
| `GET` | `/api/v1/analytics/ai-usage/` | AI request counts, token totals (when reported), per-feature breakdown, and live plan quota status. |
| `GET` | `/api/v1/analytics/productivity/` | Derived productivity rates (zero-denominator safe) and formula definitions. |
| `GET` | `/api/v1/analytics/automation/` | Follow-up status metrics and automation rule/execution counts. |
| `GET` | `/api/v1/analytics/export/` | Formula-injection-safe `text/csv` attachment export (audited via `analytics_exported`). |

---

## 2. Subscription & Billing Endpoints (`/api/v1/plans/*`, `/subscriptions/*`, `/billing/*`)

| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/api/v1/plans/` | Public | Lists active public `SubscriptionPlan` records + configurable template notice. |
| `GET` | `/api/v1/subscriptions/current/` | User | Current subscription, resolved entitlements, live usage snapshot, and payment provider status. |
| `POST` | `/api/v1/subscriptions/checkout/` | User | Activates Free plan immediately or initiates server-side provider checkout (`503` when unconfigured). |
| `POST` | `/api/v1/subscriptions/change-plan/` | User | Schedules downgrades at period end (preserving data) or directs upgrades to verified checkout. |
| `POST` | `/api/v1/subscriptions/cancel/` | User | Cancels subscription (`at_period_end`, `reason`, `confirmed: true`). |
| `POST` | `/api/v1/subscriptions/resume/` | User | Clears pending cancellation or scheduled downgrade. |
| `GET` | `/api/v1/subscriptions/history/` | User | Immutable `SubscriptionEvent` log for caller. |
| `GET` | `/api/v1/billing/transactions/` | User | Caller's `PaymentTransaction` records. |
| `GET` | `/api/v1/billing/invoices/` | User | Caller's verified `Invoice` records. |
| `GET` | `/api/v1/billing/invoices/<uuid>/` | User | Owner-scoped invoice detail JSON or `?download=1` plain-text receipt (`404` for non-owners). |
| `POST` | `/api/v1/billing/webhooks/<provider>/` | Signed Webhook | CSRF-exempt endpoint requiring valid `Stripe-Signature` HMAC-SHA256; idempotent deduplication. |

---

## 3. Platform Admin Endpoints (`/api/v1/admin/*`)

All endpoints require `IsPlatformAdmin` (`401`/`403` for non-admins).

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/v1/admin/dashboard/` | Platform KPIs (users, active subscriptions, verified revenue, AI/email/automation activity, health summary). |
| `GET` | `/api/v1/admin/users/` | Paginated user directory (`search`, `role`, `status`, `verified`, `plan`, `page`, `page_size`). |
| `GET` | `/api/v1/admin/users/<uuid>/` | User account detail, subscription summary, and usage totals. |
| `POST` | `/api/v1/admin/users/<uuid>/suspend/` | Suspends account (`reason`, `confirmed: true`), revokes JWTs, preserves data, blocks self/last-admin lockout. |
| `POST` | `/api/v1/admin/users/<uuid>/reactivate/` | Reactivates suspended account (`reason`) with audit entry. |
| `PATCH` | `/api/v1/admin/users/<uuid>/role/` | Updates role (`role`, `reason`, `confirmed: true`), blocks self-demotion/last-admin demotion. |
| `GET` | `/api/v1/admin/subscriptions/` | Paginated platform subscriptions list (`status`, `plan`, `page`, `page_size`). |
| `GET` / `POST` | `/api/v1/admin/plans/` | List all plans (including inactive) or create a configurable plan. |
| `PATCH` | `/api/v1/admin/plans/<uuid>/` | Update plan pricing, limits, feature flags, or active state (audited). |
| `GET` | `/api/v1/admin/usage/` | Platform-wide AI usage by feature and sending/scheduling/automation/payment status breakdowns. |
| `GET` | `/api/v1/admin/audit-logs/` | Read-only searchable, paginated audit trail with secret redaction. |
| `GET` | `/api/v1/admin/system-health/` | Truthful secret-free component health checks (`healthy`, `configured`, `not_configured`, `unknown`, `degraded`, `unhealthy`). |

---

## 4. Extended Notification Endpoints (`/api/v1/notifications/*`)

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/v1/notifications/` | Paginated notifications filtered by `category`, `status` (`all`\|`unread`\|`read`\|`archived`), `date_from`, `date_to`, `page`, `limit`. |
| `GET` | `/api/v1/notifications/unread-count/` | Unread non-archived notification count. |
| `POST` | `/api/v1/notifications/read-all/` (and `/mark-all-read/`) | Marks all unread active notifications as read. |
| `POST` / `PATCH` | `/api/v1/notifications/<uuid>/read/` | Marks single notification read. |
| `POST` / `PATCH` | `/api/v1/notifications/<uuid>/unread/` | Marks single notification unread. |
| `POST` / `PATCH` | `/api/v1/notifications/<uuid>/archive/` | Archives notification without deleting. |
| `DELETE` | `/api/v1/notifications/<uuid>/` | Soft-deletes notification for owner. |
| `GET` / `PATCH` | `/api/v1/notifications/preferences/` | Reads/updates `UserPreferences` notification channels + truthful email delivery provider status. |
