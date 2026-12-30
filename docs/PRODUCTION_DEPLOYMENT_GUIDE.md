# MailGenius AI — Production Deployment Guide

**Scope:** Real-world production deployment for the Django 5.2 / DRF / PostgreSQL backend, durable automation worker, private object storage, and React 19 / Vite 8 frontend SPA.  
**Last Updated:** 2026-12-06

---

## 1. Recommended Production Topology

To eliminate browser third-party cookie blocking (`SameSite=None` rejections in Safari ITP, Brave, Firefox ETP, and Chrome Privacy Sandbox), serve the frontend SPA and Django API on the **same origin** or a **shared root domain**:

### Option A (Recommended): Unified Single-Domain Render Web Service (`https://mailgenius-ai-ue8o.onrender.com`)
Root `render.yaml` builds the React SPA (`VITE_API_BASE_URL=/api/v1`, `VITE_BASE_PATH=/`) and serves `dist/` alongside `/api/v1/*` directly from Django + Gunicorn + WhiteNoise (`SERVE_FRONTEND_SPA=True`, `DJANGO_ADMIN_PATH=django-admin/`):

- **Single Origin:** `https://mailgenius-ai-ue8o.onrender.com`
- **Cookies:** First-party host-only cookies (`AUTH_COOKIE_DOMAIN=""`, `AUTH_COOKIE_SECURE=True`, `AUTH_COOKIE_SAMESITE=Lax`)
- **Database:** Managed PostgreSQL 15+ with TLS (`DB_SSL_REQUIRE=True`) and automated daily snapshots + PITR
- **Background Worker:** Always-on Render Worker running `python manage.py run_automation_worker --poll-seconds 15 --batch-size 25`
- **Private File Storage:** Private S3-compatible bucket (AWS S3 / Cloudflare R2 / GCS S3-interop) with Block Public Access enabled — **never** rely on ephemeral container local disk in production

### Option B: Render Static Site + Backend Rewrite Proxy (if separating frontend & backend services)
If `https://mailgenius-ai-ue8o.onrender.com` is configured as a Render Static Site instead of the unified Django web service, Render **Redirects/Rewrites** MUST proxy `/api/*` and `/health/*` to the backend **above** the SPA fallback rule:
1. `Source: /api/*` → `Destination: https://mailgenius-backend-yt8a.onrender.com/api/*` → `Action: Rewrite`
2. `Source: /health/*` → `Destination: https://mailgenius-backend-yt8a.onrender.com/health/*` → `Action: Rewrite`
3. `Source: /*` → `Destination: /index.html` → `Action: Rewrite`

### Option C: Shared Custom Domain (e.g., `app.<yourdomain>.com` + `api.<yourdomain>.com`)
- **Frontend SPA:** `https://app.<yourdomain>.com`
- **Backend API:** `https://api.<yourdomain>.com`
- **Cookie Domain:** `AUTH_COOKIE_DOMAIN=.<yourdomain>.com` (`AUTH_COOKIE_SECURE=True`, `AUTH_COOKIE_SAMESITE=Lax`)

---

## 2. Database Preparation (PostgreSQL 15+)

1. Provision a dedicated PostgreSQL 15+ database (e.g., `mailgenius_db`) with TLS enabled and least-privilege application credentials.
2. Provide `DATABASE_URL` (e.g., `postgresql://user:pass@host:5432/mailgenius_db?sslmode=require`) and `DB_SSL_REQUIRE=True`.
3. Run pre-deploy database initialization from `backend/`:
   ```bash
   python manage.py makemigrations --check --dry-run
   python manage.py migrate --noinput
   python manage.py seed_demo_account
   ```
4. Create the initial Platform Admin account securely via Django shell or `createsuperuser` (never via demo login):
   ```bash
   python manage.py createsuperuser
   ```
   Confirm the superuser has `role="admin"`, `is_email_verified=True`, and `is_active=True`.

---

## 3. Backend Deployment (Render Blueprint or Docker/Gunicorn)

The repository includes an updated Phase 20 blueprint at `backend/render.yaml` defining both `mailgenius-backend` (web) and `mailgenius-automation-worker` (background worker).

### Required Production Settings Enforcement (`config.settings.production`)
At startup, Django **fails fast** if any of the following are missing or insecure:
- `DJANGO_DEBUG` must be `False`
- `DJANGO_SECRET_KEY` must be ≥ 50 characters and non-default
- `JWT_SIGNING_KEY` (if set) must be ≥ 32 characters
- `DJANGO_ALLOWED_HOSTS` must be explicitly populated (no wildcards)
- `FRONTEND_URL`, `CORS_ALLOWED_ORIGINS`, and `CSRF_TRUSTED_ORIGINS` must all be explicitly set to HTTPS production origins
- `AUTH_COOKIE_SECURE` must be `True`

### Production Preflight Check
Before routing live traffic, verify zero Django deployment warnings:
```bash
DJANGO_SETTINGS_MODULE=config.settings.production python manage.py check --deploy
```

### Gunicorn Command
```bash
gunicorn config.wsgi:application \
  --bind 0.0.0.0:$PORT \
  --workers 2 \
  --threads 2 \
  --timeout 60 \
  --access-logfile - \
  --error-logfile -
```

### Health Probes
- **Liveness:** `GET /health/` → `200 OK` (`{"status": "ok"}`)
- **Readiness (verifies live PostgreSQL connectivity):** `GET /health/ready/` → `200 OK` or `503 Service Unavailable`
- **Admin Diagnostics (admin auth required):** `GET /api/v1/admin/system-health/`

---

## 4. Background Worker Deployment

Scheduled email dispatches, follow-up due scans, scheduled automation rules, and Phase 19 email notification retries require a running worker process:

- **Option A — Built-in Durable PostgreSQL Worker (Default, zero Redis required):**
  ```bash
  python manage.py run_automation_worker --poll-seconds 15 --batch-size 25
  ```
  Uses PostgreSQL `SELECT ... FOR UPDATE SKIP LOCKED`, stale-claim TTL recovery, and `close_old_connections()` between ticks so multiple replicas can run safely without duplicate sends.
- **Option B — Optional Celery + Redis:**
  Set `CELERY_BROKER_URL` and `CELERY_RESULT_BACKEND` and start Celery Worker + Beat targeting `apps/automation/tasks.py` and `apps/gmail/tasks.py`.

---

## 5. Private Object Storage Requirement

Phases 6, 8, 16, and 17 store user avatars, draft attachments, outgoing Gmail attachments, resumes, and uploaded documents under private UUID paths outside public static routes. Before accepting production user uploads on ephemeral containers (Render, Railway, ECS, Cloud Run), configure `STORAGES["default"]` with `django-storages` + private S3-compatible bucket credentials, server-side encryption (SSE-S3/KMS), and Block Public Access enabled. Files are always streamed through authenticated owner-checked Django views with `X-Content-Type-Options: nosniff`.

---

## 6. Frontend Deployment (Vercel SPA)

`vercel.json` is pre-configured with SPA rewrites (`/(.*) → /index.html`) and strict browser security headers (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy: microphone=(self), camera=(), geolocation=()`).

### Required Vercel Environment Variables
- `VITE_API_BASE_URL=https://api.<yourdomain>.com/api/v1`
- `VITE_DEMO_LOGIN_ENABLED=false` (never enable in production)
- **NEVER** prefix backend secrets (`GEMINI_API_KEY`, `GOOGLE_CLIENT_SECRET`, `DJANGO_SECRET_KEY`) with `VITE_`.

### Build Verification
```bash
npm ci
npm run lint
npm test
npm run build
```
Verify `dist/` contains zero occurrences of `localhost:8000` or secret key prefixes.

---

## 7. External Service Activation Checklists

### 7.1 Transactional Email (`EMAIL_PROVIDER=smtp` or `resend`)
- Configure DNS **SPF**, **DKIM**, and **DMARC** records for `DEFAULT_FROM_EMAIL` / `RESEND_FROM_EMAIL`.
- Test OTP registration and password reset against a real external inbox.
- Optionally set `NOTIFICATION_EMAIL_DELIVERY_ENABLED=True` for Phase 19 email notifications.

### 7.2 Gemini AI (`GEMINI_API_KEY`)
- Keep `AI_ENGINE_ENABLED=True`, `GEMINI_MODEL=gemini-4-hydrogen`, and set `GEMINI_API_KEY` server-side only.
- Verify connectivity from `/app/ai/status` as an admin user (`POST /api/v1/ai/test-connection/`).

### 7.3 Google OAuth 2.0 & Gmail API (`GOOGLE_OAUTH_ENABLED=True`)
- Enable Gmail API in Google Cloud Console and configure OAuth consent screen with Privacy Policy and Limited Use disclosures.
- Register exact redirect URI: `https://api.<yourdomain>.com/api/v1/integrations/google/callback/`.
- Generate a Fernet key (`python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`) and store in `GOOGLE_TOKEN_ENCRYPTION_KEY`.
- Note: Public access beyond 100 test users for `gmail.readonly` and `gmail.send` requires Google Trust & Safety verification and CASA Tier 2/3 security assessment.

---

## 8. Rollout & Rollback Checklist

1. Take an on-demand PostgreSQL snapshot before deploying any migration.
2. Deploy backend (`migrate` + `seed_demo_account` + `collectstatic`), confirm `GET /health/ready/` returns `200`, then deploy frontend SPA and automation worker.
3. Verify login, dashboard load, draft save, and `/admin/health` smoke checks.
4. **Rollback:** Revert frontend deployment in Vercel, roll back backend release to previous commit/image, pause worker if schema mismatch exists, and restore PostgreSQL snapshot only if a destructive migration occurred (all Phase 1–20 migrations are additive).
