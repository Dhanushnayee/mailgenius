# MailGenius AI — Authentication API Reference (`/api/v1/auth/`)

**Status:** `[IMPLEMENTED — PHASE 05]`  
**OpenAPI / Swagger (dev):** `GET /api/v1/schema/`, `GET /api/v1/docs/`, `GET /api/v1/redoc/` (gated by `ENABLE_API_DOCS`).  
**Authentication Mechanism:** HttpOnly JWT cookies (`mg_access_token`, `mg_refresh_token`) + CSRF double-submit header (`X-CSRFToken` echoing `csrftoken` cookie on unsafe cookie-backed calls). Tokens are **never** returned in JSON response bodies.

---

## Standard Envelopes

**Success:**
```json
{
  "success": true,
  "message": "Human-readable message",
  "data": {},
  "errors": null
}
```

**Error:**
```json
{
  "success": false,
  "message": "Human-readable error",
  "data": null,
  "errors": { "code": "ERROR_CODE" }
}
```

All auth responses emit `Cache-Control: no-store, no-cache, must-revalidate, max-age=0`.

---

## Endpoint Summary

| Method | Path | Auth | Throttle Scope | Description |
|---|---|---|---|---|
| `GET` | `/api/v1/auth/csrf/` | Public | Default | Seeds `csrftoken` cookie and returns token string |
| `POST` | `/api/v1/auth/register/` | Public | `auth_register` (`5/min`) | Creates inactive unverified user and sends 6-digit OTP email |
| `POST` | `/api/v1/auth/verify-email/` | Public | `auth_otp_verify` (`10/min`) | Verifies OTP, activates user, sets HttpOnly JWT cookies |
| `POST` | `/api/v1/auth/resend-otp/` | Public | `auth_otp_resend` (`3/min`) | Invalidates previous OTP and sends a new OTP (cooldown enforced) |
| `POST` | `/api/v1/auth/login/` | Public | `auth_login` (`10/min`) | Authenticates email/password and sets HttpOnly JWT cookies |
| `POST` | `/api/v1/auth/refresh/` | Cookie + CSRF | `auth_refresh` (`30/min`) | Rotates refresh token (blacklists prior token) and reissues cookies |
| `POST` | `/api/v1/auth/logout/` | Cookie + CSRF (if cookie set) | Default | Blacklists refresh token and clears auth cookies |
| `GET` | `/api/v1/auth/me/` | Access Cookie | Default | Returns safe profile for active, verified user |
| `POST` | `/api/v1/auth/password-reset/request/` | Public | `auth_password_reset` (`5/min`) | Sends reset link/token if active account exists (generic 200) |
| `POST` | `/api/v1/auth/password-reset/confirm/` | Public | `auth_password_reset` (`5/min`) | Validates single-use token, updates Argon2 hash, revokes all sessions |

---

## Request & Response Examples

### 1. `POST /api/v1/auth/register/`
**Request:**
```json
{
  "full_name": "Alex Morgan",
  "email": "alex@company.com",
  "password": "ReplaceWithStrong!Password1",
  "confirm_password": "ReplaceWithStrong!Password1",
  "terms_accepted": true
}
```
- **201 Created:** Returns safe `user` object (`is_active: false`, `is_email_verified: false`), `requires_verification: true`, `otp_expires_at`, `resend_cooldown_seconds`.
- **400 Bad Request:** Field validation errors (`email`, `password`, `confirm_password`, `terms_accepted`).
- **409 Conflict:** `EMAIL_ALREADY_REGISTERED`.
- **503 Service Unavailable:** `EMAIL_PROVIDER_NOT_CONFIGURED` or `EMAIL_DELIVERY_FAILED` (database transaction rolled back cleanly).

### 2. `POST /api/v1/auth/verify-email/`
**Request:** `{ "email": "alex@company.com", "otp": "123456" }`
- **200 OK:** Activates account, sets `mg_access_token` (`HttpOnly`, `Path=/`) and `mg_refresh_token` (`HttpOnly`, `Path=/api/v1/auth/`), returns safe `user`.
- **400 Bad Request:** `OTP_INVALID` (includes `remaining_attempts`), `OTP_EXPIRED`, `ALREADY_VERIFIED`.
- **429 Too Many Requests:** `OTP_ATTEMPTS_EXCEEDED` (active OTP invalidated) or `RATE_LIMITED`.

### 3. `POST /api/v1/auth/resend-otp/`
**Request:** `{ "email": "alex@company.com" }`
- **200 OK:** Generic anti-enumeration message + `resend_cooldown_seconds`.
- **429 Too Many Requests:** `OTP_COOLDOWN` (`retry_after_seconds` + `Retry-After` header) or `RATE_LIMITED`.
- **503 Service Unavailable:** Email delivery failure.

### 4. `POST /api/v1/auth/login/`
**Request:** `{ "email": "alex@company.com", "password": "...", "remember_me": false }`
- **200 OK:** Sets HttpOnly JWT cookies (`max_age=None` session cookie when `remember_me=false`, `30d` persistent cookie when `remember_me=true`) and returns safe `user`.
- **401 Unauthorized:** `INVALID_CREDENTIALS` (generic message; never reveals whether email exists).
- **403 Forbidden:** `EMAIL_NOT_VERIFIED` (returned only after password matches!) or `ACCOUNT_INACTIVE`.
- **429 Too Many Requests:** `ACCOUNT_LOCKED` (after 5 failed attempts) or `RATE_LIMITED`.

### 5. `GET /api/v1/auth/me/`
- **200 OK:**
```json
{
  "success": true,
  "message": "Authenticated user retrieved.",
  "data": {
    "user": {
      "id": "uuid-v4",
      "full_name": "Alex Morgan",
      "first_name": "Alex",
      "last_name": "Morgan",
      "email": "alex@company.com",
      "is_email_verified": true,
      "email_verified_at": "2026-12-04T12:00:00Z",
      "is_active": true,
      "account_status": "active",
      "date_joined": "2026-12-04T11:58:00Z"
    }
  },
  "errors": null
}
```
- **401 Unauthorized:** Missing, expired, or invalid `mg_access_token` cookie.

### 6. `POST /api/v1/auth/refresh/` & `POST /api/v1/auth/logout/`
- Require `X-CSRFToken` header matching the `csrftoken` cookie whenever auth cookies are sent.
- `refresh/` rotates the refresh token, blacklists the consumed token, preserves `remember_me` expiry semantics, and clears cookies on `401`.
- `logout/` blacklists the current refresh token (if valid), succeeds idempotently on already-expired sessions, and deletes both cookies.

### 7. `POST /api/v1/auth/password-reset/request/` & `confirm/`
- `request/`: `{ "email": "alex@company.com" }` → always returns generic `200 OK` when email does not exist or is inactive/unverified (`503` if email provider fails for an active account).
- `confirm/`: `{ "email": "alex@company.com", "token": "<url-safe-token>", "new_password": "...", "confirm_password": "..." }` → verifies single-use token, updates Argon2 password hash, blacklists **all** outstanding refresh tokens for the user, and clears auth cookies.
