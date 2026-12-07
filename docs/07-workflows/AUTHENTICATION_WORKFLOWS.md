# MailGenius AI — Authentication Workflows

**Status:** `[IMPLEMENTED — PHASE 05]`

---

## 1. Registration & Email OTP Verification
1. User submits `/register` (`full_name`, `email`, `password`, `confirm_password`, `terms_accepted`).
2. Frontend validates inputs locally (never treating local validation as security) and calls `POST /api/v1/auth/register/`.
3. Backend normalizes email, checks uniqueness (`409` if duplicate), validates strong password, and opens `transaction.atomic()`.
4. Creates `User` (`is_active=False`, `is_email_verified=False`, Argon2id password hash) + salted HMAC-hashed `EmailVerificationOTP`.
5. Sends verification email via configured provider (`smtp` or `resend`). If delivery fails or provider is unconfigured, transaction **rolls back** cleanly and returns `503`.
6. On `201 Created`, frontend routes to `/verify-email?email=<email>` with initial resend countdown.
7. User enters 6-digit code → `POST /api/v1/auth/verify-email/`.
8. Backend verifies hash in constant time under `select_for_update()`. Wrong code increments `attempt_count` (auto-invalidating on 5th). Valid code marks `consumed_at`, sets `is_email_verified=True` & `is_active=True`, issues `mg_access_token` + `mg_refresh_token` HttpOnly cookies + `csrftoken`, and returns safe `user`.
9. `AuthContext` stores safe `user` in React state and navigates to `/app/dashboard`.

## 2. Login & Session Persistence
1. User visits `/login`, enters email, password, and optional `Keep me signed in for 30 days` (`remember_me`).
2. `POST /api/v1/auth/login/` validates credentials against Argon2id hash (auto-upgrading legacy PBKDF2 hashes on success).
3. If password is wrong: increments `failed_login_attempts`, temporarily locks after 5 failures (`429`), otherwise returns generic `401`.
4. If password matches but `is_email_verified=False`: returns `403 EMAIL_NOT_VERIFIED`; Login page displays direct `Verify email address` action to `/verify-email`.
5. On `200 OK`: backend emits HttpOnly cookies; `AuthContext` sets authenticated user and redirects to sanitized `location.state.from` or `/app/dashboard`.
6. On page reload: `AuthProvider` calls `GET /api/v1/auth/me/`. If access cookie expired (`401`), `apiClient` executes a **single-flight** `POST /api/v1/auth/refresh/` (with `X-CSRFToken`), rotates refresh cookie, and retries queued requests automatically without refresh loops.

## 3. Protected Routes
- `/app/*` is wrapped in `ProtectedRoute`: shows skeleton loader while checking `/auth/me/`, redirects guests to `/login` (preserving intended path), redirects unverified sessions to `/verify-email`.
- `/login`, `/register`, `/forgot-password`, `/reset-password` are wrapped in `GuestOnlyRoute`: verified signed-in users are redirected to `/app/dashboard`.
- Backend endpoints enforce authentication independently via `CookieJWTAuthentication` + `IsVerifiedActiveUser`.

## 4. Logout
1. User opens account dropdown in `Navbar` and clicks **Sign out**.
2. `AuthContext.logout()` seeds CSRF token if missing, calls `POST /api/v1/auth/logout/`.
3. Backend blacklists the refresh token in `token_blacklist_blacklistedtoken` and deletes both HttpOnly cookies.
4. Frontend clears `AuthContext` user state, clears React Query cache (`queryClient.clear()`), and redirects to `/login`.

## 5. Forgot Password & Reset Password
1. User submits email on `/forgot-password` → `POST /api/v1/auth/password-reset/request/`.
2. For active verified accounts, backend invalidates any prior reset token, stores a salted HMAC hash of a 256-bit `token_urlsafe(32)` secret (`30 min` TTL), and emails the link `${FRONTEND_URL}/reset-password?email=...&token=...` plus manual token. Always returns generic `200 OK` for unknown emails.
3. User opens the link (or pastes token manually) on `/reset-password`, chooses a strong new password → `POST /api/v1/auth/password-reset/confirm/`.
4. Backend verifies hash, marks token consumed, saves new Argon2id hash, resets lockout counters, **blacklists all outstanding refresh tokens** for that user, and clears auth cookies.
5. Frontend displays confirmation state linking back to `/login`.
