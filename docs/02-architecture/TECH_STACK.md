# MailGenius AI — Technology Stack & Migration Decision Record

**Status:** `[DOCUMENTED]` (Phase 01 Specification — Target Architecture vs. Existing Starter Audit)  
**Cross-References:** [`../EXISTING_PROJECT_AUDIT.md`](../EXISTING_PROJECT_AUDIT.md) | [`../ASSUMPTIONS_AND_DECISIONS.md`](../ASSUMPTIONS_AND_DECISIONS.md) | [`SYSTEM_ARCHITECTURE.md`](./SYSTEM_ARCHITECTURE.md)

---

## 1. Intended Final Technology Stack (Phase 1 Specification)

### 1.1 Frontend Stack
| Technology | Role | Version Target | Justification |
|---|---|---|---|
| **React.js** | UI component library | `19.x` | Mature ecosystem, rich-text editor compatibility, declarative state and modular components. |
| **JavaScript (ES2022+, JSX)** | Primary frontend language *(NOT TypeScript)* | ES Modules | Explicitly requested in Phase 1 specification for rapid iteration and team accessibility; enforced with ESLint + JSDoc contracts where helpful. |
| **Vite** | Build tool & dev server | `8.x` (already installed) | Fast cold starts, route-level code splitting, clean env variable prefixing (`VITE_*`). |
| **Tailwind CSS** | Utility-first styling & design tokens | `4.x` (already installed) | Consistent design tokens, dark/light theme support via CSS variables, zero runtime CSS overhead. |
| **React Router** | Client-side routing & route guards | `react-router-dom` `7.x` (or `6.x` LTS) | Nested layouts (`PublicLayout`, `AuthLayout`, `AppShell`, `AdminShell`), loader/guard patterns, clean 64-route tree. |
| **Axios** | HTTP API client | `1.x` | Interceptors for JWT Bearer attachment, transparent single-flight refresh rotation, timeout & error normalization. |
| **TanStack Query** | Server state management & caching | `5.x` | Deduplicated requests, pagination caching, optimistic updates (favorites/read state), stale-while-revalidate, polling for async doc extraction. |
| **TipTap** | Rich-text email editor | `2.x` (ProseMirror-based) | Headless, extensible, clean HTML/plain-text serialization, accessible toolbars, safe link sanitization. |
| **Lucide React** | Icon system | `0.546+` (already installed) | Crisp, uniform 24px stroke icons with tree-shaking. |
| **Recharts** | Analytics data visualization | `2.x` | Declarative React charts (`ResponsiveContainer`, area, bar, pie/donut) for user & admin usage reports. |

### 1.2 Backend Stack
| Technology | Role | Justification |
|---|---|---|
| **Python** | Primary backend language (`3.11+`; `3.11.2` observed in environment) | Official first-class support for Google Gen AI SDK, Google API Python Client, document extraction, and Django ecosystem. |
| **Django** | Core web framework (`5.x` LTS) | Batteries-included security (CSRF, password hashing, ORM parameterization), mature modular app architecture, structured migrations. |
| **Django REST Framework (DRF)** | REST API framework | Serializers for strict input/output validation, permission classes, throttling/rate limiting, pagination, and OpenAPI schema hooks. |
| **SimpleJWT** | JWT authentication (`djangorestframework-simplejwt`) | Short-lived access tokens + rotating, blacklisted refresh tokens mapped to `authentication_sessions`. |
| **PostgreSQL** | Primary relational database (`16.x`) | ACID compliance, `SELECT FOR UPDATE SKIP LOCKED` for safe scheduled sends, UUID keys, JSONB support, full-text search, UTF-8 multilingual scripts. |
| **Psycopg** | PostgreSQL adapter (`psycopg` v3) | Modern, fast binary/async-capable PostgreSQL driver recommended by Django 5. |
| **drf-spectacular** | OpenAPI 3.1 / Swagger generation | Auto-generates accurate Swagger UI & ReDoc specs from DRF views and serializers. |
| **cryptography** | Field-level encryption at rest | Authenticated symmetric encryption (`Fernet` / AES-256-GCM with `MultiFernet` key rotation) for Gmail OAuth tokens. |

### 1.3 AI Integration Stack
| Technology | Role | Justification |
|---|---|---|
| **Google Gemini API** | LLM inference engine | High-quality multilingual generation (strong English, Telugu, Hindi support), structured JSON outputs, large context window for threads/resumes. |
| **Official Google Gen AI Python SDK (`google-genai`)** | Python API client | Current official SDK supporting structured `response_schema` JSON outputs, centralized client config, and token usage metadata. |

### 1.4 Gmail Integration Stack
| Technology | Role | Justification |
|---|---|---|
| **Google OAuth 2.0** | Server-side authorization code flow | Industry-standard delegated access; supports incremental scopes, offline refresh tokens, and token revocation. |
| **Google Gmail API (v1)** | Real mailbox integration | Direct official access to messages, threads, drafts, sending, and attachments. |
| **Google API Python Client** | Official Python wrapper (`google-api-python-client`, `google-auth`, `google-auth-oauthlib`) | Verified token refresh, discovery docs, and retry support. |

### 1.5 Background Processing & Messaging
| Technology | Role | Justification |
|---|---|---|
| **Celery** | Distributed task queue | Executes scheduled email dispatch, async PDF/DOCX extraction, data exports, email OTP delivery, and retryable cleanup tasks. |
| **Celery Beat** | Periodic task scheduler | Dispatches due scheduled emails, follow-up reminder checks, expired OTP purges, and token health sweeps (`django-celery-beat`). |
| **Redis** | Message broker, cache & throttle store | Low-latency Celery broker, DRF rate-limit counter store, short-lived caching, and distributed locks. |

### 1.6 Document Processing & Object Storage
| Technology | Role | Justification |
|---|---|---|
| **S3-Compatible Object Storage** | Private blob store (AWS S3 / Cloudflare R2 / MinIO dev) | Offloads PDFs, DOCX, attachments, and data-export ZIPs from stateless web/worker servers; supports pre-signed expiring URLs. |
| **`pypdf` + `python-docx`** | Document text extraction | Pure-Python safe extraction of text from PDF and OOXML `.docx` files without invoking shell binaries. |
| **`python-magic`** | MIME magic-byte verification | Validates real file headers rather than trusting client-supplied filenames or `Content-Type`. |
| **`bleach` / `nh3`** | HTML sanitization | Strips unsafe scripts, event handlers, and dangerous URL schemes from incoming Gmail HTML and AI/user rich text. |

### 1.7 Documentation & Deployment Stack
| Area | Choice | Notes |
|---|---|---|
| **Documentation** | Markdown + Mermaid + OpenAPI 3.1 (Swagger) | Versioned alongside code under `docs/` and auto-served in dev/staging at `/api/schema/swagger-ui/`. |
| **Frontend Hosting** | **Vercel** | Global CDN, automatic SPA rewrites, preview deployments, clean `VITE_API_BASE_URL` env config. |
| **Backend & Worker Hosting** | **Render** | Hosts Django/Gunicorn web service, Celery worker service, and Celery Beat scheduler. |
| **Managed PostgreSQL** | Render Managed Postgres (or Neon/RDS) | Automated daily backups, TLS connections, point-in-time recovery. |
| **Managed Redis** | Render Key Value / Upstash Redis | TLS-enabled persistent broker & cache. |

---

## 2. Divergence Audit: Existing Workspace vs. Intended Stack

Per Phase 1 preservation rules, the existing starter template was **not** overwritten or stripped. The exact differences are recorded below:

| Layer | Existing Workspace Today | Intended Target Stack | Divergence Type | Status |
|---|---|---|---|---|
| **Frontend Framework** | React `19.0.1` + Vite `8.3.0` + Tailwind `4.3.3` + `lucide-react` | React + Vite + Tailwind + `lucide-react` + Router/Axios/Query/TipTap/Recharts | Minor (missing packages) | Compatible — add packages in Phase 2 |
| **Frontend Language** | **TypeScript** (`tsconfig.json`, `*.tsx`, `typescript ^7.0.2`) | **JavaScript** (`*.jsx` / `*.js`, NOT TypeScript) | **Language Divergence** | Preserved in Phase 1 — requires migration confirmation in Phase 2 |
| **Backend Runtime** | None written (`express ^4.21.2` + `tsx` preinstalled in `package.json`) | **Python `3.11+` + Django + DRF + SimpleJWT** | **Stack Divergence** | No backend code exists yet; `backend/` planned in Phase 2 |
| **Gemini SDK** | `@google/genai ^2.4.0` (Node/JS SDK preinstalled) | `google-genai` (Python SDK) | **SDK Language Divergence** | No API calls exist yet |
| **Database** | None configured | **PostgreSQL + Psycopg** | Missing | Planned for Phase 2–3 |
| **Background Queue** | None configured | **Celery + Redis** | Missing | Planned for Phase 2 / Phase 18 |
| **Lockfile / Env** | `bun.lock`, `.env.example` (`GEMINI_API_KEY`, `APP_URL`) | Frontend `package-lock.json`/`bun.lock` + Backend `requirements.txt` / `pyproject.toml` | Missing backend manifest | Planned for Phase 2 |
| **Animation Lib** | `motion ^12.23.24` (preinstalled) | Optional | Non-conflicting | Retain or keep optional |

---

## 3. Migration & Coexistence Strategy (Decision Required Before Phase 2)

Because the current starter repo runs in a **Node.js/Vite preview environment (port 3000)** while the target deployment is **Vercel (React JS) + Render (Django + Celery + PostgreSQL + Redis)**, two clear paths exist for Phase 2:

### Option A — Full Target Stack in Monorepo (Matches Section 4 Exactly — Default Blueprint)
- Create `/frontend/` (or migrate root Vite app from `.tsx` to `.jsx`/`.js` in Phase 2 once approved, updating `vite.config.js` and adding ESLint).
- Create `/backend/` containing Django + DRF + SimpleJWT + Celery + `google-genai` + `google-api-python-client`.
- Provision local/dockerized or managed PostgreSQL & Redis (`docker-compose.yml` for local dev; `render.yaml` + `vercel.json` for production).
- **Important Caveat:** In a Node-only browser preview sandbox without running PostgreSQL/Redis/Docker daemons, live preview execution of the Django + Celery stack requires external managed URLs or running locally / on Render.

### Option B — Live Sandbox Adaptation (Only If User Wants Everything Running Inside Current Single-Container Preview)
- Keep React + Vite + Tailwind + Express (`server.ts`) inside this sandbox with hosted PostgreSQL and `@google/genai` (JS SDK) if the user prioritizes live single-container AI Studio preview over Django/Python.
- **Note:** Option B deviates from Section 4 and would **only** be chosen if explicitly confirmed by the user. All Phase 1 documentation strictly follows **Option A** (the exact stack specified in Section 4).

See [`../ASSUMPTIONS_AND_DECISIONS.md`](../ASSUMPTIONS_AND_DECISIONS.md) (ADR-001, ADR-002) for formal sign-off items.
