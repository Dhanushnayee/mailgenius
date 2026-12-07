# MailGenius AI — Engineering & Product Documentation Index

**Project:** MailGenius AI  
**Category:** AI-Powered Email Productivity and Communication Platform  
**Current Phase:** Phase 20 — Complete Integration, Security, Testing & Production Deployment  
**Documentation Status:** Phases 01–20 Documentation Complete  
**Last Updated:** 2026-12-06  

---

## Purpose

This directory contains the engineering, product, design, database, API, security, workflow, testing, and roadmap documentation for **MailGenius AI**. It serves as the single source of truth across all 20 phases of the development roadmap.

> **Status Distinction:** Everything described under `docs/` represents **planned and specified** architecture unless explicitly marked `[IMPLEMENTED]` or `[PARTIALLY COMPLETED]` in [`PHASE_STATUS.md`](./PHASE_STATUS.md). Through Phase 6, the Django/PostgreSQL foundation, real authentication (Phase 5), and user profiles, private avatars, 6-step onboarding, preferences, data export, and two-step account deletion (Phase 6) are implemented and verified by automated tests (`80/80` Django, `17/17` Vitest).

---

## Documentation Directory Structure

```text
docs/
├── README.md                              # Documentation index (this file)
├── EXISTING_PROJECT_AUDIT.md              # Mandatory Phase 1 audit of the existing workspace
├── PHASE_STATUS.md                        # Phase status, verification, and acceptance checklists (Phases 1–3)
├── PHASE_2_SETUP.md                       # Phase 2 setup & verification summary
├── PHASE_3_DATABASE_BACKEND.md            # Phase 3 database design, custom User, DRF & verification summary
├── PHASE_4_FRONTEND.md                    # Phase 4 frontend design system, layout shell & verification summary
├── PHASE_5_AUTHENTICATION.md              # Phase 5 real authentication architecture & verification summary
├── PHASE_6_USER_MANAGEMENT.md             # Phase 6 user profiles, onboarding, preferences & account summary
├── USER_PROFILE_ARCHITECTURE.md           # Phase 6 models, ER relationships, role foundation & frontend state
├── ONBOARDING_WORKFLOW.md                 # Phase 6 6-step onboarding flow, persistence & route gating
├── USER_PREFERENCES.md                    # Phase 6 AI writing, application & notification preference reference
├── ACCOUNT_PRIVACY.md                     # Phase 6 data transparency, JSON export & 2-step deletion policy
├── DEVELOPMENT_ENVIRONMENT.md             # Runtime prerequisites, env vars & troubleshooting
├── DEPENDENCY_INVENTORY.md                # Installed vs. deferred frontend & backend dependencies
├── PROJECT_STRUCTURE.md                   # Phase 2–3 implemented directory tree snapshot
├── ASSUMPTIONS_AND_DECISIONS.md           # Architectural Decision Records (ADRs) & open decisions
├── KNOWN_LIMITATIONS.md                   # External dependencies, limits, and risks
├── 01-product/
│   ├── PRODUCT_REQUIREMENTS.md            # Vision, goals, target users, NFRs, scope boundaries
│   ├── FEATURE_CATALOG.md                 # Detailed specification for Modules A through Q
│   ├── USER_ROLES.md                      # 10 roles & least-privilege RBAC permission matrix
│   └── PAGE_INVENTORY.md                  # Full inventory of all routes and pages (16 attributes each)
├── 02-architecture/
│   ├── SYSTEM_ARCHITECTURE.md             # Modular monolith, AI engine, Gmail integration & 10 Mermaid diagrams
│   ├── TECH_STACK.md                      # Target stack, existing starter divergence & migration rationale
│   └── PROJECT_STRUCTURE.md               # Actual Phase 4 layout + target monorepo conventions
├── 03-design/
│   ├── UI_UX_SPECIFICATION.md             # Global app shell, scroll isolation, layout & accessibility rules
│   ├── DESIGN_SYSTEM.md                   # Light/dark tokens, typography, spacing & component specs
│   └── UI_IMPLEMENTATION.md               # Implemented Phase 4 design system, scroll & component inventory
├── 04-database/
│   ├── DATABASE_DESIGN.md                 # 28 PostgreSQL entities, fields, constraints, indexes, retention
│   └── ER_DIAGRAM.md                      # Mermaid entity-relationship diagrams
├── 05-api/
│   └── API_SPECIFICATION.md               # /api/v1/ endpoint catalog, envelopes, OpenAPI & error handling
├── 06-security/
│   └── SECURITY_ARCHITECTURE.md           # Security controls, privacy compliance & 11-item threat model
├── 07-workflows/
│   └── USER_WORKFLOWS.md                  # 25 end-to-end step-by-step user journeys
├── 08-testing/
│   └── TEST_STRATEGY.md                   # Frontend, backend, integration, security & E2E test plan
└── 09-roadmap/
    └── DEVELOPMENT_ROADMAP.md             # Exact 20-phase delivery roadmap with exit criteria
```

---

## Complete Document Index

| # | Document | Category | Primary Audience | Summary |
|---|----------|----------|------------------|---------|
| 1 | [`README.md`](./README.md) | Root | All | Master index and navigation guide for project documentation. |
| 2 | [`EXISTING_PROJECT_AUDIT.md`](./EXISTING_PROJECT_AUDIT.md) | Audit | Engineering, Tech Lead | File-by-file inspection of the current repository, stack gaps, and preservation status. |
| 3 | [`01-product/PRODUCT_REQUIREMENTS.md`](./01-product/PRODUCT_REQUIREMENTS.md) | Product | Product, Engineering | Product vision, target personas (14 groups), scope, and measurable non-functional requirements. |
| 4 | [`01-product/FEATURE_CATALOG.md`](./01-product/FEATURE_CATALOG.md) | Product | Product, Engineering, QA | Functional specs, inputs/outputs, validation, and errors for Modules A–Q. |
| 5 | [`01-product/USER_ROLES.md`](./01-product/USER_ROLES.md) | Product / Security | Product, Backend, Security | 10-role hierarchy and granular least-privilege permission matrix across 8 domains. |
| 6 | [`01-product/PAGE_INVENTORY.md`](./01-product/PAGE_INVENTORY.md) | Product / UX | Product, Frontend, Design | Complete hierarchy of 60 pages with 16 documented attributes per page. |
| 7 | [`02-architecture/SYSTEM_ARCHITECTURE.md`](./02-architecture/SYSTEM_ARCHITECTURE.md) | Architecture | Engineering, Architects | Modular monolith, AI engine design, Gmail OAuth/API design, and 10 Mermaid diagrams. |
| 8 | [`02-architecture/TECH_STACK.md`](./02-architecture/TECH_STACK.md) | Architecture | Engineering, DevOps | Intended target stack (React JS + Django + Gemini + Celery) vs. current starter template. |
| 9 | [`02-architecture/PROJECT_STRUCTURE.md`](./02-architecture/PROJECT_STRUCTURE.md) | Architecture | Engineering | Proposed monorepo directory conventions for frontend, backend, workers, and docs. |
| 10 | [`03-design/UI_UX_SPECIFICATION.md`](./03-design/UI_UX_SPECIFICATION.md) | Design | Design, Frontend | Global shell, independent scrolling, layout density rules, responsive & WCAG 2.2 AA rules. |
| 11 | [`03-design/DESIGN_SYSTEM.md`](./03-design/DESIGN_SYSTEM.md) | Design | Design, Frontend | Light/dark theme tokens, type/spacing scales, shadows, radii, and component standards. |
| 12 | [`04-database/DATABASE_DESIGN.md`](./04-database/DATABASE_DESIGN.md) | Database | Backend, DBA | Full catalog of 28 logical entities with types, keys, constraints, indexes, and retention. |
| 13 | [`04-database/ER_DIAGRAM.md`](./04-database/ER_DIAGRAM.md) | Database | Backend, DBA, Architects | Mermaid ER diagrams (master overview and domain-focused views). |
| 14 | [`05-api/API_SPECIFICATION.md`](./05-api/API_SPECIFICATION.md) | API | Frontend, Backend, QA | Versioned `/api/v1/` inventory, response envelopes, rate limits, OpenAPI plan, and error handling. |
| 15 | [`06-security/SECURITY_ARCHITECTURE.md`](./06-security/SECURITY_ARCHITECTURE.md) | Security | Security, Backend, DevOps | Auth hardening, token encryption, prompt-injection defense, privacy, and 11-threat model. |
| 16 | [`07-workflows/USER_WORKFLOWS.md`](./07-workflows/USER_WORKFLOWS.md) | Workflows | Product, Engineering, QA | 25 end-to-end user journeys mapping UI, API, DB, external services, and error states. |
| 17 | [`08-testing/TEST_STRATEGY.md`](./08-testing/TEST_STRATEGY.md) | QA | QA, Engineering | Testing pyramid, tooling plan, security tests, E2E journeys, and CI quality gates. |
| 18 | [`09-roadmap/DEVELOPMENT_ROADMAP.md`](./09-roadmap/DEVELOPMENT_ROADMAP.md) | Roadmap | All | Authoritative 20-phase roadmap with dependencies, deliverables, and exit criteria. |
| 19 | [`PHASE_STATUS.md`](./PHASE_STATUS.md) | Governance | All | Current phase tracking and Phase 1 20-point acceptance criteria verification. |
| 20 | [`ASSUMPTIONS_AND_DECISIONS.md`](./ASSUMPTIONS_AND_DECISIONS.md) | Governance | Product, Engineering | Architectural Decision Records (ADRs), core assumptions, and unresolved user questions. |
| 21 | [`KNOWN_LIMITATIONS.md`](./KNOWN_LIMITATIONS.md) | Governance | Product, Engineering, Ops | External quotas, Google OAuth verification, runtime caveats, and mitigation plans. |
| 22 | [`PHASE_2_SETUP.md`](./PHASE_2_SETUP.md) | Setup (Phase 2) | Engineering, DevOps | Phase 2 inspection, reused assets, configured frontend/backend & verification log. |
| 23 | [`DEVELOPMENT_ENVIRONMENT.md`](./DEVELOPMENT_ENVIRONMENT.md) | Setup (Phase 2) | Engineering | Runtime prerequisites, env vars, commands, DB readiness & troubleshooting reference. |
| 24 | [`DEPENDENCY_INVENTORY.md`](./DEPENDENCY_INVENTORY.md) | Setup (Phase 2) | Engineering, Security | Installed package versions (frontend & backend) vs. intentionally deferred packages. |
| 25 | [`PROJECT_STRUCTURE.md`](./PROJECT_STRUCTURE.md) | Setup (Phase 2) | Engineering | Actual implemented Phase 2 directory tree vs. planned Phase 3–20 directories. |
| 26 | [`PHASE_3_DATABASE_BACKEND.md`](./PHASE_3_DATABASE_BACKEND.md) | Backend (Phase 3) | Backend, DBA, Security | Phase 3 inspection, PostgreSQL config, custom `User` model, migrations, DRF foundation, security & test log. |
| 27 | [`03-design/UI_IMPLEMENTATION.md`](./03-design/UI_IMPLEMENTATION.md) | Design (Phase 4) | Frontend, Design, QA | Implemented design tokens, Light/Dark themes, independent scroll architecture, and 24-component inventory. |
| 28 | [`PHASE_4_FRONTEND.md`](./PHASE_4_FRONTEND.md) | Frontend (Phase 4) | Frontend, Engineering | Phase 4 inspection, reused code, new modules, 32 configured routes, verification log, and deferred scope. |
| 29 | [`PHASE_5_AUTHENTICATION.md`](./PHASE_5_AUTHENTICATION.md) | Auth (Phase 5) | Engineering, Security | Phase 5 real authentication architecture, migrations, test results, and email provider notes. |
| 30 | [`05-api/AUTHENTICATION_API.md`](./05-api/AUTHENTICATION_API.md) | API (Phase 5) | Frontend, Backend, QA | `/api/v1/auth/*` request/response contracts, status codes, cookies, CSRF, and OpenAPI routes. |
| 31 | [`06-security/AUTHENTICATION_SECURITY.md`](./06-security/AUTHENTICATION_SECURITY.md) | Security (Phase 5) | Security, Backend | Argon2id, HttpOnly JWT rotation/blacklist, OTP/reset HMAC hashing, lockout, CSRF, and prod checks. |
| 32 | [`07-workflows/AUTHENTICATION_WORKFLOWS.md`](./07-workflows/AUTHENTICATION_WORKFLOWS.md) | Workflows (Phase 5) | Product, Engineering, QA | End-to-end flows for registration, OTP verification, login, refresh, logout, and password reset. |
| 33 | [`PHASE_6_USER_MANAGEMENT.md`](./PHASE_6_USER_MANAGEMENT.md) | User Mgmt (Phase 6) | Engineering, Product | Phase 6 master summary, migrations, routes, Pillow dependency, and deferred scope. |
| 34 | [`USER_PROFILE_ARCHITECTURE.md`](./USER_PROFILE_ARCHITECTURE.md) | Architecture (Phase 6) | Backend, Frontend, DBA | 1:1 profile/preference models, concurrency, timezone sync, role foundation, and React context. |
| 35 | [`ONBOARDING_WORKFLOW.md`](./ONBOARDING_WORKFLOW.md) | Workflows (Phase 6) | Product, Frontend, QA | 6-step onboarding wizard, skip/resume/restart flows, and `ProtectedRoute` gating. |
| 36 | [`USER_PREFERENCES.md`](./USER_PREFERENCES.md) | Preferences (Phase 6) | Product, Engineering | AI writing, application theme/format, and notification preference schemas & defaults. |
| 37 | [`ACCOUNT_PRIVACY.md`](./ACCOUNT_PRIVACY.md) | Privacy (Phase 6) | Security, Legal, Users | Stored data transparency, safe JSON export, and two-step deletion with 30-day purge window. |
| 38 | [`05-api/PROFILE_AND_ACCOUNT_API.md`](./05-api/PROFILE_AND_ACCOUNT_API.md) | API (Phase 6) | Frontend, Backend, QA | Complete contracts for `/api/v1/{profile,onboarding,preferences,account}/*` and password change. |
| 39 | [`06-security/USER_DATA_SECURITY.md`](./06-security/USER_DATA_SECURITY.md) | Security (Phase 6) | Security, Backend | Ownership isolation, role tampering rejection, Pillow avatar sanitization, and audit redaction. |
| 40 | [`PHASE_14_GOOGLE_OAUTH.md`](./PHASE_14_GOOGLE_OAUTH.md) | Integrations (Phase 14) | Engineering, Security, Ops | Server-side Google OAuth 2.0 flow, Google Cloud setup, `Fernet`/`MultiFernet` encryption, models, and troubleshooting. |
| 41 | [`05-api/PHASE_14_GOOGLE_OAUTH_API.md`](./05-api/PHASE_14_GOOGLE_OAUTH_API.md) | API (Phase 14) | Frontend, Backend, QA | Complete contracts for `/api/v1/integrations/google/{connect,callback,status,account,verify,disconnect}/`. |
| 42 | [`PHASE_15_GMAIL_INBOX_SYNC.md`](./PHASE_15_GMAIL_INBOX_SYNC.md) | Integrations (Phase 15) | Engineering, Security, Ops | Read-only Gmail inbox, incremental consent, MIME sanitization, selective/incremental sync, and Phase 16 handoff notes. |
| 43 | [`05-api/PHASE_15_GMAIL_API.md`](./05-api/PHASE_15_GMAIL_API.md) | API (Phase 15) | Frontend, Backend, QA | Complete contracts for all 16 `/api/v1/gmail/*` read-only mailbox and synchronization endpoints. |
| 44 | [`PHASE_16_GMAIL_SENDING.md`](./PHASE_16_GMAIL_SENDING.md) | Integrations (Phase 16) | Engineering, Security, Ops | Real Gmail sending architecture, incremental `gmail.send` OAuth, RFC 5322 MIME builder, attachment security, idempotency, and safe reconciliation. |
| 45 | [`05-api/PHASE_16_GMAIL_SENDING_API.md`](./05-api/PHASE_16_GMAIL_SENDING_API.md) | API (Phase 16) | Frontend, Backend, QA | Complete contracts for all 11 `/api/v1/gmail/{send,attachments,sent}/*` endpoints and honest delivery status values. |
| 46 | [`PHASE_17_RESUME_DOCUMENT_VOICE_AI.md`](./PHASE_17_RESUME_DOCUMENT_VOICE_AI.md) | Productivity AI (Phase 17) | Engineering, Security, Ops | Resume AI, Document AI, and Voice-to-Email architecture, pure-Python parsers, BM25 chunk retrieval, disclaimers, and env config. |
| 47 | [`05-api/PHASE_17_RESUME_DOCUMENT_VOICE_API.md`](./05-api/PHASE_17_RESUME_DOCUMENT_VOICE_API.md) | API (Phase 17) | Frontend, Backend, QA | Complete contracts for all 22 `/api/v1/{resume,documents,voice}/*` endpoints and status codes. |
| 48 | [`PHASE_18_SCHEDULING_FOLLOWUPS_AUTOMATION.md`](./PHASE_18_SCHEDULING_FOLLOWUPS_AUTOMATION.md) | Automation (Phase 18) | Engineering, Security, Ops | Email scheduling, strict IANA/DST handling, durable PostgreSQL worker, optional Celery adapters, follow-ups, controlled automation rules, and persistent notifications. |
| 49 | [`05-api/PHASE_18_SCHEDULING_AUTOMATION_API.md`](./05-api/PHASE_18_SCHEDULING_AUTOMATION_API.md) | API (Phase 18) | Frontend, Backend, QA | Complete contracts for `/api/v1/{scheduled-emails,follow-ups,automations}/*` endpoints, notification mark-read routes, and DST error shapes. |
| 50 | [`PHASE_19_ANALYTICS_ADMIN_BILLING_NOTIFICATIONS.md`](./PHASE_19_ANALYTICS_ADMIN_BILLING_NOTIFICATIONS.md) | SaaS Core (Phase 19) | Engineering, Security, Ops | User analytics, Admin Dashboard RBAC & governance, configurable plans, centralized entitlements, Stripe webhook verification, and extended notifications. |
| 51 | [`05-api/PHASE_19_ANALYTICS_BILLING_API.md`](./05-api/PHASE_19_ANALYTICS_BILLING_API.md) | API (Phase 19) | Frontend, Backend, QA | Complete contracts for `/api/v1/{analytics,plans,subscriptions,billing,admin,notifications}/*` endpoints. |
| 52 | [`PHASE_20_FINAL_INTEGRATION_SECURITY_DEPLOYMENT.md`](./PHASE_20_FINAL_INTEGRATION_SECURITY_DEPLOYMENT.md) | Release (Phase 20) | All | Complete Phase 1–20 integration inventory, defects fixed, migration graph audit, and release readiness summary. |
| 53 | [`PRODUCTION_DEPLOYMENT_GUIDE.md`](./PRODUCTION_DEPLOYMENT_GUIDE.md) | Deployment (Phase 20) | DevOps, Backend, Frontend | PostgreSQL, Render/Gunicorn, worker, private S3 storage, Vercel SPA, external service activation, and rollback guide. |
| 54 | [`SECURITY_AUDIT.md`](./SECURITY_AUDIT.md) | Security (Phase 20) | Security, Engineering | Full-stack security control matrix, resolved Phase 20 findings, and residual risk mitigations. |
| 55 | [`TESTING_AND_QA.md`](./TESTING_AND_QA.md) | QA (Phase 20) | QA, Engineering | Multi-layer test pyramid, exact commands, Phase 20 test coverage, and GitHub Actions CI gates. |
| 56 | [`API_INTEGRATION_REFERENCE.md`](./API_INTEGRATION_REFERENCE.md) | API (Phase 20) | Frontend, Backend, QA | Canonical `/api/v1/*` domain-to-frontend-service contract map, error codes, cookies, CSRF, and refresh contract. |
| 57 | [`ROLE_PERMISSION_MATRIX.md`](./ROLE_PERMISSION_MATRIX.md) | Security (Phase 20) | Product, Security, Backend | Authoritative implemented roles (`individual`..`admin`), frontend vs. backend RBAC, and plan entitlements. |
| 58 | [`ENVIRONMENT_CONFIGURATION.md`](./ENVIRONMENT_CONFIGURATION.md) | Config (Phase 20) | DevOps, Engineering | Complete frontend `VITE_*` and backend `.env` variable catalog with defaults and production fail-fast rules. |
| 59 | [`OPERATIONS_RUNBOOK.md`](./OPERATIONS_RUNBOOK.md) | Operations (Phase 20) | SRE, Ops, Admins | Health probes, request correlation, DB backup/restore, worker triage, Fernet/JWT/Stripe key rotation, and incident playbooks. |

---

## Recommended Reading Order

1. **New to the project:** `EXISTING_PROJECT_AUDIT.md` → `01-product/PRODUCT_REQUIREMENTS.md` → `09-roadmap/DEVELOPMENT_ROADMAP.md`
2. **Backend / DB Engineers:** `02-architecture/SYSTEM_ARCHITECTURE.md` → `04-database/DATABASE_DESIGN.md` → `04-database/ER_DIAGRAM.md` → `05-api/API_SPECIFICATION.md` → `06-security/SECURITY_ARCHITECTURE.md`
3. **Frontend / UI Engineers:** `01-product/PAGE_INVENTORY.md` → `03-design/UI_UX_SPECIFICATION.md` → `03-design/DESIGN_SYSTEM.md` → `07-workflows/USER_WORKFLOWS.md`
4. **QA / Security Engineers:** `01-product/FEATURE_CATALOG.md` → `01-product/USER_ROLES.md` → `06-security/SECURITY_ARCHITECTURE.md` → `08-testing/TEST_STRATEGY.md`

---

## Documentation Conventions

- **Status Tags:** `[IMPLEMENTED]`, `[PARTIAL]`, `[DOCUMENTED]`, `[PLANNED]`, `[NOT IMPLEMENTED]`.
- **Cross-References:** Large definitions live in a single canonical file and are referenced via relative Markdown links to avoid drift.
- **No Secrets:** Actual API keys, OAuth client secrets, JWT signing keys, or user credentials must never be committed to documentation.
- **Change Control:** Updating the 20-phase roadmap, database schema, or API contracts requires updating the relevant doc and logging an ADR in [`ASSUMPTIONS_AND_DECISIONS.md`](./ASSUMPTIONS_AND_DECISIONS.md).
