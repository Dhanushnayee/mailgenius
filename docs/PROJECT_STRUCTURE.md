# MailGenius AI — Actual vs. Planned Project Structure

**Last Updated:** 2026-12-04 (Phase 02)  
**Target Long-Term Blueprint (Phase 1):** [`02-architecture/PROJECT_STRUCTURE.md`](./02-architecture/PROJECT_STRUCTURE.md)

> **Adaptation Note:** Because the pre-existing workspace already mounted its working Vite + React + Tailwind CSS v4 frontend at the repository root (`/`) with port `3000` preview tooling, the frontend remains at `/` rather than creating a duplicate `frontend/` folder. The Django backend lives cleanly beside it in `/backend/`.

---

## 1. Currently Implemented Directory Tree (Phase 2)

Only directories with actual Phase 2 files were created (no empty placeholder app modules):

```text
/                                        [IMPLEMENTED] Repository & Vite Frontend Root
├── .env.example                         [IMPLEMENTED] Root/frontend safe env template
├── .gitignore                           [IMPLEMENTED] Frontend, backend, env, IDE & OS ignores
├── .prettierignore                      [IMPLEMENTED] Prettier ignore patterns
├── .prettierrc                          [IMPLEMENTED] Prettier formatting rules
├── DEVELOPMENT.md                       [IMPLEMENTED] Cross-platform setup & troubleshooting guide
├── README.md                            [IMPLEMENTED] Project overview & quickstart
├── bun.lock                             [IMPLEMENTED] Preserved frontend lockfile
├── eslint.config.js                     [IMPLEMENTED] ESLint 9 flat config (JS/JSX only)
├── index.html                           [IMPLEMENTED] HTML entry loading /src/main.jsx
├── metadata.json                        [IMPLEMENTED] Platform app metadata
├── package.json                         [IMPLEMENTED] Frontend manifest & scripts
├── vercel.json                          [IMPLEMENTED] Vercel SPA rewrite & security headers
├── vite.config.js                       [IMPLEMENTED] Vite + React + Tailwind v4 JS config
│
├── src/                                 [IMPLEMENTED] Pure JavaScript React source (.js/.jsx)
│   ├── App.jsx                          [IMPLEMENTED] Wires QueryClientProvider + RouterProvider
│   ├── main.jsx                         [IMPLEMENTED] React 19 createRoot entry point
│   ├── app/
│   │   ├── queryClient.js               [IMPLEMENTED] TanStack Query client defaults
│   │   └── router.jsx                   [IMPLEMENTED] React Router foundation (/, /roadmap, *)
│   ├── components/
│   │   └── RootLayout.jsx               [IMPLEMENTED] Minimal Phase 2 shell layout
│   ├── pages/
│   │   ├── HomePage.jsx                 [IMPLEMENTED] Development-ready welcome page
│   │   ├── RoadmapPage.jsx              [IMPLEMENTED] Initial milestone overview
│   │   └── NotFoundPage.jsx             [IMPLEMENTED] 404 route fallback
│   ├── services/
│   │   ├── apiClient.js                 [IMPLEMENTED] Centralized Axios instance & error normalizer
│   │   └── healthService.js             [IMPLEMENTED] Real GET /health/ request helper
│   ├── styles/
│   │   └── index.css                    [IMPLEMENTED] Tailwind CSS v4 (@import 'tailwindcss')
│   └── utils/
│       └── env.js                       [IMPLEMENTED] Safe frontend env accessor helpers
│
├── backend/                             [IMPLEMENTED] Python 3.11 / Django 5.2 / DRF backend
│   ├── .env.example                     [IMPLEMENTED] Safe Django env template
│   ├── .venv/                           [LOCAL / GITIGNORED] Bootstrapped Python virtualenv
│   ├── manage.py                        [IMPLEMENTED] Django CLI loading backend/.env
│   ├── pyproject.toml                   [IMPLEMENTED] Ruff linting & formatting rules
│   ├── render.yaml                      [IMPLEMENTED] Render deployment blueprint foundation
│   ├── apps/
│   │   └── __init__.py                  [IMPLEMENTED] Namespace for Phase 3+ domain apps
│   ├── config/
│   │   ├── __init__.py                  [IMPLEMENTED]
│   │   ├── asgi.py                      [IMPLEMENTED] ASGI entrypoint
│   │   ├── urls.py                      [IMPLEMENTED] Mounts /health/ and /api/v1/health/
│   │   ├── wsgi.py                      [IMPLEMENTED] WSGI entrypoint
│   │   └── settings/
│   │       ├── __init__.py              [IMPLEMENTED]
│   │       ├── base.py                  [IMPLEMENTED] Shared settings, PostgreSQL, DRF, CORS
│   │       ├── development.py           [IMPLEMENTED] Local dev overrides (ports 5173 & 3000)
│   │       └── production.py            [IMPLEMENTED] Strict prod validation, WhiteNoise, HSTS
│   ├── core/
│   │   ├── __init__.py                  [IMPLEMENTED]
│   │   ├── env.py                       [IMPLEMENTED] Typed env helpers & PostgreSQL URL parser
│   │   └── views.py                     [IMPLEMENTED] Real GET /health/ endpoint
│   └── requirements/
│       ├── base.txt                     [IMPLEMENTED] Pinned core runtime packages
│       ├── development.txt              [IMPLEMENTED] Extends base.txt + ruff
│       └── production.txt               [IMPLEMENTED] Extends base.txt + gunicorn + whitenoise
│
└── docs/                                [IMPLEMENTED] Phase 1 (21 docs) + Phase 2 (4 docs)
    ├── README.md
    ├── EXISTING_PROJECT_AUDIT.md
    ├── PHASE_STATUS.md
    ├── PHASE_2_SETUP.md
    ├── DEVELOPMENT_ENVIRONMENT.md
    ├── DEPENDENCY_INVENTORY.md
    ├── PROJECT_STRUCTURE.md
    ├── ASSUMPTIONS_AND_DECISIONS.md
    ├── KNOWN_LIMITATIONS.md
    ├── 01-product/
    ├── 02-architecture/
    ├── 03-design/
    ├── 04-database/
    ├── 05-api/
    ├── 06-security/
    ├── 07-workflows/
    ├── 08-testing/
    └── 09-roadmap/
```

---

## 2. Superseded Files Removed During Phase 2 JavaScript Migration

To strictly enforce JavaScript-only (`.js` / `.jsx`) and avoid duplicate entry points, the following empty starter files were replaced:
- `vite.config.ts` → replaced by `vite.config.js`
- `tsconfig.json` → removed (`lint` now runs `eslint .`)
- `src/main.tsx` → replaced by `src/main.jsx`
- `src/App.tsx` → replaced by `src/App.jsx`
- `src/index.css` → moved to `src/styles/index.css`

---

## 3. Planned Directories (Intentionally NOT Created Yet)

Created progressively as each roadmap phase begins:

| Directory | Status | Target Phase |
|---|---|---|
| `public/` | `[PLANNED]` | Phase 04 (favicons & static public assets) |
| `src/features/` | `[PLANNED]` | Phases 05–19 (auth, workspace, AI studio, Gmail, docs, automation, admin) |
| `src/hooks/` | `[PLANNED]` | Phases 04–17 (shared React hooks: `useAuth`, `useAutosave`, `useSpeechRecognition`) |
| `src/context/` | `[PLANNED]` | Phases 04–05 (`ThemeContext`, `SidebarContext`, `AuthContext`) |
| `src/layouts/` | `[PLANNED]` | Phase 04 (`PublicLayout`, `AuthLayout`, `OnboardingLayout`, `AppShell`, `AdminShell`) |
| `src/components/ui/` | `[PLANNED]` | Phase 04 (11 design system primitives) |
| `backend/apps/accounts/` | `[PLANNED]` | Phase 03 |
| `backend/apps/audit/` | `[PLANNED]` | Phase 03 |
| `backend/apps/authentication/` | `[PLANNED]` | Phase 05 |
| `backend/apps/emails/` | `[PLANNED]` | Phase 08 |
| `backend/apps/ai_engine/` | `[PLANNED]` | Phase 09 |
| `backend/apps/templates_library/` | `[PLANNED]` | Phase 13 |
| `backend/apps/gmail_integration/` | `[PLANNED]` | Phase 14 |
| `backend/apps/documents/` | `[PLANNED]` | Phase 17 |
| `backend/apps/automation/` | `[PLANNED]` | Phase 18 |
| `backend/apps/analytics/`, `subscriptions/`, `notifications/`, `administration/` | `[PLANNED]` | Phase 19 |
| `backend/tests/` & `src/__tests__/` | `[PLANNED]` | Phases 03–20 |
| `docker-compose.yml` | `[PLANNED]` | Optional local multi-container helper (Phase 03/18) |
