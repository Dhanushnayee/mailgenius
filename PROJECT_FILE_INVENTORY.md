# MailGenius AI — Complete Project File Inventory

**Audit Date:** 2026-12-16
**Repository Totals:**
- **Frontend (`src/`):** 393 files (`.js` / `.jsx` / `.css` — 0 `.ts` / `.tsx` files)
- **Backend (`backend/`, excluding `__pycache__`):** 290 files (284 `.py` files + 3 `requirements/*.txt` + `.env.example`, `pyproject.toml`, `render.yaml`)
- **E2E (`e2e/`):** 1 file (`e2e/mailgenius.spec.js`)
- **Docs (`docs/`):** 40 existing phase & operations docs
- **Root Config & Guide Files:** 15 pre-existing files + 9 audit deliverable reports

---

## 1. Root Configuration & Entrypoints (`/`)

| File | Role |
|---|---|
| `.env.example` | Frontend Vite & root environment template (`VITE_API_BASE_URL`, `VITE_APP_NAME`, `VITE_BASE_PATH`) |
| `.gitignore` | Ignores `node_modules/`, `dist/`, `.env*`, Python `__pycache__/`, `staticfiles/`, `media/` |
| `.prettierignore` / `.prettierrc` | Code formatting rules for `.js`/`.jsx` frontend |
| `DEVELOPMENT.md` | Local development setup guide |
| `README.md` | Project overview and phase roadmap |
| `bun.lock` / `package.json` | React 19, Vite 8, Tailwind CSS v4, TipTap 3, Axios, React Query 5, React Router 7, DOMPurify, Vitest, Playwright |
| `eslint.config.js` | ESLint 9 flat config for React + hooks + Vitest |
| `index.html` | Root HTML entrypoint with CSP/meta tags and theme preload hook |
| `metadata.json` | App metadata manifest (`MailGenius AI`) |
| `playwright.config.js` | Playwright E2E test configuration targeting `http://127.0.0.1:4173` |
| `render.yaml` | Optional single-domain Render blueprint (updated `PYTHON_VERSION: "3.11.11"`, deduplicated `startCommand`) |
| `vercel.json` | Optional Vercel static SPA rewrite rules |
| `vite.config.js` | Vite build, `@` -> `/src` alias, manual vendor/feature chunks, Vitest jsdom config |
| `e2e/mailgenius.spec.js` | Playwright smoke & auth E2E scenarios |
| `.github/workflows/ci.yml` | GitHub Actions frontend lint/test/build + backend PostgreSQL test workflow |
| `.github/workflows/deploy-pages.yml` | GitHub Pages build/deploy workflow targeting `https://mailgenius-backend-yt8a.onrender.com/api/v1` |

---

## 2. Backend File Structure (`backend/`)

### 2.1 Core & Config

| Directory / File | Count / Contents |
|---|---|
| `backend/manage.py` | Django CLI entrypoint |
| `backend/pyproject.toml` | Ruff / Python lint configuration |
| `backend/render.yaml` | Two-service Render backend (`mailgenius-backend`) + worker (`mailgenius-automation-worker`) blueprint *(updated in audit)* |
| `backend/requirements/` | `base.txt`, `development.txt`, `production.txt` |
| `backend/config/` | `settings/{__init__,base,development,production}.py`, `urls.py`, `api_v1_urls.py`, `wsgi.py`, `asgi.py`, `celery.py` |
| `backend/core/` | `env.py`, `exceptions.py`, `logging.py`, `middleware.py`, `pagination.py`, `responses.py`, `spa.py`, `spa_utils.py`, `validators.py`, `views.py`, `tests_pure_phase20.py` |

### 2.2 Domain Apps (`backend/apps/`)

| App | Files | Migrations (leaves = 1 each) | Pure & Django Test Modules | Primary Responsibility |
|---|---|---|---|---|
| `accounts` | 51 | `0001` .. `0012_remove_billing_notifications.py` | `test_auth.py`, `test_phase6.py`, `test_demo_production_pure.py`, `test_resend_otp_pure.py`, `test_security_fixes_pure.py`, `tests.py` | Custom `User` (UUID PK), `UserProfile`, `UserPreferences`, `EmailOTP`, `PasswordResetToken`, `LoginSession`, `SecurityAuditLog`, Demo Login, Cookie JWT Auth |
| `workspace` | 6 | *(uses `accounts`/`emails`/`automation`)* | `tests.py` | Dashboard overview, activity feed, productivity score, getting-started checklist, role-aware nav, notifications |
| `emails` | 28 | `0001` .. `0003_phase16_draft_sent_status.py` | `tests.py`, `tests_phase13.py`, `tests_pure_phase13.py` | Email drafts, attachments, sanitized HTML/plain storage, templates, draft version snapshots, search, history |
| `ai_engine` | 49 | `0001` .. `0004_aiemailintelligencerecord.py` | *(tested via phase 9-12 & service guards)* | Google GenAI (`google-genai==1.20.0`) Gemini 4 provider, prompt registry, generator, writing tools (rewrite/grammar/tone/shorten/expand/improve), smart reply, summarize, translate, subject generator, usage tracking |
| `integrations` | 21 | `0001` .. `0003_phase16_gmail_send_oauth_mode.py` | `tests.py`, `tests_pure_phase14.py` | Google OAuth 2.0 flow, `GoogleOAuthState`, Fernet-encrypted `GoogleAccountConnection` refresh tokens, incremental Gmail scope elevation |
| `gmail` | 32 | `0001` .. `0002_phase16_gmail_sending_and_attachments.py` | `tests.py`, `tests_phase16.py`, `tests_pure_phase15.py`, `tests_pure_phase16.py` | Read-only Gmail inbox/threads/drafts sync, selective query sync, MIME builder, magic-byte attachment security, idempotent `GmailSendAttempt` sending |
| `document_ai` | 27 | `0001_initial.py` | `tests_phase17.py`, `tests_pure_phase17.py` | Resume parsing & ATS estimation, Document PDF/DOCX extraction + chunked QA, Voice-to-Email audio validation & draft generation |
| `automation` | 29 | `0001` .. `0002_phase19_notification_delivery_and_archive.py` | `tests_phase18.py`, `tests_pure_phase18.py` | Scheduled email sends (DST/timezone-aware), follow-up trackers, rules engine, in-app & email `Notification`, `run_automation_worker` command |
| `analytics` | 14 | *(aggregates across models)* | `tests_phase19.py` | User analytics overview/email/AI/productivity/automation + CSV export; Admin platform KPIs, user directory, suspend/reactivate/role updates, audit logs, system health |

> **Removed Billing Artifacts Verified Absent:** `backend/apps/billing` does not exist; `billing_notifications` and `admin_billing_notifications` have zero remaining occurrences in active source code.

---

## 3. Frontend File Structure (`src/` — 393 files)

| Subdirectory / Entry | File Count | Contents & Role |
|---|---|---|
| `src/main.jsx`, `src/App.jsx` | 2 | React 19 root mount (`QueryClientProvider`, `ThemeProvider`, `ToastProvider`, `AuthProvider`, `UserProfileProvider`, `SidebarProvider`, `RouterProvider`) |
| `src/app/` | 3 | `router.jsx` (all public, `/app/*`, `/settings/*`, `/admin/*` routes + lazy `lazyWithRetry`), `navigation.js` (7-section nav & command palette config), `queryClient.js` |
| `src/styles/` | 5 | Tailwind CSS v4 tokens, design themes (`light`/`dark`), TipTap & scrollbar styling |
| `src/context/` | 6 | `AuthContext.jsx` (in-memory user, Cookie JWT + CSRF bootstrap, race-condition guard), `UserProfileContext.jsx`, `ThemeContext.jsx`, `ToastContext.jsx`, `SidebarContext.jsx`, `contexts.js` |
| `src/services/` | 29 | `apiClient.js` (Axios `withCredentials: true`, single-flight `/auth/refresh/` interceptor, CSRF header injection) + domain services (`auth`, `profile`, `dashboard`, `email`, `emailTemplate`, `emailVersion`, `ai`, `gmail`, `googleIntegration`, `resume`, `documentAI`, `voiceEmail`, `scheduling`, `automation`, `analytics`, `admin`, `notification`, `health`, `navigation`, `search`) |
| `src/hooks/` | 41 | Domain React Query & state hooks (`useAuth`, `useDraftAutosave`, `useGmailSend`, `useGmailInbox`, `useGoogleConnection`, `useScheduling`, `useAnalytics`, `useAdminDashboard`, etc.) |
| `src/components/` | 211 | Modular UI primitives (`ui/`), layout shells (`layout/`), auth guards (`auth/`), email/TipTap editor (`email/`), Gmail UI (`gmail/`), AI tool panels (`ai/`), Document/Resume/Voice (`resume/`, `document/`, `voice/`), automation/analytics/admin (`scheduling/`, `automation/`, `analytics/`, `admin/`) |
| `src/pages/` | 61 | Public pages, auth flows (login, demo login, register, verify email, forgot/reset password), onboarding, workspace dashboard, compose/drafts/templates/history/search, Gmail inbox/threads/sent, AI toolkit, Resume/Document/Voice AI, Scheduled/Follow-ups/Automation, Analytics, Settings/Privacy, Admin Console |
| `src/constants/` | 10 | Route, AI tool, Gmail send limits, role/status, and navigation constants |
| `src/utils/` | 7 | `env.js` (with new `resolveBackendUrl`), `sanitizeEmailContent.js` (`DOMPurify`), `emailValidation.js`, `profileValidation.js`, `authErrors.js`, `cn.js` |
| `src/test/` | 18 | `setup.js`, `phase1.test.jsx`..`phase20.test.jsx`, `auth.test.jsx`, `auditFixes.test.jsx` |

### Verified Orphan / Legacy Exports Kept for Reference
These files are intact and exported cleanly without breaking builds or imports, though not wired into active `router.jsx` or runtime views:
- `src/services/healthService.js`
- `src/services/navigationService.js`
- `src/components/RootLayout.jsx`
- `src/hooks/useGmailAttachments.js`
- `src/hooks/useSendStatus.js`
- `src/pages/app/FeaturePlaceholderPage.jsx`
