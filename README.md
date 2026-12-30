# MailGenius AI

**AI-powered email productivity and communication platform** for generating, editing, translating, summarizing, automating, and sending professional emails with Google Gemini and authorized Gmail integration.

> **Current Project Status:** **Phase 02 of 20** (Project Setup & Development Environment).  
> Complete product/architecture specifications live under [`docs/`](./docs/README.md). Application business features (authentication, AI engine, Gmail OAuth, workspace editor, automation, admin) are scheduled across Phases 03–20.

---

## Technology Stack

| Layer | Technologies (Phase 2 Active) |
|---|---|
| **Frontend** | React 19, JavaScript (ES2022/JSX — **no TypeScript**), Vite 8, Tailwind CSS v4, React Router 7, Axios, TanStack Query 5, Lucide React |
| **Backend** | Python 3.11+, Django 5.2 LTS, Django REST Framework, `psycopg` (PostgreSQL v3 driver), `django-cors-headers`, `python-dotenv` |
| **Quality Tools** | ESLint 9, Prettier 3, Ruff |
| **Deployment Targets** *(Phase 20)* | Vercel (frontend), Render (backend), Managed PostgreSQL, Managed Redis, S3-compatible object storage |

---

## Repository Layout

```text
.
├── src/                  # React (JavaScript-only .js/.jsx) frontend source
├── index.html            # Vite HTML entry loading /src/main.jsx
├── vite.config.js        # Vite + React + Tailwind CSS v4 config
├── eslint.config.js      # ESLint 9 flat configuration
├── .prettierrc           # Prettier formatting rules
├── vercel.json           # Vercel SPA rewrite & security header blueprint
├── package.json          # Frontend scripts & dependencies
├── .env.example          # Safe frontend/root environment template
├── backend/              # Python + Django + DRF modular monolith backend
│   ├── config/           # Modular Django settings (base, development, production), urls, wsgi, asgi
│   ├── core/             # Safe env validation & real GET /health/ endpoint
│   ├── apps/             # Domain Django apps namespace (populated from Phase 3)
│   ├── requirements/     # Pinned base.txt, development.txt, production.txt
│   ├── manage.py
│   ├── pyproject.toml    # Ruff linting & formatting rules
│   ├── render.yaml       # Render deployment blueprint foundation
│   └── .env.example      # Safe backend environment template
├── docs/                 # Complete Phase 1 & Phase 2 engineering documentation
├── README.md             # This file
└── DEVELOPMENT.md        # Step-by-step Windows & Linux/macOS setup guide
```

---

## Quick Start (Two Terminals)

See [`DEVELOPMENT.md`](./DEVELOPMENT.md) for complete prerequisites, PowerShell commands, virtual environment activation, PostgreSQL setup, and troubleshooting.

1. **Create local environment files** (never commit `.env` files):
   - Copy `.env.example` → `.env.local` (frontend/root)
   - Copy `backend/.env.example` → `backend/.env` (backend)

2. **Terminal 1 — Django Backend (`http://localhost:8000`):**
   ```bash
   backend/.venv/bin/python backend/manage.py runserver 0.0.0.0:8000
   # Health check: curl http://localhost:8000/health/
   ```

3. **Terminal 2 — Vite Frontend (`http://localhost:3000` or `5173`):**
   ```bash
   npm run dev        # Port 3000 (default hosted preview port)
   npm run dev:5173   # Port 5173 (standard local Vite port)
   ```

---

## Key Documentation Links

- [`DEVELOPMENT.md`](./DEVELOPMENT.md) — Complete local development setup & troubleshooting
- [`docs/README.md`](./docs/README.md) — Master documentation index (all Phase 1 & Phase 2 docs)
- [`docs/PHASE_STATUS.md`](./docs/PHASE_STATUS.md) — Phase-by-phase progress & acceptance checklists
- [`docs/PHASE_2_SETUP.md`](./docs/PHASE_2_SETUP.md) — Phase 2 configuration & verification report
- [`docs/DEPENDENCY_INVENTORY.md`](./docs/DEPENDENCY_INVENTORY.md) — Installed vs. deferred packages
- [`docs/PROJECT_STRUCTURE.md`](./docs/PROJECT_STRUCTURE.md) — Actual vs. planned directory tree
- [`docs/09-roadmap/DEVELOPMENT_ROADMAP.md`](./docs/09-roadmap/DEVELOPMENT_ROADMAP.md) — Finalized 20-phase roadmap
