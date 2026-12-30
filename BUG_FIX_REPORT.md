# MailGenius AI — Bug Fix Report

This report documents every code/configuration defect uncovered and resolved safely during this audit pass, alongside the regression tests added to prevent regressions.

---

## Fix 1: Render Blueprint `FRONTEND_URL`, Python Runtime Pin, Demo Defaults ON & Startup Seeding
- **Files Modified:**
  - `/backend/render.yaml`
  - `/render.yaml`
  - `/backend/core/env.py`
  - `/.env.example`
- **Root Cause:**
  1. Both Render blueprints pinned `PYTHON_VERSION: "3.11.2"`, which fails on Render's newer base image (`/opt/render/project/python/Python-3.11.2/bin/python3.11: No such file or directory` followed by PEP 668 `externally-managed-environment`).
  2. `backend/render.yaml` set `FRONTEND_URL: "https://dhanushnayee.github.io"` even though the primary production frontend is `https://mailgenius-ai-ue8o.onrender.com`, causing Google OAuth callbacks and password-reset emails to redirect to GitHub Pages.
  3. Worker services had `DEMO_ACCOUNT_ENABLED: "False"`, `DEMO_ACCOUNT_PASSWORD` used `sync: false` (blocking zero-prompt Blueprint deploys), `get_env_bool` returned `False` if an env var was set to blank `""`, and Render Free plans skip `preDeployCommand` so `seed_demo_account` must also run in `startCommand`.
- **Fix Applied:**
  - Updated `PYTHON_VERSION` to `"3.11.11"` across web and worker services in both `/backend/render.yaml` and `/render.yaml`.
  - Updated `FRONTEND_URL` in `/backend/render.yaml` to `"https://mailgenius-ai-ue8o.onrender.com"` while preserving `"https://dhanushnayee.github.io,https://mailgenius-ai-ue8o.onrender.com"` in `CORS_ALLOWED_ORIGINS` and `CSRF_TRUSTED_ORIGINS`.
  - Enabled `DEMO_ACCOUNT_ENABLED: "True"` and `DEMO_LOGIN_ENABLED: "True"` across all web and worker services, defaulted `DEMO_ACCOUNT_PASSWORD` to `""` (passwordless `/api/v1/auth/demo-login/` ready out of the box), uncommented `VITE_DEMO_LOGIN_ENABLED=true` in `.env.example`, updated `get_env_bool()` in `backend/core/env.py` to treat blank env values as `default`, and ensured both `preDeployCommand` and `startCommand` execute `migrate --noinput && seed_demo_account` idempotently.
- **Regression Test:** `test_render_blueprints_python_version_frontend_url_and_demo_defaults_on` in `backend/core/tests_pure_phase20.py`.

---

## Fix 2: Cross-Origin Attachment Download URL Resolution
- **Files Modified:**
  - `/src/utils/env.js`
  - `/src/services/emailService.js`
  - `/src/components/email/AttachmentList.jsx`
- **Root Cause:**
  Django's `EmailAttachmentSerializer.get_download_url()` returns a relative path (`/api/v1/emails/attachments/<id>/download/`). `AttachmentList.jsx` rendered `<a href={attachment.download_url}>` directly. In a two-service Render deployment (`mailgenius-ai-ue8o.onrender.com` -> `mailgenius-backend-yt8a.onrender.com`), a relative `/api/v1/...` `<a href>` resolves against the Static Site origin instead of the Django backend, causing attachment downloads to fail with a frontend 404 page.
- **Fix Applied:**
  - Added `resolveBackendUrl(pathOrUrl, env)` in `src/utils/env.js`, returning `blob:` and absolute `http(s)://` URLs intact and prepending `getBackendOrigin(env)` to relative backend paths.
  - Updated `emailService.getAttachmentDownloadUrl(attachmentId, rawDownloadUrl = '')` to use `resolveBackendUrl`.
  - Updated `AttachmentList.jsx` to pass `attachment.download_url` through `resolveBackendUrl(...)` while keeping mock-compatible fallback to `emailService.getAttachmentDownloadUrl(attachment.id)`.
- **Regression Test:** Cross-origin resolution unit + component test in `src/test/auditFixes.test.jsx`.

---

## Fix 3: Scheduled Emails Banner Full-Page Reload in Compose Editor
- **File Modified:** `/src/components/email/ComposeEmail.jsx`
- **Root Cause:**
  Line 1692 rendered `<a href="/app/email/scheduled">View Scheduled Emails</a>`, triggering a hard browser navigation that drops React memory state and breaks subpath base deployments.
- **Fix Applied:**
  Imported `Link` from `react-router-dom` and replaced the `<a>` element with `<Link to="/app/email/scheduled">`.

---

## Fix 4: CSV Export Content-Sniffing Protection
- **File Modified:** `/backend/apps/analytics/views.py`
- **Root Cause:**
  `AnalyticsExportView.get()` returned `text/csv; charset=utf-8` with `Content-Disposition: attachment` without explicitly setting `X-Content-Type-Options: nosniff`.
- **Fix Applied:**
  Added `response["X-Content-Type-Options"] = "nosniff"`.
- **Regression Test:** `test_analytics_csv_export_sets_nosniff_and_workspace_logs_errors` in `backend/core/tests_pure_phase20.py`.

---

## Fix 5: Workspace Exception Logging & Seed Command Cleanup
- **Files Modified:**
  - `/backend/apps/workspace/views.py`
  - `/backend/apps/accounts/management/commands/seed_demo_account.py`
- **Root Cause:**
  - `NotificationUnreadCountView.get()` caught `Exception` silently without emitting any warning log.
  - `seed_demo_account.py` contained 13 unused top-level imports and an unused `User = get_user_model()` module variable from prior refactoring.
- **Fix Applied:**
  - Added `logger = logging.getLogger("mailgenius.workspace.views")` and `logger.warning("Failed to fetch unread notification count (%s)", type(exc).__name__)` in `NotificationUnreadCountView.get()`.
  - Removed all dead imports and unused `User` alias in `seed_demo_account.py`.
- **Regression Test:** `test_analytics_csv_export_sets_nosniff_and_workspace_logs_errors` and `test_seed_demo_account_has_no_unused_top_level_imports` in `backend/core/tests_pure_phase20.py`.

---

## Fix 6: `AppRegistryNotReady` Crash During Render `collectstatic` When `dist/` Exists
- **Files Modified:**
  - `/backend/config/settings/production.py`
  - `/backend/core/spa.py`
- **Root Cause:**
  When `dist/` existed during build/startup (`FRONTEND_DIST_DIR.is_dir()`), `config/settings/production.py` imported `whitenoise_spa_headers` from `core.spa`. `core/spa.py` imported `core.exceptions` at module top level, which imported `rest_framework.views` -> `rest_framework.schemas` -> `DEFAULT_AUTHENTICATION_CLASSES` -> `apps.accounts.authentication` -> `django.contrib.auth.models.AbstractBaseUser` before Django had finished loading `INSTALLED_APPS`, crashing `manage.py collectstatic` with `django.core.exceptions.AppRegistryNotReady: Apps aren't loaded yet.`.
- **Fix Applied:**
  - Updated `backend/config/settings/production.py` to import `whitenoise_spa_headers` from pure-Python `core.spa_utils` (zero Django/DRF imports).
  - Moved `from core.exceptions import not_found_view` inside `spa_index_view()` in `backend/core/spa.py`.
- **Regression Test:** `test_production_settings_does_not_import_drf_or_models_early` in `backend/core/tests_pure_phase20.py`.

---

## Pre-Existing Verified Fixes Preserved on Disk
- `backend/apps/accounts/migrations/0012_remove_billing_notifications.py` — Safely drops `billing_notifications` from `UserPreferences` state and uses `DROP COLUMN IF EXISTS` for idempotent PostgreSQL repair.
- `backend/apps/accounts/services/profile_service.py` — Uses `UserPreferences.objects.select_related("user").get_or_create(user=user)` with zero references to removed billing fields.
- `backend/apps/analytics/services/admin_service.py` — Queries `first_name__icontains` / `last_name__icontains` instead of property `full_name__icontains`.
