# MailGenius AI — User Profile & Role Architecture

**Status:** `[IMPLEMENTED — PHASE 06]`  
**Owner App:** `backend/apps/accounts/`

---

## 1. Entity Relationships

`accounts.User` remains the single canonical identity record (`email`, `first_name`, `last_name`, `password`, verification, lockout, `role`, and deletion timestamps). Phase 6 never duplicates `email` or name columns onto `UserProfile`.

```text
accounts_user (1) ──── (1) accounts_user_profile
accounts_user (1) ──── (1) accounts_user_preferences
accounts_user (1) ──── (0..*) accounts_email_change_request   [partial unique: 1 active]
accounts_user (1) ──── (0..*) accounts_deletion_request       [partial unique: 1 active]
accounts_user (1) ──── (0..*) accounts_audit_log              [ON DELETE SET NULL + user_id_snapshot]
```

---

## 2. Models Summary

| Model | Table | Key Columns & Constraints |
|---|---|---|
| `User` *(extended)* | `accounts_user` | `role` (`TextChoices`, default `individual`), `deleted_at`, `deletion_scheduled_purge_at`, `account_status` property (`pending_deletion` when `deleted_at` set) |
| `UserProfile` | `accounts_user_profile` | `user` (`OneToOneField`, `CASCADE`), avatar metadata (`avatar_storage_key`, `avatar_content_type`, `avatar_size_bytes`, `avatar_updated_at`), `phone_number`, `country`, `state`, `city`, `timezone`, `preferred_language`, `bio`, `job_title`, `company`, `industry`, `experience_level`, `employment_status`, `education_level`, `use_cases` (`JSONField`), `other_use_case`, onboarding fields (`onboarding_completed`, `onboarding_completed_at`, `onboarding_current_step`, `onboarding_skipped_steps`), `version` (optimistic concurrency) |
| `UserPreferences` | `accounts_user_preferences` | AI writing prefs, application prefs (`theme`, `interface_language`, `timezone`, `date_format`, `time_format`), 6 notification booleans, `version` |
| `EmailChangeRequest` | `accounts_email_change_request` | `new_email`, `code_hash` (HMAC-SHA256), `salt`, `expires_at`, `attempt_count`, `max_attempts`, `consumed_at`, `invalidated_at`; partial unique index for active requests |
| `AccountDeletionRequest` | `accounts_deletion_request` | `token_hash` (HMAC-SHA256), `salt`, `reason`, `expires_at`, `scheduled_purge_at`, `attempt_count`, `max_attempts`, `confirmed_at`, `invalidated_at`; partial unique index for active requests |
| `AccountAuditLog` | `accounts_audit_log` | `user` (`SET_NULL`), `user_id_snapshot` (`UUIDField`), `action`, `ip_address`, `user_agent`, sanitized `metadata` (`JSONField`) |

---

## 3. Automatic Provisioning & Backfill

1. **Signal (`apps/accounts/signals.py`):** Registered in `AccountsConfig.ready()`. Creates default `UserProfile` and `UserPreferences` on `User` creation (`created=True`, skips `raw=True` fixture loads).
2. **Lazy Service Fallback (`profile_service.py`):** `get_or_create_profile(user)` and `get_or_create_preferences(user)` guarantee resilience even if a record was removed manually.
3. **Data Migration (`0004_backfill_user_profiles_and_preferences.py`):** Backfills all pre-existing users safely and sets `role="admin"` on existing superusers.

---

## 4. Profile Completion Calculation

`UserProfile.compute_completion()` evaluates **15 fields** deterministically on the backend (returning `(percentage, missing_fields)`):

`full_name`, `avatar`, `phone_number`, `country`, `state`, `city`, `timezone`, `preferred_language`, `bio`, `job_title`, `company`, `industry`, `experience_level`, `employment_status`, `education_level` (plus `use_cases` checked inside the profile model definition).

---

## 5. Optimistic Concurrency & Timezone Synchronization

- `UserProfile` and `UserPreferences` each carry an integer `version` initialized to `1`.
- Updates run inside `transaction.atomic()` with `select_for_update()`. If the caller sends `expected_version` and it does not match the locked DB row, the API returns **HTTP `409 Conflict`** (`VERSION_CONFLICT`) without overwriting concurrent edits.
- Updating `timezone` on either `UserProfile` or `UserPreferences` automatically synchronizes the paired record inside the same database transaction.

---

## 6. Role Foundation

Allowed `UserRole` values: `individual`, `student`, `professional`, `job_seeker`, `recruiter`, `business`, `admin`.

- `UserManager.create_user()` defaults to `individual` and raises `ValueError` if `role="admin"` is passed.
- `UserManager.create_superuser()` defaults to `admin`.
- All user-facing Phase 6 serializers call `_reject_restricted_fields()`, explicitly returning HTTP `400` if a client attempts to submit `role`, `is_staff`, `is_superuser`, `is_active`, `is_email_verified`, `email`, `user`, `user_id`, `id`, or `deleted_at`.
- Django Admin exposes `role` strictly to staff/superusers (`UserAdmin`).

---

## 7. Frontend State Architecture

- `src/context/UserProfileContext.jsx` loads `GET /api/v1/profile/` and `GET /api/v1/preferences/` in parallel once `AuthContext` resolves an authenticated, email-verified user.
- `preferences.theme` syncs automatically into `ThemeContext` (`light`, `dark`, `system`).
- On logout, session expiration, or account deletion, all profile/preference state is immediately cleared from React memory.
- `useOptionalUserProfile()` allows layout components (such as `Navbar`) to degrade gracefully when rendered in isolated unit tests without `UserProfileProvider`.
