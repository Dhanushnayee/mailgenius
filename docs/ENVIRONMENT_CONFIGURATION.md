# MailGenius AI — Environment Configuration Reference

**Templates:** Root `.env.example` (frontend `VITE_*`) and `backend/.env.example` (server-side Django/integrations)  
**Last Updated:** 2026-12-06

> **Secret Hygiene Rule:** Never commit `.env` files to version control, and **never** expose backend secrets (`DJANGO_SECRET_KEY`, `JWT_SIGNING_KEY`, `GEMINI_API_KEY`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_TOKEN_ENCRYPTION_KEY`, `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`, `EMAIL_HOST_PASSWORD`, `RESEND_API_KEY`, `DATABASE_URL`) with a `VITE_` prefix.

---

## 1. Frontend Variables (`.env.example`)

| Variable | Required in Prod? | Default (Dev) | Default (Prod Build) | Purpose |
|---|---|---|---|---|
| `VITE_API_BASE_URL` | Recommended | `http://localhost:8000/api/v1` | `/api/v1` | Backend API base URL (never falls back to `localhost` in production builds) |
| `VITE_APP_NAME` | Optional | `MailGenius AI` | `MailGenius AI` | Display application name |
| `VITE_DEMO_LOGIN_ENABLED` | Optional (keep `false` in prod) | Enabled unless `false` | `false` (strict opt-in) | Controls visibility of demo login button; client-only offline preview fallback is **always disabled** in production |

---

## 2. Backend Core, Database & Security Variables (`backend/.env.example`)

| Variable | Required in Prod? | Default | Purpose |
|---|---|---|---|
| `DJANGO_SETTINGS_MODULE` | **Yes** | `config.settings.development` | Set to `config.settings.production` in production |
| `DJANGO_DEBUG` | **Yes** | `True` (dev) / `False` (prod) | Must be `False` in production (startup fails otherwise) |
| `DJANGO_SECRET_KEY` | **Yes** | None | ≥ 50-char high-entropy secret key (fail-fast in prod) |
| `JWT_SIGNING_KEY` | Recommended | Falls back to `DJANGO_SECRET_KEY` | Dedicated ≥ 32-char JWT HMAC signing key |
| `DJANGO_ALLOWED_HOSTS` | **Yes** | `localhost,127.0.0.1` | Comma-separated production API hostnames |
| `DATABASE_URL` (or `DB_NAME`/`DB_USER`/`DB_PASSWORD`/`DB_HOST`/`DB_PORT`) | **Yes** | Local Postgres `mailgenius_db` | PostgreSQL 15+ connection string (`DATABASE_URL` takes precedence) |
| `DB_SSL_REQUIRE` | **Yes** (`True`) | `False` | Forces TLS `sslmode=require` on PostgreSQL connections |
| `FRONTEND_URL` | **Yes** | `http://localhost:3000` | Canonical HTTPS frontend origin (used for emails & checkout redirect allowlist) |
| `CORS_ALLOWED_ORIGINS` | **Yes** | `http://localhost:5173,http://localhost:3000` | Allowed browser CORS origins (also allowed for billing redirect URLs) |
| `CSRF_TRUSTED_ORIGINS` | **Yes** | `http://localhost:5173,http://localhost:3000` | Strictly required in production for cookie CSRF validation |
| `AUTH_COOKIE_SECURE` | **Yes** (`True`) | `False` (dev) / `True` (prod) | Requires HTTPS transmission of `HttpOnly` JWT cookies |
| `AUTH_COOKIE_DOMAIN` | Recommended | Empty | Shared root domain (e.g., `.yourdomain.com`) for `app.` + `api.` deployments |
| `AUTH_COOKIE_SAMESITE` | Optional | `Lax` | Cookie SameSite policy (`Lax` recommended under shared root domain) |
| `DJANGO_SECURE_SSL_REDIRECT` | **Yes** (`True`) | `True` (prod) | Enforces HTTPS redirect behind TLS-terminating proxy |
| `ENABLE_API_DOCS` | Optional (`False` in prod) | `True` in DEBUG / `False` in prod | Toggles `/api/v1/{schema,docs,redoc}/` |
| `DEMO_ACCOUNT_ENABLED` | **Must be `False`** | `true` (dev) / `False` (prod) | Startup fails in production if enabled |

---

## 3. External Service & Integration Variables (All Server-Side Only)

| Service | Key Variables | Default / Fail-Closed Behavior |
|---|---|---|
| **Transactional Email & OTP** | `EMAIL_PROVIDER` (`smtp` \| `resend`), `EMAIL_BACKEND` (`django.core.mail.backends.smtp.EmailBackend`), `EMAIL_HOST` (`smtp.gmail.com`), `EMAIL_PORT` (`587`), `EMAIL_USE_TLS` (`True`), `EMAIL_USE_SSL` (`False`), `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL`, `EMAIL_TIMEOUT` (`20`), `OTP_EXPIRY_MINUTES` (`5`), `OTP_RESEND_COOLDOWN_SECONDS` (`60`), `OTP_MAX_ATTEMPTS` (`5`), `OTP_TEST_MODE` (`False` default; strictly `False` in prod), `OTP_TEST_EMAIL`, optional `RESEND_API_KEY` / `RESEND_FROM_EMAIL` | Primary provider: Gmail SMTP (`EMAIL_PROVIDER=smtp`); never falls back to `ConsoleEmailBackend`; fails closed (`503`) if `EMAIL_HOST_PASSWORD` or credentials are missing; production fails fast on missing SMTP/Resend credentials or `OTP_TEST_MODE=True` |
| **Gemini AI Engine** | `AI_ENGINE_ENABLED`, `GEMINI_API_KEY`, `GEMINI_MODEL` (`gemini-4-hydrogen`), `GEMINI_TIMEOUT_SECONDS`, `AI_DAILY_REQUEST_LIMIT`, `AI_MONTHLY_TOKEN_LIMIT`, `VOICE_SERVER_TRANSCRIPTION_ENABLED` (`False`), `GEMINI_TRANSCRIBE_MODEL` (`gemini-3.5-transcribe`) | Unset `GEMINI_API_KEY` → fails closed (`503 ai_not_configured`); deprecated `1.5`/`2.0`/`gemini-pro` models rejected |
| **Google OAuth & Gmail** | `GOOGLE_OAUTH_ENABLED`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI`, `GOOGLE_TOKEN_ENCRYPTION_KEY` (supports comma-separated Fernet rotation), `GMAIL_SYNC_*`, `GMAIL_SEND_*` | `GOOGLE_OAUTH_ENABLED=False` → fails closed; invalid/missing Fernet key fails closed |
| **Resume & Document AI** | `RESUME_AI_MAX_FILE_SIZE_MB` (`10`), `DOCUMENT_AI_MAX_FILE_SIZE_MB` (`15`), `DOCUMENT_AI_MAX_PAGES` (`100`), `VOICE_MAX_AUDIO_MB` (`10`) | Safe size, page, and retention limits enforced server-side |
| **Scheduler & Automation** | `SCHEDULER_ENABLED`, `SCHEDULER_POLL_SECONDS` (`15`), `SCHEDULER_BATCH_SIZE` (`25`), `SCHEDULER_CLAIM_TTL_SECONDS` (`300`), optional `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` | PostgreSQL-backed durable worker runs without Redis; Celery optional |
| **Stripe Billing** | `PAYMENT_PROVIDER` (`unconfigured` \| `stripe`), `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`, `STRIPE_WEBHOOK_TOLERANCE_SECONDS` (`300`) | `unconfigured` → paid checkout fails closed (`503`); production fails fast if `stripe` selected without both keys |
