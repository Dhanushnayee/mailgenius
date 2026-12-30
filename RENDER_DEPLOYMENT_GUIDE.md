# MailGenius AI — Render Production Deployment Guide

This project uses a **two-service Render architecture** backed by Render Managed PostgreSQL:
- **Backend Web Service:** `https://mailgenius-backend-yt8a.onrender.com` (`runtime: python`, `rootDir: backend`)
- **Frontend Static Site:** `https://mailgenius-ai-ue8o.onrender.com` (React + Vite `dist/`)
- **Optional Automation Worker:** `mailgenius-automation-worker` (`rootDir: backend`)

> **Why earlier Demo Login on `mailgenius-ai-ue8o.onrender.com` returned 404:**
> The frontend Static Site was built with `VITE_API_BASE_URL` unset (defaulting production builds to `/api/v1`), which caused browser calls to `/api/v1/auth/demo-config/` to hit the Static Site instead of `https://mailgenius-backend-yt8a.onrender.com/api/v1/auth/demo-config/`.

---

## 1. Render Service #1 — Backend Python Web Service (`mailgenius-backend`)

Defined in `/backend/render.yaml`:

- **Root Directory:** `backend`
- **Runtime:** Python **`3.11.11`** (`PYTHON_VERSION="3.11.11"`) — *fixes the earlier `Python-3.11.2: No such file or directory` / PEP 668 build failure.*
- **Build Command:**
  ```bash
  pip install -r requirements/production.txt && python manage.py collectstatic --noinput
  ```
- **Pre-Deploy Command (Starter Plan+):**
  ```bash
  python manage.py migrate --noinput && python manage.py seed_demo_account
  ```
- **Start Command:**
  ```bash
  python manage.py migrate --noinput && python manage.py seed_demo_account && gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers 2 --threads 2 --timeout 60 --access-logfile - --error-logfile -
  ```
  > *Both `preDeployCommand` and `startCommand` run `migrate --noinput && seed_demo_account` idempotently so the default demo account (`demo@mailgenius.ai`) is seeded on both Render Free and Starter plans.*
- **Health Check Path:** `/health/`
- **Required Cross-Origin, Cookie & Demo Env Vars:**
  - `DJANGO_SETTINGS_MODULE=config.settings.production`
  - `DEMO_ACCOUNT_ENABLED=True`
  - `DEMO_LOGIN_ENABLED=True`
  - `DEMO_ACCOUNT_EMAIL=demo@mailgenius.ai`
  - `DEMO_ACCOUNT_FULL_NAME=Maya Lin`
  - `DEMO_ACCOUNT_PASSWORD=""` *(leave empty for secure passwordless `/api/v1/auth/demo-login/` or set a custom password in Render Dashboard)*
  - `FRONTEND_URL=https://mailgenius-ai-ue8o.onrender.com`
  - `DJANGO_ALLOWED_HOSTS=mailgenius-backend-yt8a.onrender.com,mailgenius-ai-ue8o.onrender.com`
  - `CORS_ALLOWED_ORIGINS=https://dhanushnayee.github.io,https://mailgenius-ai-ue8o.onrender.com`
  - `CSRF_TRUSTED_ORIGINS=https://dhanushnayee.github.io,https://mailgenius-ai-ue8o.onrender.com`
  - `AUTH_COOKIE_SECURE=True`
  - `AUTH_COOKIE_SAMESITE=None` *(required for cross-origin cookie auth from `mailgenius-ai-ue8o.onrender.com` to `mailgenius-backend-yt8a.onrender.com`)*
  - `AUTH_COOKIE_DOMAIN=` *(leave empty for host-only cookies)*

---

## 2. Render Service #2 — Frontend Static Site (`mailgenius-ai`)

Configure on the Render Static Site serving `https://mailgenius-ai-ue8o.onrender.com`:

- **Root Directory:** `.` (repository root)
- **Build Command:**
  ```bash
  npm ci && npm run build
  ```
  *(or `npm install --include=dev --no-audit --no-fund && npm run build`)*
- **Publish Directory:** `dist`
- **Build Environment Variables (CRITICAL):**
  - `VITE_API_BASE_URL=https://mailgenius-backend-yt8a.onrender.com/api/v1`
  - `VITE_BASE_PATH=/`
  - `VITE_APP_NAME=MailGenius AI`
- **Redirects / Rewrites Rule (Render Static Site Dashboard -> Redirects/Rewrites):**
  - **Source:** `/*`
  - **Destination:** `/index.html`
  - **Action:** `Rewrite`

---

## 3. Render Service #3 — Background Worker (Optional, for Scheduled Emails & Rules)

Defined in `/backend/render.yaml` (`mailgenius-automation-worker`):
- **Root Directory:** `backend`
- **Build Command:** `pip install -r requirements/production.txt`
- **Start Command:** `python manage.py run_automation_worker --poll-seconds 15 --batch-size 25`
- Shares PostgreSQL (`DATABASE_URL`), `DJANGO_SECRET_KEY`, email/Gemini/Google OAuth env vars with `mailgenius-backend`.

---

## 4. Post-Deploy Smoke Verification Checklist

1. `GET https://mailgenius-backend-yt8a.onrender.com/health/` -> HTTP 200 JSON.
2. `GET https://mailgenius-backend-yt8a.onrender.com/health/ready/` -> HTTP 200 JSON (`database: connected`).
3. `GET https://mailgenius-backend-yt8a.onrender.com/api/v1/auth/demo-config/` -> HTTP 200 JSON (`enabled: true`, `account_ready: true`).
4. Open `https://mailgenius-ai-ue8o.onrender.com/login`, inspect DevTools Network tab -> XHR hits `https://mailgenius-backend-yt8a.onrender.com/api/v1/auth/demo-config/`.
5. Click **Demo Login** -> `POST https://mailgenius-backend-yt8a.onrender.com/api/v1/auth/demo-login/` returns HTTP 200 with `Set-Cookie: mg_access_token=...; HttpOnly; Secure; SameSite=None` -> redirects to `/app/dashboard` and persists on `F5` refresh.
6. Direct navigation to `https://mailgenius-ai-ue8o.onrender.com/login` or `/app/dashboard` serves `index.html` (via Render Static Site rewrite rule).

---

## 5. Alternative Single-Domain Blueprint (`/render.yaml`)

If you later consolidate frontend + backend into one Render Python Web Service (`SERVE_FRONTEND_SPA=True`, `AUTH_COOKIE_SAMESITE=Lax`, `VITE_API_BASE_URL=/api/v1`), `/render.yaml` at repo root is preconfigured and tested (`PYTHON_VERSION="3.11.11"`).
