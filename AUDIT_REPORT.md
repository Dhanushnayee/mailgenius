# MailGenius AI — Complete Audit Report

**Audit Scope:** Full-stack inspection of 393 frontend files, 290 backend files, database migrations, authentication/demo login flows, AI/email/OAuth integrations, security headers/cookies, and Render deployment configuration.
**Target Production Architecture:** Two-service Render deployment (`https://mailgenius-ai-ue8o.onrender.com` Static Site -> `https://mailgenius-backend-yt8a.onrender.com` Python Web Service + PostgreSQL).

---

## 1. Executive Summary

The MailGenius AI codebase is cleanly structured, strongly modularized across 9 Django domain apps and a pure-JavaScript React 19 SPA, and has 100% route parity between the backend (**179** registered `/api/v1/*` routes) and frontend (**204** verified `apiClient` calls, **0 unmatched routes**).

All billing notification remnants (`billing_notifications`, `admin_billing_notifications`, and the `apps/billing` module) are confirmed **completely removed** from models, migrations (`accounts/0012_remove_billing_notifications.py`), serializers, services, and UI.

During the audit, **6 concrete production/reliability issues** were identified and fixed safely, while **3 external/Render platform conditions** were identified that require operational configuration on Render (detailed in `RENDER_DEPLOYMENT_GUIDE.md`).

---

## 2. Static & Automated Audit Findings

### 2.1 Backend Static AST Inspection (`backend/` — 284 `.py` files)

| Check | Result | Notes |
|---|---|---|
| Python syntax / `compileall` | **PASS (0 errors)** | All 284 `.py` files compiled cleanly with Python 3.11 |
| Bare `except:` clauses | **PASS (0 found)** | Clean exception specificity across all modules |
| Stray `print()` statements | **PASS (0 outside management commands)** | Structured logging (`core.logging.SensitiveDataFilter`) used |
| `TODO` / `FIXME` markers | **PASS (0 found)** | No unfinished implementation markers |
| Raw SQL / ORM `.extra()` | **PASS (Safe)** | Only parameterized health checks `SELECT 1` in `core/views.py` and `analytics/services/admin_service.py` |
| Unprotected DRF Views | **PASS (0 found)** | Every `APIView` either declares `permission_classes` explicitly (`AllowAny` only on auth/health/demo-config) or inherits an authenticated base class (`IsAuthenticated` + verified/non-suspended user) |
| Migration Graph & `db_table` uniqueness | **PASS** | 30 migration files across 7 apps with migrations; exactly 1 leaf per app; >= 34 unique `db_table` names; zero missing cross-app dependencies |

### 2.2 Frontend Static & Parity Inspection (`src/` — 393 files)

| Check | Result | Notes |
|---|---|---|
| Pure JavaScript policy | **PASS (0 `.ts`/`.tsx` files)** | Enforced by Vitest/AST check and ESLint |
| Broken imports / ESLint | **PASS (0 errors)** | `npm run lint` passed cleanly |
| `VITE_*` secret leakage | **PASS (0 found)** | `GEMINI_API_KEY`, `GOOGLE_CLIENT_SECRET`, `DJANGO_SECRET_KEY`, `DATABASE_URL` never appear in `src/` or `dist/` |
| `dangerouslySetInnerHTML` XSS audit | **PASS (Sanitized)** | Used only in `EmailPreview.jsx`, `GmailMessageViewer.jsx`, and `SendConfirmationDialog.jsx`, each backed by `DOMPurify` |
| Auth token storage in `localStorage`/`sessionStorage` | **PASS (0 tokens stored)** | Only UI state (`mg_theme`, sidebar state, recent searches, chunk reload guard) stored locally |
| `window.open` / `console.log` audit | **PASS (0 found)** | Clean popup-free navigation and clean runtime logs |
| API Route Contract Parity | **PASS (179 backend / 204 frontend calls)** | **0 unmatched frontend endpoints** |

---

## 3. Issues Identified & Fixed in Codebase

| ID | Severity | Component | Finding | Status |
|---|---|---|---|---|
| **AUD-01** | **High** | `backend/render.yaml` | `FRONTEND_URL` pointed to `https://dhanushnayee.github.io` instead of `https://mailgenius-ai-ue8o.onrender.com`, breaking Google OAuth post-callback redirects and password-reset URLs for Render users | **Fixed** (while retaining GitHub Pages in `CORS_ALLOWED_ORIGINS` & `CSRF_TRUSTED_ORIGINS`) |
| **AUD-02** | **High** | `backend/render.yaml`, `/render.yaml` | `PYTHON_VERSION` was pinned to `"3.11.2"`, which fails on Render's newer Debian Bookworm images (`Python-3.11.2: No such file or directory` / PEP 668 error); plus `migrate && seed_demo_account` ran twice (`preDeployCommand` AND `startCommand`) | **Fixed** (`"3.11.11"` + deduplicated `startCommand`) |
| **AUD-03** | **High** | `src/utils/env.js`, `src/services/emailService.js`, `src/components/email/AttachmentList.jsx` | Backend `EmailAttachmentSerializer` emits relative `/api/v1/emails/attachments/<id>/download/`. On two-service Render deployments, `<a href="/api/v1/...">` hits the Static Site SPA fallback (404 HTML) instead of the Django backend | **Fixed** (`resolveBackendUrl()` resolves relative URLs against `getBackendOrigin()`) |
| **AUD-04** | **Medium** | `src/components/email/ComposeEmail.jsx` | Scheduled-send banner used `<a href="/app/email/scheduled">`, causing a full browser reload and losing SPA/subpath routing | **Fixed** (converted to `<Link to="/app/email/scheduled">`) |
| **AUD-05** | **Low** | `backend/apps/analytics/views.py` | `AnalyticsExportView` CSV download omitted `X-Content-Type-Options: nosniff` | **Fixed** |
| **AUD-06** | **Low** | `backend/apps/workspace/views.py` & `seed_demo_account.py` | `NotificationUnreadCountView` silently swallowed unexpected errors without logging; `seed_demo_account.py` contained 14 dead imports/aliases | **Fixed** |

---

## 4. Operational Configuration Required on Render (Non-Codebase)

1. **Frontend Static Site Environment (`mailgenius-ai-ue8o.onrender.com`):**
   - Must be built with **`VITE_API_BASE_URL=https://mailgenius-backend-yt8a.onrender.com/api/v1`** and **`VITE_BASE_PATH=/`**.
   - **Root cause of earlier 404/demo-login error:** Previously, the static site was deployed without `VITE_API_BASE_URL` pointing to `mailgenius-backend-yt8a.onrender.com`, so `src/utils/env.js` defaulted production builds to `/api/v1`, sending `/api/v1/auth/demo-config/` to the Static Site (`404 Not Found` HTML).
   - Static Site **Redirects/Rewrites** on Render must include `/* -> /index.html` (`Rewrite`) so direct loads to `/login` or `/app/dashboard` work cleanly.
2. **Backend Web Service Secrets (`mailgenius-backend-yt8a.onrender.com`):**
   - Populate `sync: false` secrets in the Render Dashboard (`DATABASE_URL`, `DJANGO_SECRET_KEY`, `JWT_SIGNING_KEY`, `DEMO_ACCOUNT_PASSWORD`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL`, `GEMINI_API_KEY`, and if OAuth enabled: `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI`, `GOOGLE_TOKEN_ENCRYPTION_KEY`).
3. **Database Migration Verification on Live Render PostgreSQL:**
   - Django/PostgreSQL runtime dependencies are not installed in this build container; run `python manage.py migrate --noinput` and `python manage.py seed_demo_account` on Render (handled automatically via `preDeployCommand`).
