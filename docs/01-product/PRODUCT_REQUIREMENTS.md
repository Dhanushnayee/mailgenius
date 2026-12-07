# MailGenius AI — Product Requirements Document (PRD)

**Status:** `[DOCUMENTED]` (Phase 01 Specification — Not Yet Implemented)  
**Product Name:** MailGenius AI  
**Category:** AI-Powered Email Productivity and Communication Platform  
**Roadmap Scope:** Phases 01–20 (see [`../09-roadmap/DEVELOPMENT_ROADMAP.md`](../09-roadmap/DEVELOPMENT_ROADMAP.md))  

---

## 1. Product Vision & Mission

**Vision:** Empower individuals, professionals, and organizations worldwide to write, refine, translate, summarize, automate, and manage high-impact email communication with speed, clarity, factual integrity, and full user control.

**Primary Objective:** Build a production-grade, AI-powered email assistant integrated directly with real Gmail accounts via secure server-side Google OAuth 2.0, combining structured Google Gemini AI workflows, rich-text workspace editing, document intelligence, voice input, reusable templates, scheduled automation, and privacy-respecting usage analytics.

### Core Product Principles

1. **Human-in-the-Loop Control:** The system never sends an email or replies on a user's behalf without explicit user authorization or a previously confirmed scheduled rule.
2. **Factual Integrity:** AI writing assistants—especially career and resume-based generation—must never fabricate degrees, skills, employers, dates, or achievements.
3. **Privacy by Default:** Private email contents, attachments, and uploaded documents are isolated per user. Administrators have zero routine access to private email bodies.
4. **Honest Telemetry:** Analytics only report metrics supported by reliable server or provider data (no fabricated open/click rates).
5. **Least-Privilege Integration:** Gmail OAuth requests only the minimal scopes required for the enabled capability; access and refresh tokens remain strictly server-side and encrypted at rest.
6. **Accessible & Calm UX:** Premium SaaS interface compliant with WCAG 2.2 AA, supporting light and dark themes, independent scroll regions, and efficient viewport usage.

---

## 2. Target User Segments (14 Personas)

| # | Segment | Primary Pain Points | Primary MailGenius AI Modules |
|---|---------|---------------------|-------------------------------|
| 1 | **Students** | Writing formal academic requests, professor outreach, scholarship/leave emails in a second language. | A (Generator), B (Editor), D (Translator), G (Templates) |
| 2 | **College Graduates** | Tailoring internship/fresher applications and thank-you notes without sounding generic. | J (Career), K (Documents), A (Generator), F (Subjects) |
| 3 | **Job Seekers** | High volume of personalized applications, recruiter follow-ups, interview rescheduling, rejection replies. | J (Career), K (Documents), M (Automation), I (Gmail) |
| 4 | **Employees** | Status updates, diplomatic escalations, summarizing long email threads, clear tone management. | B (Editor), C (Smart Reply), E (Summarizer), H (Workspace) |
| 5 | **Freelancers** | Client proposals, scope clarification, invoice follow-ups, onboarding emails, multi-account management. | G (Templates), I (Multi-Gmail), M (Automation), H (Workspace) |
| 6 | **Business Owners** | Fast executive replies, vendor negotiations, summarizing threads, saving time on routine outreach. | E (Summarizer), C (Smart Reply), L (Voice), I (Gmail) |
| 7 | **Entrepreneurs** | Investor outreach, partnership pitches, customer feedback responses, crisp subject lines. | A (Generator), F (Subjects), B (Editor), N (Analytics) |
| 8 | **HR Professionals** | Consistent interview invites, policy notices, onboarding communications, respectful rejections. | G (Templates), J (Career), H (Workspace), M (Automation) |
| 9 | **Recruiters** | Personalized candidate outreach based on resumes, scheduling, follow-up reminders. | K (Documents), J (Career), G (Templates), M (Automation) |
| 10 | **Marketing Professionals** | Persuasive copy, A/B subject alternatives, multilingual announcements, tone adaptation. | A (Generator), F (Subjects), D (Translator), B (Editor) |
| 11 | **Customer Support Teams** | Empathetic apologies, clear resolution steps, thread summarization, fast standardized replies. | C (Smart Reply), E (Summarizer), G (Templates), B (Editor) |
| 12 | **General Personal Users** | Landlord/bank letters, complaints, event RSVPs, multilingual family/official correspondence. | A (Generator), D (Translator), L (Voice), G (Templates) |
| 13 | **Small Businesses** | Shared template libraries, consistent brand voice, seat management, usage monitoring. | G (Templates), O (User Mgmt), Q (Subscriptions), N (Analytics) |
| 14 | **Enterprise Teams** | Multi-role governance (Org Owner/Admin), audit trails, strict privacy, configurable usage quotas. | P (Admin), Q (Subscriptions), O (User Mgmt), Security/RBAC |

---

## 3. Product Scope Overview (17 Functional Modules)

Full input/output schemas, validation rules, and error states for every module are maintained in [`FEATURE_CATALOG.md`](./FEATURE_CATALOG.md).

| Module | Name | Target Implementation Phases | High-Level Objective |
|--------|------|------------------------------|----------------------|
| **A** | AI Email Generator | Phases 09–10 | Generate structured, tone/length/language-controlled emails & alternatives from prompts. |
| **B** | AI Email Editor | Phase 11 | 12 independent writing improvement operations (grammar, rewrite, tone, shorten, expand, etc.). |
| **C** | Smart Reply | Phase 12 | Intent-aware multi-option replies preserving thread context without accidental sending. |
| **D** | Email Translator | Phase 12 | Tone- and meaning-preserving translation (Telugu, English, Hindi, and other verified languages). |
| **E** | Email Summarizer | Phase 12 | Concise summaries, key points, action items, dates/deadlines, and requests for single/thread emails. |
| **F** | Email Subject Generator | Phase 12 | Short, descriptive, non-deceptive subject line alternatives grounded in email body context. |
| **G** | Email Templates | Phase 13 | 14 curated system categories + custom CRUD templates, favorites, and placeholder personalization. |
| **H** | Email Workspace | Phase 08, 13 | Rich-text (TipTap) & plain-text composition, To/CC/BCC, attachments, drafts, history, versioning, export. |
| **I** | Gmail Integration | Phases 14–16 | Server-side OAuth 2.0, multi-account support, inbox/threads, drafts, real sending, quota/error handling. |
| **J** | Career Email Assistant | Phase 17 | Job/internship/recruiter/HR/interview/cover-letter flows strictly grounded in true user facts. |
| **K** | Document Assistant | Phase 17 | Secure PDF/DOCX/TXT upload, validation, text extraction, resume analysis, document-grounded emails. |
| **L** | Voice to Email | Phase 17 | Microphone permission handling, speech-to-text capture, editable transcript, spoken-to-email generation. |
| **M** | Email Automation | Phase 18 | Scheduled sending, follow-up reminders, reusable workflows, Celery retries, duplicate prevention, logs. |
| **N** | Analytics | Phase 19 | Accurate generated/draft/sent stats, monthly & AI token usage, template stats, charts, date filters. |
| **O** | User Management | Phases 05–06 | Profiles, language/tone/signature defaults, connected accounts, sessions, notifications, export, deletion. |
| **P** | Administration | Phase 19 | Admin dashboard, account status, usage/abuse monitoring, subscription controls, audit logs, system health. |
| **Q** | Subscriptions & Usage | Phase 19 | Free, Pro, Business, Enterprise plan definitions & configurable quota enforcement (no invented pricing). |

### Explicit Non-Goals (Out of Scope for V1 / Early Phases)

- Cold-email spam blasting, scraped lead lists, or deceptive/clickbait subject optimization.
- Hidden tracking pixels claiming email opens or clicks without verified provider telemetry.
- Non-Gmail IMAP/SMTP or Microsoft Outlook/Exchange sync (may be evaluated post-Phase 20).
- Native iOS/Android mobile apps (responsive mobile web is the V1 target).
- Fully autonomous background email sending on incoming messages without explicit prior rule/user authorization.
- Pricing numbers or live payment gateway settlement contracts (plan pricing is intentionally deferred per Phase 1 instructions).

---

## 4. Non-Functional Requirements (NFRs)

> **Important Note:** All metrics below are **engineering targets and goals** for the completed system—not claims of currently implemented or benchmarked performance.

| Category | ID | Target / Requirement | Measurement Method | Assumptions & Dependencies |
|----------|----|----------------------|--------------------|----------------------------|
| **Performance** | NFR-PERF-01 | Common backend CRUD API response time **< 500 ms at p95**, excluding external Gemini API and Gmail API network latency. | Application metrics / load testing (k6 or Locust) | Indexed PostgreSQL queries, Redis caching for hot reads, same-region DB/API hosting. |
| **Performance** | NFR-PERF-02 | Frontend initial interactive bundle load (LCP) **< 2.5 s** on simulated 4G desktop/mobile connections. | Lighthouse / Web Vitals | Route-based code splitting in Vite, lazy loading TipTap & Recharts, CDN edge delivery (Vercel). |
| **Performance** | NFR-PERF-03 | AI generation time-to-response budget **< 12 s p95** (non-streaming structured JSON) with hard upstream timeout (e.g., 30 s) and clear progress UI. | Backend timer logs on Gemini client | Dependent on Google Gemini API latency and prompt/document size. |
| **Scalability** | NFR-SCAL-01 | Stateless web API processes enabling horizontal scaling behind a load balancer; Celery workers scale independently from web dynos. | Architecture & deployment config | No in-memory session storage; shared PostgreSQL, Redis, and S3-compatible storage. |
| **Scalability** | NFR-SCAL-02 | All list endpoints must enforce pagination (default `20`, max `100` items per page) to support mailboxes and histories with 10,000+ records. | API contract & automated tests | Composite DB indexes on `(user_id, created_at DESC)`. |
| **Availability** | NFR-AVAIL-01 | Target **99.5% monthly uptime** for core API and frontend during initial production phase (excluding planned maintenance windows). | Uptime health checks (`/api/v1/health/`) | Dependent on Render, Vercel, managed PostgreSQL, and managed Redis SLAs. |
| **Reliability** | NFR-REL-01 | **Zero duplicate email sends** on retries, network timeouts, or double-clicks via idempotency keys and database state locks. | Integration & concurrency tests | Unique idempotency constraint + transactional state transitions (`queued` → `sending` → `sent`). |
| **Reliability** | NFR-REL-02 | Transient background job failures (network/429/5xx) retry with bounded exponential backoff + jitter and dead-letter logging. | Celery task configuration & tests | Persistent Redis broker and `automation_executions` / `email_operation_logs` audit trail. |
| **Maintainability** | NFR-MAINT-01 | Modular monolith architecture with strict domain boundaries (Django apps), centralized Gemini model registry, and OpenAPI 3.1 schema generation. | Code review & automated lint checks | `drf-spectacular` auto-generation; no scattered hardcoded model identifiers. |
| **Accessibility** | NFR-A11Y-01 | Target **WCAG 2.2 Level AA** conformance across public, auth, and core workspace pages (keyboard nav, focus rings, ARIA labels, contrast >= 4.5:1 normal text / >= 3:1 large text). | axe-core automated scans + manual keyboard/screen-reader audit | Semantic HTML landmarks and high-contrast light/dark design tokens. |
| **Security** | NFR-SEC-01 | Zero plaintext secrets in code, logs, or frontend bundles; all OAuth tokens encrypted at rest using authenticated symmetric encryption (AES-256-GCM / Fernet with key rotation support). | Secret scanning, SAST, dependency audit | Server-side environment variables and KMS/key rotation policy. |
| **Security** | NFR-SEC-02 | Strict tenant/user isolation verified at queryset and object-permission layers for every authenticated endpoint. | Automated cross-user authorization test suite | Every user-owned model carries explicit `owner`/`user` FK and permission guard. |
| **Privacy** | NFR-PRIV-01 | Users can export their personal data (JSON/ZIP archive) and request complete account deletion including OAuth revocation and cascading file removal. | Workflow verification & DB retention jobs | Compliant with GDPR/DPDP-aligned data subject rights patterns. |
| **Responsiveness** | NFR-RESP-01 | Full functional usability across mobile (`360px–767px`), tablet (`768px–1023px`), and desktop (`1024px–1920px+`) viewports without unintended horizontal overflow. | Viewport matrix tests | Tailwind responsive breakpoints and collapsible drawer sidebar. |
| **Observability** | NFR-OBS-01 | Structured JSON logs with correlation/request IDs, PII/token redaction, error tracking, and queue depth monitoring. | Logging middleware & health endpoints | Never log email body content, OTP codes, passwords, or OAuth tokens. |
| **Testability** | NFR-TEST-01 | External dependencies (Gemini API, Gmail API, OTP mailer, S3 storage) abstracted behind service interfaces so tests run deterministically with fakes/mocks. | CI test pipeline | See [`../08-testing/TEST_STRATEGY.md`](../08-testing/TEST_STRATEGY.md). |
| **Internationalization** | NFR-I18N-01 | Full UTF-8 (`utf8mb4`/PostgreSQL `UTF8`) support for Indic scripts (Telugu, Hindi), Latin, and multi-language email content; UI string externalization readiness for future localization. | Multilingual rendering & translation tests | Web fonts supporting Devanagari and Telugu scripts cleanly. |

---

## 5. Success Metrics & Product KPIs (Planned)

Once implemented and deployed in Phase 20, product health will be measured using accurate, non-fabricated server metrics:

- **Activation:** % of verified users who complete onboarding and generate their first email within 24 hours.
- **Draft-to-Send Conversion:** % of AI-generated emails saved as drafts or sent via connected Gmail accounts.
- **Edit Efficiency:** Ratio of regeneration requests per finalized email (lower indicates higher first-draft quality).
- **Gmail Integration Health:** OAuth connection completion rate and token refresh success rate.
- **Automation Reliability:** Scheduled email on-time dispatch rate (within ±60 s of target timestamp) and duplicate send count (target: `0`).
- **System Reliability:** Error rate across `/api/v1/` endpoints and p95 latency excluding upstream AI/Gmail calls.

---

## 6. Cross-References

- Detailed module requirements: [`FEATURE_CATALOG.md`](./FEATURE_CATALOG.md)
- User roles & permissions matrix: [`USER_ROLES.md`](./USER_ROLES.md)
- Full page & route catalog: [`PAGE_INVENTORY.md`](./PAGE_INVENTORY.md)
- System, AI & Gmail architecture: [`../02-architecture/SYSTEM_ARCHITECTURE.md`](../02-architecture/SYSTEM_ARCHITECTURE.md)
- Error handling specification: [`../05-api/API_SPECIFICATION.md`](../05-api/API_SPECIFICATION.md#7-error-handling-specification)
- Security & privacy controls: [`../06-security/SECURITY_ARCHITECTURE.md`](../06-security/SECURITY_ARCHITECTURE.md)
- End-to-end user journeys: [`../07-workflows/USER_WORKFLOWS.md`](../07-workflows/USER_WORKFLOWS.md)
