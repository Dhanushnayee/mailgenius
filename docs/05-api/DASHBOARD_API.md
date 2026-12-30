# MailGenius AI — Dashboard, Navigation, Notifications & Demo Auth API

**Status:** `[NEW — PHASE 07]`  
**API Prefix:** `/api/v1/`  
**Authentication:** Phase 5 HttpOnly JWT Cookie (`CookieJWTAuthentication`) + `IsVerifiedActiveUser` (unless noted)

---

## 1. Response Envelope

All Phase 7 endpoints return the standard MailGenius AI envelope:

```json
{
  "success": true,
  "message": "...",
  "data": {}
}
```

All authenticated endpoints apply `@never_cache` and filter strictly by `request.user`.

---

## 2. Dashboard Endpoints (`backend/apps/workspace/`)

| Method | Endpoint | Permission | Description |
|---|---|---|---|
| `GET` | `/api/v1/dashboard/overview/` | `IsVerifiedActiveUser` | Returns real user summary, profile completion %, notification channel counts, and 6 structured workspace metric slots (honestly flagged `available: false` for Phases 08–18). |
| `GET` | `/api/v1/dashboard/activity/` | `IsVerifiedActiveUser` | Returns real `AccountAuditLog` events strictly scoped to `request.user`. Supports `?category=<all|account|profile|preferences|security|email|drafts|ai|templates|gmail|sent>&limit=<1..50>`. |
| `GET` | `/api/v1/dashboard/productivity/` | `IsVerifiedActiveUser` | Returns real 7-day daily `AccountAuditLog` counts, profile readiness, active Phase 06 AI writing defaults, and honest future-phase status for email/AI trend series. |
| `GET` | `/api/v1/dashboard/getting-started/` | `IsVerifiedActiveUser` | Computes onboarding/setup checklist completion strictly from PostgreSQL `UserProfile` & `UserPreferences` state. |
| `GET` | `/api/v1/dashboard/admin-summary/` | `IsVerifiedActiveUser` + `HasRequiredRole(["admin"])` | RBAC-protected aggregate workspace summary returning `403 Forbidden` for standard users and `200 OK` for admin/staff accounts. |

---

## 3. Navigation & Notifications Endpoints

| Method | Endpoint | Permission | Description |
|---|---|---|---|
| `GET` | `/api/v1/navigation/` | `IsVerifiedActiveUser` | Returns authoritative 7-group navigation tree with route metadata and zero fabricated badges. |
| `GET` | `/api/v1/notifications/` | `IsVerifiedActiveUser` | Returns real notifications scoped to `request.user` (empty array with `delivery_active: false` until Phase 19 delivery engine). |
| `GET` | `/api/v1/notifications/unread-count/` | `IsVerifiedActiveUser` | Returns `{ "unread_count": 0 }` from real backend state. |

---

## 4. Environment-Gated Demo Configuration Endpoint

| Method | Endpoint | Permission | Description |
|---|---|---|---|
| `GET` | `/api/v1/auth/demo-config/` | `AllowAny` | Returns `{ "enabled": false }` when `DEMO_LOGIN_ENABLED` is `False` (default in `base.py` & `production.py`) or env credentials are unset. When enabled in dev/demo with `DEMO_ACCOUNT_EMAIL` + `DEMO_ACCOUNT_PASSWORD` configured, returns `{ "enabled": true, "email": "...", "password": "...", "account_ready": <bool> }`. Does **not** bypass authentication; the frontend still submits credentials to `POST /api/v1/auth/login/`. |
