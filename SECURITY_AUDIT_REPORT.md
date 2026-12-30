# MailGenius AI — Security Audit Report

## 1. Authentication, Session & Demo Login Security

| Control | Implementation & Verified Invariants | Status |
|---|---|---|
| **Password Hashing** | Argon2id (`Argon2PasswordHasher` primary) | **PASS** |
| **JWT Cookie Transport** | `mg_access_token` (`HttpOnly=True`, `Path=/`) and `mg_refresh_token` (`HttpOnly=True`, `Path=/api/v1/auth/`). Never stored in `localStorage` or `sessionStorage` | **PASS** |
| **Cross-Origin Cookie Policy** | Production enforces `AUTH_COOKIE_SECURE=True`, `CSRF_COOKIE_SECURE=True`, and auto-upgrades `SameSite=Lax` to `SameSite=None` when cross-site origins (`mailgenius-ai-ue8o.onrender.com` -> `mailgenius-backend-yt8a.onrender.com`) are configured (`has_cross_site_origins()`) | **PASS** |
| **CSRF Protection** | `CsrfViewMiddleware` enabled; `CSRF_TRUSTED_ORIGINS` strictly validates explicit HTTPS origins (zero wildcards); frontend pre-fetches `ensureCsrfToken()` and sends `X-CSRFToken` | **PASS** |
| **Token Revocation & Suspension** | `CookieJWTAuthentication` rejects blacklisted `jti` tokens, tokens issued before `password_changed_at`, inactive/unverified users, and suspended users (`suspended_at`) | **PASS** |
| **Demo Credential Isolation** | `DEMO_ACCOUNT_PASSWORD` is strictly server-side; `GET /api/v1/auth/demo-config/` returns readiness booleans only; zero demo passwords in `src/` or API payloads | **PASS** |

---

## 2. Authorization & RBAC

- **Default DRF Permission:** `IsAuthenticated` globally on `REST_FRAMEWORK["DEFAULT_PERMISSION_CLASSES"]`.
- **View Permission Coverage:** Verified all DRF `APIView` classes across `backend/apps/*`:
  - `AllowAny` strictly limited to `/health/`, `/health/ready/`, registration/OTP/login/demo-config/demo-login/password-reset/token-refresh, and OAuth callback validation.
  - All `/api/v1/admin/*` endpoints require `IsPlatformAdmin` (`role == admin`, verified, active, non-suspended, with immutable `SecurityAuditLog` trail).
  - Domain views enforce `IsVerifiedActiveUser` and strict object-level `user=request.user` ownership filters.

---

## 3. Input Validation, XSS, SQLi & File Upload Controls

| Threat Vector | Mitigation Verified | Status |
|---|---|---|
| **Cross-Site Scripting (XSS)** | Backend HTML fields pass through `bleach` sanitization; frontend previews (`EmailPreview`, `GmailMessageViewer`, `SendConfirmationDialog`) strictly sanitize with `DOMPurify`; zero raw unsanitized HTML rendering | **PASS** |
| **Email Header Injection** | MIME builder (`apps/gmail/`) strips/rejects CR/LF characters in subjects, display names, and recipient addresses | **PASS** |
| **Attachment Security** | `apps/gmail/` and `apps/emails/` enforce size limits (10 MB file / 25 MB raw MIME), block path traversal, null bytes, double extensions, disguised executables/HTML/SVG, and validate magic bytes | **PASS** |
| **SQL Injection** | Django ORM parameterized queries everywhere; only raw SQL statements are constant `SELECT 1` health checks and `DROP COLUMN IF EXISTS` in migration `0012` | **PASS** |
| **CSV Content Sniffing** | `AnalyticsExportView` now sets `X-Content-Type-Options: nosniff` alongside `Content-Disposition: attachment` | **PASS (Fixed)** |

---

## 4. External API Secrets, OAuth & Log Redaction

- **Gemini API (`GEMINI_API_KEY`):** Accessed exclusively server-side in `backend/apps/ai_engine/`. `VITE_*` contains zero secrets (verified across `src/` and production `dist/` bundle).
- **Google OAuth 2.0 (`apps/integrations/`):**
  - Enforces explicit HTTPS `GOOGLE_REDIRECT_URI` (no wildcards) in production.
  - Single-use HMAC SHA-256 `GoogleOAuthState` tokens (`GOOGLE_OAUTH_STATE_TTL=600`).
  - `id_token` validates `iss`, `aud`, `exp`, `sub`, and `email_verified`.
  - OAuth refresh tokens encrypted at rest via `Fernet` (`GOOGLE_TOKEN_ENCRYPTION_KEY`, supporting multi-key rotation).
  - Incremental least-privilege scopes (`openid email profile` -> `gmail.readonly` -> `gmail.send`).
- **Log Redaction:** `core.logging.SensitiveDataFilter` redacts passwords, tokens, API keys, OTPs, and Google OAuth callback secrets from logs.
- **Production Fail-Closed Guards (`config/settings/production.py`):**
  - Refuses startup if `DJANGO_SECRET_KEY` is weak/default, `OTP_TEST_MODE=True`, `EMAIL_PROVIDER` uses console/dummy/test backend, `DATABASE_URL` is absent, or `CORS_ALLOWED_ORIGINS` / `CSRF_TRUSTED_ORIGINS` contain wildcards.
