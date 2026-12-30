# MailGenius AI — First-Time Onboarding Workflow

**Status:** `[IMPLEMENTED — PHASE 06]`  
**Frontend Route:** `/app/onboarding` (`src/pages/app/OnboardingWizardPage.jsx`)  
**Backend Endpoints:** `GET /api/v1/onboarding/`, `PATCH /api/v1/onboarding/`, `POST /api/v1/onboarding/complete/`

---

## 1. Entry & Route Gating

1. After **Email OTP Verification** (`VerifyEmailPage.jsx`) or **Sign In** (`LoginPage.jsx`), the frontend inspects `user.onboarding_completed`:
   - `false` → default redirect to `/app/onboarding`
   - `true` → default redirect to `/app/dashboard`
2. `ProtectedRoute.jsx` checks `user?.onboarding_completed === false` on every `/app/*` route:
   - Redirects to `/app/onboarding` if the user is not already on `/app/onboarding` (preventing redirect loops).
   - Preserves backward compatibility with isolated tests where `onboarding_completed` is omitted (`undefined`).
3. `GuestOnlyRoute.jsx` routes already-authenticated users to `/app/onboarding` when `onboarding_completed === false` and `/app/dashboard` otherwise.

---

## 2. Six-Step Wizard Structure

| Step | Key | Title | Required? | Persisted Fields |
|---|---|---|---|---|
| 1 | `welcome` | Welcome | Required | Introduces workspace highlights and advances to Step 2 |
| 2 | `personal` | Personal information | Required | `full_name` (min 2 chars), `country`, `city`, `preferred_language`, `timezone` (browser-detected default) |
| 3 | `professional` | Professional context | Optional (skippable) | `job_title`, `company`, `industry`, `experience_level`, `employment_status` |
| 4 | `writing` | Default writing preferences | Optional (skippable) | `default_email_tone`, `custom_tone_description` (required when tone is `custom`), `default_email_length`, `preferred_writing_language`, `signature_behavior`, `default_signature_text` |
| 5 | `use-cases` | Primary use cases | Optional (skippable) | Multi-select `use_cases` allowlist + optional `other_use_case` |
| 6 | `summary` | Review & finish | Required | Summarizes selections and calls `POST /api/v1/onboarding/complete/` |

---

## 3. Persistence, Refresh Recovery & Skip Semantics

- Each **Save & continue** or **Skip for now** sends `PATCH /api/v1/onboarding/` with `current_step`, `skipped_steps`, and only the fields modified on that step.
- Refreshing the browser reloads `GET /api/v1/onboarding/` and restores `current_step`, `skipped_steps`, and previously saved profile/preference values directly from PostgreSQL.
- `OnboardingWizardPage` keeps a ref to `user` rather than re-subscribing `loadOnboardingState` to `user` reference changes, ensuring calling `syncFromBundle()` after a step save never resets the wizard back to Step 1.

---

## 4. Completion & Explicit Restart

- **Completion (`POST /api/v1/onboarding/complete/`):** Atomically saves any final payload fields, verifies the user's canonical `full_name` is non-blank (returning `400` otherwise), sets `onboarding_completed = True` and `onboarding_completed_at = now()`, records an `onboarding_completed` audit event, refreshes auth/profile state, and navigates to `/app/dashboard`.
- **Completed users visiting `/app/onboarding`:** Automatically redirect to `/app/dashboard` unless an explicit restart is requested.
- **Explicit Restart:** Users can re-run setup from Profile Overview (`/app/onboarding?restart=1` or `location.state.restart = true`), which invokes `PATCH /api/v1/onboarding/` with `{"restart": true}` to reset `onboarding_completed = False`, `onboarding_current_step = 1`, and `onboarding_skipped_steps = []` while preserving existing saved profile and preference details.
