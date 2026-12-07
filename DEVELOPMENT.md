# MailGenius AI — Local Development Guide

This guide covers setting up, running, linting, building, and troubleshooting **MailGenius AI** on a fresh **Windows (PowerShell)** or **Linux / macOS (Bash/Zsh)** machine.

---

## 1. Required Software

| Software | Purpose | Download / Install Source |
|---|---|---|
| **Node.js (LTS)** | Runs Vite dev server, React build, ESLint, Prettier | [nodejs.org](https://nodejs.org/) |
| **npm** (or **Bun**) | Frontend package manager (bundled with Node.js) | Bundled with Node.js / [bun.sh](https://bun.sh/) |
| **Python 3** | Runs Django, DRF, `psycopg`, and Ruff | [python.org](https://www.python.org/) |
| **PostgreSQL** | Primary relational database (configured for Phase 3+) | [postgresql.org](https://www.postgresql.org/download/) |
| **Git** | Version control | [git-scm.com](https://git-scm.com/) |

---

## 2. Supported Runtime Versions

| Runtime | Supported Range | Verified Container Version |
|---|---|---|
| **Node.js** | `>= 20.19` or `>= 22.12` (LTS) | `v22.23.5` |
| **Python** | `>= 3.11, < 3.14` *(compatible with Django 5.2 LTS)* | `3.11.2` |
| **PostgreSQL** | `15.x` – `17.x` *(16.x recommended)* | Not installed in preview container |
| **Git** | `>= 2.30` | `2.34.1` |

---

## 3. Repository Structure

To preserve the existing working Vite root without creating duplicate frontends, the React frontend lives at the repository root (`/`) and the Django backend lives in `/backend/`.

```text
MailGenius-AI/
├── src/                  # React frontend source (JavaScript-only: .js / .jsx)
│   ├── app/              # router.jsx, queryClient.js
│   ├── components/       # Shared UI layouts (RootLayout.jsx)
│   ├── pages/            # Route-level pages (HomePage, RoadmapPage, NotFoundPage)
│   ├── services/         # apiClient.js (Axios), healthService.js
│   ├── styles/           # index.css (Tailwind CSS v4)
│   └── utils/            # env.js (safe frontend env helpers)
├── backend/              # Python / Django 5.2 / DRF backend
│   ├── apps/             # Domain apps (Phase 3+)
│   ├── config/           # settings/{base,development,production}.py, urls, wsgi, asgi
│   ├── core/             # env.py, views.py (GET /health/)
│   ├── requirements/     # base.txt, development.txt, production.txt
│   ├── manage.py
│   ├── pyproject.toml    # Ruff configuration
│   ├── render.yaml       # Render deployment blueprint
│   └── .env.example
├── docs/                 # Phase 1 & Phase 2 engineering documentation
├── index.html
├── package.json
├── vite.config.js
├── eslint.config.js
├── .prettierrc
├── vercel.json
├── .env.example
├── .gitignore
├── README.md
└── DEVELOPMENT.md
```

> **Strict Language Rule:** All frontend code uses **JavaScript (`.js` / `.jsx`)** only. Do **not** add `.ts` or `.tsx` files.

---

## 4. Frontend Installation

The workspace includes a `bun.lock` lockfile; you may use `bun install` or `npm install` consistently.

**Linux / macOS / Windows PowerShell:**
```bash
# Option 1: Using npm
npm install

# Option 2: Using bun (matches existing bun.lock)
bun install
```

---

## 5. Backend Installation & Virtual Environment Setup

### Linux / macOS (Bash/Zsh)
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements/development.txt
```

> **Debian/Ubuntu Note:** If `python3 -m venv .venv` fails because `ensurepip` is missing, install `sudo apt-get install -y python3-venv python3-pip` or bootstrap pip with `python3 -m venv --without-pip .venv && curl -fsSL https://bootstrap.pypa.io/get-pip.py | .venv/bin/python`.

### Windows (PowerShell)
```powershell
cd backend
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements\development.txt
```

> **PowerShell Execution Policy Note:** If script activation is blocked, run once for your user account:
> `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser`

---

## 6. Environment File Setup

Create local `.env` files by copying the tracked `.env.example` templates.

### Frontend (`/.env.local`)
**Linux / macOS:**
```bash
cp .env.example .env.local
```
**Windows (PowerShell):**
```powershell
Copy-Item .env.example .env.local
```

Key frontend variable:
```env
VITE_API_BASE_URL=http://localhost:8000/api/v1
VITE_APP_NAME=MailGenius AI
```

### Backend (`/backend/.env`)
**Linux / macOS:**
```bash
cp backend/.env.example backend/.env
```
**Windows (PowerShell):**
```powershell
Copy-Item backend\.env.example backend\.env
```

Generate a strong local `DJANGO_SECRET_KEY`:
```bash
python -c "import secrets; print(secrets.token_urlsafe(50))"
```

Update `backend/.env` with your local PostgreSQL connection string:
```env
DJANGO_SETTINGS_MODULE=config.settings.development
DJANGO_SECRET_KEY=<paste-generated-secret-here>
DJANGO_DEBUG=True
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
DATABASE_URL=postgresql://mailgenius_user:your_local_password@localhost:5432/mailgenius
FRONTEND_URL=http://localhost:5173
CORS_ALLOWED_ORIGINS=http://localhost:5173,http://localhost:3000
```

---

## 7. PostgreSQL Setup (Local Database Readiness)

Production business models and migrations are created in **Phase 3**. Prepare your local PostgreSQL server now so Phase 3 migrations run smoothly.

1. **Install PostgreSQL 16** (official installer on Windows; `brew install postgresql@16` on macOS; `sudo apt install postgresql` on Ubuntu/Debian).
2. **Create database and role using `psql`:**
   ```sql
   CREATE USER mailgenius_user WITH PASSWORD 'replace_with_strong_local_password';
   CREATE DATABASE mailgenius OWNER mailgenius_user ENCODING 'UTF8';
   GRANT ALL PRIVILEGES ON DATABASE mailgenius TO mailgenius_user;
   ```
3. **Verify connection from Django virtual environment:**
   ```bash
   python -c "import os, psycopg; from dotenv import load_dotenv; load_dotenv(); c = psycopg.connect(os.environ['DATABASE_URL']); print('Connected:', c.info.dbname); c.close()"
   ```
4. **Do NOT run destructive resets or create Phase 3 business tables yet.**

---

## 8. Starting the Backend (Terminal 1)

**Linux / macOS:**
```bash
cd backend
source .venv/bin/activate
python manage.py runserver 0.0.0.0:8000
```

**Windows (PowerShell):**
```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python manage.py runserver 127.0.0.1:8000
```

Verify the real health endpoint:
```bash
curl http://localhost:8000/health/
# Expected JSON:
# {"status":"healthy","service":"mailgenius-backend"}
```
Also available at `http://localhost:8000/api/v1/health/`.

---

## 9. Starting the Frontend (Terminal 2)

From the repository root:
```bash
# Port 3000 (default for hosted container preview)
npm run dev

# Port 5173 (standard local Vite development origin)
npm run dev:5173
```

Open `http://localhost:5173` (or `http://localhost:3000`) in your browser. Both origins are pre-allowed in `config/settings/development.py` and `backend/.env.example`.

---

## 10. Running Lint & Format Checks

### Frontend
```bash
npm run lint           # Run ESLint across src/, vite.config.js, eslint.config.js
npm run lint:fix       # Auto-fix safe ESLint issues
npm run format:check   # Check Prettier formatting
npm run format         # Format files with Prettier
```

### Backend
```bash
cd backend
ruff check .           # Lint Python files (PEP 8, imports, bugbear, security rules)
ruff format --check .  # Check Python formatting
python manage.py check # Django system checks
```

---

## 11. Running Production Builds

### Frontend Build (Vercel-compatible)
```bash
npm run build          # Outputs optimized static bundle to dist/
npm run preview        # Preview the production dist/ bundle locally
```

### Backend Production Settings Check (Render-compatible)
Production settings (`config.settings.production`) require `DJANGO_SECRET_KEY` (>= 32 chars, non-placeholder), `DJANGO_ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, and `DATABASE_URL` (`sslmode=require` by default). Deployment itself is deferred to Phase 20.

---

## 12. Common Development Errors & Troubleshooting

| Symptom | Likely Cause | Fix |
|---|---|---|
| `Couldn't import Django` | Virtual environment not activated or packages not installed | Activate `backend/.venv` and run `pip install -r requirements/development.txt`. |
| `No module named ensurepip` on Debian/Ubuntu | System image omits `python3-venv` | Install `python3-venv` via `apt` or use `--without-pip` + `get-pip.py`. |
| `CORS header 'Access-Control-Allow-Origin' missing` | Frontend origin differs from `CORS_ALLOWED_ORIGINS` | Add your exact frontend origin (e.g., `http://localhost:5173` or `http://localhost:3000`) with no trailing slash to `backend/.env`. |
| `ImproperlyConfigured: DATABASE_URL must use postgresql://` | Typo or SQLite URL in `backend/.env` | Set `DATABASE_URL=postgresql://user:pass@localhost:5432/mailgenius`. |
| `psycopg.OperationalError: connection refused` | PostgreSQL service stopped or wrong port | Start local PostgreSQL service and confirm port `5432` and credentials. |
| Port `3000` / `5173` / `8000` already in use | Previous dev server still running | Stop the existing process or pass an alternate port (and update `CORS_ALLOWED_ORIGINS` if needed). |
| ESLint or Prettier errors on commit/PR | Formatting drift or unused variable | Run `npm run lint:fix` and `npm run format`. |

---

## 13. Safe Environment Variable Handling Rules

1. **NEVER commit `.env` or `.env.local` files** — `.gitignore` excludes them while preserving `.env.example` and `backend/.env.example`.
2. **NEVER put secrets in `VITE_*` variables** — Vite embeds every `VITE_*` variable into the public client JavaScript bundle. Keep `GEMINI_API_KEY`, `DJANGO_SECRET_KEY`, `DATABASE_URL`, and Google OAuth client secrets **strictly on the backend**.
3. **NEVER log secret values** — `backend/core/env.py` intentionally reports only missing variable names, never their values.
4. **Rotate keys immediately** if a local secret is ever accidentally shared or pasted into an external issue tracker.
