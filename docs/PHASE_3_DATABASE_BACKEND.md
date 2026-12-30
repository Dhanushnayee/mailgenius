# MailGenius AI — Phase 3: Database Design & Backend Foundation

**Phase:** PHASE 03 – Database Design and Backend Foundation  
**Status:** **COMPLETE** *(All database, migration, model, DRF, health/readiness, logging, admin, security, and automated test deliverables implemented and verified against PostgreSQL 15.20)*  
**Date Verified:** 2026-12-04  
**Stack:** Python `3.11.2`, Django `5.2.1` (LTS), Django REST Framework `3.16.0`, `psycopg[binary]` `3.2.6`, `django-cors-headers` `4.7.0`, `python-dotenv` `1.1.0`, Ruff `0.11.4`, PostgreSQL `15.20` (compatible with PostgreSQL 15/16+)

---

## 1. Existing Project Inspection Summary

Prior to implementing Phase 3, the repository state from Phases 1 and 2 was inspected and classified:

| Component | Status Before Phase 3 | Action Taken |
|---|---|---|
| Frontend (`src/`, root Vite JS-only SPA) | Already implemented & working (Phase 2) | **Preserved untouched** (0 `.ts`/`.tsx` files) |
| Phase 1 & 2 documentation (`docs/`, `README.md`, `DEVELOPMENT.md`) | Already implemented (25 files in `docs/`) | **Preserved**; targeted Phase 3 additions/updates |
| `backend/.venv/` & pinned `requirements/{base,development,production}.txt` | Already implemented & working | **Reused** (zero duplicate packages) |
| `backend/config/settings/{base,development,production}.py` | Partially implemented (Phase 2 skeleton) | **Extended safely** with `AUTH_USER_MODEL`, `DB_*`/`DATABASE_URL`, `RequestIDMiddleware`, password hashers, DRF defaults, throttling, structured redacted logging, `WhiteNoiseMiddleware` placement |
| `backend/core/env.py` | Partially implemented (`DATABASE_URL` only) | **Extended** with `build_postgres_database_config()` supporting both `DATABASE_URL` and `DB_NAME`/`DB_USER`/`DB_PASSWORD`/`DB_HOST`/`DB_PORT` |
| `backend/core/` utilities (`models`, `responses`, `exceptions`, `pagination`, `permissions`, `validators`, `middleware`, `logging`) | Missing | **Implemented** |
| `backend/apps/accounts/` (`User`, `UserManager`, `UserAdmin`, migrations) | Missing | **Implemented** prior to initial migrations |
| `/health/` endpoint | Already implemented (Phase 2) | **Preserved** & kept flat contract |
| `/health/ready/` & `/api/v1/health/ready/` | Missing | **Implemented** with safe PostgreSQL `SELECT 1` probe |
| Automated backend tests (`apps.accounts.tests`, `core.tests`) | Missing | **Implemented & executed** (`35 / 35` passing on PostgreSQL `test_mailgenius_db`) |
| Local PostgreSQL database server | Missing (not installed in Phase 2 container) | Unpacked PostgreSQL `15.20` binaries (`postgresql-15`, `postgresql-client-15`); ran isolated UTF-8 cluster in `/tmp/pg_mg_data` to execute real migrations, schema inspection, HTTP probes, and tests, then cleanly shut down and removed temp files |
| Future-phase apps (auth/OTP/JWT, profiles, Gemini, Gmail OAuth, emails, templates, documents, voice, automation, subscriptions, analytics, admin UI) | Planned for later phases | **Intentionally deferred** |

---

## 2. Database Configuration (PostgreSQL Only)

- **Default database name:** `mailgenius_db`
- **Engine:** `django.db.backends.postgresql` (using `psycopg` v3 driver)
- **Silent SQLite fallback:** **None.** Both `parse_postgres_url()` and `build_postgres_database_config()` explicitly reject non-PostgreSQL schemes (e.g. `sqlite:///...`) with `ImproperlyConfigured`.
- **Dual configuration support (`backend/core/env.py`):**
  1. `DATABASE_URL` (takes precedence when set — supports `postgres://` and `postgresql://`, optional `?sslmode=...`).
  2. Individual variables: `DB_NAME` (default `mailgenius_db`), `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`, `DB_CONN_MAX_AGE`, `DB_CONNECT_TIMEOUT`, `DB_SSLMODE`.
- **Connection resilience:** `CONN_HEALTH_CHECKS = True`, configurable `connect_timeout`, optional `sslmode`.
- **Production fail-closed mode:** `config/settings/production.py` calls `build_postgres_database_config(require_explicit=True)`, raising `ImproperlyConfigured` if required variables are absent without leaking secret values in exception text.
- **Timezone decision:** Phase 1 [`DATABASE_DESIGN.md`](./04-database/DATABASE_DESIGN.md) standardized storage in **UTC** (`TIMESTAMPTZ`). `TIME_ZONE` reads `DJANGO_TIME_ZONE` defaulting to `"UTC"` with `USE_TZ = True`. Operators can override `DJANGO_TIME_ZONE=Asia/Kolkata` via environment configuration if desired.

### Local PostgreSQL Setup (Persistent Developer Workstation)

In this hosted container, `/var/log/postgresql` is read-only so `postgresql-common`'s system service registration could not complete (`dpkg` returned `Operation not permitted` on `./var/log/postgresql`). Real `postgresql-15` binaries (`15.20`) were verified using an ephemeral non-root UTF-8 cluster. On a developer machine or CI runner, create the persistent database with:

```sql
CREATE ROLE mailgenius_user WITH LOGIN CREATEDB PASSWORD '<strong-local-password>';
CREATE DATABASE mailgenius_db
  OWNER mailgenius_user
  ENCODING 'UTF8'
  LC_COLLATE 'C.UTF-8'
  LC_CTYPE 'C.UTF-8'
  TEMPLATE template0;
```

Then copy `backend/.env.example` to `backend/.env`, populate credentials (never commit `backend/.env`), and run:

```bash
backend/.venv/bin/python backend/manage.py migrate
```

---

## 3. Custom User Model & Reusable Base Models

### 3.1 Reusable Abstract Base Models (`backend/core/models.py`)
- **`UUIDModel`:** Primary key `id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)`.
- **`TimeStampedModel`:** `created_at = models.DateTimeField(auto_now_add=True, db_index=True)` and `updated_at = models.DateTimeField(auto_now=True)`.
- **`BaseModel(UUIDModel, TimeStampedModel)`:** Combines UUIDv4 PK and timezone-aware audit timestamps (`abstract = True`).

### 3.2 Foundational Custom `User` Model (`backend/apps/accounts/models.py`)
Established **before** running initial migrations (`AUTH_USER_MODEL = "accounts.User"`, table `accounts_user`).

- **Inheritance:** `BaseModel`, `AbstractBaseUser`, `PermissionsMixin`
- **Authentication Identifier:** `USERNAME_FIELD = "email"`, `EMAIL_FIELD = "email"`, `REQUIRED_FIELDS = []`
- **Columns:** `id` (`uuid` PK), `email` (`varchar(255)` unique normalized lowercase), `password` (`varchar(128)` Django hashed), `first_name` (`varchar(150)`), `last_name` (`varchar(150)`), `is_active` (`boolean`, default `True`), `is_staff` (`boolean`, default `False`), `is_superuser` (`boolean`, default `False`), `date_joined` (`timestamptz`), `last_login` (`timestamptz`, nullable), `created_at` (`timestamptz`), `updated_at` (`timestamptz`).
- **Database Constraints:**
  - `uq_accounts_user_email_lower` — `UNIQUE (LOWER(email))` (case-insensitive uniqueness at the PostgreSQL level)
  - `ck_accounts_user_email_non_empty` — `CHECK (NOT email = '')`
- **Indexes:**
  - `accounts_user_pkey` (`id`)
  - `accounts_user_email_key` (`email`) & `accounts_user_email_b2644a56_like`
  - `accounts_user_created_at_04bd66b9` (`created_at`)
  - `idx_user_active_staff` (`is_active`, `is_staff`)
  - `idx_user_created_desc` (`created_at DESC`)
- **Validation & Normalization:**
  - `validate_no_crlf` prevents carriage-return/newline header injection in `email`, `first_name`, and `last_name`.
  - `clean_fields()`, `clean()`, and `save()` normalize outer whitespace and lowercase `email` (skipping stripping if `\r`/`\n` is present so `validate_no_crlf` always rejects injection payloads).
- **Custom `UserManager` (`backend/apps/accounts/managers.py`):**
  - `normalize_email()` trims and lowercases the entire email address.
  - `create_user()` enforces valid email format, hashes passwords (or calls `set_unusable_password()` when `password=None`), and explicitly rejects `is_staff=True` or `is_superuser=True`.
  - `create_superuser()` enforces `is_staff=True`, `is_superuser=True`, and a non-empty password.
- **Django Admin (`backend/apps/accounts/admin.py`):**
  - Registered with `UserAdmin`, `CustomUserCreationForm`, and `CustomUserChangeForm` using `ReadOnlyPasswordHashField` (never exposes plaintext or editable raw hashes).
  - Configured with `list_display`, `search_fields`, `list_filter`, `date_hierarchy`, and `readonly_fields` (`id`, `last_login`, `date_joined`, `created_at`, `updated_at`).

---

## 4. Migrations Created & Applied

- **Created:** `backend/apps/accounts/migrations/0001_initial.py` (dependency: `auth.0012_alter_user_first_name_max_length`)
- **Applied on PostgreSQL 15.20 (`mailgenius_db`, `UTF8`, `C.UTF-8`):** **19 / 19 migrations** (`accounts`: 1, `admin`: 3, `auth`: 12, `contenttypes`: 2, `sessions`: 1)
- **PostgreSQL Tables Verified (`10` tables in `public` schema, owned by `mailgenius_user`):**
  `accounts_user`, `accounts_user_groups`, `accounts_user_user_permissions`, `auth_group`, `auth_group_permissions`, `auth_permission`, `django_admin_log`, `django_content_type`, `django_migrations`, `django_session`.
- **Foreign Keys Referencing `accounts_user.id` (UUID):**
  `accounts_user_groups.user_id`, `accounts_user_user_permissions.user_id`, `django_admin_log.user_id`.
- **Consistency Check:** `python backend/manage.py makemigrations --check --dry-run` passed with zero pending uncreated migrations.

---

## 5. REST API Foundation & Routing

- **Root URLs (`backend/config/urls.py`):**
  - `/admin/` — Django Admin
  - `/health/` — Liveness probe (`GET`)
  - `/health/ready/` — Database readiness probe (`GET`)
  - `/api/v1/` — Versioned API namespace (`backend/config/api_v1_urls.py`)
  - Custom JSON handlers: `handler400`, `handler404`, `handler500` (`core.exceptions`)
- **Versioned API Routes (`backend/config/api_v1_urls.py`):**
  - `GET /api/v1/health/`
  - `GET /api/v1/health/ready/`
- **Standard API Response Envelope (`backend/core/responses.py`):**
  ```json
  {
    "success": true,
    "message": "OK",
    "data": {},
    "errors": null
  }
  ```
  - Includes `is_enveloped()` guard to guarantee responses are **never double-wrapped**.
  - **Intentional Probe Exception:** `/health/`, `/api/v1/health/`, `/health/ready/`, and `/api/v1/health/ready/` preserve the flat Phase 2 probe contract (`{"status": "healthy", "service": "mailgenius-backend"}` and `{"status": "ready"|"not_ready", "service": "mailgenius-backend", "checks": {"database": "ok"|"unavailable"}}`) for standard cloud load-balancer / orchestrator compatibility.
- **Exception Handling (`backend/core/exceptions.py`):**
  - Maps DRF & Django validation, auth (`401`), permission (`403`), not found (`404`), method not allowed (`405`), throttling (`429`), database (`503`), and unhandled server (`500`) errors to safe JSON envelopes with `request_id`.
  - Never returns raw tracebacks, SQL errors, DSNs, or credentials to clients.
- **Pagination (`backend/core/pagination.py`):** `StandardResultsSetPagination` (`page_size=20`, `max_page_size=100`) returning `{items, pagination}` inside the standard envelope.
- **Reusable Permissions (`backend/core/permissions.py`):** `IsActiveUser`, `IsOwner`, `IsStaffOrReadOnly`.
- **Throttling Defaults:** `AnonRateThrottle` (`60/min`), `UserRateThrottle` (`120/min`) via env-configurable rates.

---

## 6. Middleware, Logging & Security Controls

- **Request Correlation (`backend/core/middleware.py`):** `RequestIDMiddleware` validates caller-supplied `X-Request-ID` against a strict safe character pattern (rejecting spaces/CRLF) or generates `req_<uuid4hex>`, stores it in a `contextvars.ContextVar`, attaches it to `request.request_id`, and returns `X-Request-ID` on every response.
- **Centralized Secret-Redacting Logging (`backend/core/logging.py`):**
  - `SensitiveDataFilter` safely renders parameterized log messages before applying regex masking for passwords, secrets, tokens, Bearer headers, cookies, OTPs, API keys, PostgreSQL DSN passwords, and email/document body keys (`body_html`, `body_text`, `extracted_text`), and redacts `exc_text` when populated.
  - `RequestContextFilter` injects `request_id` into every log line.
- **Password & Session Security (`config/settings/base.py`):**
  - Explicit `PASSWORD_HASHERS` (`PBKDF2PasswordHasher`, `PBKDF2SHA1PasswordHasher`, `BCryptSHA256PasswordHasher`, `ScryptPasswordHasher`). *(Note: `argon2-cffi` / Argon2id remains planned for Phase 4 authentication hardening.)*
  - Password `MinimumLengthValidator` raised to `min_length=10`.
  - Upload limits capped at `10 MB` (`DATA_UPLOAD_MAX_MEMORY_SIZE`, `FILE_UPLOAD_MAX_MEMORY_SIZE`).
  - `SESSION_COOKIE_HTTPONLY = True`, `CSRF_TRUSTED_ORIGINS` configured via env.
- **Production Hardening (`config/settings/production.py`):**
  - Enforces strong `DJANGO_SECRET_KEY` (>= 32 chars, rejects placeholder).
  - Enforces explicit PostgreSQL credentials (`require_explicit=True`).
  - Places `WhiteNoiseMiddleware` directly after `SecurityMiddleware`.
  - Passed `python backend/manage.py check --deploy` with **0 issues / 0 silenced**.

---

## 7. Automated Verification Results

| Check / Command | Result | Details |
|---|---|---|
| `backend/.venv/bin/python backend/manage.py makemigrations accounts` | **PASS** | Created `backend/apps/accounts/migrations/0001_initial.py` |
| `backend/.venv/bin/python backend/manage.py migrate --noinput` | **PASS** | Applied 19/19 migrations on PostgreSQL 15.20 (`mailgenius_db`) |
| `backend/.venv/bin/python backend/manage.py makemigrations --check --dry-run` | **PASS** | Zero pending model changes |
| `psql \dt` & `\d accounts_user` | **PASS** | Verified 10 tables, UUID PK, `uq_accounts_user_email_lower`, `ck_accounts_user_email_non_empty`, indexes, 3 FK references, `UTF8` encoding |
| `backend/.venv/bin/python backend/manage.py test apps.accounts core -v 2` | **PASS** | **35 / 35 tests passed** in `4.668s` against separate PostgreSQL `test_mailgenius_db` |
| `DATABASE_URL` connection mode check | **PASS** | Returned `(1, 'mailgenius_db', 'UTC')` with `DB_*` unset |
| Live HTTP `manage.py runserver 127.0.0.1:8001 --noreload` | **PASS** | `200 OK` on `/health/`, `/api/v1/health/`, `/health/ready/`, `/api/v1/health/ready/` with CORS & `X-Request-ID` |
| Live DB-unavailable `GET /health/ready/` check | **PASS** | Returned `503` `{"status":"not_ready","service":"mailgenius-backend","checks":{"database":"unavailable"}}` with zero leaked credentials |
| `DEBUG=False` JSON 404 handler check | **PASS** | Returned `404 application/json` standard error envelope with `request_id` |
| `production.py` missing-secret fail-closed check | **PASS** | Raised `ImproperlyConfigured` on unset `DJANGO_SECRET_KEY` |
| `production.py` `manage.py check --deploy` (synthetic valid env) | **PASS** | `System check identified no issues (0 silenced).` |
| `backend/.venv/bin/ruff check backend` | **PASS** | `All checks passed!` |
| `backend/.venv/bin/ruff format --check backend` | **PASS** | `29 files already formatted` |
| Frontend `npm run build` (`compile_applet`) & `npm run lint` (`lint_applet`) | **PASS** | Preserved JS-only frontend with 0 `.ts`/`.tsx` files |

---

## 8. Issues Encountered & Resolved During Verification

1. **Ruff lint findings on new files:** Added `per-file-ignores` for `S105`/`S106` strictly on test modules (`**/tests.py`, `**/tests/*.py`) in `backend/pyproject.toml` so production modules retain full security rules; sorted imports and modernized union `isinstance` checks in `backend/core/exceptions.py`.
2. **Parameterized log redaction bug:** Updated `SensitiveDataFilter.filter()` in `backend/core/logging.py` to format parameterized `%s` messages *before* regex redaction (with safe fallback on malformed args) so redacting `api_key=%s` doesn't strip placeholders before `record.getMessage()`.
3. **`User.full_clean()` whitespace normalization order:** Django executes `clean_fields()` before `clean()`, causing padded emails (`"  Mixed.Case@Domain.ORG  "`) to fail `EmailField` validation before `clean()` ran. Added `User.clean_fields()` normalization that skips stripping when `\r`/`\n` is present so `validate_no_crlf` still blocks header injection.
4. **`SimpleTestCase` DB guard on migration check:** Moved `test_no_pending_uncreated_migrations` into `MigrationConsistencyTests(TestCase)` since Django's `makemigrations --check` queries the `django_migrations` table.
5. **Container `/var/log/postgresql` restriction:** Verified real PostgreSQL `15.20` using an isolated non-root UTF-8 cluster in `/tmp/pg_mg_data` (stopped and removed after verification). No `backend/.env` with live credentials was committed.

---

## 9. Deferred Items (Future Phases — Not Implemented)

- User registration, login, logout, email OTP verification, password reset, SimpleJWT / session token endpoints (Phase 4)
- `argon2-cffi` password hasher upgrade & `drf-spectacular` OpenAPI generation (Phase 4+)
- `profiles`, `organizations`, `organization_memberships`, `roles`, `permissions`, `otp_records`, `authentication_sessions` tables (Phases 4–6)
- Google Gemini AI integration & `ai_usage_logs` (Phases 9–12)
- Google OAuth 2.0, Gmail API integration, `connected_accounts`, encrypted `oauth_credentials` (Phases 14–16)
- Email workspace, versions, templates, documents, voice, scheduling/Celery/Redis, billing/subscriptions, analytics, and custom admin dashboard (Phases 7–19)
