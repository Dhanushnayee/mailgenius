# MailGenius AI — Dependency Inventory

**Last Updated:** 2026-12-04 (Phase 02)  
**Policy:** Install only packages required for the active phase. Pre-existing starter dependencies are preserved and explicitly labeled. Future-phase packages are documented separately below rather than installed prematurely.

---

## 1. Frontend Dependencies (`package.json`)

### 1.1 Active Phase 2 Runtime Dependencies

| Package | Version Spec | Resolved Version | Status | Purpose |
|---|---|---|---|---|
| `react` | `^19.0.1` | `19.3.1` | Pre-existing (reused) | Core UI component library |
| `react-dom` | `^19.0.1` | `19.3.1` | Pre-existing (reused) | DOM renderer (`createRoot`) |
| `react-router-dom` | `^7.5.0` | `7.18.7` | **Newly installed** | Client-side routing foundation |
| `axios` | `^1.8.4` | `1.22.0` | **Newly installed** | HTTP API client & response interceptor foundation |
| `@tanstack/react-query` | `^5.71.0` | `5.108.4` | **Newly installed** | Server-state caching & query client foundation |
| `lucide-react` | `^0.546.0` | `0.546.0` | Pre-existing (reused) | Standard UI icon library |

### 1.2 Active Phase 2 Build, Styling & Quality Tools

| Package | Version Spec | Resolved Version | Classification | Status | Purpose |
|---|---|---|---|---|---|
| `vite` | `^8.3.0` | `8.4.1` | Build tool *(in `dependencies` from starter)* | Pre-existing (reused) | Dev server & production bundler |
| `@vitejs/plugin-react` | `^6.1.1` | `6.3.1` | Build plugin *(in `dependencies` from starter)* | Pre-existing (reused) | React JSX transform & Fast Refresh |
| `tailwindcss` | `^4.3.3` | `4.3.5` | Dev (`devDependencies`) | Pre-existing (reused) | Tailwind CSS v4 core |
| `@tailwindcss/vite` | `^4.3.3` | `4.3.5` | Build plugin *(in `dependencies` from starter)* | Pre-existing (reused) | Official Tailwind v4 Vite plugin |
| `eslint` | `^9.23.0` | `9.39.5` | Dev (`devDependencies`) | **Newly installed** | JavaScript / JSX linting |
| `@eslint/js` | `^9.23.0` | — | Dev (`devDependencies`) | **Newly installed** | ESLint recommended JS ruleset |
| `eslint-plugin-react` | `^7.37.4` | — | Dev (`devDependencies`) | **Newly installed** | React JSX lint rules |
| `eslint-plugin-react-hooks` | `^5.2.0` | — | Dev (`devDependencies`) | **Newly installed** | Rules of Hooks validation |
| `eslint-plugin-react-refresh` | `^0.4.19` | — | Dev (`devDependencies`) | **Newly installed** | Fast Refresh boundary checks |
| `globals` | `^16.0.0` | — | Dev (`devDependencies`) | **Newly installed** | Browser/Node globals for ESLint flat config |
| `prettier` | `^3.5.3` | `3.10.2` | Dev (`devDependencies`) | **Newly installed** | Consistent code formatter |

### 1.3 Pre-Existing Starter Packages Preserved (Not Actively Used in Phase 2 JS Frontend)

Kept untouched per preservation rule (*"Never remove existing dependencies without justification"*). Removal can be explicitly scheduled once deployment moves solely to Vercel + Render:
- `@google/genai` (`^2.4.0`) — starter JS Gemini SDK (backend uses Python `google-genai` in Phase 9).
- `express` (`^4.21.2`), `dotenv` (`^17.2.3`) — starter Node server libraries (backend uses Python/Django).
- `motion` (`^12.23.24`) — optional animation library.
- `typescript` (`^7.0.2`), `tsx` (`^4.21.0`), `@types/node`, `@types/react`, `@types/react-dom`, `@types/express`, `autoprefixer`, `esbuild` — starter dev tooling (**unused**; project enforces JavaScript-only `.js`/`.jsx`).

---

## 2. Backend Dependencies (`backend/requirements/`)

Installed inside isolated `backend/.venv/` (Python `3.11.2`).

### 2.1 Core Runtime (`backend/requirements/base.txt`)

| Package | Pinned Version | Status | Purpose |
|---|---|---|---|
| `Django` | `5.2.1` | **Newly installed** | Core web framework (LTS, supports Python 3.10–3.13) |
| `djangorestframework` | `3.16.0` | **Newly installed** | REST API toolkit, views, serializers, permissions |
| `psycopg[binary]` | `3.2.6` | **Newly installed** | PostgreSQL v3 adapter (binary wheel includes libpq) |
| `django-cors-headers` | `4.7.0` | **Newly installed** | Configurable cross-origin resource sharing middleware |
| `python-dotenv` | `1.1.0` | **Newly installed** | Loads local `backend/.env` variables safely |

*Transitive dependencies installed automatically:* `asgiref==3.13.0`, `sqlparse==0.6.1`, `psycopg-binary==3.2.6`, `typing_extensions==4.16.0`.

### 2.2 Development Tools (`backend/requirements/development.txt`)

| Package | Pinned Version | Status | Purpose |
|---|---|---|---|
| `ruff` | `0.11.4` | **Newly installed** | Fast Python linter (PEP 8, imports, bugbear, security) & formatter |

### 2.3 Production Foundation (`backend/requirements/production.txt` — *Pinned, Not Installed Locally*)

| Package | Pinned Version | Status | Purpose |
|---|---|---|---|
| `gunicorn` | `23.0.0` | Documented / pinned | Production WSGI HTTP server for Render |
| `whitenoise` | `6.9.0` | Documented / pinned | Efficient static asset serving in production |

---

## 3. Intentionally Deferred Dependencies (Future Phases)

Do **not** install these until their corresponding roadmap phase begins:

| Layer | Package(s) | Planned Phase | Purpose |
|---|---|---|---|
| Frontend | `@tiptap/react`, `@tiptap/starter-kit`, TipTap extensions | Phase 08 | Rich-text email composer |
| Frontend | `dompurify` | Phase 08 / 15 | Client-side HTML sanitization defense-in-depth |
| Frontend | `recharts` | Phase 19 | Usage & admin analytics charts |
| Frontend | `vitest`, `@testing-library/react`, `msw`, `playwright`, `@axe-core/playwright` | Phase 04–20 | Automated unit, integration, A11y & E2E tests |
| Backend | `drf-spectacular` | Phase 03 | Auto-generated OpenAPI 3.1 / Swagger docs |
| Backend | `djangorestframework-simplejwt`, `argon2-cffi` | Phase 05 | JWT rotation & Argon2id password hashing |
| Backend | `nh3` (or `bleach`) | Phase 08 | Server-side HTML sanitization |
| Backend | `boto3`, `django-storages` | Phase 08 / 17 | Private S3-compatible object storage |
| Backend | `google-genai`, `pydantic` | Phase 09 | Official Google Gen AI Python SDK & structured output validation |
| Backend | `google-api-python-client`, `google-auth`, `google-auth-oauthlib`, `cryptography` | Phase 14 | Gmail OAuth 2.0, Gmail API & `MultiFernet` token encryption |
| Backend | `pypdf`, `python-docx`, `python-magic`, `defusedxml` | Phase 17 | Safe document MIME verification & text extraction |
| Backend | `celery`, `redis`, `django-celery-beat` | Phase 17 / 18 | Background queue, scheduled email execution & retries |
| Backend | `pytest`, `pytest-django`, `factory-boy`, `freezegun`, `bandit` | Phase 03–20 | Backend & security test suites |
