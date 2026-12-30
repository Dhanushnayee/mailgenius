# MailGenius AI — Phase 6: User Profiles, Onboarding, Preferences & Account Management

**Status:** `[PARTIALLY COMPLETED]` *(Code, PostgreSQL migrations, 80/80 Django tests, 17/17 Vitest tests, Ruff, ESLint, Vite build, and deploy check verified; live external SMTP/Resend email delivery for email-change OTP & interactive Chromium visual check pending external config/browser.)*  
**Last Verified:** 2026-12-04  
**Related Docs:** [`USER_PROFILE_ARCHITECTURE.md`](./USER_PROFILE_ARCHITECTURE.md) | [`ONBOARDING_WORKFLOW.md`](./ONBOARDING_WORKFLOW.md) | [`USER_PREFERENCES.md`](./USER_PREFERENCES.md) | [`ACCOUNT_PRIVACY.md`](./ACCOUNT_PRIVACY.md) | [`05-api/PROFILE_AND_ACCOUNT_API.md`](./05-api/PROFILE_AND_ACCOUNT_API.md) | [`06-security/USER_DATA_SECURITY.md`](./06-security/USER_DATA_SECURITY.md)

---

## 1. Overview & Objectives

Phase 6 extends the Phase 5 authentication foundation non-destructively to deliver a complete, PostgreSQL-backed user management experience:

- **User Profile System (`UserProfile`):** 1:1 with `accounts.User` (no duplicate identity/email columns), auto-provisioned via `post_save` signal + lazy fallback + data migration backfill, 15-field server-computed completion percentage, and optimistic concurrency (`version` / `409 Conflict`).
- **Private Avatar Uploads:** Multi-layer image validation (extension, MIME, size cap, Pillow decode/verify, decompression-bomb cap `16M` pixels, `512×512` Lanczos resize, full EXIF stripping, CSPRNG UUID key under `avatars/<user_id>/<uuid>.<ext>`), streamed strictly to the authenticated owner via `GET /api/v1/profile/avatar/` with `X-Content-Type-Options: nosniff`.
- **6-Step Onboarding Wizard:** Guided post-verification setup at `/app/onboarding` with step persistence, optional step skipping, explicit restart (`restart=True`), atomic completion, and automatic route gating without redirect loops.
- **Dedicated User Preferences (`UserPreferences`):** AI writing defaults, application/appearance preferences (live theme sync with `ThemeContext`), and 6 notification toggles (honestly labeled as preference persistence prior to future delivery engines).
- **Account & Security Settings:** Nested `/app/settings/*` workspace covering Account details & verified OTP email change, AI Writing Preferences, Application Preferences, Notifications, Password Change (Argon2id + refresh token revocation), and Privacy & Data Management.
- **Privacy & Data Lifecycle:** Personal data inspection, safe JSON download export (all secrets/hashes/OTPs/tokens excluded), and two-step confirmed account deletion with PII scrubbing, avatar file removal, 30-day scheduled purge retention, and immutable `AccountAuditLog`.
- **Role Foundation:** Backend-controlled `User.role` enum (`individual`, `student`, `professional`, `job_seeker`, `recruiter`, `business`, `admin`); self-promotion rejected with HTTP `400`; `create_user(role="admin")` rejected with `ValueError`.

---

## 2. Preservation of Phases 1–5

- `backend/apps/accounts/migrations/0001_initial.py` and `0002_user_auth_fields_and_tokens.py` were **not modified or deleted**.
- Phase 5 `CookieJWTAuthentication`, `IsVerifiedActiveUser`, Argon2id password hashing, HttpOnly cookie lifecycle, refresh rotation/blacklist, CSRF protection, and all 10 existing `/api/v1/auth/*` endpoints remain intact.
- Frontend remains **100% JavaScript/JSX** (`0` `.ts`/`.tsx` files in `src/`), reusing the Phase 4 design system primitives and semantic light/dark CSS tokens.
- Existing `src/test/auth.test.jsx` (`9/9`) and backend Phase 3/5 tests (`61/61`) continue to pass without breaking contracts.

---

## 3. New Dependency

| Side | Package | Version | Purpose |
|---|---|---|---|
| Backend | `Pillow` | `11.2.1` | Image decoding, format verification, decompression-bomb protection, Lanczos resize, EXIF stripping |
| Frontend | *(none added)* | — | Built entirely with existing React 19, React Router 7, Axios, Lucide, and Tailwind CSS v4 stack |

---

## 4. Database Migrations

1. `accounts.0003_phase6_profile_preferences_and_account` — Additive fields on `accounts_user` (`role`, `deleted_at`, `deletion_scheduled_purge_at`) and 5 new tables (`accounts_user_profile`, `accounts_user_preferences`, `accounts_email_change_request`, `accounts_deletion_request`, `accounts_audit_log`) with check constraints, indexes, and PostgreSQL partial unique indexes for single active email-change/deletion requests per user.
2. `accounts.0004_backfill_user_profiles_and_preferences` — Reversible data migration creating default `UserProfile` and `UserPreferences` rows for pre-existing users and syncing existing superusers to `role="admin"`.

---

## 5. Implemented Frontend Routes

- `/app/onboarding` — 6-step onboarding wizard (`OnboardingWizardPage.jsx`)
- `/app/profile` — Profile overview with completion bar & preference summary (`ProfileOverviewPage.jsx`)
- `/app/profile/edit` — Full profile editor + private `AvatarUploader` (`ProfileEditPage.jsx`)
- `/app/settings` — Redirects to `/app/settings/account`
- `/app/settings/account` — Personal details, account metadata, verified OTP email change (`AccountSettingsPage.jsx`)
- `/app/settings/writing` — AI writing defaults (`WritingPreferencesPage.jsx`)
- `/app/settings/application` — Theme, language, timezone, date/time formats (`ApplicationPreferencesPage.jsx`)
- `/app/settings/notifications` — 6 notification preference toggles (`NotificationPreferencesPage.jsx`)
- `/app/settings/security` — Session posture & change password (`SecuritySettingsPage.jsx`)
- `/app/settings/privacy` — Stored data overview, JSON export preview/download, 2-step deletion (`PrivacyDataPage.jsx`)

*(Obsolete Phase 4 demo shell `src/pages/app/SettingsPage.jsx` was removed after replacing `/app/settings` with the real nested settings layout.)*

---

## 6. Strictly Deferred Scope (Out of Phase 6)

Gemini API integration, AI email generation, Gmail OAuth/inbox/thread sync, rich-text email editor, templates, email history, scheduled sending, follow-up automation, analytics dashboards, subscription billing, custom admin panel UI, full RBAC UI, and outbound notification delivery infrastructure remain deferred to Phases 07–20.
