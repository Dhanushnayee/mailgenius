# MailGenius AI — Existing Project Audit Report

**Audit Date:** 2026-12-04  
**Phase:** Phase 01 — Product Requirements and Complete Architecture  
**Auditor Role:** Principal Full-Stack Engineer & Senior Product Architect  
**Scope:** Complete read-only inspection of the workspace prior to documentation creation.

---

## 1. Executive Summary

The workspace is a **fresh, empty starter template** scaffolded with React 19, Vite 8, Tailwind CSS v4, and TypeScript 7. No MailGenius AI product features, backend services, database schemas, authentication flows, Gmail integrations, AI calls, or test suites exist yet.

One critical architectural divergence exists between the starter template and the intended MailGenius AI target stack specified in Phase 1: the workspace is configured for **TypeScript + Node.js/Express + `@google/genai` (JS SDK)**, whereas the target Phase 1 stack specifies **React + JavaScript (non-TypeScript) + Python/Django/DRF + PostgreSQL + Celery/Redis + `google-genai` (Python SDK)**. Per preservation rules, no existing files or dependencies were deleted or silently replaced; the divergence is formally documented here and in [`02-architecture/TECH_STACK.md`](./02-architecture/TECH_STACK.md) and [`ASSUMPTIONS_AND_DECISIONS.md`](./ASSUMPTIONS_AND_DECISIONS.md).

---

## 2. Runtime Environment Inspection

| Runtime / Tool | Observed Status | Version / Details |
|----------------|-----------------|-------------------|
| Node.js | Available | `v22.23.5` |
| Python 3 | Available | `Python 3.11.2` |
| Git Repository | Not initialized | No `.git` directory found (`fatal: not a git repository`) |
| Lockfile | Present | `bun.lock` (68,434 bytes) |
| Node Modules | Installed | `/node_modules` directory present |
| Dev Server Port | Configured | Port `3000`, host `0.0.0.0` (`vite --port=3000 --host=0.0.0.0`) |

---

## 3. Complete Root & Subdirectory File Inventory

### Pre-Existing Files Inspected

| Path | Type | Size / Lines | Status | Summary of Contents |
|------|------|--------------|--------|---------------------|
| `/.env.example` | Config template | 10 lines | Preserved | Declares `GEMINI_API_KEY` and `APP_URL` placeholders (no secrets). |
| `/.gitignore` | Git ignore | 9 lines | Preserved | Ignores `node_modules/`, `build/`, `dist/`, `coverage/`, `.DS_Store`, `*.log`, `.env*` (except `!.env.example`). |
| `/bun.lock` | Lockfile | 68,434 bytes | Preserved | Dependency lockfile for installed npm packages. |
| `/index.html` | HTML entry | 18 lines | Updated (metadata only) | Standard HTML5 root mounting `#root` and `/src/main.tsx`. Default placeholder title/meta synced to MailGenius AI. |
| `/metadata.json` | Platform manifest | 6 lines | Updated (metadata only) | Applet metadata (`name`, `description`, `requestFramePermissions: []`, `majorCapabilities: ["MAJOR_CAPABILITY_SERVER_SIDE_GEMINI_API"]`). |
| `/package.json` | Node manifest | 37 lines | Preserved | Declares scripts (`dev`, `build`, `preview`, `clean`, `lint`) and dependencies listed in Section 4. |
| `/tsconfig.json` | TypeScript config | 27 lines | Preserved | `target: ES2022`, `module: ESNext`, `moduleResolution: bundler`, `jsx: react-jsx`, path alias `@/* -> ./*`. |
| `/vite.config.ts` | Build config | 49 lines | Preserved | Registers `@vitejs/plugin-react`, `@tailwindcss/vite`, a `copy-unbundled-src-assets` build plugin, `@` alias, and `DISABLE_HMR` toggle. |
| `/src/main.tsx` | React entry | 5 lines | Preserved | Mounts `<App />` via `react-dom/client` `createRoot` and imports `./index.css`. |
| `/src/App.tsx` | Root component | 9 lines | Preserved | Minimal placeholder: `export default function App() { return <div></div>; }`. |
| `/src/index.css` | Global stylesheet | 2 lines | Preserved | Single line: `@import "tailwindcss";`. |

### Directories Absent Prior to Phase 1

- No `/backend` or Django project directory.
- No `/frontend` dedicated subdirectory (Vite root is currently `/`).
- No `/src/components`, `/src/pages`, `/src/services`, `/src/hooks`, `/src/context`, or `/src/assets`.
- No `/docs` directory (created in Phase 1).
- No `/tests`, `/e2e`, or CI/CD workflows (`.github/`).
- No Docker, `render.yaml`, `vercel.json`, or infrastructure-as-code files.

---

## 4. Installed Dependencies Inspection (`package.json`)

### Production Dependencies

| Package | Version Spec | Relevance to Target Stack |
|---------|-------------|---------------------------|
| `react` | `^19.0.1` | Aligns with React frontend target. |
| `react-dom` | `^19.0.1` | Aligns with React frontend target. |
| `vite` | `^8.3.0` | Aligns with Vite build tool target. |
| `@vitejs/plugin-react` | `^6.1.1` | Aligns with Vite + React plugin target. |
| `tailwindcss` (dev) & `@tailwindcss/vite` | `^4.3.3` | Aligns with Tailwind CSS target (v4 CSS-first architecture). |
| `lucide-react` | `^0.546.0` | Aligns with Lucide React icon library target. |
| `motion` | `^12.23.24` | Preinstalled animation library; optional enhancement. |
| `@google/genai` | `^2.4.0` | Official JS/TS Gemini SDK (target backend uses Python `google-genai` SDK). |
| `express` | `^4.21.2` | Preinstalled Node HTTP server (target backend is Python/Django/DRF). |
| `dotenv` | `^17.2.3` | Preinstalled Node env loader (target backend uses `python-dotenv` / `django-environ`). |

### Development Dependencies

| Package | Version Spec | Notes |
|---------|-------------|-------|
| `typescript` | `^7.0.2` | Target frontend specifies JavaScript (not TypeScript); see ADR-002. |
| `tsx` | `^4.21.0` | TypeScript execution runner for Node scripts. |
| `@types/react`, `@types/react-dom`, `@types/node`, `@types/express` | See `package.json` | TypeScript type declarations. |
| `autoprefixer` | `^10.4.21` | CSS vendor prefixing (Tailwind v4 handles most prefixing natively). |
| `esbuild` | `^0.25.0` | Bundler utility. |

### Target Frontend Dependencies Not Yet Installed (Deferred to Phase 2+)

- `react-router-dom` (React Router)
- `axios`
- `@tanstack/react-query`
- `@tiptap/react`, `@tiptap/starter-kit`, and TipTap formatting extensions
- `recharts`

### Target Backend Dependencies Not Yet Installed (Deferred to Phase 2+)

- `django`, `djangorestframework`, `djangorestframework-simplejwt`, `django-cors-headers`, `django-environ`, `drf-spectacular`
- `psycopg[binary]`
- `google-genai`
- `google-api-python-client`, `google-auth`, `google-auth-oauthlib`, `google-auth-httplib2`
- `celery`, `redis`, `django-celery-beat`, `django-celery-results`
- `cryptography` (token encryption at rest), `pypdf` / `python-docx` / `python-magic` (document extraction & validation), `boto3` (S3-compatible storage)

---

## 5. Architectural Gap Classification

| Dimension | Category | Findings |
|-----------|----------|----------|
| **Frontend Build Shell** | **Fully Implemented (Minimal)** | Vite 8 + React 19 + Tailwind CSS v4 builds and serves cleanly on port 3000. |
| **Root Metadata (`metadata.json`, `index.html`)** | **Implemented (Updated in Phase 1)** | Updated from blank placeholders to identify `MailGenius AI`. |
| **Environment Template (`.env.example`)** | **Partially Implemented** | Defines `GEMINI_API_KEY` and `APP_URL`; missing Django, PostgreSQL, Redis, JWT, SMTP/OTP, OAuth, encryption, and storage variables (planned for Phase 2). |
| **Frontend Application UI & Routing** | **Missing / Not Implemented** | `src/App.tsx` renders an empty `<div></div>`. No router, theme system, layout shell, components, or pages exist. |
| **Backend Application** | **Missing / Not Implemented** | No Django project, no Express `server.ts`, no API endpoints. |
| **Database & Persistence** | **Missing / Not Implemented** | No PostgreSQL schema, ORM models, or migrations. |
| **Authentication & RBAC** | **Missing / Not Implemented** | No registration, login, OTP, JWT, session handling, or permissions. |
| **AI Engine (Gemini)** | **Missing / Not Implemented** | No Gemini client calls, prompt templates, or structured response schemas. |
| **Gmail OAuth & API Integration** | **Missing / Not Implemented** | No Google OAuth flow, encrypted token storage, or Gmail service calls. |
| **Document Processing & Voice** | **Missing / Not Implemented** | No upload handler, storage backend, text extractor, or Web Speech integration. |
| **Background Tasks & Automation** | **Missing / Not Implemented** | No Celery worker, beat scheduler, or Redis broker configured. |
| **Testing & CI/CD** | **Missing / Not Implemented** | No unit, integration, security, or E2E tests. `npm run lint` runs `tsc --noEmit` only (no ESLint/Pytest configured yet). |
| **Git Repository** | **Missing / Not Initialized** | Workspace has `.gitignore` but no `.git` metadata. |
| **Deployment Configuration** | **Missing / Not Implemented** | No `vercel.json`, `render.yaml`, or Dockerfile. |
| **Broken Functionality** | **None Observed** | No broken source files detected in the empty starter template. |

---

## 6. Reusable Assets

1. **Vite + Tailwind CSS v4 toolchain** (`vite.config.ts`, `src/index.css`) — modern, fast frontend bundler ready for reuse in Phase 2/4.
2. **React 19 + Lucide React** — already installed and directly matching the target stack.
3. **`.gitignore` baseline** — safely ignores `.env*` secrets, build outputs, and `node_modules`.
4. **`.env.example` secret pattern** — clean template preserving separation between secrets and committed code.
5. **`copy-unbundled-src-assets` Vite plugin** — ensures static assets under `src/assets` resolve in production builds.

---

## 7. Preservation Compliance Checklist

- [x] No existing working files deleted.
- [x] Existing starter project not replaced or rewritten.
- [x] `src/App.tsx`, `src/main.tsx`, `src/index.css` preserved untouched.
- [x] `package.json`, `bun.lock`, `tsconfig.json`, `vite.config.ts` preserved untouched.
- [x] `.env.example` and `.gitignore` preserved untouched.
- [x] No actual credentials inspected or written into documentation.
- [x] No second frontend or backend created.
- [x] No future-phase features implemented.
