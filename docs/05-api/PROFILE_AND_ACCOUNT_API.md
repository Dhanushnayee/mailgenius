# MailGenius AI — Profile, Onboarding, Preferences & Account API Specification

**Status:** `[IMPLEMENTED — PHASE 06]`  
**API Prefix:** `/api/v1/`  
**Authentication:** `CookieJWTAuthentication` (HttpOnly `mg_access_token` cookie) + `IsVerifiedActiveUser`  
**CSRF Requirement:** All unsafe methods (`POST`, `PATCH`, `DELETE`) require valid `X-CSRFToken` header matching the `csrftoken` cookie (obtainable via `GET /api/v1/auth/csrf/`).  
**OpenAPI / Swagger:** Live at `/api/v1/schema/`, `/api/v1/docs/`, and `/api/v1/redoc/`.

---

## 1. Standard Response Envelope

All JSON endpoints return the canonical Phase 3 envelope:

```json
{
  "success": true,
  "message": "Human-readable status summary.",
  "data": {}
}
```

Errors return `{"success": false, "message": "...", "data": null, "errors": {...}}`. Every JSON endpoint sets `Cache-Control: no-store, no-cache, must-revalidate, max-age=0`.

---

## 2. Endpoint Inventory

### 2.1 Profile & Private Avatar

| Method | Path | Purpose | Throttle | Key Status Codes |
|---|---|---|---|---|
| `GET` | `/api/v1/profile/` | Retrieve own profile + projected user summary + completion % + pending email change | `user` | `200`, `401` |
| `PATCH` | `/api/v1/profile/` | Partially update own profile (syncs canonical `User` name and `UserPreferences.timezone`). Supports optional `expected_version`. | `user` | `200`, `400`, `401`, `403`, `409` |
| `GET` | `/api/v1/profile/avatar/` | Stream own private sanitized avatar bytes (`X-Content-Type-Options: nosniff`, `Cache-Control: private, max-age=300`) | `user` | `200`, `401`, `404` |
| `POST` | `/api/v1/profile/avatar/` | Multipart upload (`avatar` file field: JPG, PNG, WebP `<= 2 MB`). Re-encodes, resizes (`<= 512×512`), strips EXIF, deletes superseded file. | `profile_avatar` (`20/hour`) | `200`, `400`, `401`, `403`, `429` |
| `DELETE` | `/api/v1/profile/avatar/` | Remove current avatar from storage and clear metadata | `profile_avatar` (`20/hour`) | `200`, `401`, `403`, `429` |

### 2.2 Onboarding

| Method | Path | Purpose | Throttle | Key Status Codes |
|---|---|---|---|---|
| `GET` | `/api/v1/onboarding/` | Retrieve onboarding progress (`current_step`, `total_steps: 6`, `skipped_steps`, `onboarding_completed`, `user`, `profile`, `preferences`) | `user` | `200`, `401` |
| `PATCH` | `/api/v1/onboarding/` | Persist step progress (`current_step`, `skipped_steps`, nested `profile`, nested `preferences`) or explicitly restart (`{"restart": true}`) | `user` | `200`, `400`, `401`, `403`, `409` |
| `POST` | `/api/v1/onboarding/complete/` | Persist final selections, validate non-blank `full_name`, mark onboarding completed | `user` | `200`, `400`, `401`, `403` |

### 2.3 Preferences

| Method | Path | Purpose | Throttle | Key Status Codes |
|---|---|---|---|---|
| `GET` | `/api/v1/preferences/` | Retrieve AI writing, application, and notification preferences | `user` | `200`, `401` |
| `PATCH` | `/api/v1/preferences/` | Partially update preferences (supports optional `expected_version`; syncs `timezone` to `UserProfile`) | `user` | `200`, `400`, `401`, `403`, `409` |

### 2.4 Security & Account Management

| Method | Path | Purpose | Throttle | Key Status Codes |
|---|---|---|---|---|
| `POST` | `/api/v1/auth/change-password/` | Verify `current_password`, validate strong `new_password`/`confirm_password`, Argon2id hash, blacklist all existing refresh tokens, optionally keep current session (`keep_current_session`, default `true`) | `auth_change_password` (`10/hour`) | `200`, `400`, `401`, `403`, `429` |
| `POST` | `/api/v1/account/email-change/request/` | Verify `current_password`, validate unused `new_email`, send 6-digit HMAC-hashed OTP to new email + security notice to old email. **Fails closed `503` if `EMAIL_PROVIDER=unconfigured`.** | `account_email_change` (`5/hour`) | `200`, `400`, `401`, `403`, `409`, `429`, `503` |
| `POST` | `/api/v1/account/email-change/confirm/` | Verify 6-digit `otp`, atomically update `User.email`, notify old address | `account_email_change` (`5/hour`) | `200`, `400`, `401`, `403`, `409`, `429` |
| `GET` | `/api/v1/account/export/` | Return sanitized personal data export JSON (`?download=1` sends attachment) | `account_export` (`5/hour`) | `200`, `401`, `429` |
| `POST` | `/api/v1/account/delete/request/` | Step 1 deletion: verify `current_password`, return short-lived `confirmation_token` + `required_phrase` (`"DELETE MY ACCOUNT"`) | `account_delete` (`5/hour`) | `200`, `400`, `401`, `403`, `429` |
| `POST` | `/api/v1/account/delete/confirm/` | Step 2 deletion: verify `current_password`, `confirmation_token`, and exact `confirmation_phrase`; deactivate account, scrub PII, remove avatar, blacklist tokens, clear auth cookies | `account_delete` (`5/hour`) | `200`, `400`, `401`, `403`, `429` |

---

## 3. Restricted Field Rejection

Submitting any backend-controlled field (`role`, `is_staff`, `is_superuser`, `is_active`, `is_email_verified`, `email_verified_at`, `user`, `user_id`, `id`, `email`, `groups`, `user_permissions`, `deleted_at`) to `PATCH /api/v1/profile/`, `PATCH /api/v1/preferences/`, `PATCH /api/v1/onboarding/`, or `POST /api/v1/onboarding/complete/` is explicitly rejected with **HTTP `400 Bad Request`**.
