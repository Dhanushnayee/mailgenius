# Security Summary

During the project-wide audit of **MailGenius AI** (pure-JS React 19 + Vite 8 + Tailwind CSS v4 frontend; Django 5.2 + DRF 3.16 + PostgreSQL backend), we reviewed authentication, authorization, audit logging, XSS sanitization, file uploads, OAuth/Gmail integration, automation safety, routing, and CI/CD pipelines, and closed the following concrete gaps:

1. **Closed Suspended & Soft-Deleted Account Bypass Gaps in Login, Refresh & Password Reset:**
   `login_user`, `rotate_refresh_token`, `request_password_reset`, `confirm_password_reset`, and `CookieJWTAuthentication` previously relied selectively on `is_active` and omitted consistent `deleted_at` and `suspended_at` checks across every authentication lifecycle entrypoint. We extracted a single deterministic eligibility policy (`is_user_account_eligible` / `get_account_restriction_error` in `backend/apps/accounts/services/account_security_pure.py`) and enforced it consistently across `auth_service.py`, `token_service.py`, and `authentication.py` so suspended or soft-deleted accounts are rejected even if `is_active` is stale, while preserving existing verification prompts for newly registered unverified accounts.

2. **Eliminated Nested Credential Leaks in Account Audit Metadata:**
   `_sanitize_metadata` in `backend/apps/accounts/services/audit_service.py` previously checked only top-level dictionary keys and stringified nested dicts/lists verbatim, allowing nested credential fields (`refresh_token`, `password`, `secret`, `api_key`, `otp`, `authorization_code`) inside sub-objects or arrays to be written into `AccountAuditLog.metadata`. We replaced it with `sanitize_audit_metadata` (`account_security_pure.py`), which recursively traverses nested dictionaries and lists (up to bounded depth/length limits) and strips any key matching blocked credential names or sensitive key substrings before persistence.

3. **Fixed Admin Route Tab Synchronization, Legacy Compose Redirect, E2E Paths & CI Lockfile Drift:**
   - Synchronized `AdminDashboardPage` `activeTab` state when `initialTab` changes across `/admin` subroutes (`/admin`, `/admin/users`, `/admin/usage`, `/admin/audit`, `/admin/health`).
   - Added `/app/compose` legacy redirect to `/app/email/compose` in `src/app/router.jsx` and updated `e2e/mailgenius.spec.js` and `playwright.config.js` so E2E navigation checks target real workspace/admin paths and honor `PLAYWRIGHT_BASE_URL` in CI.
   - Installed `@playwright/test` into `devDependencies` (`bun.lock`) and updated `.github/workflows/ci.yml` and `.github/workflows/deploy-pages.yml` to install via `bun install --frozen-lockfile` matching the repository's `bun.lock` instead of failing on a missing `package-lock.json`.
   - Updated stale "Phase 14–16" copy on `DashboardPage.jsx` to reflect current Google OAuth and Gmail capabilities honestly.

## PoC Verification

Each fix is backed by executable proof-of-concept regression tests:

- **Recursive Audit Metadata Sanitization (`backend/apps/accounts/test_security_fixes_pure.py` & `backend/apps/accounts/test_auth.py`):**
  - Verifies nested secrets inside multi-level dictionaries and dictionaries nested inside lists (`password`, `refresh_token`, `api_key`, `client_secret`, `authorization_code`, `token`, `otp`, `x_custom_secret`) are completely stripped while benign diagnostic keys remain intact, and excessively nested structures truncate safely.
- **Suspended & Soft-Deleted Account Enforcement (`backend/apps/accounts/test_security_fixes_pure.py` & `backend/apps/accounts/test_auth.py`):**
  - Verifies accounts with `suspended_at != None` or `deleted_at != None` (even when `is_active=True`) are rejected across eligibility checks, password login (`403`), refresh token rotation (`401`), access cookie authentication, and password reset dispatch (`0` emails sent).
- **Frontend Navigation, Admin Tab Sync & Bundle Safety (`src/test/auditFixes.test.jsx`, `src/test/phase20.test.jsx`):**
  - Verifies `AdminDashboardPage` syncs `aria-selected` tab state when `initialTab` changes across `/admin` routes, confirms `/app/compose` and all sidebar routes map to registered routes, confirms DOMPurify strips `<script>`, `onerror`, and `javascript:` payloads in `EmailPreview` and `GmailMessageViewer`, and confirms Vite production build emits zero hardcoded secrets or `localhost:8000` fallbacks.
- **CI Lockfile & Playwright Configuration (`backend/apps/accounts/test_security_fixes_pure.py`):**
  - Verifies `.github/workflows/ci.yml` and `.github/workflows/deploy-pages.yml` match `bun.lock` (`bun install --frozen-lockfile`), `package.json` includes `@playwright/test`, `playwright.config.js` reads `PLAYWRIGHT_BASE_URL`, and zero `.ts`/`.tsx` files exist in `src/` or `e2e/`.
