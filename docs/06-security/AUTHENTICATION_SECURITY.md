# MailGenius AI — Authentication Security Specification

**Status:** `[IMPLEMENTED — PHASE 05]`

---

## 1. Password Hashing & Validation
- **Primary Hasher:** `Argon2PasswordHasher` (`argon2-cffi==23.1.0`, Argon2id).
- **Backwards Compatibility:** `PBKDF2PasswordHasher`, `PBKDF2SHA1PasswordHasher`, and `ScryptPasswordHasher` remain secondary hashers so existing Phase 3 accounts verify cleanly and auto-upgrade to Argon2id on next login.
- **Validation Rules:** Minimum 10 characters, user-attribute similarity check, common password list, numeric-only rejection, and `PasswordComplexityValidator` (uppercase, lowercase, digit, special character).

## 2. Token Storage, Rotation & Revocation
- **Zero Web Storage Tokens:** Access and refresh JWTs are **never** stored in `localStorage` or `sessionStorage` and **never** returned inside JSON response bodies.
- **HttpOnly Cookies:**
  - `mg_access_token`: `HttpOnly`, `Path=/`, lifetime `15 min` (`JWT_ACCESS_TOKEN_MINUTES`).
  - `mg_refresh_token`: `HttpOnly`, `Path=/api/v1/auth/` (scoped strictly to auth routes), lifetime `1 day` session cookie (`max_age=None`) or `30 days` persistent cookie when `remember_me=true`.
  - `Secure=True` enforced unconditionally in `config/settings/production.py`.
  - `SameSite=Lax` default (configurable via `AUTH_COOKIE_SAMESITE` for cross-site HTTPS architectures; see shared root-domain recommendation below).
- **Rotation & Blacklisting:** SimpleJWT `ROTATE_REFRESH_TOKENS=True` and `BLACKLIST_AFTER_ROTATION=True`. Reusing a rotated or logged-out refresh token returns `401 Unauthorized`.
- **Global Session Revocation on Password Reset:** Confirming a password reset adds every outstanding `OutstandingToken` for that user into `BlacklistedToken`.

## 3. CSRF & CORS Protections
- `CORS_ALLOW_ALL_ORIGINS = False` (strict explicit origin allowlist via `CORS_ALLOWED_ORIGINS`).
- `CORS_ALLOW_CREDENTIALS = True`.
- `CSRF_TRUSTED_ORIGINS` strictly matched to trusted frontend origins.
- Unsafe requests (`POST`, `PUT`, `PATCH`, `DELETE`) carrying auth cookies enforce Django's `CSRFCheck` via `X-CSRFToken` (seeded by `GET /api/v1/auth/csrf/` and automatically attached by `src/services/apiClient.js`).

## 4. OTP & Password Reset Secret Security
- **Generation:** `secrets.randbelow` (6-digit zero-padded OTP) and `secrets.token_urlsafe(32)` (256-bit password reset token).
- **Storage:** Per-record 128-bit random salt (`secrets.token_hex(16)`) + purpose-scoped HMAC-SHA256 digest keyed by Django `SECRET_KEY`. Plaintext values are never stored or returned.
- **Verification:** Constant-time comparison via `hmac.compare_digest` inside `transaction.atomic()` with `select_for_update()` to block concurrent replay races.
- **Database Enforcement:** PostgreSQL partial unique constraints (`uq_accounts_single_active_email_otp`, `uq_accounts_single_active_pw_reset`) guarantee at most one active unconsumed OTP and reset token per user.
- **Lifecycle Limits:**
  - Email OTP: `10 min` TTL, max `5` wrong attempts (auto-invalidated on 5th), `60s` resend cooldown, prior OTP invalidated on resend.
  - Password Reset: `30 min` TTL, max `5` wrong attempts, `60s` resend cooldown, prior token invalidated on new request.

## 5. Brute-Force, Rate Limiting & Enumeration Protections
- **Per-IP Rate Throttles:** Dynamic DRF throttles on register (`5/min`), login (`10/min`), OTP verify (`10/min`), OTP resend (`3/min`), password reset (`5/min`), and refresh (`30/min`).
- **Per-Account Lockout:** 5 consecutive failed logins trigger a temporary `15 min` database-backed lockout (`locked_until`).
- **Anti-Enumeration:**
  - Unknown-email login performs dummy Argon2 hashing (`User().set_password(password)`) and returns generic `Invalid email address or password.`
  - `EMAIL_NOT_VERIFIED` (`403`) is revealed **only after** the caller proves ownership of the correct password.
  - `resend-otp/` and `password-reset/request/` return generic `200 OK` responses for unknown addresses.

## 6. Log Redaction & Production Guardrails
- Plaintext passwords, OTPs, reset tokens, JWTs, and API keys are never passed to loggers.
- `core.logging.SensitiveDataFilter` automatically redacts sensitive key-value patterns (`password`, `otp`, `reset_token`, `jwt_signing_key`, `resend_api_key`, `email_host_password`, `authorization`, `cookie`, DSN passwords).
- `config/settings/production.py` enforces `DEBUG=False`, high-entropy `DJANGO_SECRET_KEY` (>= 32 chars) and optional `JWT_SIGNING_KEY`, `AUTH_COOKIE_SECURE=True`, `SESSION_COOKIE_SECURE=True`, `CSRF_COOKIE_SECURE=True`, HSTS (1 year + subdomains + preload), `X_FRAME_OPTIONS="DENY"`, `DB_SSL_REQUIRE=True`, and **rejects** test/console email providers at startup.
- Frontend `getSafeRedirectPath()` rejects external URLs, protocol-relative URLs (`//evil.example`), and newline characters to prevent open redirects.
- Django Admin views for `EmailVerificationOTP` and `PasswordResetToken` are read-only and explicitly exclude `code_hash`, `token_hash`, and `salt`.
