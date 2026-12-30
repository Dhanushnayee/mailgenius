# Security Summary

During Phase 20, we audited the entire MailGenius AI backend (Django/DRF/PostgreSQL) and frontend (React/Vite) before production deployment and resolved six concrete security and reliability gaps while verifying existing defenses across authentication, authorization, HTML sanitization, file uploads, OAuth, and billing webhooks:

1. **Blocked Open Redirects on Billing Checkout URLs:** `SubscriptionService._validate_redirect_url` previously allowed any `http://` or `https://` redirect URL for Stripe checkout success/cancel redirects. We added `validate_allowed_redirect_url()` (`backend/apps/billing/entitlement_rules.py`) to restrict redirects strictly to configured `FRONTEND_URL` / `CORS_ALLOWED_ORIGINS` origins or safe root-relative paths, blocking external domains, protocol-relative URLs (`//evil.example`), `javascript:`, `data:`, and newline header injection.
2. **Closed Suspended-Account Access Gaps:** Previously, suspending a user blocked new logins and billing entitlements, but unexpired access cookies were not checked against `suspended_at` in JWT cookie authentication, DRF permissions, or the frontend route guard. We enforced `suspended_at is None` checks consistently in `CookieJWTAuthentication`, `IsVerifiedActiveUser`, `HasRequiredRole`, `EntitlementService`, and React `ProtectedRoute` + `AuthContext` + `LoginPage`.
3. **Hardened Frontend Production Builds & Demo Login Controls:** We updated `src/utils/env.js`, `src/context/AuthContext.jsx`, and `src/pages/auth/LoginPage.jsx` so production builds never fall back to `http://localhost:8000/api/v1` (defaulting to `/api/v1`), disable demo login UI by default unless explicitly opted in, and unconditionally disable client-side offline preview sessions in production. We also ensured React Query cached user data is purged on `401` session expiration as well as logout.
4. **Enforced Server-Side Plan & Storage Entitlements Consistently:** We mapped `BillingError` (`403` / `429`) globally in `core/exceptions.py`, fixed the missing `entitlement_source` property on `EffectiveEntitlementResult`, and wired centralized feature, item-count, and `storage_mb` enforcement into `AIService`, Resume/Document/Voice uploads, Email & Gmail attachments, Google OAuth/Sync/Send, Scheduling, Follow-ups, Automation, and Analytics CSV Export.
5. **Hardened Admin Search, Query Validation & Nested Audit Redaction:** We fixed a `FieldError` crash in `AdminPlatformService.list_users` (`full_name__icontains` → `first_name`/`last_name`), guarded integer pagination and date-filter query params across admin and billing endpoints against unhandled `ValueError` crashes, and upgraded `_redact_audit_metadata` to recursively scrub secrets inside nested dictionaries and lists.
6. **Strengthened Production Settings & Confirmed Baseline Defenses:** We updated `config/settings/production.py` to require explicit `CSRF_TRUSTED_ORIGINS`, set `SECURE_REFERRER_POLICY`, and fail fast when `PAYMENT_PROVIDER=stripe` lacks `STRIPE_SECRET_KEY` or `STRIPE_WEBHOOK_SECRET`. We also verified all three frontend `dangerouslySetInnerHTML` sinks (`EmailPreview`, `GmailMessageViewer`, `SendConfirmationDialog`) strictly pass through DOMPurify with safe link attributes and blocked tracking pixels.

## PoC Verification

Each fix is backed by automated proof-of-concept regression tests executed in the test suites:

- **Open Redirect Blocking (`backend/core/tests_pure_phase20.py` & `backend/core/tests_phase20_integration.py`):**
  - Verifies `validate_allowed_redirect_url` accepts `https://app.mailgenius.example/app/billing?ok=1` and `/app/billing`, while rejecting `https://evil.example/phish`, `//evil.example/phish`, `javascript:alert(1)`, `data:text/html,...`, and CRLF-injected URLs.
  - Integration test verifies `POST /api/v1/billing/checkout/` rejects untrusted external redirect URLs with HTTP `400`.
- **Suspended Account Revocation (`src/test/phase20.test.jsx` & `backend/core/tests_phase20_integration.py`):**
  - Frontend test renders `ProtectedRoute` with a suspended user session and confirms workspace content is blocked and the user is redirected to `/login` with the suspended-account notice.
  - Backend integration test suspends an active user via admin API, confirms subsequent API requests with the previously valid cookie fail with `401`/`403`, and confirms access is restored only after admin reactivation.
- **Production Build & Demo Bypass Defense (`src/test/phase20.test.jsx`):**
  - Verifies production environment flags force `/api/v1` (no `localhost:8000`), set `allowDemoUi: false` by default, and keep `allowOfflinePreview: false` even when `VITE_DEMO_LOGIN_ENABLED=true`.
  - Verifies `AuthProvider.logout()` purges sensitive React Query cache entries.
- **XSS Sanitization & Admin RBAC (`src/test/phase20.test.jsx` & `backend/core/tests_phase20_integration.py`):**
  - Injects `<script>`, `<img onerror=...>`, and `<a href="javascript:alert(1)">` payloads into `EmailPreview` and `GmailMessageViewer` and confirms all dangerous tags, event handlers, and `javascript:` URIs are stripped.
  - Confirms non-admin users receive `403` on `/api/v1/admin/*` and see Access Denied on `/admin/*`, while cross-user object access across drafts, templates, follow-ups, notifications, resumes, and documents returns `404`.
- **Migration Graph & Admin Query Stability (`backend/core/tests_pure_phase20.py`):**
  - AST-verifies all 26 migrations across 8 apps have valid internal dependencies and 40 unique `db_table` names, and confirms `admin_service.py` never references `full_name__icontains`.

**Environment Note:** Pure-Python stdlib tests, `py_compile`, Vitest/RTL tests, ESLint, and Vite production build + bundle secret scanning were executed directly in this build container. Django/PostgreSQL runtime integration tests (`backend/core/tests_phase20_integration.py`) and live Chromium Playwright E2E tests (`e2e/mailgenius.spec.js`) require PostgreSQL + Python virtualenv + Chromium and are wired to run automatically in GitHub Actions (`.github/workflows/ci.yml`).
