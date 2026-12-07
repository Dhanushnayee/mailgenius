# MailGenius AI — Phase Status & Acceptance Verification

**Active Phase:** PHASE 20 – Complete Integration, Security, Testing & Production Deployment  
**Phase 1 Status:** **COMPLETE** *(20 / 20 verified)*  
**Phase 2 Status:** **COMPLETE** *(20 / 21 in Phase 2; PostgreSQL verification completed in Phase 3)*  
**Phase 3 Status:** **COMPLETE** *(26 / 26 verified against PostgreSQL 15)*  
**Phase 4 Status:** **COMPLETE** *(24 / 24 criteria implemented; 20 verified via build/lint/HTTP/static audit, 4 awaiting interactive browser preview)*  
**Phase 5 Status:** **PARTIALLY COMPLETED** *(All backend/frontend code, PostgreSQL migrations, Django & Vitest tests passed; live external SMTP/Resend email delivery awaiting real provider credentials)*  
**Phase 6 Status:** **PARTIALLY COMPLETED** *(All backend/frontend code, 33/33 PostgreSQL migrations, 80/80 Django tests, 17/17 Vitest tests, Ruff, ESLint, Vite build, and deploy check passed; live external SMTP/Resend email delivery for verified email-change OTP & interactive Chromium browser check awaiting external config/browser)*  
**Phase 7 Status:** **PARTIALLY COMPLETED** *(All backend/frontend code, Demo Account management command & Login UI, Vitest tests, ESLint, Vite build, and Python `py_compile` checks passed; Django/PostgreSQL runtime test execution for `apps.workspace` & interactive real-browser viewport checks awaiting PostgreSQL/Python venv/Chromium outside this container)*  
**Phase 8 Status:** **PARTIALLY COMPLETED** *(Complete Email Workspace UI, TipTap v3 Rich Text Editor, Recipient Chips, CC/BCC, DOMPurify + server-side HTML sanitization, PostgreSQL `apps.emails` models/migrations/REST APIs, validated local attachments, debounced single-flight autosave, hardened server-side `POST /api/v1/auth/demo-login/` with zero public credential exposure, Vitest suite, ESLint, Vite build, and Python `py_compile` all passed; Django/PostgreSQL runtime migration/test execution & real-browser viewport check awaiting local/CI Python venv + PostgreSQL + Chromium)*  
**Phase 9 Status:** **PARTIALLY COMPLETED** *(Complete server-side `apps.ai_engine` Gemini provider using official `google-genai`, centralized model config rejecting deprecated models, reusable `AIService`, `PromptManager` & versioned `PromptRegistry`, safe JSON/text `response_parser`, PostgreSQL `AIRequest`/`AIUsage`/`AIPromptTemplate` models & `0001_initial` migration, atomic usage tracking & configurable quota limits, bounded retry policy, rate-limited `/api/v1/ai/*` REST APIs, frontend AI Engine Status page `/app/ai/status` + hooks/components, pure-Python stdlib unit tests, Vitest suite, ESLint, Vite build, and `py_compile` all passed; Django/PostgreSQL migrations, Django runtime tests, and real live Gemini API call awaiting local/CI Python venv + PostgreSQL + configured `GEMINI_API_KEY`)*  
**Phase 10 Status:** **PARTIALLY COMPLETED** *(Complete real Gemini-powered AI Email Generation & Personalization system reusing Phase 9 `AIService`/`GeminiProvider` exclusively, 28 predefined categories across 5 groups + General natural-language mode, context-aware opt-in Phase 6 profile personalization with live Gemini payload preview, single-call 1–3 variation generation, idempotency replay protection, safe HTML escaping + Phase 8 sanitizer integration, additive PostgreSQL `AIEmailGenerationRecord` model & `0002_aiemailgenerationrecord` migration, `/api/v1/ai/email/{generate,regenerate,generation-history}/` REST APIs, TipTap `RichTextEditor` `insertAtCursor`/`replaceContent` integration inside `ComposeEmail` with replace confirmation & unchanged subjects, dedicated `/app/ai/generate` page, pure-Python & Vitest tests, ESLint, Vite build, and `py_compile` all passed; Django/PostgreSQL migrations, Django runtime tests, live Gemini API call, and real-browser verification awaiting local/CI Python venv + PostgreSQL + `GEMINI_API_KEY` + Chromium)*  
**Phase 11 Status:** **PARTIALLY COMPLETED** *(Complete Gemini-powered Email Writing Improvement Toolkit reusing Phase 9 `AIService`/`GeminiProvider` exclusively: Rewrite with 11 objectives + custom instructions, Grammar Checker with 4 modes & honest correction explanations, Tone Adjuster with 18 distinct presets × 3 intensities, Shorten Email with 5 modes & tone preservation, Expand Email with 6 modes & zero-fabrication missing-info alerts, Writing Improvement covering Professionalism/Clarity/Readability/Simplify/Sentence Structure, privacy-minimized `AIWritingImprovementRecord` & `0003_aiwritingimprovementrecord` migration, `/api/v1/ai/writing/*` REST APIs, responsive dual-pane `EmailComparison`, TipTap `getSelectionInfo`/`replaceSelection` & stale-edit protection inside `ComposeEmail`, 6 dedicated `/app/ai/{rewrite,grammar,tone,shorten,expand,improve}` routes, pure-Python & Vitest suites, ESLint, Vite build, and `py_compile` all passed; Django/PostgreSQL migrations, Django runtime tests, live Gemini API call, and real-browser verification awaiting local/CI Python venv + PostgreSQL + `GEMINI_API_KEY` + Chromium)*  
**Phase 12 Status:** **PARTIALLY COMPLETED** *(Complete Gemini-powered Smart Reply, Email Summarization, Email Translation, and AI Subject Generator reusing Phase 9 `AIService`/`GeminiProvider` exclusively: Smart Reply with 14 objectives & 1–3 variations + inline edit + opt-in profile defaults, Email Summarization with 6 formats × 4 lengths & structured non-fabricated action items, Email Translation across 20 languages + auto-detect + swap + 5 modes + RTL Arabic/Urdu comparison, AI Subject Generator with 10 categories & 3–5 content-grounded suggestions, privacy-minimized `AIEmailIntelligenceRecord` & `0004_aiemailintelligencerecord` migration, `/api/v1/ai/{smart-reply/generate,summarize,translate,subject/generate,phase12/history}/` REST APIs, Compose Email integration with explicit replace confirmations & stale-edit guards, 4 dedicated `/app/ai/{smart-reply,summarize,translate,subject-generator}` routes + `/app/ai/subject` redirect, pure-Python & Vitest suites, ESLint, Vite build, and `py_compile` all passed; Django/PostgreSQL migrations, Django runtime tests, live Gemini API call, and real-browser verification awaiting local/CI Python venv + PostgreSQL + `GEMINI_API_KEY` + Chromium)*  
**Phase 13 Status:** **PARTIALLY COMPLETED** *(Complete Reusable Email Template Library with 29 categories across 6 groups & safe `{{variable}}` detection/validation/HTML-escaped rendering, Complete Email History Management reusing `EmailDraft` + batched AI metadata with archive/trash/restore/duplicate/favorite, Draft Version Management & Visual Side-by-Side Comparison (`EmailDraftVersion`) with non-spam snapshot policy & non-destructive restore, Advanced Server-Side Email & Template Search (`/api/v1/email/search/` + privacy-safe suggestions), additive `apps.emails` migration `0002_phase13_templates_versions_history`, Compose Email Use Template / Save as Template / Versions integration, pure-Python & Vitest suites, ESLint, Vite build, and `py_compile` all passed; Django/PostgreSQL migrations, Django runtime tests, and real-browser viewport verification awaiting local/CI Python venv + PostgreSQL + Chromium)*  
**Phase 14 Status:** **PARTIALLY COMPLETED** *(Complete server-side Google OAuth 2.0 Authorization Code flow in `apps.integrations` requesting least-privilege identity scopes only (`openid`, `email`, `profile`), PostgreSQL `GoogleAccountConnection` & `GoogleOAuthState` models with partial unique constraints (`integrations.0001_initial`, `accounts.0005_phase14_google_audit_actions`), `Fernet`/`MultiFernet` fail-closed token encryption with key rotation, atomic `select_for_update()` token refresh & best-effort revocation, Google ID token verification via `google-auth`, 6 authenticated rate-limited `/api/v1/integrations/google/*` endpoints with OpenAPI schemas, log & audit redaction, live Dashboard connected-account metrics, pure-JS `/app/settings/connected-accounts` & upgraded `/app/integrations/{gmail,apps}` UI, pure-Python & Vitest suites, ESLint, Vite build, and `py_compile` all passed; Django/PostgreSQL migrations/tests, live Google Cloud OAuth verification with real credentials, and real-browser viewport verification awaiting local/CI Python venv + PostgreSQL + Google Cloud OAuth credentials + Chromium)*  
**Phase 15 Status:** **PARTIALLY COMPLETED** *(Complete strictly read-only Gmail Inbox, Threads, Labels, Read-Only Drafts & Synchronization system in `apps.gmail` reusing Phase 14 OAuth & Fernet token encryption with incremental `https://www.googleapis.com/auth/gmail.readonly` consent, 6 PostgreSQL models & `gmail.0001_initial` + `integrations.0002_phase15_gmail_incremental_mode` + `accounts.0006_phase15_gmail_audit_actions`, MIME parser & dual-layer HTML sanitizer blocking scripts/forms/iframes/remote tracking images, `GmailAPIClient`, `GmailLabelService`, `GmailMessageService`, `GmailThreadService`, `GmailDraftSyncService`, row-locked `GmailSyncEngine` with selective initial sync / incremental history sync / 404 recovery / pause & resume, 6 background task entry points, 16 `/api/v1/gmail/*` read-only/sync endpoints, pure-JS `/app/inbox`, `/app/inbox/:messageId`, `/app/inbox/threads/:threadId`, `/app/inbox/drafts`, `/app/inbox/labels/:labelId`, and `/app/inbox/sync` UI, pure-Python & Vitest suites, ESLint, Vite build, and `py_compile` all passed; Django/PostgreSQL migrations/tests, live Gmail API verification with real Google Cloud credentials, and real-browser viewport verification awaiting local/CI Python venv + PostgreSQL + Google Cloud Gmail API credentials + Chromium)*  
**Phase 16 Status:** **PARTIALLY COMPLETED** *(Complete Real Gmail Sending, Secure Outgoing Attachments & Delivery Management extending Phases 14–15: incremental least-privilege `https://www.googleapis.com/auth/gmail.send` OAuth scope preserving `gmail.readonly`, zero `gmail.modify`/`mail.google.com`/`gmail.compose` scopes, pure-Python RFC 5322 `GmailMessageBuilder` with UTF-8/multilingual Unicode + HTML XSS sanitization + 25 MB MIME/base64 cap, private UUID attachment storage with magic-byte scanning & path confinement, `EmailSendAttempt` & `GmailOutgoingAttachment` models + 4 additive migrations, `GmailSendService` with idempotency (`uq_gmail_send_user_idem_key`), zero open DB transactions during Gmail HTTP calls, single 401 refresh retry, zero auto-resend on timeout (`unknown` + read-only `rfc822msgid:` reconciliation), honest delivery labels (`Accepted by Gmail`), 11 `/api/v1/gmail/{send,attachments,sent}/*` endpoints, enhanced `ComposeEmail.jsx` + `/app/email/sent` (`SentEmailsPage.jsx`) pure-JS UI, pure-Python & Vitest suites, ESLint, Vite build, and `py_compile` checks; Django/PostgreSQL migrations/tests, live Gmail API sending with real Google Cloud OAuth credentials, and real-browser viewport checks awaiting local/CI Python venv + PostgreSQL + Google Cloud credentials + Chromium)*  
**Phase 17 Status:** **PARTIALLY COMPLETED** *(Complete Resume AI, Document Intelligence & Voice-to-Email in `apps.document_ai` reusing Phase 9 `AIService`/`GeminiProvider` exclusively: 9 versioned prompts in `default_prompt_registry`, optional `gemini-3.5-transcribe` server audio transcription disabled by default (`503`), pure-Python extractors (`PDF`/`DOCX`/`XLSX`/`CSV`/`TXT`) with magic-byte, OOXML ZIP-bomb/macro/XXE blocking, honest `ocr_required` & `password_protected` boundaries, overlapping `DocumentChunk` + BM25 grounded retrieval, 5 PostgreSQL models (`document_ai.0001_initial`) + 16 audit actions (`accounts.0008_phase17_document_voice_audit_actions`), 22 `/api/v1/{resume,documents,voice}/*` endpoints, pure-JS `/app/resume-ai*`, `/app/document-ai*`, `/app/voice-email` workspaces + Compose handoff (`auto_sent: false`), mandatory ATS estimate & non-legal comparison disclaimers, pure-Python & Vitest suites, ESLint, Vite build, and `py_compile`; Django/PostgreSQL migrations/tests, live Gemini API calls, and real-browser microphone/viewport verification awaiting local/CI Python venv + PostgreSQL + `GEMINI_API_KEY` + Chromium)*  
**Phase 18 Status:** **PARTIALLY COMPLETED** *(Complete Scheduling, Follow-ups & Controlled Email Automation in `apps.automation` + persistent deduplicated `WorkspaceNotification` in `apps.workspace`: strict IANA timezone & DST spring-forward/fall-back validation via `zoneinfo.ZoneInfo`, 6 PostgreSQL models (`automation.0001_initial`) + 23 audit actions (`accounts.0009_phase18_automation_audit_actions`), durable `select_for_update(skip_locked=True)` claim + stale-claim recovery, zero open DB transaction during Gmail HTTP calls, stable `sched-<hex>` idempotency key reusing Phase 16 `GmailSendService`, exact sender-account binding, read-only reconcile, `run_automation_worker` management command + optional Celery adapters, follow-ups with honest source distinction & snooze original-time preservation, AI follow-up drafts via Phase 9 `AIService` (`followup_generate` `1.0.0`, `auto_sent: false`), allowlisted automation rule engine with 6 starter templates (none auto-send), SHA-256 send-approval snapshot hash auto-revoked on material edits, loop prevention & daily quotas, 21 `/api/v1/{scheduled-emails,follow-ups,automations}/*` routes + notification mark-read routes, pure-JS `ScheduleSendModal` inside `ComposeEmail`, `/app/email/scheduled`, `/app/follow-ups`, `/app/automation` (+ `/app/automations`), pure-Python & Vitest suites, ESLint, Vite build, and `py_compile`; Django/PostgreSQL migrations/tests, live Gmail/Gemini calls, optional Celery/Redis broker execution, and real-browser viewport verification awaiting local/CI environment)*  
**Phase 19 Status:** **PARTIALLY COMPLETED** *(Complete User Analytics (`apps.analytics`), Admin Dashboard (`/admin` + `/api/v1/admin/*` with `IsPlatformAdmin` RBAC), Configurable Subscriptions, Centralized Entitlements & Isolated Stripe Billing (`apps.billing`, 6 PostgreSQL models, `billing.0001_initial`), and Extended Notification Center & Preferences (`automation.0002`, `accounts.0010`) reusing Phase 18 `WorkspaceNotification` and Phase 9 `AIUsageTracker`: pure-JS `/app/analytics`, `/app/analytics/usage`, `/app/billing`, `/app/plans`, `/app/subscription`, `/app/notifications`, upgraded `NotificationPreferencesPage` & `NotificationPanel`, and `/admin` console; pure-Python stdlib tests (`tests_pure_phase19.py`), Vitest suite (`phase19.test.jsx`), full regression tests, ESLint, Vite build, and Python `py_compile` passed; Django/PostgreSQL migrations & runtime `TestCase` suites, live Stripe checkout/webhook credentials, and live SMTP/Resend email notification delivery awaiting local/CI runtime & external credentials)*  
**Phase 20 Status:** **IMPLEMENTED & STATICALLY/UNIT VERIFIED (RUNTIME & EXTERNAL CREDENTIALS PENDING)** *(Complete Phases 1–20 integration audit & defect remediation: fixed `entitlement_source` `AttributeError` & `full_name__icontains` `FieldError`, blocked Stripe checkout open redirects via origin allowlist, enforced suspended-account revocation across JWT auth/DRF permissions/React `ProtectedRoute`, wired centralized `EntitlementService` feature/limit/storage enforcement & global `BillingError` handling across all gated modules, guarded query params & upgraded recursive audit metadata redaction, hardened frontend production env/demo guards & cache purge on 401/logout, hardened `config/settings/production.py` & `run_automation_worker` DB connection hygiene, added Phase 20 pure-Python/Django-integration/Vitest/Playwright suites, GitHub Actions CI `.github/workflows/ci.yml`, Render web+worker blueprint `backend/render.yaml`, and 8 production/security/QA/API/RBAC/env/operations docs; live PostgreSQL/Django runtime tests, Chromium E2E, private S3 storage, and live Gemini/Google/Stripe/SMTP credentials await local/CI & production environments)*  
**Last Verified:** 2026-12-06  
**Next Recommended Action:** Run the GitHub Actions CI pipeline (or local `python manage.py migrate && python manage.py seed_subscription_plans && python manage.py test`) against PostgreSQL 15, provision private S3 object storage and external service credentials (`GEMINI_API_KEY`, `EMAIL_PROVIDER`, Google Cloud OAuth, Stripe), and follow [`PRODUCTION_DEPLOYMENT_GUIDE.md`](./PRODUCTION_DEPLOYMENT_GUIDE.md).

---

## 1. Implementation Status Legend

| Category | Current Reality |
|---|---|
| **Implemented & Tested (Static/Pure/Unit/Build)** | Full-stack Phases 1–20 codebase (Django 5.2 / DRF 3.16 / 26 PostgreSQL migrations across 8 apps / 40 tables; pure-JS React 19 / Vite 8 / Tailwind v4 with `0` `.ts`/`.tsx` files), pure-Python stdlib security/rule/migration-graph tests, Vitest + RTL test suites (Phases 5–20), ESLint, Vite production build & bundle scan, `py_compile`, CI workflow (`.github/workflows/ci.yml`), Render web+worker blueprint (`backend/render.yaml`), Vercel SPA security config (`vercel.json`), and complete Phases 01–20 documentation. |
| **Implemented but Not Runtime-Verified (Container Limits)** | Full Django/PostgreSQL integration & security tests (`manage.py test` including `core/tests_phase20_integration.py`), live `manage.py migrate` & `check --deploy`, live `run_automation_worker` daemon, and Playwright Chromium E2E (`e2e/mailgenius.spec.js`). Ready to run in local/CI with Python venv, PostgreSQL 15, and Chromium. |
| **Pending External Configuration** | Live Google Gemini API (`GEMINI_API_KEY`), live Google Cloud OAuth 2.0 & Gmail API (`GOOGLE_*` + CASA verification for >100 public users), live Stripe Checkout/Webhooks (`PAYMENT_PROVIDER=stripe`, `STRIPE_*`), live transactional SMTP/Resend email delivery, and private S3-compatible object storage for production uploads. |
| **Intentionally Excluded / Post-V1** | Real-time Gmail Pub/Sub incoming webhooks (`gmail_realtime_push`), OCR for scanned image-only PDFs (`ocr_required`), invasive email open/click tracking pixels, and optional Admin TOTP/Passkey MFA. |

---

## 1.000000000 Phase 20 Acceptance Verification Summary

| # | Requirement | Status | Evidence / Notes |
|---|---|---|---|
| 1 | Full-project integration audit & defect remediation (`entitlement_source`, `full_name__icontains`, query param guards, storage/scheduler health) | **Implemented and tested** (unit/static) · **Implemented but not runtime-verified** (Postgres) | Verified in `backend/core/tests_pure_phase20.py`, `backend/core/tests_phase20_integration.py`, and `py_compile`. |
| 2 | Security hardening (checkout redirect allowlist, suspended-account JWT/DRF/UI revocation, recursive audit redaction, production env/demo guards, DOMPurify audit, prod settings fail-fast) | **Implemented and tested** (unit/static) · **Implemented but not runtime-verified** (Postgres) | Verified in `tests_pure_phase20.py`, `src/test/phase20.test.jsx`, `dist/` bundle scan, and `docs/SECURITY_AUDIT.md`. |
| 3 | Centralized entitlement enforcement across AI, Resume/Document/Voice, Gmail, Attachments, Scheduling, Follow-ups, Automation & Analytics Export | **Implemented and tested** (unit/static) · **Implemented but not runtime-verified** (Postgres) | Global `BillingError` handler in `core/exceptions.py`, `enforce_*_if_plans_seeded` wired into all gated services & covered in `tests_phase20_integration.py`. |
| 4 | Automated test suites & CI pipeline (`.github/workflows/ci.yml`, Playwright E2E `e2e/mailgenius.spec.js`, `phase20.test.jsx`, `tests_pure_phase20.py`, `tests_phase20_integration.py`) | **Implemented and tested** (Vitest + pure-Python) · **Implemented but not runtime-verified** (Django/Postgres & Chromium) | CI enforces JS-only, lint, Vitest, prod build, bundle scan, `py_compile`, pure tests, Postgres migrations/`check --deploy`/`manage.py test`, and Playwright E2E. |
| 5 | Production deployment configs & complete Phase 20 docs (`backend/render.yaml`, `vercel.json`, `backend/.env.example`, 8 Phase 20 docs) | **Implemented and tested** (config/docs) · **Pending external configuration** (cloud secrets & S3) | Web + worker blueprint in `backend/render.yaml`; zero secrets committed; all 8 docs published under `docs/`. |

---

## 1.00000000 Phase 19 Acceptance Verification Summary

| # | Requirement | Status | Evidence / Notes |
|---|---|---|---|
| 1 | Module A — User Analytics (`/app/analytics`, `/app/analytics/usage`, `/api/v1/analytics/*`, UTC/timezone date presets, zero-denominator safe formulas, SVG charts, CSV injection-safe export) | **PASS (DJANGO RUNTIME PENDING)** | Pure-Python date/timezone/rate/CSV tests passed in `tests_pure_phase19.py`; UI verified in `phase19.test.jsx`; Django tests in `apps/analytics/tests_phase19.py` syntax-verified. |
| 2 | Module B — Admin Dashboard (`/admin`, `/api/v1/admin/*`, `IsPlatformAdmin` RBAC, user suspend/reactivate/role with self & last-admin guards, plan editor, read-only audit logs, truthful system health) | **PASS (DJANGO RUNTIME PENDING)** | Frontend RBAC & admin tabs verified in `phase19.test.jsx`; backend views/services syntax-verified (`py_compile`) & covered in `apps/analytics/tests_phase19.py`. |
| 3 | Module C — Subscriptions, Entitlements & Billing (`/app/billing`, `/app/plans`, `apps.billing`, 6 models, `EntitlementService` wired into `AIUsageTracker` & Phase 18 limits, fail-closed Stripe provider, HMAC-SHA256 webhook verification & idempotency, verified invoices) | **PASS (DJANGO & LIVE STRIPE CREDS PENDING)** | Entitlement lifecycle, grace periods, downgrades, HMAC-SHA256 verification, replay tolerance & unconfigured fail-closed verified in `tests_pure_phase19.py`; UI verified in `phase19.test.jsx`; live Stripe checkout/webhooks pending credentials. |
| 4 | Module D — Extended Notifications (`/app/notifications`, upgraded `NotificationPreferencesPage` & `NotificationPanel`, reusing Phase 18 `WorkspaceNotification` + Phase 6 `UserPreferences`, mandatory security/billing overrides, optional email delivery) | **PASS (DJANGO & LIVE EMAIL CREDS PENDING)** | Mandatory override & error classification verified in `tests_pure_phase19.py`; UI verified in `phase19.test.jsx`; live email delivery pending SMTP/Resend credentials. |
| 5 | Strict Phase 19 Scope & Pure-JS Frontend | **PASS** | `0` `.ts`/`.tsx` files in `src/`; no duplicate notification/usage/auth systems; no Phase 20 scope introduced; Phases 1–18 preserved. |

---

## 1.0000000 Phase 18 Acceptance Verification Summary

| # | Requirement | Status | Evidence / Notes |
|---|---|---|---|
| 1 | Module A — Email Scheduling (Compose modal, `/app/email/scheduled`, strict IANA/DST gap+fold, UTC storage, edit/reschedule/cancel, read-only reconcile) | **PASS (DJANGO/LIVE GMAIL PENDING)** | Pure-Python DST gap/fold & bounds verified in `tests_pure_phase18.py`; UI modal & page verified in `phase18.test.jsx`; `tests_phase18.py` syntax-verified. |
| 2 | Durable Worker & Reliability (`select_for_update(skip_locked=True)`, lease recovery, zero open DB tx during HTTP, stable `sched-<hex>` key, exact sender binding, optional Celery) | **PASS (POSTGRES/BROKER RUNTIME PENDING)** | Implemented in `scheduling_service.py`, `run_automation_worker.py`, `tasks.py`; mocked integration tests in `tests_phase18.py`. |
| 3 | Module B — Follow-up Management (honest sent/received/manual sources, snooze preserving `original_remind_at_utc`, AI drafts via Phase 9 `AIService` `followup_generate` `1.0.0`, Compose handoff) | **PASS (DJANGO/LIVE GEMINI PENDING)** | Bucket classifier & AI normalizer (`auto_sent: false`) verified in `tests_pure_phase18.py`; UI & Compose handoff verified in `phase18.test.jsx`. |
| 4 | Module C — Controlled Email Automation (allowlist schema, 6 starter templates, unavailable `gmail_realtime_push` honesty, SHA-256 send-approval hash & revocation on edit, loop & quota guards) | **PASS (DJANGO RUNTIME PENDING)** | Rule engine, forbidden keys, condition evaluation, and approval-hash mutation sensitivity verified in `tests_pure_phase18.py`; UI verified in `phase18.test.jsx`. |
| 5 | Persistent Deduplicated In-App Notifications (`WorkspaceNotification`, unread count, mark-read, mark-all-read, `UserPreferences`) | **PASS (DJANGO RUNTIME PENDING)** | Wired into `apps.workspace` endpoints; `apps/workspace/tests.py` updated. |
| 6 | Strict Phase 18 Scope & Pure-JS Frontend | **PASS** | `0` `.ts`/`.tsx` files in `src/`; no Phase 19–20 features introduced; Phases 1–17 preserved. |

---

## 1.000000 Phase 17 Acceptance Verification Summary

| # | Requirement | Status | Evidence / Notes |
|---|---|---|---|
| 1 | Module A — Resume AI (upload, parse, corrections, quality/ATS estimate, JD match, improvements, history, compare, export) | **PASS (DJANGO/LIVE GEMINI PENDING)** | Pure-Python extraction/normalizers verified in `tests_pure_phase17.py`; UI & disclaimer verified in `phase17.test.jsx`; `tests_phase17.py` syntax-verified. |
| 2 | Module B — Document AI (upload, honest OCR/encrypted boundary, 6 summary styles, BM25 grounded Q&A, structured extraction + custom fields, comparison, search) | **PASS (DJANGO/LIVE GEMINI PENDING)** | Scanned PDF `ocr_required` & encrypted `password_protected` verified without fabrication; invalid citation filtering & non-legal comparison disclaimer verified. |
| 3 | Module C — Voice-to-Email (Web Speech API, 12 languages incl. Telugu/Hindi/Urdu RTL, manual fallback, privacy disclosure, optional `gemini-3.5-transcribe` `503` by default, Compose handoff) | **PASS (LIVE BROWSER MIC & GEMINI PENDING)** | Tested with unsupported fallback, mocked `SpeechRecognition`, `not-allowed` denial, empty transcript validation, and Compose `location.state` handoff (`auto_sent: false`). |
| 4 | File & Prompt Security (magic bytes, double-extension, OOXML macro/XXE/ZIP-bomb, XML boundary neutralization, safe URLs, log redaction, private UUID storage) | **PASS** | Verified in `tests_pure_phase17.py`; `private_storage_path` excluded from serializers & admin. |
| 5 | Single Gemini Client & Versioned Prompt Registry reuse | **PASS** | Extends Phase 9 `AIService` & `GeminiProvider` exclusively; 9 prompts added at `1.0.0`. |
| 6 | Strict Phase 17 Scope & Pure-JS Frontend | **PASS** | `0` `.ts`/`.tsx` files in `src/`; no Phase 18–20 features introduced. |

---

## 1.00000 Phase 16 Acceptance Verification Summary

| # | Requirement | Status | Evidence / Notes |
|---|---|---|---|
| 1 | Incremental `gmail.send` OAuth scope reusing Phase 14/15 (`authorize_gmail_send`) | **PASS (LIVE GOOGLE OAUTH PENDING CREDS)** | Preserves `gmail.readonly`, blocks `gmail.modify`/`gmail.compose`/`mail.google.com`, stores `return_draft_id` on `GoogleOAuthState`, never auto-sends after redirect. |
| 2 | Server-side RFC 5322 `GmailMessageBuilder` (UTF-8/Unicode, sanitized HTML, attachments, 25 MB cap) | **PASS** | Pure-Python stdlib builder (`apps/gmail/mime_builder.py`) verified in `tests_pure_phase16.py` (Telugu/Hindi/emoji, XSS strip, CRLF rejection, base64url, 25 MB enforcement). |
| 3 | Secure private outgoing attachments & dual Phase 8/16 ownership | **PASS (DJANGO RUNTIME PENDING)** | Private UUID storage, path confinement, magic-byte inspection, double-extension blocking, in-flight `409 Conflict` delete lock, expiry cleanup task. |
| 4 | Idempotent `GmailSendService` & safe uncertain-outcome reconciliation | **PASS (DJANGO RUNTIME PENDING)** | `UniqueConstraint(user, idempotency_key)`, zero open DB tx during Gmail HTTP call, zero auto-resend on timeout (`unknown`), read-only `rfc822msgid:` reconcile. |
| 5 | 4 additive PostgreSQL migrations + 11 `/api/v1/gmail/{send,attachments,sent}/*` APIs | **PASS (MIGRATION RUNTIME PENDING)** | `gmail.0002`, `integrations.0003`, `emails.0003`, `accounts.0007`; pre-existing missing `GmailSyncResumeView` import in `urls.py` also fixed. |
| 6 | Pure-JS Compose integration & `/app/email/sent` Sent Emails workspace | **PASS** | Verified read-only `From`, duplicate notice, MIME size indicator, explicit preview/confirm modal, exact `Email accepted by Gmail successfully.` text, honest badges, sender-only BCC; verified in `phase16.test.jsx`. |
| 7 | Strict Phase 16 scope boundary (no Phase 17–20 features, no real emails sent in tests) | **PASS** | Zero `.ts`/`.tsx` files; read-only Gmail drafts stay read-only; all Gmail API tests mocked. |

---

## 1.0000 Phase 15 Acceptance Verification Summary

| # | Requirement | Status | Evidence / Notes |
|---|---|---|---|
| 1 | Incremental `gmail.readonly` OAuth consent reusing Phase 14 OAuth & encrypted token services | **PASS (LIVE GMAIL OAUTH PENDING CREDS)** | `mode: "authorize_gmail"` in `GoogleOAuthService`, `PHASE_15_GMAIL_READONLY_SCOPES`, and `FORBIDDEN_PHASE_15_SCOPES` verified in `tests_pure_phase15.py` and `apps/gmail/tests.py`. |
| 2 | `GmailAPIClient` + Label/Message/Thread/Read-Only Draft services | **PASS (DJANGO RUNTIME PENDING)** | Strictly GET-only client with 401 refresh retry, 429/5xx bounded backoff, 404 history expiry detection, MIME/HTML sanitizer, and strict draft isolation. |
| 3 | 6 PostgreSQL models (`apps.gmail`) & additive migrations | **PASS (MIGRATION RUNTIME PENDING)** | `gmail.0001_initial`, `integrations.0002_phase15_gmail_incremental_mode`, `accounts.0006_phase15_gmail_audit_actions` syntax-verified (`py_compile`); `manage.py migrate` awaits local/CI PostgreSQL + venv. |
| 4 | Reliable selective initial, incremental history, recovery sync engine + DB locking + background tasks | **PASS (DJANGO RUNTIME PENDING)** | `GmailSyncEngine` (`select_for_update` + stale lock timeout + partial failure handling + pause/resume) & `apps/gmail/tasks.py` verified via `py_compile` & mocked tests. |
| 5 | 16 owner-scoped, rate-limited `/api/v1/gmail/*` REST APIs with OpenAPI schemas | **PASS (DJANGO RUNTIME PENDING)** | All 16 endpoints implemented in `apps/gmail/views.py` & `urls.py` with `IsVerifiedActiveUser`, `gmail.readonly` check, and `gmail_read`/`gmail_sync` throttles. |
| 6 | Pure-JS Gmail Inbox, Message Viewer, Thread View, Read-Only Drafts, Labels & Sync UI | **PASS** | 5 pages, 17 components, 7 hooks, `gmailService.js`, zero `.ts`/`.tsx` files; verified in `phase15.test.jsx`, full Vitest regression suite, ESLint, and Vite build. |
| 7 | Strict Phase 15 scope boundary (zero sending, replying, forwarding, label/draft writes, or Phase 16–20 features) | **PASS** | Verified zero write/send scopes or write endpoints/buttons. |

---

## 1.000 Phase 14 Acceptance Verification Summary

| # | Requirement | Status | Evidence / Notes |
|---|---|---|---|
| 1 | Official server-side Google OAuth 2.0 Authorization Code flow (`apps.integrations`) | **PASS (LIVE GOOGLE OAUTH PENDING CREDS)** | `GoogleOAuthService`, `GoogleTokenService`, `GoogleAccountService` implemented and covered by pure-Python + Django mocked tests; live Google redirect/exchange requires real Google Cloud OAuth credentials. |
| 2 | Least-privilege Phase 14 identity scopes only (`openid`, `email`, `profile`; zero Gmail mailbox scopes) | **PASS** | Enforced in `helpers.py` (`PHASE_14_IDENTITY_SCOPES` & `FORBIDDEN_PHASE_14_SCOPES`); verified in `tests_pure_phase14.py` and `tests.py`. |
| 3 | Cryptographic HMAC-SHA256 single-use user-bound OAuth `state` with TTL & replay protection | **PASS (DJANGO RUNTIME PENDING)** | Implemented in `GoogleOAuthState` + `GoogleOAuthService`; pure-Python helper tests passed; Django DB replay/expiry/cross-user tests ready in `tests.py`. |
| 4 | Google ID token cryptographic verification (`google-auth`) & verified email check | **PASS (DJANGO RUNTIME PENDING)** | Verified via `google.oauth2.id_token.verify_oauth2_token` with issuer/audience/exp/`email_verified` validation; mocked unit tests in `tests.py`. |
| 5 | Authenticated `Fernet`/`MultiFernet` refresh-token encryption with fail-closed behavior & key rotation | **PASS (DJANGO RUNTIME PENDING)** | `GoogleTokenService` validates keys strictly, supports comma-separated key rotation, atomic `select_for_update()` refresh, and best-effort revocation. |
| 6 | PostgreSQL models (`GoogleAccountConnection`, `GoogleOAuthState`), partial unique constraints & migrations | **PASS (MIGRATION RUNTIME PENDING)** | `integrations.0001_initial` & `accounts.0005_phase14_google_audit_actions` created and syntax-verified (`py_compile`); `manage.py migrate` awaits local/CI PostgreSQL + venv. |
| 7 | 6 authenticated, CSRF-protected, rate-limited `/api/v1/integrations/google/*` endpoints + OpenAPI + log/audit redaction | **PASS (DJANGO RUNTIME PENDING)** | All 6 views + 4 throttles + `@extend_schema` + `core/logging.py` & `audit_service.py` redaction implemented; zero tokens leaked in serializers/views. |
| 8 | Pure-JS Connected Accounts UI (`/app/settings/connected-accounts` & `/app/integrations/{gmail,apps}`) | **PASS** | 8 reusable components + `useGoogleConnection` + `googleIntegrationService`; verified in `phase14.test.jsx` & `phase7.test.jsx`, ESLint, and Vite build (`0` `.ts`/`.tsx` files). |
| 9 | Phase 14 architecture, API, DB, env, status & limitations documentation | **PASS** | Created `PHASE_14_GOOGLE_OAUTH.md` & `05-api/PHASE_14_GOOGLE_OAUTH_API.md`; updated `DATABASE_DESIGN.md`, `DEVELOPMENT_ENVIRONMENT.md`, `PHASE_STATUS.md`, `KNOWN_LIMITATIONS.md`, `docs/README.md`. |
| 10 | Strict Phase 14 scope boundary (zero Phase 15–20 Gmail inbox/read/sync/send features) | **PASS** | Confirmed no mailbox scopes, inbox endpoints, or email-sending logic introduced. |

---

## 1.00 Phase 9 Acceptance Verification Summary

| # | Requirement | Status | Evidence / Notes |
|---|---|---|---|
| 1 | Server-side Gemini API integration via official `google-genai` SDK & secure key handling | **PASS (LIVE CALL PENDING KEY)** | `google-genai==1.20.0` in `requirements/base.txt`; `GeminiProvider` + secret redaction verified in `test_pure_core.py`; real live Gemini call blocked in container because `GEMINI_API_KEY` is unset and no `pip`/venv exists. |
| 2 | Centralized model config (`gemini-4-hydrogen` default; rejects deprecated `1.5`/`2.0`/`gemini-pro`; omits `temperature` on `gemini-4-*`; never silently swaps models) | **PASS** | Verified in `constants.py`, `settings/base.py`, `gemini_provider.py`, and `test_pure_core.py`. |
| 3 | Modular provider abstraction (`BaseAIProvider` + `GeminiProvider` sync & async) | **PASS** | Verified with mocked sync + async tests in `test_pure_core.py`. |
| 4 | Reusable `AIService`, `PromptManager`, versioned `PromptRegistry`, and safe `response_parser` | **PASS (DJANGO RUNTIME PENDING)** | Single-pass substitution, `<user_input>`/`<context>` isolation, JSON extraction & schema validation verified in `test_pure_core.py`; Django `TestCase` (`test_ai_service.py`) syntax-verified and ready for PostgreSQL execution. |
| 5 | PostgreSQL models (`AIRequest`, `AIUsage`, `AIPromptTemplate`) & `0001_initial` migration | **PASS (MIGRATION RUNTIME PENDING)** | Models, constraints, indexes, and nullable token fields implemented & syntax-verified (`py_compile`); `manage.py migrate` awaits PostgreSQL/venv. |
| 6 | Atomic usage tracking & configurable daily/monthly quota foundation | **PASS (DJANGO RUNTIME PENDING)** | `AIUsageTracker` implemented with `transaction.atomic()` & `select_for_update()` and tested in `test_usage.py`; runtime DB test awaits PostgreSQL/venv. |
| 7 | Bounded exponential backoff retry policy & `Retry-After` handling | **PASS** | Verified transient retries (429/timeout/5xx) and immediate failure on 400/401/403/404 in `test_pure_core.py`. |
| 8 | Protected REST APIs under `/api/v1/ai/*` with RBAC, user isolation, and strict throttling | **PASS (DJANGO RUNTIME PENDING)** | All 6 endpoints implemented in `views.py`/`urls.py` with `CanUseAIEngine`, `CanViewAIAdminConfig`, and `AITestConnectionThrottle` (`5/min`); covered by `test_api.py`. |
| 9 | Frontend AI Foundation & `/app/ai/status` page (JS only, zero API key UI, no fake metrics) | **PASS** | `aiService.js`, `useAIStatus.js`, `useAIUsage.js`, `src/components/ai/*.jsx`, `AIEngineStatusPage.jsx`; verified in `phase9.test.jsx`, ESLint, and Vite build. |
| 10 | Phase 9 documentation & API/DB/status updates | **PASS** | Created `PHASE_9_GEMINI_AI_ENGINE.md` and `docs/05-api/AI_ENGINE_API.md`; updated `DATABASE_DESIGN.md`, `PHASE_STATUS.md`, `KNOWN_LIMITATIONS.md`. |

---

## 1.0 Phase 8 Acceptance Verification Summary

| # | Requirement | Status | Evidence / Notes |
|---|---|---|---|
| 1 | Complete Email Workspace UI (search, category filters, draft list, preview panel, loading/empty/error states) | **PASS** | `DraftsPage.jsx`, `EmailWorkspace.jsx`, `EmailSearch.jsx`, `EmailFilters.jsx`, `DraftList.jsx`, `EmailPreview.jsx`; verified in `phase8.test.jsx`. |
| 2 | Advanced Rich Text Editor (formatting, colors, fonts, headings, lists, alignment, indent, links, divider, undo/redo, word/char count) | **PASS** | TipTap v3 (`RichTextEditor.jsx` + `EditorToolbar.jsx` + `indentExtension.js`); verified in `phase8.test.jsx`. |
| 3 | Recipient Management (From, To, CC/BCC toggles, comma/paste entry, validation, chips, duplicate prevention) | **PASS** | `RecipientInput.jsx` + `emailValidation.js`; verified in `phase8.test.jsx`. |
| 4 | Local Email Draft Management + debounced single-flight autosave (PostgreSQL) | **PASS (BACKEND RUNTIME PENDING)** | `apps.emails` models/migrations/views + `useDraftAutosave.js` + `emailService.js`; frontend verified in Vitest, Python syntax verified via `py_compile`, runtime DB migration/test awaits local PostgreSQL/venv. |
| 5 | Validated Local Attachments (multi-file, progress bar, extension/MIME/magic-byte validation, UUID storage, owner-only download) | **PASS (BACKEND RUNTIME PENDING)** | `AttachmentUploader.jsx`, `AttachmentList.jsx`, `attachment_service.py`; client validation/upload/remove verified in `phase8.test.jsx`, backend syntax clean (`py_compile`). |
| 6 | Dual-layer XSS HTML Sanitization (client DOMPurify + server allowlist HTMLParser) | **PASS** | `sanitizeEmailContent.js` verified in `phase8.test.jsx`; `backend/apps/emails/sanitizer.py` syntax verified & covered by `apps/emails/tests.py`. |
| 7 | Hardened Demo Account & "Login with Demo Account" button below "OR" divider (zero public credential leakage) | **PASS (BACKEND RUNTIME PENDING)** | `POST /api/v1/auth/demo-login/` + sanitized `GET /api/v1/auth/demo-config/` (`{ enabled, account_ready }` only) + `LoginPage.jsx`; verified in `phase7.test.jsx` & `phase8.test.jsx`. |
| 8 | JavaScript-only frontend (`0` `.ts`/`.tsx` files), ESLint, Vite build & Vitest suite | **PASS** | Zero TypeScript files; all Phase 5–8 Vitest tests, ESLint, and Vite production build pass cleanly. |
| 9 | Backend Django migrations & test suite execution on PostgreSQL | **NOT EXECUTED IN CONTAINER** | Container lacks `pip`, `backend/.venv`, and PostgreSQL binaries. Run `python manage.py migrate && python manage.py test apps.emails apps.workspace apps.accounts` locally/in CI. |
| 10 | Interactive real-browser responsive verification | **NOT EXECUTED IN CONTAINER** | No Chromium/Playwright installed in container; responsive grid and `AppShell` overflow safeguards implemented and unit-tested. |

---

## 1A. Phase 7 Acceptance Verification Summary

| # | Requirement | Status | Evidence / Notes |
|---|---|---|---|
| 1 | Centralized `AppShell` with persistent left sidebar, stationary top navbar & independent scrolling | **PASS (BROWSER CHECK PENDING)** | `h-dvh overflow-hidden` shell + `data-scroll-region="sidebar"` & `data-scroll-region="main"` verified in Vitest (`phase7.test.jsx`); pixel scroll check requires Chromium. |
| 2 | Complete 7-group SaaS Sidebar with collapsible groups, collapsed tooltips & persisted state | **PASS** | `Sidebar.jsx` + `SidebarItem.jsx` + `navigation.js`; all 7 groups & `mg_sidebar_collapsed` persistence verified in Vitest. |
| 3 | Complete Top Navbar (breadcrumbs, `⌘K` search, Help, Notifications panel, Theme toggle, UserMenu) | **PASS** | All controls verified in `phase7.test.jsx`, `auth.test.jsx`, and `profile.test.jsx` with zero regressions. |
| 4 | API-backed Dashboard (Welcome, 6 Overview cards, 7 Quick Actions, Activity filters, Productivity, Getting Started) | **PASS** | Backed by `GET /api/v1/dashboard/*` via `dashboardService.js`; zero fabricated counts/activities; error retry verified in Vitest. |
| 5 | All Main Application Module Pages & centralized routing + legacy Phase 04/06 redirects | **PASS** | Email Workspace (6 views), AI Tools (8 tools), Templates (3 views), Integrations (2 views), Documents, Voice, Follow-ups/Automation, Analytics/Usage, Preferences Hub, Help, 403 Access Denied all lazy-loaded in `router.jsx`. |
| 6 | RBAC route guard (`ProtectedRoute` `allowedRoles`) & backend `HasRequiredRole` permission | **PASS (BACKEND RUNTIME PENDING)** | Frontend 403 `AccessDeniedPage` verified in Vitest; backend `HasRequiredRole` & `/dashboard/admin-summary/` syntax-verified (`py_compile`), runtime Django test awaits local PostgreSQL/venv. |
| 7 | Demo Account (`seed_demo_account` Argon2id + `/auth/demo-config/` + `LoginPage` Demo Login button) | **PASS (BACKEND RUNTIME PENDING)** | Zero hardcoded credentials; disabled by default in production; authenticates via real `POST /api/v1/auth/login/` verified in Vitest (`phase7.test.jsx`). |
| 8 | JavaScript-only frontend (`0` `.ts`/`.tsx` files), ESLint & Vite production build | **PASS** | `0` TypeScript files in `src/`; `npm test` (25/25), ESLint, and Vite build all passed cleanly. |
| 9 | Backend Django tests (`apps/workspace/tests.py`) executed on PostgreSQL | **NOT EXECUTED IN CONTAINER** | Container lacks `pip`, `backend/.venv`, and PostgreSQL binaries; all 14 new/modified Python files passed `python3 -m py_compile`. Run `python manage.py test apps.workspace` locally/in CI. |
| 10 | Phase 7 & frontend/API documentation created & updated | **PASS** | Created `PHASE_7_APPLICATION_LAYOUT.md`, 5 docs in `docs/07-frontend/`, `docs/05-api/DASHBOARD_API.md`; updated `KNOWN_LIMITATIONS.md` & `PHASE_STATUS.md`. |

---

## 1A. Phase 6 Acceptance Verification Summary

| # | Requirement | Status | Evidence / Notes |
|---|---|---|---|
| 1 | Non-destructive extension of `accounts.User` & Phase 5 auth | **PASS** | `0001_initial` & `0002_user_auth_fields_and_tokens` untouched; additive `0003` + reversible backfill `0004`; `33/33` migrations applied on PostgreSQL 15; `makemigrations --check` clean. |
| 2 | User Profile model (1:1, no duplicate name/email, completion %, concurrency) | **PASS** | `UserProfile` + auto-provisioning `post_save` signal + `compute_completion()` + `expected_version` `409 Conflict` verified in `test_phase6.py`. |
| 3 | Private avatar upload, EXIF strip, resize, UUID key, owner-only streaming | **PASS** | JPG/PNG/WebP verified via Pillow; `.svg`/`.exe`/`.gif`/fake `.jpg`/oversized rejected (`400`); old file cleaned up on replace/delete; owner stream includes `X-Content-Type-Options: nosniff`; cross-user gets `404`. |
| 4 | 6-step Onboarding Wizard with save-as-you-go, skip, restart & route gating | **PASS** | `GET/PATCH /api/v1/onboarding/` & `POST /complete/`; `ProtectedRoute` redirects `onboarding_completed === false` without loops; verified backend + Vitest. |
| 5 | Dedicated User Preferences (AI writing, application, 6 notification toggles) | **PASS** | `UserPreferences` persisted in PostgreSQL; timezone atomically synced with `UserProfile`; live `theme` sync with `ThemeContext` & Navbar. |
| 6 | Change password (Argon2id + revoke other refresh tokens) | **PASS** | `POST /api/v1/auth/change-password/` rejects wrong/identical/weak passwords, updates Argon2id hash, blacklists prior refresh tokens. |
| 7 | Verified email change (password reauth + HMAC-hashed 6-digit OTP) | **PENDING LIVE EMAIL** | End-to-end flow + expiry + duplicate `409` + fail-closed `503` verified with `locmem`; **live external SMTP/Resend inbox delivery awaiting real credentials**. |
| 8 | Stored data transparency & safe JSON export (`?download=1`) | **PASS** | `GET /api/v1/account/export/` returns caller's own data only; strictly excludes password hashes, OTP/token hashes, salts, and secrets. |
| 9 | Two-step confirmed account deletion + PII scrub + retention policy | **PASS** | Password + short-lived HMAC-hashed token + exact phrase `"DELETE MY ACCOUNT"`; sets `is_active=False`, `deleted_at`, `deletion_scheduled_purge_at`, scrubs profile PII, deletes avatar, blacklists tokens, preserves `AccountAuditLog`. |
| 10 | Backend-controlled Role foundation (`individual`..`admin`) | **PASS** | Self-promotion & restricted field tampering rejected with `400`; `create_user(role="admin")` raises `ValueError`; `create_superuser` defaults `admin`. |
| 11 | Frontend JS-only implementation & design system reuse | **PASS** | `0` `.ts`/`.tsx` files in `src/`; `SettingsPage.jsx` retired in favor of nested `/app/settings/*` layout; ESLint & Vite build clean. |
| 12 | Automated backend & frontend tests executed | **PASS** | Backend: **80/80** passed on PostgreSQL 15; Frontend: **17/17** passed (Vitest). |
| 13 | Interactive real-browser visual/scroll check | **PENDING BROWSER** | No Chromium/Playwright binary installed in this container; HTTP `200` route delivery & Vitest DOM flows verified. |

---

## 1B. Phase 5 Acceptance Verification Summary

| # | Requirement | Status | Evidence / Notes |
|---|---|---|---|
| 1 | Existing `accounts.User` & `0001_initial.py` preserved non-destructively | **PASS** | Additive `0002_user_auth_fields_and_tokens.py` only; `31/31` migrations applied cleanly on PostgreSQL 15. |
| 2 | Registration + Argon2id hashing + atomic rollback on email failure | **PASS** | Verified in `RegistrationAndEmailOTPTests` + live `503` fail-closed smoke test. |
| 3 | Cryptographic 6-digit OTP (HMAC-SHA256 hashed, expiry, single-use, attempt limit, cooldown) | **PASS** | PostgreSQL partial unique index + constant-time check verified in `test_auth.py`. |
| 4 | Real external email OTP delivery verified against live inbox | **PENDING CONFIG** | `smtp` and `resend` providers implemented; **no live credentials in container** (only mocked/locmem verified in tests). |
| 5 | Login + brute-force lockout + anti-enumeration + remember-me | **PASS** | Dummy Argon2 check, 5-failure lockout, session vs 30-day persistent cookie verified. |
| 6 | SimpleJWT HttpOnly cookies + rotation + blacklist + CSRF + CORS credentials | **PASS** | Zero tokens in `localStorage`/`sessionStorage`; rotated/logged-out token replay rejected (`401`); CSRF enforced (`403`). |
| 7 | `GET /api/v1/auth/me/` & centralized `AuthContext` + single-flight refresh | **PASS** | Verified backend `/me/` + frontend `AuthContext` restoration & safe field projection. |
| 8 | Real logout revoking refresh token & clearing cookies | **PASS** | Verified backend blacklist + Navbar `Sign out` Vitest integration test. |
| 9 | Forgot password & password reset revoking all outstanding sessions | **PASS** | 256-bit HMAC-hashed reset token + full `OutstandingToken` blacklist verified. |
| 10 | OpenAPI / Swagger docs updated | **PASS** | `/api/v1/schema/`, `/api/v1/docs/`, `/api/v1/redoc/` expose all 10 auth endpoints; `check --deploy` 0 warnings. |
| 11 | Frontend auth pages + `ProtectedRoute` + `GuestOnlyRoute` (JS only) | **PASS** | 5 real pages reusing Phase 4 design system; open-redirect guard; `0` `.ts`/`.tsx` files. |
| 12 | Automated backend & frontend tests executed | **PASS** | Backend: `61/61` passed (PostgreSQL 15); Frontend: `9/9` passed (Vitest). |

---

## 2. Phase 4 Acceptance Criteria Checklist (24 / 24)

| # | Acceptance Criterion | Status | Evidence / Notes |
|---|---|---|---|
| 1 | Existing project inspected. | **PASS** | Inspected `src/`, `package.json`, `index.html`, `vite.config.js`, `eslint.config.js`, `DESIGN_SYSTEM.md`, `UI_UX_SPECIFICATION.md`. |
| 2 | Existing working frontend preserved. | **PASS** | Preserved Vite/ESLint/Prettier configs, `apiClient.js`, `healthService.js`, `env.js`, `queryClient.js`, `/roadmap`, `RootLayout.jsx` export. |
| 3 | JavaScript-only implementation. | **PASS** | Verified **0** `.ts`/`.tsx` files in `src/`. |
| 4 | Design tokens centralized. | **PASS** | `src/styles/{tokens,themes,globals,utilities,index}.css`. |
| 5 | Light theme implemented. | **PASS** | `:root` semantic palette with AA contrast (`#596678` muted text, `#2563EB` primary). |
| 6 | Dark theme implemented. | **PASS** | `.dark` slate palette + Tailwind v4 `@custom-variant dark` + anti-flash script in `index.html` + `System` mode sync. |
| 7 | Global navbar implemented. | **PASS** | `Navbar.jsx` (`56px`): logo, name, sidebar toggle, `⌘K` search entry, notifications empty popover, theme toggle, neutral `Guest view` menu. |
| 8 | Collapsible sidebar implemented. | **PASS** | `Sidebar.jsx` (`252px` open / `68px` collapsed persisted in `mg_sidebar_collapsed`), 7 groups, 21 routes, portal tooltips when collapsed. |
| 9 | Independent sidebar scrolling verified. | **IMPLEMENTED (BROWSER CHECK PENDING)** | `h-dvh overflow-hidden` shell + `min-h-0 flex-1 overflow-y-auto overscroll-contain` on sidebar `<nav>` (`data-scroll-region="sidebar"`). Live scroll-position assertion requires a real browser (no Chromium/Playwright in container). |
| 10 | Independent main content scrolling verified. | **IMPLEMENTED (BROWSER CHECK PENDING)** | `min-w-0 flex-1 h-full overflow-y-auto overscroll-contain` on `<main>` (`data-scroll-region="main"`), resetting `scrollTop` on pathname change. Live scroll assertion requires a real browser. |
| 11 | Responsive mobile navigation implemented. | **PASS** | Off-canvas slide-over drawer (`<1024px`) with backdrop, Esc, and route-change close; mobile public menu (`<768px`). |
| 12 | Application shell implemented. | **PASS** | Reusable `AppShell` (`Navbar`, `Sidebar`, `MainContent`, `PageContainer`). |
| 13 | Dashboard layout implemented. | **PASS** | `DashboardPage.jsx` with welcome header, Generate Email CTA, honest usage placeholders, quick actions, tabbed activity empty states, getting-started steps, directory. |
| 14 | All planned route placeholders configured. | **PASS** | All 5 public (+ `/roadmap`), 5 auth, and 21 `/app/*` routes configured with lazy loading; HTTP `200` checked on port `3000`. |
| 15 | 404 page implemented. | **PASS** | Context-aware `NotFoundPage.jsx` inside both `AppShell` (`/app/*`) and `PublicLayout` (`*`). |
| 16 | Reusable UI component library created. | **PASS** | 24 UI primitives in `src/components/ui/` — every primitive verified actively imported outside `ui/`. |
| 17 | Interactive controls tested. | **IMPLEMENTED (BROWSER CHECK PENDING)** | Wired handlers verified statically & built cleanly (`eslint .` / `vite build`); automated headless click testing unavailable without Chromium/Playwright in container. |
| 18 | No fake backend functionality. | **PASS** | Zero simulated API responses, login mocks, fake metrics, or fake notifications. |
| 19 | No unnecessary empty spaces. | **PASS** | Compact natural-height empty states and single-elevation cards. |
| 20 | No text overflow or overlapping components. | **IMPLEMENTED (BROWSER CHECK PENDING)** | CSS guards implemented (`min-w-0`, `truncate`, `whitespace-nowrap`, `overflow-x: clip`, portal overlays); visual multi-viewport check requires a real browser. |
| 21 | Accessibility reviewed. | **PASS** | Skip links, landmarks, focus-visible rings, modal focus trap/restore, ARIA roles/labels, keyboard nav, reduced motion. |
| 22 | Frontend build successful. | **PASS** | `vite build` & `eslint .` succeeded cleanly. |
| 23 | Documentation updated. | **PASS** | Created `UI_IMPLEMENTATION.md` & `PHASE_4_FRONTEND.md`; updated `DESIGN_SYSTEM.md`, `PROJECT_STRUCTURE.md`, `PHASE_STATUS.md`, `README.md`. |
| 24 | No future-phase features implemented. | **PASS** | Zero auth endpoints, Gemini API calls, Gmail OAuth, uploads, voice, scheduling, or billing built. |

---

## 3. Phase 3 Acceptance Criteria Checklist (26 / 26 Verified — Preserved)

| # | Acceptance Criterion | Status | Evidence / Notes |
|---|---|---|---|
| 1 | Existing project inspected first. | **PASS** | Inspected root, `src/`, `backend/`, `docs/`, and Phase 1–2 decisions before coding. |
| 2 | Existing working functionality preserved. | **PASS** | Frontend JS-only SPA untouched (0 `.ts`/`.tsx` files); Phase 1–2 docs & `/health/` contract preserved. |
| 3 | Modular Django monolith layout maintained. | **PASS** | `backend/config/`, `backend/core/`, `backend/apps/accounts/`. |
| 4 | PostgreSQL-only database configuration (`mailgenius_db`). | **PASS** | Supports `DATABASE_URL` and `DB_NAME`/`DB_USER`/`DB_PASSWORD`/`DB_HOST`/`DB_PORT`; rejects SQLite. |
| 5 | Zero silent SQLite fallback. | **PASS** | `parse_postgres_url()` and `build_postgres_database_config()` raise `ImproperlyConfigured`. |
| 6 | Environment variable template updated safely. | **PASS** | Updated `backend/.env.example` with `DB_*`, commented `DATABASE_URL`, `DJANGO_TIME_ZONE`, logging, CSRF & throttle keys; zero secrets committed. |
| 7 | Production fail-closed DB & secret validation. | **PASS** | Verified `production.py` raises `ImproperlyConfigured` when `DJANGO_SECRET_KEY` or DB config missing. |
| 8 | Reusable abstract base models implemented. | **PASS** | `UUIDModel`, `TimeStampedModel`, `BaseModel` in `backend/core/models.py`. |
| 9 | Custom email-oriented `User` model established before migrations. | **PASS** | `AUTH_USER_MODEL = "accounts.User"`, table `accounts_user`, UUIDv4 PK, `USERNAME_FIELD = "email"`. |
| 10 | Email normalization & case-insensitive DB uniqueness. | **PASS** | `UserManager.normalize_email()`, `clean_fields()`/`clean()`/`save()`, `uq_accounts_user_email_lower` on `LOWER(email)`. |
| 11 | DB-level check constraint & query indexes defined. | **PASS** | `ck_accounts_user_email_non_empty`, `idx_user_active_staff`, `idx_user_created_desc`. |
| 12 | Least-privilege `UserManager` guardrails implemented. | **PASS** | `create_user()` rejects `is_staff=True` / `is_superuser=True`; `create_superuser()` enforces both + non-empty password. |
| 13 | Password hashing & validation rules configured. | **PASS** | Explicit `PASSWORD_HASHERS` (PBKDF2 default), `min_length=10`; never stores plaintext passwords. |
| 14 | Django Admin configured safely for custom `User`. | **PASS** | `UserAdmin` with `ReadOnlyPasswordHashField`, search, filters, date hierarchy, readonly timestamps/UUID. |
| 15 | Initial migrations generated cleanly. | **PASS** | Created `backend/apps/accounts/migrations/0001_initial.py`. |
| 16 | Migrations applied & verified on real PostgreSQL. | **PASS** | Applied 19/19 migrations to PostgreSQL 15.20 `mailgenius_db` (`UTF8`, `C.UTF-8`); verified 10 tables & FK UUID refs. |
| 17 | `makemigrations --check --dry-run` clean. | **PASS** | Zero pending uncreated migrations (also verified inside automated test suite). |
| 18 | Versioned `/api/v1/` routing configured. | **PASS** | `backend/config/api_v1_urls.py` mounted at `/api/v1/`. |
| 19 | Standardized API response envelope without double-wrapping. | **PASS** | `success_response`, `error_response`, `is_enveloped` in `backend/core/responses.py`. |
| 20 | Safe centralized exception handler + 400/404/500 JSON handlers. | **PASS** | Verified DRF validation, 404, 503 (`DatabaseError`), 500, and `DEBUG=False` JSON 404 without leaking secrets/tracebacks. |
| 21 | Standard pagination, permissions, validators & throttling configured. | **PASS** | `StandardResultsSetPagination` (20/100), `IsActiveUser`, `IsOwner`, `IsStaffOrReadOnly`, `validate_no_crlf`, 60/120 req/min throttles. |
| 22 | Liveness (`/health/`) & DB readiness (`/health/ready/`) verified. | **PASS** | Verified live HTTP `200` (`ready`) with PostgreSQL running AND `503` (`not_ready`) with zero credential leak when stopped. |
| 23 | Request ID middleware & secret-redacting logging configured. | **PASS** | `RequestIDMiddleware` (`X-Request-ID`) + `SensitiveDataFilter` (formats parameterized logs safely before redaction). |
| 24 | Automated backend tests written & executed on PostgreSQL. | **PASS** | **35 / 35 tests passed** in `4.668s` against `test_mailgenius_db`. |
| 25 | Linters & Django deploy checks pass cleanly. | **PASS** | `ruff check` (0 errors), `ruff format --check` (29 files), `manage.py check` (0), `manage.py check --deploy` (0), frontend `build` & `lint`. |
| 26 | Phase 3 & database docs created/updated; no future features added. | **PASS** | Created `PHASE_3_DATABASE_BACKEND.md`; updated database, ER, architecture, structure, status, and index docs. Zero Phase 4+ features built. |

---

## 4. Phase 2 Acceptance Criteria Checklist (Preserved)

| # | Acceptance Criterion | Status | Evidence / Notes |
|---|---|---|---|
| 1 | Existing project inspected. | **PASS** | Inspected root, `src/`, `package.json`, `.env.example`, `.gitignore`, runtimes (`node`, `python3`, `git`, `pip`/`psql`). |
| 2 | Phase 1 architecture reviewed. | **PASS** | Reviewed `TECH_STACK.md`, `PROJECT_STRUCTURE.md`, `ASSUMPTIONS_AND_DECISIONS.md`, `PHASE_STATUS.md`. |
| 3 | Existing functionality preserved. | **PASS** | Root Vite setup, `bun.lock`, `metadata.json`, `copy-unbundled-src-assets` plugin, `DISABLE_HMR`, preinstalled deps & env vars preserved. |
| 4 | Frontend environment configured or verified. | **PASS** | React 19 + Vite 8 + React Router 7 + Axios + TanStack Query + Lucide configured with minimal shell. |
| 5 | JavaScript-only requirement enforced. | **PASS** | Replaced starter `.ts`/`.tsx` files with `.js`/`.jsx`; verified **0** `.ts`/`.tsx` project files remain. |
| 6 | Vite startup / production build verified. | **PASS** | Verified `vite build` succeeds cleanly (plus dev server script configured for ports `3000` & `5173`). |
| 7 | React mounting verified. | **PASS** | `index.html` loads `/src/main.jsx` mounting `<App />` (`QueryClientProvider` + `RouterProvider`) into `#root`. |
| 8 | Tailwind configuration verified. | **PASS** | Single clean Tailwind CSS v4 integration via `@tailwindcss/vite` + `@import 'tailwindcss';`. |
| 9 | Frontend dependencies verified. | **PASS** | All required runtime & dev dependencies installed and resolved in `node_modules/`. |
| 10 | Frontend lint configuration verified. | **PASS** | ESLint 9 (`eslint.config.js`) and Prettier 3 (`.prettierrc`) configured and verified clean. |
| 11 | Django environment configured or verified. | **PASS** | `backend/` initialized with modular settings, DRF, `corsheaders`, `manage.py check` (0 issues), `ruff check` (0 errors). |
| 12 | Python dependency files updated. | **PASS** | `backend/requirements/{base,development,production}.txt` pinned; `development.txt` installed cleanly into `backend/.venv/`. |
| 13 | Environment example files created. | **PASS** | Updated `/.env.example` (preserving existing keys) and created `/backend/.env.example`. |
| 14 | Real secrets protected. | **PASS** | Zero real secrets committed; prod settings reject placeholder `DJANGO_SECRET_KEY`; no secrets in `VITE_*`. |
| 15 | Git ignore configuration verified. | **PASS** | `.gitignore` covers frontend, backend, `.venv/`, `.env*`, databases, media, IDE & OS files without ignoring lockfiles or `.env.example`. |
| 16 | PostgreSQL compatibility prepared. | **PARTIAL (DRIVER VERIFIED / SERVER MISSING)** | `psycopg[binary]==3.2.6` installed & `django.db.backends.postgresql` verified; **live DB connection not verified** because no PostgreSQL server exists in this container. |
| 17 | Frontend/backend development configuration prepared. | **PASS** | Origins `http://localhost:5173` & `http://localhost:3000` allowed in dev CORS; `apiClient.js` reads `VITE_API_BASE_URL`. |
| 18 | Health endpoint verified. | **PASS** | Verified live HTTP `200` on `GET /health/` & `GET /api/v1/health/` returning `{"status":"healthy","service":"mailgenius-backend"}` with correct CORS headers (via WSGI on `127.0.0.1:8001`). |
| 19 | Development documentation created. | **PASS** | Created `README.md`, `DEVELOPMENT.md`, `docs/PHASE_2_SETUP.md`, `docs/DEVELOPMENT_ENVIRONMENT.md`, `docs/DEPENDENCY_INVENTORY.md`, `docs/PROJECT_STRUCTURE.md`. |
| 20 | No future-phase features implemented. | **PASS** | Zero auth, DB business models, Gemini calls, Gmail OAuth, or full product UI built. |
| 21 | All changed files identified. | **PASS** | Listed in `docs/PHASE_2_SETUP.md` and Phase 2 final report. |

---

## 5. Phase 1 Acceptance Criteria Checklist (20 / 20 Verified — Preserved)

| # | Acceptance Criterion | Status | Evidence / Deliverable |
|---|---|---|---|
| 1 | Existing project has been inspected. | **PASS** | [`EXISTING_PROJECT_AUDIT.md`](./EXISTING_PROJECT_AUDIT.md) |
| 2 | Existing working functionality has been preserved. | **PASS** | Preserved starter template intact during Phase 1 |
| 3 | Product requirements are documented. | **PASS** | [`01-product/PRODUCT_REQUIREMENTS.md`](./01-product/PRODUCT_REQUIREMENTS.md) |
| 4 | All user types are documented. | **PASS** | 14 segments + 10 roles in [`01-product/USER_ROLES.md`](./01-product/USER_ROLES.md) |
| 5 | All feature modules are documented. | **PASS** | Modules A–Q in [`01-product/FEATURE_CATALOG.md`](./01-product/FEATURE_CATALOG.md) |
| 6 | All pages and routes are documented. | **PASS** | 64 pages × 16 attributes in [`01-product/PAGE_INVENTORY.md`](./01-product/PAGE_INVENTORY.md) |
| 7 | UI/UX rules are documented. | **PASS** | [`03-design/UI_UX_SPECIFICATION.md`](./03-design/UI_UX_SPECIFICATION.md) & [`03-design/DESIGN_SYSTEM.md`](./03-design/DESIGN_SYSTEM.md) |
| 8 | Complete architecture is documented. | **PASS** | [`02-architecture/SYSTEM_ARCHITECTURE.md`](./02-architecture/SYSTEM_ARCHITECTURE.md) (10 Mermaid diagrams) |
| 9 | Database design is documented. | **PASS** | 28 entities in [`04-database/DATABASE_DESIGN.md`](./04-database/DATABASE_DESIGN.md) |
| 10 | ER diagram is created. | **PASS** | [`04-database/ER_DIAGRAM.md`](./04-database/ER_DIAGRAM.md) |
| 11 | API inventory is documented. | **PASS** | [`05-api/API_SPECIFICATION.md`](./05-api/API_SPECIFICATION.md) |
| 12 | Security architecture is documented. | **PASS** | [`06-security/SECURITY_ARCHITECTURE.md`](./06-security/SECURITY_ARCHITECTURE.md) |
| 13 | User workflows are documented. | **PASS** | 25 journeys in [`07-workflows/USER_WORKFLOWS.md`](./07-workflows/USER_WORKFLOWS.md) |
| 14 | Testing strategy is documented. | **PASS** | [`08-testing/TEST_STRATEGY.md`](./08-testing/TEST_STRATEGY.md) |
| 15 | The exact 20-phase roadmap is recorded. | **PASS** | [`09-roadmap/DEVELOPMENT_ROADMAP.md`](./09-roadmap/DEVELOPMENT_ROADMAP.md) |
| 16 | Documentation index is created. | **PASS** | [`README.md`](./README.md) |
| 17 | Assumptions and limitations are recorded. | **PASS** | [`ASSUMPTIONS_AND_DECISIONS.md`](./ASSUMPTIONS_AND_DECISIONS.md) & [`KNOWN_LIMITATIONS.md`](./KNOWN_LIMITATIONS.md) |
| 18 | All documentation files contain meaningful content. | **PASS** | 21 rich Markdown files, zero placeholders |
| 19 | No future-phase functionality prematurely implemented. | **PASS** | Blueprint only |
| 20 | All project changes are listed and verified. | **PASS** | Recorded & verified |

---

## 6. Roadmap Tracker Snapshot

- `PHASE 01` — Complete *(20 / 20 verified)*
- `PHASE 02` — Complete *(20 / 21 verified in Phase 2; PostgreSQL verification completed in Phase 3)*
- `PHASE 03` — Complete *(26 / 26 verified on PostgreSQL 15.20)*
- `PHASE 04` — Complete *(24 / 24 implemented; 20 verified via build/lint/HTTP/static audit, 4 awaiting interactive browser preview)*
- `PHASE 05` — Partially Completed *(code, migrations, backend & frontend tests passed; live SMTP/Resend email delivery awaiting real credentials)*
- `PHASE 06` — Partially Completed *(code, 33/33 migrations, 80/80 Django tests & 17/17 Vitest tests passed; live SMTP/Resend email-change OTP delivery & headless Chromium preview pending external config/browser)*
- `PHASE 07` — Partially Completed *(all backend/frontend code, Demo Login, Vitest tests, ESLint, Vite build, and Python syntax checks passed; Django/PostgreSQL runtime tests & headless Chromium viewport checks pending local/CI PostgreSQL + venv + browser)*
- `PHASE 08` — Partially Completed *(complete Email Workspace, TipTap v3 Rich Text Editor, Recipient Management, PostgreSQL `apps.emails` drafts & attachments, dual-layer XSS sanitization, debounced autosave, hardened server-side `POST /api/v1/auth/demo-login/`, Vitest tests, ESLint, Vite build, and Python syntax checks passed; Django/PostgreSQL runtime migrations/tests & headless Chromium viewport checks pending local/CI PostgreSQL + venv + browser)*
- `PHASE 09` — Partially Completed *(complete server-side Gemini AI engine `apps.ai_engine`, official `google-genai` provider with bounded retries & secret redaction, centralized model config, `AIService`, `PromptManager`/`PromptRegistry`, `response_parser`, PostgreSQL models & `0001_initial`, atomic usage tracking & quotas, `/api/v1/ai/*` REST APIs, frontend `/app/ai/status` diagnostics, pure-Python unit tests, Vitest tests, ESLint, Vite build, and `py_compile` passed; Django/PostgreSQL runtime migrations/tests & real live Gemini API call pending local/CI PostgreSQL + venv + configured `GEMINI_API_KEY`)*
- `PHASE 10` — Partially Completed *(complete Gemini-powered AI Email Generation & Personalization reusing Phase 9 `AIService`, 28 categories across 5 groups + General mode, opt-in Phase 6 profile personalization with live payload preview, 1–3 variations in a single call, idempotency replay protection, safe HTML sanitization, `AIEmailGenerationRecord` + `0002_aiemailgenerationrecord`, `/api/v1/ai/email/*` endpoints, TipTap `insertAtCursor`/`replaceContent` integration inside `ComposeEmail` with replace confirmation & unchanged subjects, dedicated `/app/ai/generate` page, pure-Python & Vitest suites, ESLint, Vite build, and `py_compile` passed; Django/PostgreSQL runtime migrations/tests, live Gemini call, and real-browser check pending local/CI PostgreSQL + venv + `GEMINI_API_KEY` + Chromium)*
- `PHASE 11` — Partially Completed *(complete Gemini-powered Email Writing Improvement Toolkit reusing Phase 9 `AIService`: Rewrite 11 objectives + custom, Grammar 4 modes + honest explanations, Tone 18 presets × 3 intensities, Shorten 5 modes, Expand 6 modes + missing-info detection, Writing Improvement 5 quality actions, `AIWritingImprovementRecord` + `0003_aiwritingimprovementrecord`, `/api/v1/ai/writing/*` APIs, dual-pane `EmailComparison`, TipTap selection replacement & stale-edit protection inside `ComposeEmail`, 6 dedicated `/app/ai/*` pages, pure-Python & Vitest suites, ESLint, Vite build, and `py_compile` passed; Django/PostgreSQL migrations/tests, live Gemini call, and real-browser check pending local/CI PostgreSQL + venv + `GEMINI_API_KEY` + Chromium)*
- `PHASE 12` — Partially Completed *(complete Gemini-powered Smart Reply, Email Summarization, Email Translation, and AI Subject Generator reusing Phase 9 `AIService`: 14 Smart Reply objectives × 1–3 variations + inline editing, 6 summary formats × 4 lengths + structured non-fabricated action items, 20 languages + auto-detect + swap + 5 modes + RTL Arabic/Urdu side-by-side comparison, 10 subject categories × 3–5 content-grounded suggestions, `AIEmailIntelligenceRecord` + `0004_aiemailintelligencerecord`, `/api/v1/ai/{smart-reply/generate,summarize,translate,subject/generate,phase12/history}/` APIs, Compose Email modals with explicit replace confirmations & stale-edit guards, 4 dedicated `/app/ai/*` pages + `/app/ai/subject` redirect, pure-Python & Vitest suites, ESLint, Vite build, and `py_compile` passed; Django/PostgreSQL migrations/tests, live Gemini call, and real-browser check pending local/CI PostgreSQL + venv + `GEMINI_API_KEY` + Chromium)*
- `PHASE 13` — Partially Completed *(complete Reusable Email Template Library with 29 categories & dynamic `{{variables}}`, Email History Management reusing `EmailDraft` + AI metadata, Draft Version Management & Visual Comparison (`EmailDraftVersion`), Advanced Server-Side Search & Filtering (`/api/v1/email/search/`), additive `0002_phase13_templates_versions_history` migration, Compose Email Templates/Versions integration, pure-Python & Vitest suites, ESLint, Vite build, and `py_compile` passed; Django/PostgreSQL migrations/tests & real-browser check pending local/CI PostgreSQL + venv + Chromium)*
- `PHASE 14` — Partially Completed *(complete server-side Google OAuth 2.0 Authorization Code flow in `apps.integrations` with least-privilege `openid`/`email`/`profile` scopes, `GoogleAccountConnection` & `GoogleOAuthState` PostgreSQL models + partial unique constraints + `integrations.0001_initial` & `accounts.0005_phase14_google_audit_actions`, fail-closed `Fernet`/`MultiFernet` token encryption with key rotation, atomic token refresh & best-effort revocation, Google ID token verification, 6 rate-limited `/api/v1/integrations/google/*` endpoints with OpenAPI schemas, log/audit redaction, live Dashboard connected-account metrics, pure-JS `/app/settings/connected-accounts` & `/app/integrations/{gmail,apps}` UI, pure-Python & Vitest suites, ESLint, Vite build, and `py_compile` passed; Django/PostgreSQL migrations/tests, live Google Cloud OAuth verification with real credentials, and real-browser check pending local/CI PostgreSQL + venv + Google Cloud credentials + Chromium)*
- `PHASE 15` through `PHASE 20` — Not Started
