# MailGenius AI — Account Privacy, Data Export & Deletion Policy

**Status:** `[IMPLEMENTED — PHASE 06]`  
**Frontend Route:** `/app/settings/privacy` (`src/pages/app/settings/PrivacyDataPage.jsx`)

---

## 1. Stored Personal Data Transparency

On `/app/settings/privacy`, authenticated users can inspect categories of personal data stored for their account:
- Core identity (`email`, verification status, `full_name`, `role`, join date, account status)
- Profile details (optional phone, location, timezone, language, bio, professional fields, use cases, private avatar metadata)
- Preferences (AI writing defaults, application theme/format settings, notification consent toggles)
- Immutable account audit log events (`action`, timestamp, sanitized non-secret metadata)

---

## 2. Personal Data Export (`GET /api/v1/account/export/`)

- **JSON Preview:** Returns the authenticated caller's own structured export inside the standard API envelope (`data.export`).
- **Download Mode (`?download=1`):** Streams `application/json; charset=utf-8` with `Content-Disposition: attachment; filename="mailgenius-account-export-YYYYMMDD.json"`, `X-Content-Type-Options: nosniff`, and `Cache-Control: no-store`.
- **Rate Limiting:** Scoped per-user (`AccountExportThrottle`, default `5/hour`).
- **Strict Secret Exclusions:** Never includes:
  - Password hashes (`argon2$...`)
  - JWT access/refresh tokens or token blacklist rows
  - Email verification OTP hashes or salts
  - Password reset token hashes or salts
  - Pending email-change OTP hashes or salts
  - Account deletion confirmation token hashes or salts
  - Any other user's records
- **Audit Trail:** Every export logs a `data_exported` entry in `AccountAuditLog`.

---

## 3. Two-Step Confirmed Account Deletion

MailGenius AI uses a **soft-delete + immediate PII scrub + 30-day scheduled purge** lifecycle (`ACCOUNT_DELETION_GRACE_DAYS = 30`, configurable via environment variable).

### Step 1 — Initiate Request (`POST /api/v1/account/delete/request/`)
- Requires current password verification (`current_password`) and optional feedback `reason` (max 500 chars).
- Invalidates any prior active deletion request for the user.
- Generates a cryptographically random confirmation token (`secrets.token_urlsafe`), stores **only** its HMAC-SHA256 hash + per-record salt (`AccountDeletionRequest`), valid for **15 minutes** (configurable via `ACCOUNT_DELETION_TOKEN_TTL_MINUTES`).
- Logs `account_deletion_requested`.

### Step 2 — Final Confirmation (`POST /api/v1/account/delete/confirm/`)
- Requires all three checks:
  1. `current_password` matches stored Argon2id hash
  2. `confirmation_token` matches stored HMAC-SHA256 hash in constant time (within expiry & attempt limit)
  3. `confirmation_phrase` equals **`DELETE MY ACCOUNT`** (exact uppercase string)
- Inside `transaction.atomic()`:
  - Marks `User.is_active = False`, sets `deleted_at = now()`, sets `deletion_scheduled_purge_at = now() + grace_period` (`account_status` becomes `pending_deletion`).
  - **Immediately scrubs mutable PII** on `UserProfile` (`phone_number`, `country`, `state`, `city`, `bio`, `job_title`, `company`, `industry`, `experience_level`, `employment_status`, `education_level`, `use_cases`, `other_use_case`, avatar metadata).
  - Schedules post-commit deletion of the stored private avatar object via `transaction.on_commit()`.
  - Invalidates all pending `EmailChangeRequest` rows and blacklists all outstanding SimpleJWT refresh tokens.
  - Preserves immutable `AccountAuditLog` rows (retaining `user_id_snapshot` UUID even if the `User` row is hard-purged after the grace window).
  - Clears HttpOnly auth cookies on the response.

> **Operational Note:** Automated scheduled hard-purge of records past `deletion_scheduled_purge_at` will run via a periodic background job once Celery/Redis workers are introduced in Phase 18.
