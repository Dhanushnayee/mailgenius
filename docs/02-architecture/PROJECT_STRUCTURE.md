# MailGenius AI — Proposed Project & Folder Structure

**Status:** `[PARTIALLY IMPLEMENTED]` *(Section 1 shows the actual Phase 04 repository layout; Section 2 preserves the Phase 01 target blueprint for Phases 05–20)*  
**Architecture Style:** Modular Monolith (Root JS-only React SPA + `backend/` Django/DRF monolith + `docs/`)  
**Cross-References:** [`TECH_STACK.md`](./TECH_STACK.md) | [`SYSTEM_ARCHITECTURE.md`](./SYSTEM_ARCHITECTURE.md) | [`../PHASE_3_DATABASE_BACKEND.md`](../PHASE_3_DATABASE_BACKEND.md) | [`../PHASE_4_FRONTEND.md`](../PHASE_4_FRONTEND.md) | [`../PROJECT_STRUCTURE.md`](../PROJECT_STRUCTURE.md)

---

## 1. Actual Implemented Layout (As of Phase 04)

> Note: Rather than creating a duplicate `frontend/` folder, the root Vite directory serves as the JavaScript-only React SPA (`0` `.ts`/`.tsx` files) alongside `backend/`. Shared cross-cutting backend utilities live in `backend/core/`.

```text
/
├── .env.example
├── .gitignore
├── .prettierignore
├── .prettierrc
├── DEVELOPMENT.md
├── README.md
├── eslint.config.js
├── index.html                             # Fonts (Plus Jakarta Sans, Public Sans, JetBrains Mono) + anti-flash theme script
├── metadata.json
├── package.json
├── vercel.json
├── vite.config.js
├── src/                                   # JavaScript-only React 19 SPA (Phases 2 & 4)
│   ├── App.jsx                            # ErrorBoundary + QueryClient + Theme + Sidebar + Toast + RouterProvider
│   ├── main.jsx
│   ├── app/
│   │   ├── navigation.js                  # Centralized 7-group sidebar nav (21 routes) + public & auth route metadata
│   │   ├── queryClient.js
│   │   └── router.jsx                     # Centralized lazy-loaded router (public, auth, /app/*, 404)
│   ├── context/
│   │   ├── contexts.js                    # Pure JS context declarations for clean Fast Refresh
│   │   ├── SidebarContext.jsx             # Desktop collapse persistence (mg_sidebar_collapsed) + mobile drawer
│   │   ├── ThemeContext.jsx               # Light/Dark/System preference (mg_theme)
│   │   └── ToastContext.jsx               # Stacked toast manager (max 3)
│   ├── hooks/
│   │   ├── useDocumentTitle.js
│   │   ├── useSidebar.js
│   │   ├── useTheme.js
│   │   └── useToast.js
│   ├── components/
│   │   ├── RootLayout.jsx                 # Preserved Phase 2 export delegating to PublicLayout
│   │   ├── layout/
│   │   │   ├── AppShell/                  # AppShell.jsx, Navbar.jsx, Sidebar.jsx, MainContent.jsx, QuickSearchModal.jsx, index.js
│   │   │   ├── AuthLayout.jsx
│   │   │   ├── ErrorBoundary.jsx
│   │   │   ├── PageContainer.jsx
│   │   │   ├── PageHeader.jsx
│   │   │   ├── PageLoader.jsx
│   │   │   ├── PublicLayout.jsx
│   │   │   ├── ResponsiveGrid.jsx
│   │   │   └── SectionHeader.jsx
│   │   └── ui/                            # 24 reusable primitives + index.js barrel
│   │       ├── Avatar.jsx, Badge.jsx, BrandMark.jsx, Breadcrumbs.jsx, Button.jsx
│   │       ├── Card.jsx, Checkbox.jsx, Dialog.jsx, Divider.jsx, Dropdown.jsx
│   │       ├── EmptyState.jsx, ErrorState.jsx, Input.jsx, Modal.jsx, Progress.jsx
│   │       ├── RadioGroup.jsx, Select.jsx, Skeleton.jsx, Spinner.jsx, Switch.jsx
│   │       ├── Tabs.jsx, Textarea.jsx, Toast.jsx, Tooltip.jsx, index.js
│   ├── pages/
│   │   ├── HomePage.jsx
│   │   ├── NotFoundPage.jsx
│   │   ├── RoadmapPage.jsx
│   │   ├── app/
│   │   │   ├── DashboardPage.jsx
│   │   │   ├── FeaturePlaceholderPage.jsx
│   │   │   └── SettingsPage.jsx
│   │   ├── auth/
│   │   │   └── AuthPlaceholderPage.jsx
│   │   └── public/
│   │       └── PublicPlaceholderPage.jsx
│   ├── services/                          # apiClient.js, healthService.js (preserved from Phase 2)
│   ├── styles/
│   │   ├── globals.css
│   │   ├── index.css                      # @import 'tailwindcss' + @custom-variant dark + modular imports
│   │   ├── themes.css
│   │   ├── tokens.css
│   │   └── utilities.css
│   └── utils/
│       ├── cn.js
│       └── env.js                         # Preserved from Phase 2
├── backend/                               # Python 3.11 / Django 5.2 / DRF 3.16 (Phase 2–3)
│   ├── .env.example                       # DB_NAME=mailgenius_db, DB_*, DATABASE_URL, CORS, CSRF, logging
│   ├── .venv/                             # Gitignored local virtualenv (Python 3.11.2)
│   ├── manage.py
│   ├── pyproject.toml                     # Ruff lint & format config
│   ├── render.yaml
│   ├── requirements/
│   │   ├── base.txt
│   │   ├── development.txt
│   │   └── production.txt
│   ├── config/
│   │   ├── __init__.py
│   │   ├── api_v1_urls.py                 # Versioned /api/v1/ routes (health, health/ready)
│   │   ├── asgi.py
│   │   ├── urls.py                        # admin/, health/, health/ready/, api/v1/, JSON error handlers
│   │   ├── wsgi.py
│   │   └── settings/
│   │       ├── __init__.py
│   │       ├── base.py
│   │       ├── development.py
│   │       └── production.py
│   ├── core/                              # Shared cross-cutting backend foundation
│   │   ├── __init__.py
│   │   ├── env.py                         # build_postgres_database_config, parse_postgres_url, secret validation
│   │   ├── exceptions.py                  # custom_exception_handler + 400/404/500 JSON views
│   │   ├── logging.py                     # SensitiveDataFilter, RequestContextFilter, redact_sensitive_text
│   │   ├── middleware.py                  # RequestIDMiddleware (contextvars + X-Request-ID)
│   │   ├── models.py                      # Abstract UUIDModel, TimeStampedModel, BaseModel
│   │   ├── pagination.py                  # StandardResultsSetPagination (20 default / 100 max)
│   │   ├── permissions.py                 # IsActiveUser, IsOwner, IsStaffOrReadOnly
│   │   ├── responses.py                   # success_response, error_response, is_enveloped
│   │   ├── tests.py                       # Core, health/readiness, DRF, config, logging & migration tests
│   │   ├── validators.py                  # normalize_email_address, validate_no_crlf, validate_non_blank
│   │   └── views.py                       # health_check, readiness_check (PostgreSQL SELECT 1)
│   └── apps/
│       ├── __init__.py
│       └── accounts/
│           ├── __init__.py
│           ├── admin.py                   # UserAdmin + ReadOnlyPasswordHashField forms
│           ├── apps.py                    # AccountsConfig (label="accounts")
│           ├── managers.py                # UserManager (lowercase email, privilege guardrails)
│           ├── models.py                  # Custom User (UUIDv4 PK, lowercase unique email, constraints)
│           ├── tests.py                   # Custom User, DB constraints, FK/M2M & UserAdmin tests
│           └── migrations/
│               ├── __init__.py
│               └── 0001_initial.py        # Initial accounts_user migration
└── docs/                                  # Phase 1 blueprint + Phase 2 & 3 docs (26 Markdown files)
```

---

## 2. Target Monorepo Structure (To Be Scaffolded in Phase 2+)

> **Preservation Note:** Do **not** create a duplicate frontend during Phase 2. Either migrate the root Vite shell cleanly into `frontend/` (converting `.tsx` → `.jsx` per approved ADR-002) or retain root as the frontend root and add `backend/` alongside it. The diagram below illustrates the clean dual-directory monorepo layout.

```text
mailgenius-ai/
├── README.md                              # High-level repo setup & quickstart
├── .gitignore
├── .env.example                           # Root summary of required variables (no secrets)
├── docker-compose.yml                     # Local Postgres, Redis, MinIO, Django, Celery, Vite
├── docs/                                  # Phase 1+ engineering documentation (EXISTS)
│   ├── README.md
│   ├── EXISTING_PROJECT_AUDIT.md
│   ├── PHASE_STATUS.md
│   ├── ASSUMPTIONS_AND_DECISIONS.md
│   ├── KNOWN_LIMITATIONS.md
│   ├── 01-product/
│   ├── 02-architecture/
│   ├── 03-design/
│   ├── 04-database/
│   ├── 05-api/
│   ├── 06-security/
│   ├── 07-workflows/
│   ├── 08-testing/
│   └── 09-roadmap/
│
├── infra/                                 # Deployment & CI/CD blueprints (Phase 2 & 20)
│   ├── render.yaml                        # Render web, worker, beat, Postgres, Redis
│   ├── vercel.json                        # Vercel SPA rewrites & security headers
│   └── nginx/                             # Optional local reverse proxy config
│
├── frontend/                              # React.js + JavaScript (ES2022) + Vite + Tailwind
│   ├── .env.example                       # VITE_API_BASE_URL, VITE_APP_NAME, etc.
│   ├── index.html
│   ├── package.json
│   ├── vite.config.js
│   ├── eslint.config.js
│   ├── public/
│   │   └── favicon.svg
│   └── src/
│       ├── main.jsx                       # React entry, QueryClientProvider, ThemeProvider, AuthProvider
│       ├── App.jsx                        # Root Router + ToastContainer + ErrorBoundary
│       ├── index.css                      # @import "tailwindcss"; + theme CSS tokens
│       ├── app/
│       │   ├── router.jsx                 # Centralized 64-route definition & lazy imports
│       │   ├── queryClient.js             # TanStack Query default stale/retry policies
│       │   └── constants.js               # Tones, lengths, categories, limits (mirrored from API)
│       ├── assets/                        # Brand logos, illustrations, static media
│       ├── context/
│       │   ├── AuthContext.jsx            # In-memory access token, current user, login/logout/refresh
│       │   ├── ThemeContext.jsx           # Light / Dark / System theme persistence
│       │   └── SidebarContext.jsx         # Expanded / collapsed / mobile drawer state
│       ├── services/
│       │   ├── apiClient.js               # Axios instance, auth interceptor, single-flight refresh
│       │   ├── errorMapper.js             # Normalizes API errors into user-friendly payloads
│       │   ├── authService.js
│       │   ├── userService.js
│       │   ├── aiService.js
│       │   ├── emailService.js
│       │   ├── templateService.js
│       │   ├── gmailService.js
│       │   ├── documentService.js
│       │   ├── automationService.js
│       │   ├── analyticsService.js
│       │   ├── subscriptionService.js
│       │   └── adminService.js
│       ├── hooks/
│       │   ├── useAuth.js
│       │   ├── useDebounce.js
│       │   ├── usePermission.js
│       │   ├── useAutosave.js
│       │   ├── useSpeechRecognition.js    # Module L browser mic/speech capture hook
│       │   └── useUnsavedChanges.js
│       ├── layouts/
│       │   ├── PublicLayout.jsx           # Sticky marketing navbar + container + footer
│       │   ├── AuthLayout.jsx             # Centered auth shell
│       │   ├── OnboardingLayout.jsx       # 7-step progress bar shell
│       │   ├── AppShell.jsx               # Global navbar + independently scrollable sidebar & main
│       │   ├── AccountLayout.jsx          # Secondary settings sub-navigation inside AppShell
│       │   └── AdminShell.jsx             # Admin-scoped AppShell with privacy notice
│       ├── components/
│       │   ├── ui/                        # Design system primitives (Button, Input, Select, Card, Modal, Toast, Dropdown, Table, Tabs, Badge, Skeleton, EmptyState, ErrorState, Switch, Tooltip)
│       │   ├── navigation/                # GlobalNavbar, AppSidebar, MobileDrawer, Breadcrumbs, PageHeader
│       │   ├── guards/                    # ProtectedRoute, VerifiedRoute, RoleRoute, GuestOnlyRoute
│       │   └── common/                    # ConfirmModal, QuotaBanner, CopyButton, DiffViewer, SanitizedHtmlView
│       ├── features/                      # Co-located domain-specific components & hooks
│       │   ├── public/
│       │   ├── auth/
│       │   ├── onboarding/
│       │   ├── dashboard/
│       │   ├── ai-generator/
│       │   ├── ai-editor/
│       │   ├── smart-reply/
│       │   ├── translator/
│       │   ├── summarizer/
│       │   ├── subject-generator/
│       │   ├── career/
│       │   ├── workspace/                 # TipTap EmailEditor, RecipientChips, AttachmentBar, SendConfirmModal
│       │   ├── templates/
│       │   ├── gmail/
│       │   ├── documents/
│       │   ├── voice/
│       │   ├── automation/
│       │   ├── analytics/
│       │   ├── account/
│       │   └── admin/
│       ├── pages/                         # Thin route-level page wrappers (64 pages grouped by domain)
│       │   ├── public/
│       │   ├── auth/
│       │   ├── onboarding/
│       │   ├── app/
│       │   ├── gmail/
│       │   ├── automation/
│       │   ├── account/
│       │   ├── admin/
│       │   └── errors/                    # NotFoundPage.jsx, ForbiddenPage.jsx
│       ├── utils/
│       │   ├── formatters.js              # Dates, IANA timezones, file sizes, token counts
│       │   ├── validators.js              # Email chips, password rules, placeholder syntax
│       │   └── sanitize.js                # DOMPurify wrapper for HTML rendering defense-in-depth
│       └── __tests__/                     # Vitest + React Testing Library unit/component suites
│
└── backend/                               # Python 3.11+ / Django 5 / DRF / Celery modular monolith
    ├── .env.example                       # Complete backend env keys (no secrets)
    ├── manage.py
    ├── pyproject.toml                     # Ruff, pytest, black/formatting config
    ├── requirements/
    │   ├── base.txt
    │   ├── dev.txt
    │   └── prod.txt
    ├── config/                            # Django project settings & entrypoints
    │   ├── __init__.py                    # Exports Celery app
    │   ├── settings/
    │   │   ├── base.py
    │   │   ├── dev.py
    │   │   ├── test.py
    │   │   └── prod.py
    │   ├── urls.py                        # Mounts /api/v1/ + OpenAPI schema routes
    │   ├── wsgi.py
    │   ├── asgi.py
    │   └── celery.py                      # Celery broker, queues, beat schedule, retry defaults
    ├── common/                            # Shared cross-cutting backend utilities
    │   ├── responses.py                   # Standard {success, message, data, errors} helpers
    │   ├── exceptions.py                  # Custom DRF exception handler (no raw stack traces)
    │   ├── pagination.py                  # Default 20 / max 100 paginator
    │   ├── permissions.py                 # IsEmailVerified, HasPermission, IsOwnerOrDeny, IsActiveOrgMember
    │   ├── encryption.py                  # MultiFernet / AES-256-GCM token encryption helpers
    │   ├── sanitizers.py                  # nh3/bleach HTML sanitizer & filename cleaner
    │   ├── throttles.py                   # Redis-backed custom DRF rate limit scopes
    │   ├── logging.py                     # Structured JSON formatter + PII/secret redaction filter
    │   ├── middleware.py                  # Request correlation ID & security headers middleware
    │   └── models.py                      # UUIDPrimaryKeyModel, TimeStampedModel, SoftDeleteModel
    ├── apps/                              # Modular monolith Django apps (strict domain boundaries)
    │   ├── accounts/                      # Users, Profiles, Organizations, Memberships, Roles, Permissions
    │   ├── authentication/                # Registration, Login, SimpleJWT, Refresh rotation, OTP, Sessions
    │   ├── ai_engine/                     # Centralized Gemini client, model registry, prompts/, schemas/, 10 services
    │   │   ├── client.py                  # Single google-genai client wrapper with timeout/retry
    │   │   ├── registry.py                # Centralized model config & verified language catalog
    │   │   ├── guardrails.py              # Untrusted-input delimiting, prompt-injection defense, output validation
    │   │   ├── prompts/                   # Versioned system & task prompt builders per capability
    │   │   ├── schemas/                   # Pydantic/Typed structured JSON output schemas
    │   │   └── services/                  # generator, editor, smart_reply, translator, summarizer, subjects, career, document_gen, voice_gen
    │   ├── emails/                        # GeneratedEmail, EmailVersion, EmailHistory, Attachment, EmailOperationLog, export
    │   ├── templates_library/             # System Template (14 categories), CustomTemplate, Favorite, placeholder engine
    │   ├── gmail_integration/             # OAuth code flow, ConnectedAccount, encrypted OAuthCredential, Gmail API client, drafts, send
    │   ├── documents/                     # Upload validation, S3 storage, Document, DocumentExtraction, async Celery parsers
    │   ├── automation/                    # ScheduledEmail, AutomationWorkflow, AutomationExecution, reminders, Celery beat/tasks
    │   ├── analytics/                     # Aggregated personal/org stats, AIUsageLog queries, CSV export
    │   ├── subscriptions/                 # Plan catalog, Subscription, BillingRecord, quota enforcement service
    │   ├── notifications/                 # In-app Notification model, email alert dispatch, user preferences
    │   ├── audit/                         # Append-only AuditLog model & recording service
    │   └── administration/                # Metadata-only admin views, status updates, system health checks
    └── tests/                             # Cross-module integration & security test suites
        ├── conftest.py
        ├── integration/
        └── security/
```

---

## 3. Architectural Boundary Rules

1. **Thin Views / Fat Services:** DRF views validate input via serializers, verify permissions/quotas, invoke a domain `services/` function, and return the standardized response envelope. Business logic does **not** live inside serializers or React components.
2. **No Cross-App Direct Writes:** App A must never mutate App B's tables directly; it calls App B's service interface (e.g., `automation` calls `gmail_integration.services.send_email()`).
3. **Single Gemini Entrypoint:** Only `apps/ai_engine/client.py` imports `google.genai`. Model names live solely in `apps/ai_engine/registry.py` backed by environment configuration.
4. **Single OAuth Credential Vault:** Only `apps/gmail_integration/services/credentials.py` decrypts `oauth_credentials`. Serializers never expose token fields.
5. **Independent Frontend Feature Folders:** Pages in `frontend/src/pages/` stay thin and compose widgets from `features/` and primitives from `components/ui/`.
