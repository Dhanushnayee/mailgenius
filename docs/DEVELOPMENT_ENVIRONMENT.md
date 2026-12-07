# MailGenius AI — Development Environment Reference

**Status:** `[IMPLEMENTED — PHASES 02–16]`  
**Quickstart Guide:** For full step-by-step installation commands (Windows PowerShell + Linux/macOS), see root [`../DEVELOPMENT.md`](../DEVELOPMENT.md).

---

## 1. Software Prerequisites & Supported Versions

| Tool | Required Version | Role | Container Status |
|---|---|---|---|
| Node.js | `>= 20.19` or `>= 22.12` LTS | Frontend build & dev server | Installed (`v22.23.5`) |
| npm / Bun | Bundled npm or Bun | Frontend dependency management (`bun.lock` present) | Installed |
| Python | `>= 3.11, < 3.14` | Django 5.2 LTS backend runtime | Installed (`3.11.2`) |
| `venv` + `pip` | Python 3.11 venv | Isolated backend packages (`backend/.venv/`) | Bootstrapped inside `backend/.venv/` (`pip 26.3`) |
| PostgreSQL | `15.x – 17.x` (`16.x` recommended) | Primary relational database | **Not installed in container** (required locally / Phase 3) |
| Git | `>= 2.30` | Source control | Installed (`2.34.1`, repo not yet initialized) |

---

## 2. Frontend Setup Summary

- **Location:** Repository root (`/`) — preserves existing Vite workspace without duplicating frontends.
- **Language:** Pure JavaScript (`.js` / `.jsx`) — **no TypeScript**.
- **Tailwind Integration:** Tailwind CSS v4 via `@tailwindcss/vite` (`@import 'tailwindcss';` in `src/styles/index.css`). Do **not** add a Tailwind v3 `tailwind.config.js` or PostCSS v3 plugin.
- **Origins:**
  - `http://localhost:3000` (`npm run dev` — hosted preview port)
  - `http://localhost:5173` (`npm run dev:5173` — standard local Vite port)

---

## 3. Backend Setup Summary

- **Location:** `/backend/`
- **Virtual Environment:** `/backend/.venv/` (excluded from Git via `.gitignore`).
- **Modular Settings:**
  - `config.settings.base` — shared apps, middleware, PostgreSQL `DATABASE_URL` parser, DRF, static/media paths, console logger.
  - `config.settings.development` — `DEBUG=True`, ephemeral local dev secret fallback if `.env` unset, local CORS origins (`5173` & `3000`), DRF browsable API.
  - `config.settings.production` — `DEBUG=False`, strict startup validation on `DJANGO_SECRET_KEY` (>= 32 chars, rejects placeholder), `ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, `DATABASE_URL` (`sslmode=require`), WhiteNoise static storage, HSTS & secure cookies.
- **Origin & Base Path:** `http://localhost:8000` / API prefix `http://localhost:8000/api/v1/`.
- **Health Endpoints:** `GET /health/` and `GET /api/v1/health/`.

---

## 4. Environment Variable Reference

### Root / Frontend (`/.env.example` → copy to `/.env.local`)

| Variable | Exposure | Default / Example | Notes |
|---|---|---|---|
| `VITE_API_BASE_URL` | Public (browser bundle) | `http://localhost:8000/api/v1` | Backend API base path |
| `VITE_APP_NAME` | Public (browser bundle) | `MailGenius AI` | Display name in minimal shell |
| `GEMINI_API_KEY` | **Server-side only** | `"MY_GEMINI_API_KEY"` | Preserved platform placeholder — **never** prefix with `VITE_` |
| `APP_URL` | Server/platform | `"MY_APP_URL"` | Preserved platform placeholder |

### Backend (`/backend/.env.example` → copy to `/backend/.env`)

| Variable | Required in Prod | Local Default / Example | Notes |
|---|---|---|---|
| `DJANGO_SETTINGS_MODULE` | Yes | `config.settings.development` | Use `config.settings.production` on Render |
| `DJANGO_SECRET_KEY` | **Yes (>=32 chars)** | `replace-with-local-development-secret` | Must be unique random string in prod |
| `DJANGO_DEBUG` | Yes (`False`) | `True` | Always `False` in production |
| `DJANGO_ALLOWED_HOSTS` | **Yes** | `localhost,127.0.0.1` | Comma-separated hostnames |
| `DATABASE_URL` | **Yes** | `postgresql://username:password@localhost:5432/mailgenius` | PostgreSQL connection URI |
| `FRONTEND_URL` | Recommended | `http://localhost:5173` | Primary frontend base URL |
| `CORS_ALLOWED_ORIGINS` | **Yes** | `http://localhost:5173,http://localhost:3000` | Explicit comma-separated origins; no wildcard |
| `DB_CONN_MAX_AGE` | Optional | `60` (prod `600`) | Persistent connection TTL in seconds |
| `DB_SSL_REQUIRE` | Optional | `False` (prod `True`) | Forces `sslmode=require` if omitted in URI |
| `JWT_SIGNING_KEY` | Optional | *(empty → uses `DJANGO_SECRET_KEY`)* | Separate JWT signing secret (`>= 32` chars in prod) |
| `JWT_ACCESS_TOKEN_MINUTES` | Optional | `15` | Short-lived access cookie lifetime |
| `JWT_REFRESH_TOKEN_DAYS` | Optional | `1` | Standard refresh token lifetime (session cookie) |
| `JWT_REFRESH_TOKEN_REMEMBER_DAYS` | Optional | `30` | Refresh lifetime when `remember_me=true` |
| `AUTH_COOKIE_SECURE` | **Yes (`True`)** | `False` (dev) / `True` (prod) | Forced `True` in `config.settings.production` |
| `AUTH_COOKIE_SAMESITE` | Optional | `Lax` | Use `None` only with HTTPS cross-site deployments |
| `EMAIL_PROVIDER` | **Yes** | `unconfigured` | Set to `smtp` or `resend` for real email OTP delivery |
| `EMAIL_HOST` / `EMAIL_PORT` | If `smtp` | *(empty)* / `587` | SMTP server host & port |
| `EMAIL_HOST_USER` / `EMAIL_HOST_PASSWORD` | If `smtp` | *(empty)* | SMTP credentials (server-side secret only) |
| `DEFAULT_FROM_EMAIL` | If `smtp` | *(empty)* | Verified sender email address |
| `RESEND_API_KEY` / `RESEND_FROM_EMAIL` | If `resend` | *(empty)* | Resend API key & verified sender address |
| `ENABLE_API_DOCS` | Optional | `True` (dev) / `False` (prod) | Controls `/api/v1/schema/`, `/docs/`, `/redoc/` |
| `GOOGLE_OAUTH_ENABLED` | If Google OAuth used | `False` | Feature flag enabling Phase 14 Google OAuth 2.0 endpoints |
| `GOOGLE_CLIENT_ID` | If enabled | *(placeholder)* | Google Cloud Web OAuth Client ID (server-side only) |
| `GOOGLE_CLIENT_SECRET` | If enabled | *(placeholder)* | Google Cloud Web OAuth Client Secret (never expose to frontend) |
| `GOOGLE_REDIRECT_URI` | If enabled | `http://localhost:8000/api/v1/integrations/google/callback/` | Exact match with Google Cloud Console; must be explicit HTTPS in production |
| `GOOGLE_TOKEN_ENCRYPTION_KEY` | If enabled | *(Fernet key)* | Comma-separated 32-byte URL-safe base64 Fernet key(s) for `MultiFernet` rotation |
| `GOOGLE_OAUTH_STATE_TTL` | Optional | `600` | Single-use OAuth state TTL in seconds (`60..1800`) |
| `GOOGLE_OAUTH_TIMEOUT_SECONDS` | Optional | `15` | Upstream Google OAuth HTTP request timeout in seconds (`3..60`) |
| `GMAIL_SEND_ENABLED` | Optional | `True` | Feature flag enabling Phase 16 real Gmail sending endpoints |
| `GMAIL_SEND_TIMEOUT_SECONDS` | Optional | `30` | Timeout in seconds for Gmail API `messages.send` requests (no auto-retry on timeout) |
| `GMAIL_SEND_MAX_RECIPIENTS` | Optional | `100` | Maximum unique recipients across To, CC, and BCC |
| `GMAIL_SEND_MAX_RECIPIENTS_PER_FIELD` | Optional | `50` | Maximum recipients per individual header field |
| `GMAIL_SEND_MAX_RAW_MESSAGE_MB` | Optional | `25` | Hard cap on RFC 5322 MIME size after base64 attachment encoding |
| `GMAIL_ATTACHMENT_MAX_FILE_SIZE_MB` | Optional | `10` | Maximum size per individual outgoing attachment |
| `GMAIL_ATTACHMENT_MAX_COUNT` | Optional | `10` | Maximum outgoing attachments per email |
| `GMAIL_ATTACHMENT_TEMP_EXPIRY_HOURS` | Optional | `24` | Expiry window before unattached temporary outgoing files are pruned |
| `GMAIL_ATTACHMENT_STORAGE_SUBDIR` | Optional | `gmail_outgoing_attachments` | Private `MEDIA_ROOT` subdirectory for UUID-named outgoing attachments |

#### Email Provider Setup Instructions
1. **Option A — Resend API:** Set `EMAIL_PROVIDER=resend`, `RESEND_API_KEY=<server-key>`, and `RESEND_FROM_EMAIL="MailGenius AI <no-reply@yourdomain.com>"` in `backend/.env` after verifying your domain's SPF/DKIM records.
2. **Option B — SMTP Server:** Set `EMAIL_PROVIDER=smtp`, `EMAIL_HOST`, `EMAIL_PORT=587`, `EMAIL_USE_TLS=True`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, and `DEFAULT_FROM_EMAIL` in `backend/.env`.
3. **Fail-Closed Behavior:** When `EMAIL_PROVIDER=unconfigured`, registration and password reset return HTTP `503` without saving un-emailed pending accounts or printing OTPs to logs.

#### Phase 14 Google OAuth 2.0 Setup Summary
1. Install pinned backend dependencies (`cryptography==44.0.2`, `google-auth==2.40.1`, `requests==2.32.3`) via `pip install -r backend/requirements/development.txt`.
2. Generate a Fernet key via `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"` and assign it to `GOOGLE_TOKEN_ENCRYPTION_KEY`.
3. Configure Google Cloud Console / Google Auth Platform OAuth credentials and set `GOOGLE_OAUTH_ENABLED=True`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, and `GOOGLE_REDIRECT_URI` in `backend/.env`. Full instructions live in [`PHASE_14_GOOGLE_OAUTH.md`](./PHASE_14_GOOGLE_OAUTH.md).

---

## 5. Database Prerequisites

- Driver `psycopg[binary]==3.2.6` is installed and verified in `backend/.venv/`.
- Engine `django.db.backends.postgresql` is active in `config/settings/base.py`.
- A running local or managed PostgreSQL instance (`mailgenius` database, `UTF8` encoding) is required before running `python manage.py runserver` (Django's startup migration check connects to DB) or Phase 3 migrations.

---

## 6. Command Cheat Sheet

| Area | Command | Purpose |
|---|---|---|
| Frontend | `npm run dev` / `npm run dev:5173` | Start Vite dev server (`3000` / `5173`) |
| Frontend | `npm run build` | Production Vite build → `dist/` |
| Frontend | `npm run preview` | Preview production bundle |
| Frontend | `npm run lint` / `npm run lint:fix` | Run ESLint 9 checks |
| Frontend | `npm run format:check` / `npm run format` | Verify / apply Prettier style |
| Frontend | `npm test` | Run Vitest + Testing Library suite |
| Backend | `python manage.py runserver 0.0.0.0:8000` | Start Django dev server |
| Backend | `python manage.py test core apps.accounts` | Run full Django test suite |
| Backend | `python manage.py check` / `check --deploy` | Run Django configuration & security checks |
| Backend | `ruff check .` | Lint Python source |
| Backend | `ruff format --check .` | Verify Python formatting |

---

## 7. Quick Troubleshooting

- **`manage.py runserver` fails with `psycopg.OperationalError`:** Start PostgreSQL locally and confirm `DATABASE_URL` in `backend/.env` matches username, password, port, and database name.
- **Port `8000` conflict:** Run `python manage.py runserver 127.0.0.1:8001` and update `VITE_API_BASE_URL=http://localhost:8001/api/v1` in `.env.local`.
- **CORS blocked in browser:** Ensure `CORS_ALLOWED_ORIGINS` contains the exact origin (`scheme://host:port`) with no trailing slash.
- Full troubleshooting table: see [`../DEVELOPMENT.md#12-common-development-errors--troubleshooting`](../DEVELOPMENT.md#12-common-development-errors--troubleshooting).
