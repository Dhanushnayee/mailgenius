# MailGenius AI — Phase 5: Real Authentication System

**Phase:** PHASE 05 – Real Authentication System (Registration, Email OTP Verification, Login, JWT, Logout & Password Reset)  
**Status:** **PARTIALLY COMPLETED** *(All backend & frontend code, PostgreSQL migrations, Argon2id hashing, SimpleJWT HttpOnly cookie auth, CSRF, rate limiting, OpenAPI docs, 61 backend tests, and 9 frontend tests passed; real external email OTP delivery is pending real SMTP or Resend credentials in `.env`)*  
**Date:** 2026-12-04

---

## 1. Existing Implementation Discovered & Preserved

- **Custom `accounts.User` model (`0001_initial.py`):** UUIDv4 primary key, normalized lowercase unique `email`, `first_name`, `last_name`, `is_active`, `is_staff`, `date_joined`. Compatible with Phase 5 — preserved untouched without destructive rebuilds.
- **Core DRF foundation (`backend/core/`):** Standard response envelopes (`success_response` / `error_response`), centralized exception handler (`custom_exception_handler`), request ID correlation, and `SensitiveDataFilter` log redaction — all preserved and reused.
- **Phase 4 frontend design system (`src/`):** Pure JavaScript/JSX (zero TypeScript), semantic Light/Dark tokens, `AuthLayout`, `AppShell`, `Navbar`, and 24 UI primitives — reused across all 5 functional authentication pages.

---

## 2. Implemented Architecture

### Backend (`backend/apps/accounts/`)
- **Models & Safe Additive Migration (`0002_user_auth_fields_and_tokens.py`):**
  - Additive fields on `accounts_user`: `is_email_verified`, `email_verified_at`, `terms_accepted_at`, `failed_login_attempts`, `locked_until`.
  - New `EmailVerificationOTP` (`accounts_email_verification_otp`) with salted HMAC-SHA256 `code_hash`, expiry, single-use `consumed_at`, `invalidated_at`, attempt counter, and partial unique constraint ensuring one active OTP per user.
  - New `PasswordResetToken` (`accounts_password_reset_token`) with salted HMAC-SHA256 `token_hash`, expiry, single-use consumption, attempt counter, and partial unique constraint ensuring one active reset token per user.
  - Installed `rest_framework_simplejwt.token_blacklist` (`OutstandingToken` & `BlacklistedToken` tables).
- **Services (`backend/apps/accounts/services/`):**
  - `email_service.py`: Official Resend Python SDK (`resend.Emails.send`) integration with verified message `id` receipts (`EmailDispatchResult`), idempotency keys, request timeouts, branded Gmail-safe HTML + plain-text OTP templates (`Verify Your Email – MailGenius AI`), SMTP support, and test-only `django_test` (strictly forbidden in `production.py`). Default `unconfigured` fails closed (`EmailProviderNotConfiguredError`) and never prints OTPs or API keys to stdout/logs.
  - `token_service.py`: CSPRNG OTP/reset generation (`secrets`), salted HMAC-SHA256 hashing with purpose scoping and constant-time `hmac.compare_digest`, SimpleJWT issuance/rotation/blacklisting, `remember_me` expiry (`1d` session cookie vs `30d` persistent cookie), and HttpOnly cookie helpers.
  - `auth_service.py`: Business logic for registration (atomic rollback on email failure), OTP verification (`select_for_update` on `User` and `EmailVerificationOTP` for replay protection), OTP resend cooldown, delivery receipt persistence (`0011_resend_otp_tracking_and_purpose.py`), login (constant-time dummy Argon2 check for unknown emails + lockout), refresh rotation, logout revocation, and password reset (revokes all outstanding refresh tokens).
- **Auth, Permissions, Throttles, Serializers & Views:**
  - `authentication.py`: `CookieJWTAuthentication` + CSRF enforcement on unsafe HTTP methods + `drf-spectacular` scheme extension.
  - `permissions.py`: `IsVerifiedActiveUser`.
  - `throttles.py`: IP-scoped and per-email dynamic DRF throttles (`auth_register`, `auth_login`, `auth_otp_verify`, `auth_otp_verify_email`, `auth_otp_resend`, `auth_otp_resend_email`, `auth_password_reset`, `auth_refresh`).
  - `validators.py`: `PasswordComplexityValidator` (uppercase, lowercase, digit, special character alongside `min_length=10`).
  - `serializers.py`, `views.py`, `urls.py`: All 10 `/api/v1/auth/*` endpoints + OpenAPI 3.0 Swagger/ReDoc under `/api/v1/schema/`, `/api/v1/docs/`, `/api/v1/redoc/`.

### Frontend (`src/`)
- `src/services/apiClient.js`: `withCredentials: true`, cross-port `X-CSRFToken` double-submit header, single-flight refresh retry (`triggerTokenRefresh`) preventing duplicate refresh loops on concurrent `401`s.
- `src/services/authService.js`: Typed API wrapper for all `/api/v1/auth/*` routes.
- `src/context/AuthContext.jsx` & `src/hooks/useAuth.js`: Centralized session state backed exclusively by `GET /api/v1/auth/me/` (zero tokens in `localStorage` or `sessionStorage`).
- `src/utils/authValidation.js`: Shared form validators, `maskEmailAddress`, `extractDigits`, DRF error mapper, and open-redirect guard (`getSafeRedirectPath`).
- `src/components/auth/`: `ProtectedRoute`, `GuestOnlyRoute`, `PasswordStrengthChecklist`, `AuthStatusBanner`, `OtpCodeInput` (6-slot accessible OTP input with paste & `one-time-code` autofill).
- `src/pages/auth/`: `RegisterPage`, `LoginPage`, `VerifyEmailPage` (masked destination email, 6-box OTP entry, live resend countdown, distinct error state banners), `ForgotPasswordPage`, `ResetPasswordPage`.
- `src/components/layout/AppShell/Navbar.jsx`: Displays real user name, email, initials avatar, and real backend logout action.

---

## 3. Automated Test & Verification Summary

- **Backend (PostgreSQL 15):** `31/31` migrations applied cleanly (`makemigrations --check --dry-run`: no drift); `61/61` Django tests passed plus `ResendEmailOTPIntegrationTests` and pure-Python `test_resend_otp_pure.py` covering official Resend SDK dispatch, verified message IDs, error classification, templates, and zero secret logging.
- **Static & Deploy Checks:** `py_compile` & `ruff check backend` verified clean.
- **Frontend:** Vitest + Testing Library auth tests covering registration, masked email display, OTP paste, expiry/attempt/delivery error banners, and resend cooldown; ESLint & Vite production build verified clean; `0` `.ts`/`.tsx` files in `src/`.
- **Real Email Delivery:** Live Gmail delivery requires setting a real `RESEND_API_KEY` and verified `RESEND_FROM_EMAIL` in `backend/.env` (see [`RESEND_OTP_SETUP.md`](./RESEND_OTP_SETUP.md)).

---

## 4. Related Documentation

- [`RESEND_OTP_SETUP.md`](./RESEND_OTP_SETUP.md)
- [`05-api/AUTHENTICATION_API.md`](./05-api/AUTHENTICATION_API.md)
- [`06-security/AUTHENTICATION_SECURITY.md`](./06-security/AUTHENTICATION_SECURITY.md)
- [`07-workflows/AUTHENTICATION_WORKFLOWS.md`](./07-workflows/AUTHENTICATION_WORKFLOWS.md)
- [`DEVELOPMENT_ENVIRONMENT.md`](./DEVELOPMENT_ENVIRONMENT.md)
- [`KNOWN_LIMITATIONS.md`](./KNOWN_LIMITATIONS.md)
