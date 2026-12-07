# MailGenius AI — Finalized 20-Phase Development Roadmap

**Status:** `[AUTHORITATIVE]` (Locked in Phase 01 — Do **not** alter phase sequence or scope without documenting a technical justification in [`../ASSUMPTIONS_AND_DECISIONS.md`](../ASSUMPTIONS_AND_DECISIONS.md))  
**Current Phase:** **PHASE 01 — Product Requirements and Complete Architecture** (Complete)  
**Next Recommended Phase:** **PHASE 02 — Project Setup and Development Environment**

---

## Exact 20-Phase Master Schedule

1. **PHASE 01 – Product Requirements and Complete Architecture** *(Current — Complete)*
2. **PHASE 02 – Project Setup and Development Environment**
3. **PHASE 03 – Database Design and Backend Foundation**
4. **PHASE 04 – Frontend Design System and Application Layout**
5. **PHASE 05 – Registration, Login, OTP and JWT Authentication**
6. **PHASE 06 – User Profiles, Onboarding, Roles and Security**
7. **PHASE 07 – Dashboard, Sidebar, Navigation and Main Pages**
8. **PHASE 08 – Email Workspace, Rich Text Editor and Email Management**
9. **PHASE 09 – Gemini API Integration and AI Engine**
10. **PHASE 10 – Advanced AI Email Generation and Personalization**
11. **PHASE 11 – Rewrite, Grammar, Tone, Shortening and Expansion**
12. **PHASE 12 – Smart Reply, Translation, Summarization and Subject Generator**
13. **PHASE 13 – Templates, Email History, Versions and Search**
14. **PHASE 14 – Google OAuth and Gmail Account Integration**
15. **PHASE 15 – Gmail Inbox, Threads, Drafts and Synchronization**
16. **PHASE 16 – Real Gmail Sending, Attachments and Delivery Management**
17. **PHASE 17 – Resume, Document AI and Voice-to-Email**
18. **PHASE 18 – Scheduling, Follow-ups and Email Automation**
19. **PHASE 19 – Analytics, Admin Dashboard, Subscriptions and Notifications**
20. **PHASE 20 – Complete Integration, Security, Testing and Deployment**

---

## Detailed Phase-by-Phase Blueprint

| Phase | Exact Title | Status | Prerequisites | Modules / Areas | Core Deliverables | Exit Criteria |
|---|---|---|---|---|---|---|
| **01** | **PHASE 01 – Product Requirements and Complete Architecture** | `[COMPLETE]` | None | All (Blueprint) | Existing project audit + 20 core docs under `docs/` covering PRD, features, roles, 64 pages, UI/UX, design system, 28 DB entities, ER diagrams, `/api/v1/`, security & threat model, 25 workflows, test strategy, roadmap. | All 20 acceptance criteria verified; existing starter preserved; zero premature code built. |
| **02** | **PHASE 02 – Project Setup and Development Environment** | `[NOT STARTED]` | Phase 01 + ADR-001/002 stack sign-off | Repo, Tooling, Infra | Resolve JS vs TS migration & Django vs sandbox runtime decision; initialize Git, monorepo folders (`frontend/`, `backend/`), ESLint/Ruff, split Django settings, `docker-compose.yml` (Postgres, Redis, MinIO), Celery app skeleton, `.env.example` keys, `/api/v1/health/`. | Frontend & backend boot cleanly; health endpoint returns `200`; linters & test runners execute. |
| **03** | **PHASE 03 – Database Design and Backend Foundation** | `[NOT STARTED]` | Phase 02 | Core DB, API Common | Core Django apps (`accounts`, `audit`, `common`), custom UUID `User` model, initial migrations for identity/RBAC/subscription plan tables, standard response envelopes, exception handler, pagination, Redis throttles, structured JSON log redactor, `drf-spectacular` OpenAPI UI. | Migrations apply cleanly against PostgreSQL; Swagger UI renders; envelope & redaction tests pass. |
| **04** | **PHASE 04 – Frontend Design System and Application Layout** | `[NOT STARTED]` | Phase 02 | UI System, Shells | Tailwind CSS light/dark theme tokens, 11 UI primitives (`Button`, `Input`, `Card`, `Modal`, `Toast`, `Dropdown`, `Table`, `Tabs`, `Skeleton`, `EmptyState`, `ErrorState`), `PublicLayout`, `AuthLayout`, `OnboardingLayout`, `AppShell` (independent scroll sidebar + navbar), `AdminShell`, public marketing/legal pages (`/`–`/faq`). | Independent scroll verified; light/dark toggle persists; WCAG contrast checks pass; responsive `360px–1920px`. |
| **05** | **PHASE 05 – Registration, Login, OTP and JWT Authentication** | `[NOT STARTED]` | Phases 03, 04 | Auth, OTP, Sessions | Argon2id password policy, register, login, logout, 6-digit hashed email OTP (10m TTL, 5 attempts, cooldown), forgot/reset password, `SimpleJWT` access (15m memory) + rotating HttpOnly refresh cookie with family reuse detection, Axios single-flight refresh interceptor, 5 auth pages. | Full register→OTP→login→refresh→logout tests pass; refresh reuse revokes family; rate limits return `429`. |
| **06** | **PHASE 06 – User Profiles, Onboarding, Roles and Security** | `[NOT STARTED]` | Phase 05 | Module O, RBAC | Seed 10 roles & granular permissions, `HasPermission` & `IsOwnerOrDeny` guards, 7-step onboarding wizard (`/onboarding/*`), profile/preferences/signature editor, password change, active session revocation screen, organization creation & membership scaffolding. | RBAC matrix unit tests pass; onboarding completes end-to-end; session revoke invalidates target device. |
| **07** | **PHASE 07 – Dashboard, Sidebar, Navigation and Main Pages** | `[NOT STARTED]` | Phases 04, 06 | App Navigation, Dashboard | Complete collapsible sidebar (248px/68px) + mobile drawer, global navbar (theme, notifications bell, user menu, quick search), `/app/dashboard` layout with live overview widgets, route guards (`ProtectedRoute`, `VerifiedRoute`, `RoleRoute`), `403`/`404` pages. | All sidebar routes navigate cleanly without layout shift; unauthorized routes redirect/deny properly. |
| **08** | **PHASE 08 – Email Workspace, Rich Text Editor and Email Management** | `[NOT STARTED]` | Phases 03, 07 | Module H | `generated_emails`, `email_versions`, `email_history`, `attachments` models; S3 private attachment upload/validation; TipTap rich-text + plain-text dual composer (`/app/compose`), To/CC/BCC chip inputs, debounced autosave, HTML sanitization, copy & export (`.txt`/`.html`/`.eml`). | Draft CRUD, autosave, attachment validation, export & XSS sanitization tests pass. |
| **09** | **PHASE 09 – Gemini API Integration and AI Engine** | `[NOT STARTED]` | Phases 03, 06 | AI Core | Centralized `apps.ai_engine` (`google-genai` SDK wrapper, `registry.py` model config & verified language catalog, prompt guardrail wrappers for untrusted input, JSON schema validator, timeout/retry handler, `ai_usage_logs` token accounting, quota pre-check). | Deterministic mock integration tests pass for happy path, timeout (`504`), safety block (`422`), bad JSON retry, and quota (`429`). |
| **10** | **PHASE 10 – Advanced AI Email Generation and Personalization** | `[NOT STARTED]` | Phases 08, 09 | Module A | `POST /api/v1/ai/generate/`, `/app/generate` 2-pane studio, 8 tones, 3 lengths, multi-variant comparison (1–3 variants), regeneration, recipient context, key points, profile preference injection, signature auto-append, one-click open in composer. | End-to-end prompt → variants → open in workspace → save works with accurate token logging. |
| **11** | **PHASE 11 – Rewrite, Grammar, Tone, Shortening and Expansion** | `[NOT STARTED]` | Phases 08, 09 | Module B | `POST /api/v1/ai/edit/` implementing all 12 independent operations (`grammar_fix`, `spelling_fix`, `restructure`, `rewrite_professional`, `rewrite_friendly`, `change_tone`, `shorten`, `expand`, `improve_clarity`, `paraphrase`, `formalize`, `proofread`), `/app/editor` split & accessible diff UI (`<ins>`/`<del>`), proofread annotations, new version checkpoint. | All 12 operations tested independently; diff honors non-color-only cues; chaining edits saves versions. |
| **12** | **PHASE 12 – Smart Reply, Translation, Summarization and Subject Generator** | `[NOT STARTED]` | Phase 09 | Modules C, D, E, F | Endpoints & pages for `/app/smart-reply` (intents, multi-option replies), `/app/translator` (Telugu, English, Hindi + registry, auto-detect, formal register, RTL support), `/app/summarizer` (brief/detailed/bullets, actions, dates, truncation warning), `/app/subject-generator` (non-deceptive subjects + char meter). | All 4 modules return validated structured JSON; Telugu/Hindi scripts render cleanly; prompt-injection fixtures pass. |
| **13** | **PHASE 13 – Templates, Email History, Versions and Search** | `[NOT STARTED]` | Phase 08 | Modules G, H | `templates`, `custom_templates`, `favorites` models; seed curated templates across all 14 categories; `/app/templates`, `/app/my-templates` (CRUD + `{{placeholder}}` personalization + HTML escaping), `/app/history` (search, multi-filter, pagination), `/app/history/:id/versions` (timeline, diff, non-destructive restore). | All 14 categories seeded; placeholder escaping prevents XSS; version restore creates `N+1` without erasing history. |
| **14** | **PHASE 14 – Google OAuth and Gmail Account Integration** | `[NOT STARTED]` | Phases 06, 08 | Module I (OAuth) | `connected_accounts` & `oauth_credentials` encrypted vault (`MultiFernet`), server-side Auth Code + PKCE + Redis `state` flow, incremental scopes (`compose` vs `compose+readonly`), multi-account limit check, primary toggle, auto-refresh under Redis lock, upstream revoke + disconnect, `/app/gmail/connect`, `/accounts`, `/settings`. | Zero raw tokens ever sent to frontend/logs; refresh & revoke tested; Google OAuth consent screen prepared. |
| **15** | **PHASE 15 – Gmail Inbox, Threads, Drafts and Synchronization** | `[NOT STARTED]` | Phase 14 | Module I (Read/Drafts) | Gmail proxy endpoints (`messages`, `threads`, `drafts`, `sent`, attachments stream), sanitized HTML reading view (remote images blocked by default), `/app/gmail/inbox`, `/messages/:id`, `/conversations`, `/drafts`, `/sent`, in-thread triggers for Smart Reply & Summarizer. | Cross-user account access returns `404`; revoked token marks `requires_reconnect`; remote images blocked by default. |
| **16** | **PHASE 16 – Real Gmail Sending, Attachments and Delivery Management** | `[NOT STARTED]` | Phases 08, 15 | Module I (Send) | `POST /api/v1/gmail/send/` with RFC-2822 MIME + attachment assembly (<=20 MB), mandatory `SendConfirmModal`, `Idempotency-Key` duplicate prevention, `pre_send` version snapshot, `email_operation_logs`, CRLF header injection protection, `gmail_send` anti-spam throttles. | Concurrent replay test executes **1** Gmail send; unconfirmed requests rejected; draft preserved on failure. |
| **17** | **PHASE 17 – Resume, Document AI and Voice-to-Email** | `[NOT STARTED]` | Phases 09, 10 | Modules J, K, L | `documents` & `document_extractions` models, magic-byte MIME verification (`python-magic`), async Celery text extraction (`pypdf`/`python-docx`), structured resume analysis, `/app/documents`, `/app/career` (10 flows + factual `grounding_checklist`), `/app/voice` (mic permissions, editable transcript, spoken-to-email). | Malicious upload suite rejected; image-only PDF fails gracefully; career assistant never fabricates credentials; mic fallback works. |
| **18** | **PHASE 18 – Scheduling, Follow-ups and Email Automation** | `[NOT STARTED]` | Phases 16, 17 | Module M | `scheduled_emails`, `automation_workflows`, `automation_executions` models; Celery Beat `SELECT FOR UPDATE SKIP LOCKED` dispatcher; bounded exponential retries; atomic cancel; follow-up reminders; `/app/automation/scheduled`, `/reminders`, `/workflows`, `/history`. | Dual-worker concurrency test produces **0** duplicate sends; canceled item never dispatches; failures emit notifications. |
| **19** | **PHASE 19 – Analytics, Admin Dashboard, Subscriptions and Notifications** | `[NOT STARTED]` | Phases 06, 18 | Modules N, O, P, Q | Verified usage analytics (`Recharts` + CSV export with formula neutralization), notification inbox & preferences, self-service data export (async ZIP) & account deletion (with OAuth revoke + S3 purge), `/app/account/*` pages, `/admin/*` (7 metadata-only governance pages), subscription quota enforcement & billing ledger. | Zero fake open/click metrics; zero private email bodies on `/admin/*`; append-only `audit_logs` enforced; export & delete work end-to-end. |
| **20** | **PHASE 20 – Complete Integration, Security, Testing and Deployment** | `[NOT STARTED]` | Phase 19 | QA, SecOps, Prod | Full Playwright E2E suite, security/IDOR/XSS/prompt-injection audit, `axe-core` WCAG 2.2 AA audit, k6 load testing (`<500 ms` p95 CRUD target), OpenAPI freeze, Vercel + Render + Managed Postgres/Redis + S3 deployment, backup/restore verification, Google OAuth verification submission prep. | All CI quality gates green; zero high/critical CVEs; production smoke tests verified; runbooks complete. |

---

## Dependency Graph Overview

```mermaid
flowchart LR
    P1[P01 Spec] --> P2[P02 Setup]
    P2 --> P3[P03 DB/API Core]
    P2 --> P4[P04 Design System]
    P3 --> P5[P05 Auth/OTP/JWT]
    P4 --> P5
    P5 --> P6[P06 Profile/RBAC]
    P6 --> P7[P07 Dashboard/Nav]
    P7 --> P8[P08 Workspace]
    P6 --> P9[P09 Gemini Core]
    P8 --> P10[P10 AI Generator]
    P9 --> P10
    P8 --> P11[P11 AI Editor]
    P9 --> P11
    P9 --> P12[P12 Reply/Trans/Sum]
    P8 --> P13[P13 Templates/Hist]
    P6 --> P14[P14 Gmail OAuth]
    P14 --> P15[P15 Inbox/Drafts]
    P8 --> P16[P16 Real Send]
    P15 --> P16
    P10 --> P17[P17 Docs/Career/Voice]
    P16 --> P18[P18 Automation]
    P17 --> P19[P19 Analytics/Admin/Subs]
    P18 --> P19
    P19 --> P20[P20 Test & Deploy]
```
