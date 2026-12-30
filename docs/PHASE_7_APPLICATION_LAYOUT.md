# Phase 7 — Dashboard, Sidebar, Navigation & All Main Application Pages

**Phase:** 07  
**Status:** Partially Completed *(All backend/frontend code, 25/25 Vitest tests, ESLint, Vite production build, and Python syntax checks verified; Django/PostgreSQL runtime test suite and live headless Chromium viewport checks await local/CI PostgreSQL + Python venv + browser)*  
**Last Updated:** 2026-12-05

---

## 1. Overview

Phase 7 upgrades MailGenius AI from an authenticated onboarding and settings foundation (Phases 1–6) into a complete, production-oriented SaaS application shell with:

- A persistent, full-height, independently scrollable **7-group SaaS sidebar** (`Overview`, `Email Workspace`, `AI Tools`, `Productivity`, `Integrations`, `Insights`, `Account`).
- A stationary **top navbar** featuring mobile/desktop sidebar controls, live route breadcrumbs, `⌘K`/`Ctrl+K` global workspace search, Help & Support shortcut, API-backed Notifications panel, Light/Dark theme synchronization, and the authenticated User Menu.
- An **API-backed Dashboard** driven by real PostgreSQL user, profile, preference, and `AccountAuditLog` data via `/api/v1/dashboard/*` with zero fabricated counts or placeholder activity.
- Structured, modular pages for **all major application modules** mapped directly to the 20-phase roadmap, preserving Phase 6 profile/onboarding/settings flows intact.
- An **environment-controlled Demo Account & Demo Login flow** (`seed_demo_account` management command, `GET /api/v1/auth/demo-config/`, and LoginPage "Login with Demo Account" button) that authenticates strictly through `POST /api/v1/auth/login/` using Argon2id password verification and HttpOnly JWT cookies—never bypassing authentication and disabled by default in production.

---

## 2. Preserved Foundations (Phases 1–6)

- **JavaScript-only frontend:** Zero `.ts` or `.tsx` files in `src/`.
- **Authentication:** Reuses Phase 5 HttpOnly JWT cookie authentication (`CookieJWTAuthentication`), refresh rotation, CSRF protection, and `AuthContext` without duplication.
- **User Management & RBAC:** Reuses Phase 6 `UserProfile`, `UserPreferences`, `AccountAuditLog`, `UserProfileContext`, `OnboardingWizardPage`, `ProfileOverviewPage`, `ProfileEditPage`, and all 6 nested `/app/settings/*` views.
- **Zero unnecessary database migrations:** Phase 7 backend endpoints aggregate existing Phase 5/6 PostgreSQL tables cleanly without schema churn.

---

## 3. Demo Account Architecture & Security

1. **Idempotent Seeding:** `python manage.py seed_demo_account` reads `DEMO_ACCOUNT_EMAIL`, `DEMO_ACCOUNT_PASSWORD`, and `DEMO_ACCOUNT_FULL_NAME` from environment variables (or CLI flags), stores the password via Django's Argon2id `set_password()`, marks the account verified and `onboarding_completed=True`, and refuses to execute when `DEMO_LOGIN_ENABLED=False` unless `--force` is passed.
2. **Environment Gating:**
   - `backend/config/settings/base.py` & `production.py` default `DEMO_LOGIN_ENABLED = False`.
   - `backend/config/settings/development.py` defaults `DEMO_LOGIN_ENABLED = True` while still requiring explicit `DEMO_ACCOUNT_EMAIL` and `DEMO_ACCOUNT_PASSWORD` in `backend/.env` (zero hardcoded credentials in source code).
   - `GET /api/v1/auth/demo-config/` returns `{ enabled: false }` whenever disabled or unconfigured.
3. **Real Login Flow:** Clicking **Login with Demo Account** on `/login` invokes `authService.login()` (`POST /api/v1/auth/login/`), issues real HttpOnly JWT cookies, updates `AuthContext`, and redirects to `/app/dashboard`.

---

## 4. Related Documentation

- [`07-frontend/FRONTEND_ARCHITECTURE.md`](./07-frontend/FRONTEND_ARCHITECTURE.md)
- [`07-frontend/ROUTING_AND_NAVIGATION.md`](./07-frontend/ROUTING_AND_NAVIGATION.md)
- [`07-frontend/DASHBOARD_DESIGN.md`](./07-frontend/DASHBOARD_DESIGN.md)
- [`07-frontend/COMPONENT_STRUCTURE.md`](./07-frontend/COMPONENT_STRUCTURE.md)
- [`07-frontend/RESPONSIVE_DESIGN.md`](./07-frontend/RESPONSIVE_DESIGN.md)
- [`05-api/DASHBOARD_API.md`](./05-api/DASHBOARD_API.md)
