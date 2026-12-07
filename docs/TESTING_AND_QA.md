# MailGenius AI — Testing & Quality Assurance Guide

**Phase:** Phase 20 Verification & CI Strategy  
**Last Updated:** 2026-12-06

---

## 1. Multi-Layer Test Pyramid

| Layer | Runner / Framework | Location | External Services Required | Status in Build Container |
|---|---|---|---|---|
| **Frontend Static & Policy Checks** | ESLint 9 + JS-only check + Vite 8 build + bundle secret scan | `src/`, `e2e/`, `dist/` | None | `Implemented and tested` |
| **Frontend Unit & Component Integration** | Vitest 4 + React Testing Library (`jsdom`) | `src/test/*.test.jsx` (16 test suites incl. `phase20.test.jsx`) | Mocked APIs | `Implemented and tested` |
| **Backend Static Syntax Verification** | `python3 -m py_compile` across all `.py` files | `backend/**/*.py` | None (stdlib only) | `Implemented and tested` |
| **Backend Pure-Python Security, Parser & Rule Tests** | Python `unittest` (stdlib only) | `backend/**/test*pure*.py` (incl. `backend/core/tests_pure_phase20.py`) | None (stdlib only) | `Implemented and tested` |
| **Backend Django + PostgreSQL Integration & Security Tests** | Django `TestCase` / DRF `APITestCase` | `backend/apps/**/test*.py` & `backend/core/tests_phase20_integration.py` | Python venv + PostgreSQL 15 (`mailgenius_db`) | `Implemented but not runtime-verified` (runs in local/CI) |
| **End-to-End Browser Smoke & Accessibility** | Playwright (pure JS, Chromium) | `playwright.config.js`, `e2e/mailgenius.spec.js` | Built frontend + backend + Chromium | `Implemented but not runtime-verified` (runs in local/CI) |

---

## 2. Exact Test Commands

### Frontend Quality Gates
```bash
# 1. Verify zero TypeScript files in JS-only frontend
find src e2e -type f \( -name '*.ts' -o -name '*.tsx' \)

# 2. Lint
npm run lint

# 3. Full Vitest suite (Phases 5–20)
npm test

# 4. Production build & secret/localhost bundle check
npm run build
grep -rnE 'localhost:8000|AIzaSy|sk_live_|whsec_|GOCSPX-' dist/ || echo "Bundle clean"
```

### Backend Static & Pure-Python Tests (Zero Third-Party Dependencies)
```bash
# 1. Compile all Python modules
find backend -name '*.py' -print0 | xargs -0 python3 -m py_compile

# 2. Run all pure-Python stdlib unit & Phase 20 security/migration-graph tests
PURE_TESTS=$(find backend -name 'test*pure*.py' | sort)
PYTHONPATH=backend python3 -m unittest $PURE_TESTS -v
```

### Backend Full Django + PostgreSQL Suite (Local / CI Environment)
```bash
cd backend
python manage.py makemigrations --check --dry-run
python manage.py migrate --noinput
python manage.py seed_subscription_plans
python manage.py test --verbosity=2
python manage.py run_automation_worker --once --batch-size 5
```

### Playwright E2E Suite (Local / CI Environment with Chromium)
```bash
npx playwright install --with-deps chromium
PLAYWRIGHT_BASE_URL=http://127.0.0.1:4173 npx playwright test
```

---

## 3. Phase 20 Test Coverage Highlights

- **`backend/core/tests_pure_phase20.py`:**
  - `EffectiveEntitlementResult.entitlement_source` property verification (prevents `AttributeError`).
  - Billing redirect URL allowlist (`validate_allowed_redirect_url`) blocking external domains, protocol-relative `//`, `javascript:`, `data:`, and CRLF injection.
  - Downgrade entitlement preservation (no user data deletion on downgrade).
  - Full 26-migration AST dependency graph verification, unique `db_table` assertion across all 40 tables, and single-leaf check per app.
  - AST regression guard confirming `admin_service.py` never queries `full_name__icontains`.
  - Production settings static hardening invariants (`CSRF_TRUSTED_ORIGINS`, `SECURE_REFERRER_POLICY`, Stripe fail-closed check, `DEMO_ACCOUNT_ENABLED` prohibition).
  - Frontend zero-`.ts`/`.tsx` policy assertion.
- **`backend/core/tests_phase20_integration.py`:**
  - Health (`/health/`, `/health/ready/`), OpenAPI schema, and security headers.
  - Cross-user object isolation (IDOR prevention) across drafts, templates, history, follow-ups, notifications, resumes, and documents.
  - Platform Admin RBAC enforcement (`403` for non-admin, `200` for admin), user search by first/last name and email, malformed pagination/date query resilience.
  - Suspended-account immediate token revocation (`401`/`403`) and admin reactivation.
  - Current subscription summary (`entitlement_source`), server-side feature & limit enforcement (`403` / `429`), checkout open-redirect rejection (`400`), and invalid Stripe signature rejection (`400`/`503`).
  - Automation worker single-pass execution (`run_automation_worker --once`).
- **`src/test/phase20.test.jsx`:**
  - Production `getApiBaseUrl` (`/api/v1` without `localhost:8000`) and `getDemoEnvConfig` (demo UI off by default; offline preview unconditionally blocked in production).
  - Suspended user redirect out of `ProtectedRoute` to `/login` with clear notice.
  - Admin RBAC route protection (blocks standard users, permits `admin`).
  - `AuthProvider` React Query cache purge on logout.
  - DOMPurify XSS neutralization in `EmailPreview` and `GmailMessageViewer`.
  - Sidebar navigation uniqueness and 100% route-registration alignment including `/admin/*`.

---

## 4. CI/CD Automation (`.github/workflows/ci.yml`)

Every push and pull request to `main` or `develop` runs:
1. **`frontend`:** JS-only policy check → ESLint → Vitest → production `npm run build` → `dist/` secret & `localhost:8000` scan.
2. **`backend-static-and-pure`:** `py_compile` across all Python files → all pure-Python stdlib unit tests.
3. **`backend-django-postgres`:** Live PostgreSQL 15 service container → `makemigrations --check --dry-run` → `migrate` → `seed_subscription_plans` → `check --deploy` (under `config.settings.production`) → full `manage.py test` → `run_automation_worker --once`.
4. **`e2e-playwright`:** Runs Playwright Chromium smoke tests on `main` or manual `workflow_dispatch`.
