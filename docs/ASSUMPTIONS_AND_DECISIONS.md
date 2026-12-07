# MailGenius AI — Architectural Assumptions & Decision Records (ADRs)

**Status:** `[DOCUMENTED]` (Phase 01 Governance Log)  
**Cross-References:** [`02-architecture/TECH_STACK.md`](./02-architecture/TECH_STACK.md) | [`KNOWN_LIMITATIONS.md`](./KNOWN_LIMITATIONS.md) | [`09-roadmap/DEVELOPMENT_ROADMAP.md`](./09-roadmap/DEVELOPMENT_ROADMAP.md)

---

## 1. Architectural Decision Records (ADRs)

### ADR-001 — Modular Monolith Backend (Django + DRF + Celery) vs. Preinstalled Node/Express Starter
- **Status:** `Proposed — Target Locked by Phase 1 Spec (Runtime Confirmation Needed for Phase 2)`
- **Context:** Section 4 defines Python + Django + Django REST Framework + SimpleJWT + PostgreSQL + Celery + Redis as the intended backend stack. However, the existing starter workspace contains Node.js (`express ^4.21.2`, `@google/genai ^2.4.0`) running on port 3000 with no Django project, PostgreSQL daemon, or Redis daemon running locally.
- **Decision:** Keep all Phase 1 architecture documentation aligned with the exact Python/Django/DRF/Celery modular monolith blueprint. Preserve existing starter files untouched in Phase 1. Before Phase 2 implementation begins, confirm whether to (A) scaffold the full Python/Django + Celery `backend/` in this repo for local/Docker/Render deployment, or (B) adapt the running single-container preview to Express + hosted Postgres if live in-browser preview inside this sandbox is prioritized.
- **Consequences:** Avoids silently discarding existing configuration or inventing an unauthorized backend stack.

### ADR-002 — Frontend Language: JavaScript (ES2022/JSX) vs. Existing TypeScript Template
- **Status:** `Proposed — Requires Phase 2 Migration Confirmation`
- **Context:** Section 4 specifies **JavaScript (NOT TypeScript)** for the React frontend, whereas the existing starter template is TypeScript (`tsconfig.json`, `src/main.tsx`, `src/App.tsx`, `vite.config.ts`).
- **Decision:** Preserve existing `.tsx`/`.ts` files untouched during Phase 1. In Phase 2, perform a single clean, deliberate migration from `.tsx` to `.jsx` (plus ESLint + JSDoc conventions) if the user confirms moving off TypeScript, updating `package.json`'s `lint` script from `tsc --noEmit` to `eslint`.
- **Consequences:** Prevents mixed TS/JS sprawl and honors strict preservation rules in Phase 1.

### ADR-003 — Separation of Application Email OTP from Gmail OAuth 2.0
- **Status:** `Accepted`
- **Context:** Users may sign up with non-Gmail addresses (university, corporate, personal domains) and should be able to verify accounts or reset passwords without granting Google mailbox permissions.
- **Decision:** Handle application account authentication (email/password, 6-digit OTP, password reset, JWT sessions) completely separately from Gmail OAuth 2.0. Send app OTP emails via a dedicated transactional email provider (e.g., Resend, Postmark, SES, or SendGrid).
- **Consequences:** Cleaner security boundaries, lower Google OAuth scope exposure, and support for multi-account Gmail linking.

### ADR-004 — JWT Storage Strategy (In-Memory Access + HttpOnly Refresh Cookie)
- **Status:** `Accepted`
- **Context:** Storing JWTs in `localStorage` exposes long-lived credentials to any XSS vulnerability.
- **Decision:** Store short-lived access JWTs (`15 min`) strictly in React memory (`AuthContext`). Store rotating refresh JWTs (`7 days`) in `HttpOnly; Secure; SameSite=Lax` cookies scoped to `/api/v1/auth/token/` paired with CSRF protection and reuse-based family revocation.
- **Consequences:** Mitigates token theft via XSS; requires proper CORS credential configuration (`Access-Control-Allow-Credentials: true` + explicit origin allowlist) between Vercel and Render (or a shared parent domain such as `app.<domain>` & `api.<domain>`).

### ADR-005 — Least-Privilege Incremental Gmail Scopes
- **Status:** `Accepted`
- **Context:** Google classifies full mailbox scope (`https://mail.google.com/`) as unnecessarily broad and heavily scrutinizes restricted scopes during verification.
- **Decision:** Separate Gmail authorization into progressive tiers: identity (`openid`, `userinfo.email`, `userinfo.profile`), compose/draft/send (`gmail.compose`), and read/inbox (`gmail.readonly`). Explicitly forbid `https://mail.google.com/`.
- **Consequences:** Reduces blast radius, increases user trust, and satisfies Google's minimum-scope review requirement.

### ADR-006 — On-Demand Gmail Proxy (No Permanent Shadow Mirror)
- **Status:** `Accepted`
- **Context:** Mirroring every user's complete Gmail inbox inside PostgreSQL creates massive storage overhead, stale sync bugs, and elevated data-breach/compliance exposure.
- **Decision:** Proxy Gmail inbox, search, and thread reads on demand via authenticated backend API calls with optional short-lived encrypted/scoped pagination caches. Persist only user-created MailGenius emails, versions, external Gmail draft/message IDs, and metadata operation logs.
- **Consequences:** Dramatically reduces private data footprint and eases Google Limited Use compliance.

### ADR-007 — Centralized Gemini Model Registry & Structured JSON Schemas
- **Status:** `Accepted`
- **Context:** Scattering hardcoded model strings across 10 AI services causes drift during deprecations and inconsistent parsing errors.
- **Decision:** Isolate all `google-genai` SDK calls in `apps/ai_engine/client.py` and centralize model identifiers + verified language lists in `apps/ai_engine/registry.py` backed by environment variables. Enforce structured JSON outputs validated via Pydantic/DRF serializers + HTML sanitization.
- **Consequences:** Single-point model upgrades, predictable frontend rendering, reliable token accounting.

### ADR-008 — Idempotency & `SKIP LOCKED` for Duplicate-Send Prevention
- **Status:** `Accepted`
- **Context:** Network retries, button double-clicks, or overlapping Celery Beat ticks could send duplicate emails—a severe trust violation.
- **Decision:** Require client `Idempotency-Key` headers backed by `UNIQUE(user_id, idempotency_key)` on `email_operation_logs` for manual sends, and use PostgreSQL `SELECT FOR UPDATE SKIP LOCKED` + unique `idempotency_key` + atomic status transitions (`scheduled` → `queued` → `sending` → `sent`) for scheduled sends.
- **Consequences:** Guarantees at-most-once upstream send invocation per confirmed intent.

### ADR-009 — No Hardcoded Pricing or Fabricated Tracking Metrics
- **Status:** `Accepted`
- **Context:** Section 5 (Modules N & Q) explicitly forbids inventing subscription pricing in Phase 1 or claiming opens/clicks without verified telemetry.
- **Decision:** Model `subscription_plans` and `subscriptions.quota_limits` as database-configurable JSON/columns with pricing deferred until business confirmation before Phase 19. Restrict analytics to verified counts (`generated`, `draft`, `accepted by Gmail for sending`, `tokens`, `templates`).
- **Consequences:** Keeps product claims honest, transparent, and compliant.

### ADR-010 — Strict Admin Non-Access to Private Email Content
- **Status:** `Accepted`
- **Context:** Users entrust sensitive career, legal, academic, and business emails to the platform.
- **Decision:** Exclude all email body fields, Gmail thread payloads, uploaded document text, and OAuth credentials from every `/api/v1/admin/*` serializer and UI screen. Make `audit_logs` strictly append-only (DB `UPDATE`/`DELETE` revoked).
- **Consequences:** Protects user privacy, limits insider threat impact, aligns with enterprise/Google CASA expectations.

---

## 2. Core Engineering & Product Assumptions

1. **Email Verification Required:** Unverified accounts cannot invoke Gemini AI, upload documents, connect Gmail, or schedule sends.
2. **Human-in-the-Loop Sending:** AI modules (Generator, Editor, Smart Reply, Career, Voice) only produce drafts/suggestions; sending always requires explicit user confirmation (or an explicitly confirmed scheduled rule).
3. **Browser Target:** Modern evergreen browsers (Chrome, Edge, Firefox, Safari — last 2 major versions) on desktop, tablet, and mobile.
4. **Timezone Storage:** All database timestamps use UTC (`TIMESTAMPTZ`); user-facing scheduled times always preserve and display the explicit IANA timezone (e.g., `Asia/Kolkata`, `America/New_York`).
5. **Document Formats:** V1 supports text-selectable `.pdf`, `.docx`, and `.txt`. Scanned image-only PDFs requiring OCR are deferred post-V1.
6. **Multilingual Scope:** Telugu, English, and Hindi are first-class tested languages; additional languages are enabled solely via the verified backend language registry.

---

## 3. Unresolved Decisions Requiring User Input (Before Respective Phases)

| # | Decision Topic | Target Phase | Options / Questions for Product Owner |
|---|---|---|---|
| 1 | **Phase 2 Execution Runtime** | Before Phase 02 | Confirm **Option A** (scaffold full Python/Django + Celery + Postgres/Redis monorepo for local/Docker/Vercel+Render) vs. **Option B** (Node/Express backend inside this hosted preview container). |
| 2 | **Frontend Language Migration** | Before Phase 02 | Confirm converting the pre-existing TypeScript starter (`*.tsx`) to pure **JavaScript (`*.jsx`)** in Phase 2 as specified in Section 4. |
| 3 | **Custom Domain Architecture** | Before Phase 05 / 20 | Confirm subdomain layout (`app.<domain>` + `api.<domain>`) to support clean `SameSite=Lax` HttpOnly refresh cookies without third-party cookie restrictions. |
| 4 | **Transactional Email OTP Provider** | Before Phase 05 | Select preferred email provider (e.g., Resend, Postmark, AWS SES, SendGrid) and verify sender domain (SPF/DKIM/DMARC). |
| 5 | **Object Storage Provider** | Before Phase 08 / 17 | Choose S3-compatible provider (AWS S3, Cloudflare R2, Backblaze B2, Supabase Storage) + MinIO for local dev. |
| 6 | **Voice-to-Email Fallback Engine** | Before Phase 17 | Confirm whether browser Web Speech API (with manual text fallback) is sufficient for V1 or if server-side audio transcription (via Gemini multimodal audio) should also be supported for Firefox/Safari parity. |
| 7 | **Plan Quotas, Pricing & Payment Gateway** | Before Phase 19 | Provide exact monthly AI generation/token/storage/account caps, actual currency pricing for Free/Pro/Business/Enterprise, and billing processor (Stripe / Razorpay). |
| 8 | **Google OAuth Production Timeline** | Before Phase 14 / 20 | Confirm readiness for Google Cloud restricted-scope verification + CASA security assessment timeline (4–8+ weeks) before public launch beyond 100 test users. |
| 9 | **Account Deletion Grace Period** | Before Phase 19 | Immediate permanent deletion vs. 7/14-day soft-delete grace window before irreversible S3/DB purge (note: Gmail OAuth tokens should still be revoked immediately). |
