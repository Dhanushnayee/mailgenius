# MailGenius AI — System Architecture

## 1. Deployment & Network Topology (Two-Service Render Architecture)

MailGenius AI runs as two independent Render services backed by managed Render PostgreSQL, preserving strict separation between public static delivery and authenticated stateful API execution:

```text
+--------------------------------------------+
| Browser Client (React 19 + Vite SPA)       |
| Origin: https://mailgenius-ai-ue8o.onrender.com
| - Auth state in React memory (NO localStorage JWTs)
| - Axios withCredentials: true              |
| - Sends X-CSRFToken header on mutations    |
+---------------------+----------------------+
                      | HTTPS CORS + Credentials
                      | VITE_API_BASE_URL=https://mailgenius-backend-yt8a.onrender.com/api/v1
                      v
+--------------------------------------------+
| Render Python Web Service                  |
| Origin: https://mailgenius-backend-yt8a.onrender.com
| - Gunicorn + Django 5.2 + DRF 3.16         |
| - HttpOnly JWT Cookies:                    |
|     mg_access_token (Path=/)               |
|     mg_refresh_token (Path=/api/v1/auth/)  |
| - SameSite=None; Secure=True (cross-site)  |
| - CSRF Cookie: csrftoken (HttpOnly=False)  |
+--------+-----------------+-----------------+
         |                 |
         v                 v
+----------------+  +------------------------+
| Render         |  | Render Background      |
| PostgreSQL 16  |  | Worker (Optional/Starter)
| (SSL Required) |  | manage.py run_automation_worker
+----------------+  +------------------------+
         |
         +--> External APIs (Server-Side Only):
              - Google GenAI SDK (`google-genai==1.20.0`, `gemini-4-hydrogen`)
              - Google OAuth 2.0 + Gmail API (`gmail.readonly`, `gmail.send`)
              - Gmail SMTP (`smtp.gmail.com:587` TLS) / Resend REST API
```

> **Note:** An optional single-domain Render blueprint also exists at `/render.yaml` (`SERVE_FRONTEND_SPA=True`, `SameSite=Lax`, `VITE_API_BASE_URL=/api/v1`). The production default documented and verified for this workspace is the two-service deployment above (`backend/render.yaml` + Render Static Site for `dist/`).

---

## 2. Backend Layering & Request Lifecycle

1. **Middleware Stack (`backend/config/settings/base.py` & `production.py`):**
   - `RequestIDMiddleware` (correlates `X-Request-ID`)
   - `SecurityMiddleware` (+ `WhiteNoiseMiddleware` immediately after in production)
   - `CorsMiddleware` (`CORS_ALLOW_ALL_ORIGINS=False`, `CORS_ALLOW_CREDENTIALS=True`)
   - `SessionMiddleware`, `CommonMiddleware`, `CsrfViewMiddleware`
   - `AuthenticationMiddleware`, `MessageMiddleware`, `XFrameOptionsMiddleware` (`DENY`)
2. **URL Routing (`backend/config/urls.py` & `config/api_v1_urls.py`):**
   - `/health/`, `/health/ready/` — Liveness and DB-checked readiness (`SELECT 1`). Exempt from SSL redirect for internal Render health probes.
   - `/api/v1/...` — **179 registered endpoints** grouped across `accounts`, `workspace`, `emails`, `ai`, `integrations/google`, `gmail`, `resumes`, `documents`, `voice`, `scheduled`, `followups`, `automation`, `analytics`, and `admin`.
   - Catch-all API 404 returns JSON (`core.views.api_not_found_view`) rather than HTML.
   - Root `/` returns service status JSON when `SERVE_FRONTEND_SPA=False` (or `dist/index.html` when enabled).
3. **Authentication & Session Model (`apps/accounts/`):**
   - Custom UUID-keyed `User` model (`USERNAME_FIELD = "email"`), Argon2id password hashing.
   - Custom `CookieJWTAuthentication` authenticates requests via `mg_access_token` HttpOnly cookie, rejecting blacklisted/revoked `jti` tokens, suspended accounts (`suspended_at`), and stale tokens predating password changes (`password_changed_at`).
   - Single-use HMAC/Argon2-safe refresh rotation issues new access + refresh cookies on `POST /api/v1/auth/refresh/`.
   - **Demo Login Architecture:**
     - `GET /api/v1/auth/demo-config/` reports `{ enabled, account_ready, admin_ready, default_role }` (never leaks credentials).
     - `POST /api/v1/auth/demo-login/` accepts optional `{"role": "user" | "admin"}`, calls `ensure_demo_account(...)` idempotently using server-side env vars (`DEMO_ACCOUNT_EMAIL`, `DEMO_ACCOUNT_PASSWORD`), and sets HttpOnly JWT cookies + returns `user` and `csrf_token` in JSON.
4. **Domain Subsystems:**
   - **Email & Drafts (`apps/emails/`):** Sanitized HTML (`bleach`) + plain text drafts, attachments with MIME/size validation, version snapshots, and reusable template variable rendering.
   - **Gemini AI Engine (`apps/ai_engine/`):** Dedicated `GeminiProvider` using `google-genai` SDK (`gemini-4-hydrogen` default; Gemini 4 model guard omits legacy `temperature` sampling), prompt templates, daily/monthly usage quotas (`UsageTracker`), and `AIGenerationLog` telemetry.
   - **Google OAuth & Gmail (`apps/integrations/`, `apps/gmail/`):** Explicit incremental OAuth scopes (`openid email profile` -> `gmail.readonly` -> `gmail.send`), HMAC single-use state tokens (`GoogleOAuthState`), Fernet-encrypted refresh tokens (`GOOGLE_TOKEN_ENCRYPTION_KEY`), idempotent MIME construction (`GmailSendAttempt` with 25 MB limit, header-injection guard, magic-byte attachment verification).
   - **Resume / Document / Voice AI (`apps/document_ai/`):** PyPDF/DOCX extraction, chunked retrieval QA (`DOCUMENT_AI_CHUNK_SIZE=1500`), OCR flagging, and server-side audio transcription gating (`VOICE_SERVER_TRANSCRIPTION_ENABLED=False` default).
   - **Scheduling & Automation (`apps/automation/`):** Timezone/DST-safe `ScheduledEmail`, follow-up triggers, rule evaluation with recursion limit (`AUTOMATION_MAX_RECURSION_DEPTH=1`), worker loop (`run_automation_worker`), and `Notification` delivery.
   - **Analytics & Admin (`apps/analytics/`):** Date-range KPIs, CSV export (`X-Content-Type-Options: nosniff`), RBAC (`IsPlatformAdmin`), user suspend/reactivate/role updates with mandatory `SecurityAuditLog` entries.

---

## 3. Frontend Architecture (`src/`)

1. **Routing & Lazy Code Splitting (`src/app/router.jsx`):**
   - `createBrowserRouter` configured with `import.meta.env.BASE_URL`.
   - `lazyWithRetry()` automatically recovers once from stale-chunk hash mismatches after deploys (`sessionStorage` guard).
   - Guards: `GuestOnlyRoute`, `ProtectedRoute`, `OnboardingGate`, `AdminRoute`.
2. **API Communication (`src/services/apiClient.js`, `src/utils/env.js`):**
   - `getApiBaseUrl()` resolves `VITE_API_BASE_URL` cleanly (appending `/api/v1` if origin-only).
   - `resolveBackendUrl()` resolves relative backend paths (e.g., `/api/v1/emails/attachments/.../download/`) against `getBackendOrigin()`, enabling cross-origin Render static site downloads to hit `https://mailgenius-backend-yt8a.onrender.com`.
   - Automatic CSRF prefetch (`ensureCsrfToken()`) and single-flight 401 token refresh queue (`failedQueue`).
3. **HTML & Rich Text Safety:**
   - Editing uses TipTap 3 (`src/components/email/RichTextEditor.jsx`).
   - All email HTML previews (`EmailPreview`, `GmailMessageViewer`, `SendConfirmationDialog`) run through strict `DOMPurify` sanitization (`sanitizeEmailHtml` / `sanitizeGmailHtmlForDisplay`).
