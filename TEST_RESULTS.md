# MailGenius AI — Verification & Test Results

**Container Environment:** Linux, Node.js `v22.23.5`, npm, Vitest `4.x`, ESLint `9.x`, Vite `v8.4.1`, Python `3.11.2` (standard library only).
**Honesty & Availability Note:** Third-party Python packages (`django`, `djangorestframework`, `psycopg`, `pytest`, `ruff`), PostgreSQL server, and Playwright Chromium binaries are **not installed** inside this preview container. Every check below states whether it **PASSED** locally or is **BLOCKED** pending Render / local PostgreSQL runtime execution.

---

## 1. Executed & Passing Checks (`PASS`)

### 1.1 Python Bytecode Compilation (`PASS`)
```bash
python3 -m compileall -q backend
```
- **Outcome:** Exit code `0` across all 284 `.py` files in `backend/`.

### 1.2 Backend Pure-Python Unit & Regression Suite (`PASS — 198/198`)
```bash
PYTHONPATH=backend python3 -m unittest $(find backend -name 'test*pure*.py' | sort) -v
```
- **Outcome:** **Ran 198 tests in 0.648s — OK** (across all 14 pure-Python test modules: `accounts`, `emails`, `integrations`, `gmail`, `document_ai`, `automation`, and `core/tests_pure_phase20.py`, including 3 new Phase 20 regression tests added in this audit).

### 1.3 Frontend ESLint (`PASS — 0 errors`)
```bash
npm run lint
```
- **Outcome:** Exit code `0` (`eslint .` completed with zero errors/warnings).

### 1.4 Frontend Vitest Component & Integration Suite (`PASS — 17 files / 135 tests`)
```bash
npm test
```
- **Outcome:** **17 passed (17) test files, 135 passed (135) tests**, including the new cross-origin `resolveBackendUrl` and `AttachmentList` test in `src/test/auditFixes.test.jsx`.

### 1.5 Production Cross-Origin Vite Build (`PASS`)
```bash
VITE_API_BASE_URL=https://mailgenius-backend-yt8a.onrender.com/api/v1 VITE_BASE_PATH=/ npm run build
```
- **Outcome:** `✓ 2195 modules transformed. ✓ built in 1.82s`.
- Verified `mailgenius-backend-yt8a.onrender.com` baked into `dist/assets/ai-shared-*.js`.
- Verified **0 occurrences** of `localhost:8000` or server secrets in `dist/`.

---

## 2. Blocked Checks Requiring Full Django / PostgreSQL / Browser Runtime (`BLOCKED`)

| Check | Status | Blocking Reason | Exact Command to Run in Target Environment |
|---|---|---|---|
| Django System & Deploy Check | **BLOCKED** | `django` not installed in container | `python backend/manage.py check --deploy` |
| Django Migration Parity Check | **BLOCKED** | `django` / PostgreSQL not installed | `python backend/manage.py makemigrations --check --dry-run` |
| Live PostgreSQL Migrations & Demo Seed | **BLOCKED** | PostgreSQL server not available | `python backend/manage.py migrate --noinput && python backend/manage.py seed_demo_account` |
| Full Django ORM/DRF Test Suite | **BLOCKED** | `django` / `psycopg` / `pytest` not installed | `python backend/manage.py test` (with `DJANGO_SETTINGS_MODULE=config.settings.development`) |
| Python Ruff Linter | **BLOCKED** | `ruff` not installed in container | `cd backend && ruff check .` |
| Playwright E2E Browser Tests | **BLOCKED** | Playwright `v1.65.2` CLI present, Chromium browser binaries not installed (`~/.cache/ms-playwright` empty) | `npx playwright install chromium && npm run test:e2e` |

*(CI workflow `.github/workflows/ci.yml` executes full Django tests against PostgreSQL 16 and Ruff checks on GitHub Actions.)*
