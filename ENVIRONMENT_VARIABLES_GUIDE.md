# MailGenius AI — Environment Variables Guide

**Security Rule:** Never expose backend secrets (`DJANGO_SECRET_KEY`, `JWT_SIGNING_KEY`, `DATABASE_URL`, `DEMO_ACCOUNT_PASSWORD`, `GEMINI_API_KEY`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_TOKEN_ENCRYPTION_KEY`, `EMAIL_HOST_PASSWORD`, `RESEND_API_KEY`) via `VITE_*` variables or frontend code.

---

## 1. Frontend Build Variables (Render Static Site: `mailgenius-ai-ue8o.onrender.com`)

| Variable | Required | Production Value (Two-Service Render) | Purpose |
|---|---|---|---|
| `VITE_API_BASE_URL` | **Yes** | `https://mailgenius-backend-yt8a.onrender.com/api/v1` | Target Django API base URL baked into `dist/` at Vite build time |
| `VITE_BASE_PATH` | Yes | `/` | Router & asset base path (`/` on Render; `/MailGenius-AI/` on GitHub Pages) |
| `VITE_APP_NAME` | No | `MailGenius AI` | Display name override |
| `VITE_DEMO_LOGIN_ENABLED` | No | *(omit or `true`)* | Defaults to enabled; set `false` only to hide Demo Login UI |

---

## 2. Backend Core, Database & Routing (Render Web Service: `mailgenius-backend-yt8a.onrender.com`)

| Variable | Required | Production Value / Example | Notes |
|---|---|---|---|
| `PYTHON_VERSION` | Yes | `3.11.11` | Avoids deprecated `3.11.2` Render base image failure |
| `DJANGO_SETTINGS_MODULE` | **Yes** | `config.settings.production` | Activates TLS, PostgreSQL strictness, cookie hardening, WhiteNoise |
| `DJANGO_DEBUG` | **Yes** | `False` | Production forces `DEBUG = False` |
| `DJANGO_SECRET_KEY` | **Secret** | 50+ random chars | Production refuses weak/default keys |
| `JWT_SIGNING_KEY` | Optional Secret | 50+ random chars | Falls back to `DJANGO_SECRET_KEY` if empty |
| `DJANGO_ALLOWED_HOSTS` | **Yes** | `mailgenius-backend-yt8a.onrender.com,mailgenius-ai-ue8o.onrender.com` | Automatically merges `RENDER_EXTERNAL_HOSTNAME` |
| `DATABASE_URL` | **Secret** | `postgresql://user:pass@host:5432/db` | Mandatory in production; SQLite unsupported |
| `DB_SSL_REQUIRE` | Yes | `True` | Enforced SSL in production |
| `DB_CONN_MAX_AGE` / `DB_CONNECT_TIMEOUT` | No | `600` / `5` | Persistent DB pool tuning |
| `FRONTEND_URL` | **Yes** | `https://mailgenius-ai-ue8o.onrender.com` | Target for password reset links & Google OAuth callback redirects |
| `CORS_ALLOWED_ORIGINS` | **Yes** | `https://dhanushnayee.github.io,https://mailgenius-ai-ue8o.onrender.com` | No wildcards (`*`) allowed in production |
| `CSRF_TRUSTED_ORIGINS` | **Yes** | `https://dhanushnayee.github.io,https://mailgenius-ai-ue8o.onrender.com` | No wildcards (`*`) allowed in production |
| `DJANGO_SECURE_SSL_REDIRECT` | Yes | `True` | `/health/` & `/health/ready/` exempted for internal probes |
| `ENABLE_API_DOCS` | No | `False` | Disables Swagger/Redoc in production |
| `SERVE_FRONTEND_SPA` | No | `False` *(or `True` for single-domain)* | Serves `dist/` from Django when `True` |
| `DJANGO_ADMIN_PATH` | No | `django-admin/` | Non-default admin path when SPA fallback active |

---

## 3. JWT Cookies & Demo Account

| Variable | Default / Production | Purpose |
|---|---|---|
| `AUTH_COOKIE_SECURE` | `True` (prod) | `Secure` cookie flag |
| `AUTH_COOKIE_SAMESITE` | `None` (two-service) / `Lax` (same-origin) | Cross-site cookie delivery requires `None` + `Secure` |
| `AUTH_COOKIE_DOMAIN` | `""` *(empty)* | Keep empty for Render host-only cookies |
| `AUTH_ACCESS_COOKIE_NAME` / `AUTH_REFRESH_COOKIE_NAME` | `mg_access_token` / `mg_refresh_token` | Cookie names |
| `JWT_ACCESS_TOKEN_MINUTES` | `15` | Short-lived access JWT |
| `JWT_REFRESH_TOKEN_DAYS` / `JWT_REFRESH_TOKEN_REMEMBER_DAYS` | `1` / `30` | Refresh lifetime |
| `DEMO_ACCOUNT_ENABLED` | `True` | Enables `GET /api/v1/auth/demo-config/`, `POST /api/v1/auth/demo-login/`, and `seed_demo_account` (blank values keep `True`) |
| `DEMO_LOGIN_ENABLED` | `True` | Alias flag kept ON by default across web, worker, and production settings |
| `DEMO_ACCOUNT_EMAIL` | `demo@mailgenius.ai` | Default demo user email |
| `DEMO_ACCOUNT_PASSWORD` | `""` *(optional)* | Empty by default so Render deploys cleanly with `set_unusable_password()` + `/api/v1/auth/demo-login/`; set a password if manual form login is desired |
| `DEMO_ACCOUNT_FULL_NAME` | `Maya Lin` | Demo display name |
| `DEMO_ADMIN_EMAIL` / `DEMO_ADMIN_PASSWORD` / `DEMO_ADMIN_FULL_NAME` | *(optional)* | Enables optional Demo Admin role login when both email+password are set |

---

## 4. Email Delivery (OTP & Password Reset) & Gemini AI

| Variable | Default / Production | Purpose |
|---|---|---|
| `EMAIL_PROVIDER` | `smtp` *(or `resend`)* | Production blocks `console`/`dummy`/`django_test` |
| `EMAIL_BACKEND` | `django.core.mail.backends.smtp.EmailBackend` | Active SMTP backend |
| `EMAIL_HOST` / `EMAIL_PORT` / `EMAIL_USE_TLS` / `EMAIL_USE_SSL` | `smtp.gmail.com` / `587` / `True` / `False` | TLS and SSL cannot both be `True` |
| `EMAIL_HOST_USER` / `EMAIL_HOST_PASSWORD` / `DEFAULT_FROM_EMAIL` | **Secret** | Gmail App Password (16-char with 2FA) |
| `RESEND_API_KEY` / `RESEND_FROM_EMAIL` / `RESEND_TIMEOUT_SECONDS` | **Secret** / `10` | Optional Resend provider when `EMAIL_PROVIDER=resend` |
| `OTP_TEST_MODE` | `False` *(forced in prod)* | Never `True` in production |
| `AI_ENGINE_ENABLED` | `True` | Enables Gemini AI features |
| `GEMINI_API_KEY` | **Secret** | Server-side Google GenAI API key |
| `GEMINI_MODEL` | `gemini-4-hydrogen` | Default Gemini 4 model |
| `GEMINI_TRANSCRIBE_MODEL` | `gemini-3.5-transcribe` | Audio transcription model |
| `VOICE_SERVER_TRANSCRIPTION_ENABLED` | `False` | Toggle server-side audio transcription |
| `AI_DAILY_REQUEST_LIMIT` / `AI_MONTHLY_TOKEN_LIMIT` | `100` / `250000` | Per-user AI safety quotas |

---

## 5. Google OAuth, Gmail, Automation & Throttles

| Variable | Default / Production | Purpose |
|---|---|---|
| `GOOGLE_OAUTH_ENABLED` | `False` *(set `True` when configured)* | Enables Google OAuth & Gmail connect |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` | **Secret** | Google Cloud OAuth 2.0 Web Client |
| `GOOGLE_REDIRECT_URI` | `https://mailgenius-backend-yt8a.onrender.com/api/v1/integrations/google/callback/` | Must be explicit HTTPS URL in prod |
| `GOOGLE_TOKEN_ENCRYPTION_KEY` | **Secret** | Fernet key (or comma-separated keys for rotation) for encrypting refresh tokens |
| `GMAIL_SYNC_ENABLED` / `GMAIL_SEND_ENABLED` | `True` / `True` | Incremental Gmail sync & MIME sending |
| `SCHEDULER_ENABLED` / `SCHEDULER_POLL_SECONDS` / `SCHEDULER_BATCH_SIZE` | `True` / `15` / `25` | Automation worker loop configuration |
| `NOTIFICATION_EMAIL_DELIVERY_ENABLED` | `False` | Optional outbound notification email delivery |
| `THROTTLE_*` / `DRF_THROTTLE_*` | `backend/.env.example` defaults | Per-endpoint DRF rate-limit strings |
