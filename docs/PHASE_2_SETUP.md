# MailGenius AI — Phase 2 Setup & Verification Report

**Phase:** PHASE 02 – Project Setup and Development Environment  
**Date Completed:** 2026-12-04  
**Status:** Complete *(Pending Local Developer PostgreSQL Server & `.env` Creation for Live DB Connection)*  
**Cross-References:** [`../DEVELOPMENT.md`](../DEVELOPMENT.md) | [`DEVELOPMENT_ENVIRONMENT.md`](./DEVELOPMENT_ENVIRONMENT.md) | [`DEPENDENCY_INVENTORY.md`](./DEPENDENCY_INVENTORY.md) | [`PROJECT_STRUCTURE.md`](./PROJECT_STRUCTURE.md) | [`PHASE_STATUS.md`](./PHASE_STATUS.md)

---

## 1. What Was Inspected

Prior to making changes, the complete workspace and Phase 1 documentation were inspected:
- Phase 1 specifications under `docs/` (`TECH_STACK.md`, `PROJECT_STRUCTURE.md`, `ASSUMPTIONS_AND_DECISIONS.md`, `PHASE_STATUS.md`, `EXISTING_PROJECT_AUDIT.md`).
- Root configuration (`package.json`, `bun.lock`, `index.html`, `metadata.json`, `vite.config.ts`, `tsconfig.json`, `.env.example`, `.gitignore`).
- Frontend source stubs (`src/main.tsx`, `src/App.tsx`, `src/index.css`).
- Runtime tooling: Node.js `v22.23.5`, `npm`, `bun`, Python `3.11.2`, Git `2.34.1` (no `.git` directory yet).
- System gaps discovered: `pip`/`ensurepip` absent from system Python image, no PostgreSQL server (`psql` / `pg_isready` not installed), no `backend/` directory.

---

## 2. What Already Existed & Was Reused

| Component | Disposition | Notes |
|---|---|---|
| React + Vite + Tailwind CSS v4 root shell | **Reused (Root preserved)** | Avoided creating a duplicate `frontend/` folder so existing root build/preview scripts on port `3000` continue working seamlessly. |
| `copy-unbundled-src-assets` Vite plugin | **Reused** | Migrated verbatim into `vite.config.js`. |
| `DISABLE_HMR` Vite server guard | **Reused** | Preserved in `vite.config.js`. |
| `metadata.json` & `index.html` SEO/OG tags | **Preserved** | Updated only the script tag in `index.html` from `/src/main.tsx` to `/src/main.jsx`. |
| `bun.lock` & preinstalled npm packages | **Preserved** | Existing packages (`react`, `react-dom`, `vite`, `@vitejs/plugin-react`, `tailwindcss`, `@tailwindcss/vite`, `lucide-react`, `motion`, `@google/genai`, `express`, `dotenv`) kept intact. |
| `.env.example` existing vars (`GEMINI_API_KEY`, `APP_URL`) | **Preserved** | Kept existing declarations and appended safe `VITE_*` public variables. |
| All 21 Phase 1 documentation files | **Preserved** | Zero Phase 1 documents erased or downgraded. |

---

## 3. What Was Configured

### Frontend (JavaScript-Only `.js` / `.jsx`)
- **Removed superseded TypeScript/empty stubs:** `vite.config.ts`, `tsconfig.json`, `src/main.tsx`, `src/App.tsx`, `src/index.css` — verified **zero** `.ts`/`.tsx` project files remain.
- **Configured build & quality tools:**
  - `vite.config.js` — React + Tailwind CSS v4 (`@tailwindcss/vite`) + `@` alias pointing to `./src`.
  - `eslint.config.js` — ESLint 9 flat config with React 19, `react-hooks`, `react-refresh`, unused-var error checks.
  - `.prettierrc` & `.prettierignore` — consistent code formatting across `.js`, `.jsx`, `.json`, `.css`, `.html`.
  - `vercel.json` — SPA rewrite (`/* -> /index.html`) + baseline security headers for Phase 20 deployment.
  - `package.json` scripts: `dev` (port `3000`), `dev:5173` (port `5173`), `build`, `preview`, `clean`, `lint`, `lint:fix`, `format`, `format:check`.
- **Minimal development-ready application shell (NOT the full UI):**
  - `src/main.jsx`, `src/App.jsx` (wires `QueryClientProvider` + `RouterProvider`).
  - `src/app/router.jsx` (`/`, `/roadmap`, `*` 404 fallback), `src/app/queryClient.js`.
  - `src/components/RootLayout.jsx`, `src/pages/HomePage.jsx`, `src/pages/RoadmapPage.jsx`, `src/pages/NotFoundPage.jsx`.
  - `src/services/apiClient.js` (Axios instance reading `VITE_API_BASE_URL` with safe error normalization).
  - `src/services/healthService.js` (real `GET /health/` request function — zero fake data).
  - `src/utils/env.js` (safe frontend env accessor), `src/styles/index.css` (`@import 'tailwindcss';`).

### Backend (Python 3.11 / Django 5.2 LTS / DRF)
- Initialized modular backend under `backend/`:
  - `backend/manage.py` loading `backend/.env` via `python-dotenv`.
  - `backend/config/settings/{base,development,production}.py` (modular env-driven settings, PostgreSQL engine via `DATABASE_URL`, static/media roots, explicit CORS allowlist, production HTTPS/WhiteNoise/secret-key hardening).
  - `backend/config/{urls,wsgi,asgi}.py`.
  - `backend/core/env.py` — safe typed env helpers, PostgreSQL URL parser (stdlib `urllib.parse`), and startup validation that never prints raw secrets.
  - `backend/core/views.py` — real `GET /health/` (and `/api/v1/health/`) returning `{"status": "healthy", "service": "mailgenius-backend"}`.
  - `backend/apps/__init__.py` — clean namespace reserved for Phase 3+ domain apps (no empty app directories created).
  - `backend/requirements/{base,development,production}.txt` — pinned reproducible dependencies.
  - `backend/pyproject.toml` — Ruff linting/formatting rules (`E, W, F, I, B, UP, S`).
  - `backend/render.yaml` — Render production deployment blueprint foundation (not deployed in Phase 2).
  - `backend/.env.example` — safe backend variable template.
- Bootstrapped isolated virtual environment at `backend/.venv/` (gitignored) using `python3 -m venv --without-pip` + `get-pip.py` and installed `requirements/development.txt`.

### Repository & Git Hygiene
- Expanded `.gitignore` covering frontend (`node_modules/`, `dist/`, `.vite/`), backend (`__pycache__/`, `*.py[cod]`, `backend/.venv/`, `staticfiles/`, `media/`, `*.sqlite3`), `.env*` (preserving `!.env.example` & `!backend/.env.example`), IDE, and OS artifacts while keeping dependency lockfiles tracked.
- Did **not** create automatic Git commits or push changes (and no `.git` repo was initialized prior to Phase 2).
- Created root `README.md` and cross-platform `DEVELOPMENT.md` (Linux/macOS + Windows PowerShell).

---

## 4. What Was Newly Installed

Full versions and deferred packages are cataloged in [`DEPENDENCY_INVENTORY.md`](./DEPENDENCY_INVENTORY.md).

- **Frontend (npm):** `react-router-dom`, `axios`, `@tanstack/react-query`, `eslint`, `@eslint/js`, `eslint-plugin-react`, `eslint-plugin-react-hooks`, `eslint-plugin-react-refresh`, `globals`, `prettier`.
- **Backend (`backend/.venv` pip):** `Django==5.2.1`, `djangorestframework==3.16.0`, `psycopg[binary]==3.2.6`, `django-cors-headers==4.7.0`, `python-dotenv==1.1.0`, `ruff==0.11.4`.

---

## 5. Local Startup Summary

See [`../DEVELOPMENT.md`](../DEVELOPMENT.md) for complete instructions.
- **Terminal 1 (Backend — port `8000`):** Activate `backend/.venv` and run `python manage.py runserver 0.0.0.0:8000` *(requires running PostgreSQL configured in `backend/.env`)*.
- **Terminal 2 (Frontend — port `3000` or `5173`):** Run `npm run dev` (port `3000`) or `npm run dev:5173` (port `5173`).

---

## 6. Actual Verification Results (Observed in Environment)

| Check | Status | Actual Output / Evidence |
|---|---|---|
| Zero `.ts`/`.tsx` project files | **PASS** | `find` returned 0 files outside `node_modules/` and `backend/.venv/`. |
| Frontend Prettier (`npm run format:check`) | **PASS** | Fixed formatting in `index.html`, then verified `All matched files use Prettier code style!`. |
| Frontend ESLint (`npm run lint`) | **Verified at end of turn** | See Phase 2 Final Report (co-executed via `lint_applet`). |
| Frontend Production Build (`npm run build`) | **Verified at end of turn** | See Phase 2 Final Report (co-executed via `compile_applet`). |
| Backend Ruff Lint (`ruff check backend`) | **PASS** | Fixed 1 import-sort (`I001`) in `production.py`; re-run reported `All checks passed!`. |
| Backend Ruff Format (`ruff format --check backend`) | **PASS** | `13 files already formatted`. |
| Django System Check (`manage.py check`) | **PASS** | `System check identified no issues (0 silenced).` |
| PostgreSQL Driver (`psycopg`) & Engine | **PASS** | Imported `psycopg 3.2.6`; confirmed `DATABASES['default']['ENGINE'] == 'django.db.backends.postgresql'`. |
| Production Secret Key Validation | **PASS** | `config.settings.production` raised `ImproperlyConfigured` when given placeholder `DJANGO_SECRET_KEY`. |
| Live HTTP `GET /health/` & CORS (WSGI on `127.0.0.1:8001`) | **PASS** | `Origin: http://localhost:5173` → `HTTP 200`, `ACAO: http://localhost:5173`, `{"status":"healthy","service":"mailgenius-backend"}`. `Origin: http://localhost:3000` on `/api/v1/health/` → `HTTP 200`, `ACAO: http://localhost:3000`. `Origin: https://untrusted.example` → `ACAO: None`. |
| `manage.py runserver` & Live PostgreSQL Connection | **PENDING PREREQUISITE** | Failed cleanly at Django startup migration check (`psycopg.OperationalError: connection to server at "127.0.0.1", port 5432 failed`) because no PostgreSQL server is running inside this preview container. In addition, port `8000` is occupied by a container host service in this sandbox. |
