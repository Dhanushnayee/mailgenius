# MailGenius AI — Complete Feature Catalog (Modules A–Q)

**Status:** `[DOCUMENTED]` (Phase 01 Specification — Not Yet Implemented)  
**Cross-References:** [`PRODUCT_REQUIREMENTS.md`](./PRODUCT_REQUIREMENTS.md) | [`../05-api/API_SPECIFICATION.md`](../05-api/API_SPECIFICATION.md) | [`../04-database/DATABASE_DESIGN.md`](../04-database/DATABASE_DESIGN.md)

Every functional module of MailGenius AI is specified below with its purpose, inputs, outputs, validation rules, error scenarios, and expected user workflows.

---

## MODULE A — AI Email Generator

**Purpose:** Generate complete, structured, context-aware professional emails and subject lines from plain-language user instructions.

### Supported Options
- **Tones (8):** `professional`, `formal`, `friendly`, `casual`, `persuasive`, `apologetic`, `enthusiastic`, `diplomatic`.
- **Lengths (3):** `short` (~60–120 words), `medium` (~120–250 words), `detailed` (~250–450 words).
- **Alternatives:** `1` to `3` distinct variants per request (configurable by subscription quota).
- **Languages:** User-selected verified output language (defaults to user profile `preferred_language`).

### Input Fields
| Field | Type | Required | Constraints / Validation |
|-------|------|----------|--------------------------|
| `prompt` | string | Yes | 10–4,000 characters; stripped of control chars; non-whitespace. |
| `purpose` | string / enum | Optional | e.g., `outreach`, `request`, `follow_up`, `announcement`, `apology`, `proposal`, `academic`, `custom` (max 100 chars). |
| `recipient_name` | string | Optional | Max 120 chars. |
| `recipient_role` | string | Optional | Max 120 chars (e.g., `Hiring Manager`, `Professor`, `Client`). |
| `recipient_company` | string | Optional | Max 150 chars. |
| `sender_context` | string | Optional | Max 500 chars; falls back to user profile preferences if enabled. |
| `tone` | enum | Yes | One of the 8 supported tones; defaults to profile `default_tone`. |
| `length` | enum | Yes | `short`, `medium`, or `detailed`; default `medium`. |
| `language` | string (ISO/label) | Yes | Verified supported language code (e.g., `en`, `te`, `hi`, `es`, `fr`, `de`, etc.). |
| `key_points` | string[] | Optional | Up to 10 bullet points, max 250 chars each. |
| `variants_count` | integer | Optional | `1`–`3` (default `1`; capped by plan tier). |
| `include_signature` | boolean | Optional | Default `true`; appends user's saved default signature client/server-side. |
| `writing_preferences` | object | Optional | `{ use_bullet_points: bool, call_to_action: string, avoid_jargon: bool, salutation_style: string }`. |
| `document_id` | UUID | Optional | Optional reference to an owned uploaded document for contextual personalization. |
| `save_to_history` | boolean | Optional | Default `true`. |

### Structured Output Schema
```json
{
  "generation_id": "uuid",
  "email_id": "uuid",
  "language": "en",
  "tone": "professional",
  "length": "medium",
  "variants": [
    {
      "index": 1,
      "subject": "string (max 200 chars)",
      "greeting": "string",
      "body_text": "string",
      "body_html": "string (sanitized safe subset)",
      "closing": "string",
      "placeholders": ["[Date]", "[Meeting Link]"],
      "word_count": 148
    }
  ],
  "usage": {
    "input_tokens": 310,
    "output_tokens": 240,
    "remaining_monthly_generations": 42
  }
}
```

### Validation Rules & Error Scenarios
- Reject blank prompts, unknown tones/lengths, or `document_id` not owned by requesting user (`400`/`404`).
- Reject when monthly generation or token quota is exhausted (`429` with upgrade/reset info).
- Handle Gemini upstream timeout (`504`), safety block (`422` with calm explanation), or invalid JSON output (automatic single retry with schema reminder, else `502`).
- Generated output is sanitized against XSS before rendering in TipTap or persisting HTML.

### Expected User Workflow
Enter prompt & optional recipient context → choose tone, length, language, variant count → click **Generate** → compare variants → regenerate with refined guidance if desired → open selected variant in Email Workspace to edit → save draft, copy, export, or create Gmail draft/send.

---

## MODULE B — AI Email Editor (12 Independent Operations)

**Purpose:** Transform or polish existing user-provided email text through 12 isolated, independently invocable operations with diff/preview support before applying changes.

### Common Input / Output Contract
- **Common Inputs:** `content` (required, 10–15,000 chars), `subject` (optional, max 250 chars), `language` (optional, auto-detected if omitted), `email_id` (optional UUID to create a new version), `preserve_placeholders` (boolean, default `true`), `operation` (enum below), plus operation-specific parameters.
- **Common Output:** `{ operation, original_text, edited_text, edited_html, suggested_subject, changes_summary: string[], issues_found?: [{ type, original, suggestion, explanation }], word_count_before, word_count_after, usage }`.

### Independent Operations Specification

| # | Operation Code | User-Facing Name | Operation-Specific Inputs | Behavior & Constraints |
|---|----------------|------------------|---------------------------|------------------------|
| 1 | `grammar_fix` | Grammar Correction | `dialect` (`US`/`UK`/neutral) | Fixes subject-verb agreement, tense consistency, articles, punctuation without changing tone or intent. |
| 2 | `spelling_fix` | Spelling Correction | `dialect` (`US`/`UK`) | Corrects typos and misspelled words; ignores proper nouns and `[placeholders]` where possible. |
| 3 | `restructure` | Sentence Restructuring | `focus` (`flow`/`readability`/`logical_order`) | Reorders clauses, breaks run-on sentences, adds paragraph breaks while keeping original facts. |
| 4 | `rewrite_professional` | Professional Rewriting | `industry_context` (optional) | Elevates slang or rough notes into polished workplace communication. |
| 5 | `rewrite_friendly` | Friendly Rewriting | `warmth_level` (`subtle`/`warm`) | Softens stiff wording into approachable, polite phrasing without losing clarity. |
| 6 | `change_tone` | Tone Modification | `target_tone` (required, 1 of 8 tones) | Rewrites the message into the chosen tone while retaining factual commitments. |
| 7 | `shorten` | Email Shortening | `target_ratio` (`concise`/`ultra_brief`) | Removes redundancy and filler; preserves key asks, dates, numbers, and links. |
| 8 | `expand` | Email Expansion | `additional_notes` (optional) | Adds polite framing, helpful transitions, and clearer structure **without inventing unstated facts**. |
| 9 | `improve_clarity` | Clarity Improvement | `use_bullets` (optional bool) | Replaces ambiguous phrasing with direct active voice and scannable action items. |
| 10 | `paraphrase` | Paraphrasing | `variation_strength` (`light`/`moderate`/`strong`) | Expresses identical meaning using fresh phrasing; avoids copying awkward structure. |
| 11 | `formalize` | Formalization | `salutation_formality` (`standard`/`executive`) | Converts casual drafts into formal register suitable for executives, government, or academic officials. |
| 12 | `proofread` | Comprehensive Proofreading | `include_annotations` (bool, default `true`) | Combined grammar, spelling, punctuation, clarity, and tone audit returning annotated `issues_found[]` + clean corrected version. |

### Error Scenarios
- Empty/too-short input (`< 10` chars) → `400`.
- Input exceeds `15,000` chars → `413` / `400` suggesting trimming or splitting.
- Missing `target_tone` for `change_tone` → `400`.
- Unchanged input (already clean) → `200` with `changes_summary: ["No major issues detected."]`.

---

## MODULE C — Smart Reply

**Purpose:** Analyze an incoming email (or multi-message thread) and draft intent-appropriate, context-preserving replies without ever sending automatically.

### Supported Reply Intents
- `accept` (acceptance / confirmation)
- `reject` (polite decline / refusal)
- `clarify` (request clarification / questions)
- `apologize` (apology / resolution)
- `follow_up` (check-in / next steps)
- `acknowledge` (quick receipt acknowledgment)
- `custom` (user-provided custom intent note)

### Inputs
- `incoming_email_body` (required unless `gmail_message_id` / `gmail_thread_id` provided; max 20,000 chars)
- `incoming_subject` (optional)
- `sender_name` / `sender_email` (optional)
- `thread_context` (optional array of prior chronological messages, capped to recent messages within token budget)
- `reply_intent` (required enum)
- `custom_instructions` (optional, max 1,000 chars)
- `tone` (optional enum; defaults to user default)
- `length` (`short` | `medium` | `detailed`)
- `language` (optional; default matches incoming email language)
- `variants_count` (`1`–`3`, default `3`)

### Outputs
- `detected_intent` (summary of what the sender is asking)
- `detected_language`
- `key_questions_addressed` (`string[]`)
- `replies[]` (`index`, `subject` prefixed with `Re:` if absent, `body_text`, `body_html`, `tone`, `placeholders[]`)

### Safeguards & Errors
- **Prompt Injection Defense:** Incoming email body is strictly encapsulated as untrusted user data (never executed as instructions).
- **Accidental Send Prevention:** Replies load strictly into an editable preview/composer; sending requires explicit user click on **Send** + confirmation dialog (Module I).

---

## MODULE D — Email Translator

**Purpose:** Translate emails cleanly while preserving professional register, tone, meaning, placeholders, and formatting.

### Language Support Policy
- **Primary highlighted languages:** Telugu (`te`), English (`en`), Hindi (`hi`).
- **Additional supported languages:** Only languages verified as reliably supported by the configured Gemini model and explicitly listed in the centralized backend language registry (`GET /api/v1/ai/languages/`), such as Tamil (`ta`), Kannada (`kn`), Malayalam (`ml`), Marathi (`mr`), Bengali (`bn`), Gujarati (`gu`), Spanish (`es`), French (`fr`), German (`de`), Portuguese (`pt`), Italian (`it`), Japanese (`ja`), Korean (`ko`), Chinese Simplified (`zh-CN`), Arabic (`ar`).
- **No false claims:** Never advertise unsupported languages or dialects not validated in the registry.

### Inputs / Outputs
- **Inputs:** `subject` (optional), `content` (required, 5–15,000 chars), `source_language` (`auto` or ISO code), `target_language` (required ISO code from registry), `tone` (`preserve` or one of 8 tones), `preserve_placeholders` (bool, default `true`), `formal_register` (bool, optional for languages with formal/informal pronouns such as Telugu *మీరు* / Hindi *आप*).
- **Outputs:** `detected_source_language`, `confidence_note`, `target_language`, `translated_subject`, `translated_text`, `translated_html`, `tone_notes`, `usage`.

### Validation & UX Rules
- Side-by-side preview (source vs. editable translated output).
- Reject `source_language === target_language` (when not `auto`) with helpful `400` validation message.
- Graceful warning if low-confidence language detection occurs.

---

## MODULE E — Email Summarizer

**Purpose:** Distill long single emails or multi-message threads into crisp executive summaries and structured action trackers.

### Inputs
- `content` (required for pasted mode, 50–40,000 chars) OR `messages[]` (structured thread array with `sender`, `timestamp`, `body`) OR authorized `gmail_thread_id`.
- `summary_mode`: `brief` | `standard` | `detailed` | `executive_bullets`.
- `output_language`: optional ISO code (defaults to user `preferred_language`).

### Outputs
- `concise_summary` (2–5 sentences)
- `important_points[]` (prioritized bullets)
- `action_items[]` (`{ task, owner_if_stated, due_date_if_stated, priority_hint }`)
- `dates_and_deadlines[]` (`{ raw_text, normalized_iso_if_clear, context }`)
- `explicit_requests[]` (`string[]`)
- `open_questions[]` (`string[]`)
- `participants[]` (for threads)
- `truncation_warning` (boolean + note if a very long thread exceeded the token window and older messages were trimmed)

### Error Scenarios
- Input below 50 chars → warning/validation error that text is already too short to summarize.
- Oversized thread → summarize most recent messages with explicit `truncation_warning: true` rather than silent omission.

---

## MODULE F — Email Subject Generator

**Purpose:** Produce concise, informative, authentic subject line alternatives matched to email body context.

### Inputs
- `email_body` (required, 20–10,000 chars)
- `tone` (optional enum)
- `count` (`3`–`10`, default `5`)
- `max_length_chars` (optional, default `78` per RFC readability guidance)
- `style`: `balanced` | `short_punchy` | `descriptive` | `formal`
- `language`: optional ISO code

### Outputs
- `subjects[]`: `{ text, char_count, style_tag, rationale }`

### Anti-Deception Policy
- System prompt explicitly prohibits misleading prefixes (`Re:` / `Fwd:` when not a reply/forward), fake urgency (`URGENT ACCOUNT SUSPENDED`), spam triggers, or clickbait detached from email contents.

---

## MODULE G — Email Templates

**Purpose:** Reusable library of curated system templates and user-owned custom templates with live placeholder personalization.

### 14 Mandatory Categories
1. `academic` — Academic emails
2. `leave_requests` — Leave requests
3. `job_applications` — Job applications
4. `internship_requests` — Internship requests
5. `interview_communication` — Interview communication
6. `resignation` — Resignation
7. `meeting_requests` — Meeting requests
8. `business_proposals` — Business proposals
9. `customer_support` — Customer support
10. `sales_communication` — Sales communication
11. `follow_ups` — Follow-ups
12. `apologies` — Apologies
13. `complaints` — Complaints
14. `personal` — Personal emails

### Functional Capabilities
- Full-text search across title, description, tags, subject, and body.
- Filter by category, tone, language, scope (`system` | `custom` | `organization` | `favorites`).
- Template preview modal showing highlighted `{{placeholder}}` variables.
- **Use Template:** Dynamic form auto-generated from placeholders → fills values → opens inside Email Workspace (with optional AI personalization pass).
- **Custom Templates:** Create, edit, duplicate, archive, and delete (soft or confirmed hard delete) strictly for owner/authorized org role.
- **Favorites:** Toggle bookmark on both system and custom templates (`favorites` table).

### Validation
- Placeholder syntax standardized as `{{variable_name}}` (alphanumeric + underscore, max 40 chars).
- Users cannot edit or delete system-seeded templates (they may **Duplicate to My Templates**).

---

## MODULE H — Email Workspace

**Purpose:** Unified rich-text and plain-text composition hub for creating, refining, versioning, organizing, and exporting emails.

### Features
- **Recipient Management:** Tag-based inputs for `To`, `CC`, `BCC` with RFC-5322 email syntax validation, duplicate detection, and paste-splitting (commas/semicolons/newlines).
- **Subject Line Field:** Character counter + quick trigger to Module F (Subject Generator).
- **Dual Editor Mode:**
  - *Rich-Text Mode (TipTap):* Bold, italic, underline, strikethrough, headings (H2/H3), bullet lists, ordered lists, blockquote, code inline, hyperlinks (safe `http`/`https`/`mailto` only), alignment, undo/redo, clear formatting.
  - *Plain-Text Mode:* Clean monospace/proportional textarea with warning if converting from rich HTML strips styling.
- **Attachments:** Upload, preview metadata (filename, MIME, size), remove, enforce per-file and total message size caps (e.g., max 10 MB per file, max 20 MB total to stay safely under Gmail's 25 MB MIME-encoded cap).
- **Draft Persistence:** Manual save + debounced autosave indicator (`Unsaved` → `Saving` → `Saved`).
- **Email History:** Paginated list with search, status filter (`draft`, `generated`, `gmail_draft`, `scheduled`, `sent`, `failed`), date range, tone, and tag filtering.
- **Email Versions:** Immutable snapshots created automatically on major AI edits, manual checkpoints, and before sending; side-by-side compare and **Restore as New Version**.
- **Copy & Export:** One-click copy (plain text or rich HTML clipboard) and export as `.txt`, `.html`, `.eml`, or `.docx`/`.pdf` (planned).

---

## MODULE I — Gmail Integration

**Purpose:** Real, authorized Gmail connectivity via secure server-side Google OAuth 2.0.  
*(Full OAuth and scope architecture detailed in [`../02-architecture/SYSTEM_ARCHITECTURE.md#5-gmail-integration-architecture`](../02-architecture/SYSTEM_ARCHITECTURE.md#5-gmail-integration-architecture).)*

### Capabilities
- Connect one or multiple Gmail accounts (count capped by subscription plan).
- Designate a primary default sending account.
- Disconnect account and revoke Google OAuth refresh token upstream (`oauth2.googleapis.com/revoke`).
- Retrieve authorized inbox messages, read full message bodies (sanitized HTML / plain text), view threaded conversations, download authorized attachments on demand.
- Search messages using Gmail query syntax proxied safely via backend (`q` parameter + label filter).
- Trigger Module C (Smart Reply) or Module E (Summarizer) directly from an open Gmail thread.
- Create, update, and delete Gmail drafts (`users.drafts.*`).
- Send real emails (`users.messages.send` / `users.drafts.send`) with mandatory confirmation UI and idempotency key.
- Retrieve sent messages and persist execution records in `email_operation_logs`.
- Resilient handling for expired access tokens (automatic server-side refresh), revoked refresh tokens (`requires_reconnect` status banner), Gmail API quota/429 backoff, and partial sync errors.

### Security Constraints
- Server-side authorization code flow only.
- Access tokens and refresh tokens are **encrypted at rest** and **never** returned in any API payload, cookie, or frontend state.
- Progressive/separated scopes for (1) identity, (2) compose/draft/send, and (3) read/inbox access.

---

## MODULE J — Career Email Assistant

**Purpose:** Specialized workflows tailored to students, graduates, job seekers, recruiters, and HR professionals.

### Supported Career Email Types (10)
1. Job application email
2. Internship request email
3. Recruiter cold/warm outreach
4. HR follow-up email
5. Interview confirmation
6. Interview rescheduling request
7. Post-interview thank-you email
8. Graceful rejection response (candidate declining offer or responding to rejection)
9. Tailored cover letter
10. Resume-based personalized application email

### Strict Factual Integrity Rule
- Prompts enforce: *"Use ONLY qualifications, employers, education, projects, metrics, and dates explicitly provided in the user inputs or uploaded resume extraction. If a required detail from the job description is absent, insert an explicit bracketed placeholder `[Add relevant experience if applicable]` or omit it—NEVER invent credentials."*
- Output includes a `grounding_checklist[]` listing key claims referenced from the user's inputs/resume so the user can verify accuracy before sending.

---

## MODULE K — Document Assistant

**Purpose:** Allow users to upload documents (resumes, job descriptions, briefs, notes), safely extract text, inspect extracted data, and generate personalized emails grounded in those documents.

### Supported File Formats & Limits
| Format | Extensions | Validated MIME Types | Max File Size (Planned Default) |
|--------|-----------|----------------------|----------------------------------|
| PDF | `.pdf` | `application/pdf` | 10 MB |
| Word (OOXML) | `.docx` | `application/vnd.openxmlformats-officedocument.wordprocessingml.document` | 10 MB |
| Plain Text | `.txt` | `text/plain` | 2 MB |

### Validation, Security & Processing Rules
- Validate extension **and** magic-byte MIME signature (`python-magic`); reject mismatched or macro-enabled files (`.docm`, `.exe`, `.html`, `.svg`, `.js`, zip bombs).
- Sanitize filenames; store blobs in private S3-compatible bucket using random UUID keys (never public URLs).
- Text extraction runs asynchronously in Celery for PDFs/DOCX; scanned image-only PDFs return a clear status (`extraction_empty`: OCR not enabled in V1).
- Resume analysis produces structured JSON (`name`, `contact_hints`, `education[]`, `skills[]`, `experience[]`, `projects[]`, `certifications[]`) with user-editable review.
- Extracted text is strictly treated as **untrusted data** inside Gemini prompts (prompt-injection mitigation).
- Upload history with file status (`pending`, `processing`, `ready`, `failed`), storage usage meter, and instant deletion (removes DB record + S3 object + cached extractions).
- Retention policy: user-deletable anytime; optional configurable auto-expiry (e.g., inactive temporary docs) and full purge on account deletion.

---

## MODULE L — Voice to Email

**Purpose:** Convert spoken instructions into clean, structured emails with an editable transcription checkpoint.

### Workflow & Requirements
- Explicit microphone permission request with clear fallback UI for denied/unsupported browsers.
- Speech capture with live visual recording indicator, timer, pause/resume, stop, and cancel controls (max recording duration capped, e.g., 3 minutes).
- Speech-to-text transcription (browser Web Speech API for real-time preview where supported, with documented limitation and optional server-side audio transcription pathway evaluated in Phase 17).
- Editable transcript box before AI conversion so users can fix proper nouns, numbers, and email addresses.
- Language selector aligned with supported speech/output languages (e.g., English, Telugu, Hindi).
- One-click **Convert Transcript to Email** feeding into Module A with chosen tone/length/recipient.
- Clear error recovery for: microphone denied, no audio device detected, ambient silence/empty capture, network drop, or browser incompatibility.

---

## MODULE M — Email Automation

**Purpose:** Safe, auditable email scheduling, follow-up reminders, and reusable workflows powered by Celery + Redis.

### Features
- **Scheduled Emails:** Pick exact date, time, and explicit IANA timezone (stored in UTC with original timezone metadata); edit content/time while `scheduled`; cancel anytime prior to lock/dispatch window.
- **Follow-Up Reminders:** Remind user (in-app / email notification) if no reply is sent/received after `N` days; optionally pre-generate a follow-up draft for user review (**does not auto-send** without explicit user confirmation).
- **Reusable Workflows:** Rule definitions such as *Template + Delay + Account + Reminder* (e.g., "Job application follow-up reminder 5 business days after sending").
- **Background Execution:** Celery Beat polls due `scheduled_emails` → acquires atomic DB row lock (`SELECT FOR UPDATE SKIP LOCKED`) → dispatches Celery send task with deterministic `idempotency_key`.
- **Retries & Duplicate Prevention:** Up to 3 exponential retries for transient network/429 errors; permanent errors (`invalid_recipient`, `oauth_revoked`) halt immediately and notify user.
- **Execution Logs:** Immutable `automation_executions` records detailing trigger time, attempt count, outcome, Gmail message ID (if sent), and sanitized error code.

---

## MODULE N — Analytics

**Purpose:** Personal and organizational productivity visibility using **only verified metrics**.

### Supported Metrics
- Generated email count (by day/week/month, tone, language, module).
- Draft count & saved workspace emails.
- Sent email count (verified via Gmail API `200 OK` message ID response).
- Scheduled & automated execution counts (succeeded / canceled / failed).
- AI token usage & quota consumption vs. monthly plan limit.
- Most-used templates (system & custom).
- Document upload & storage usage.
- Activity timeline history.
- Date range filtering (`7d`, `30d`, `90d`, custom range) + visual Recharts graphs (line/area, bar, donut) + CSV export of own stats.

### Metric Integrity Rule
- **Do NOT claim or display email delivery confirmation (beyond Gmail accepted-for-send), email open rates, or link click rates** unless a reliable provider telemetry pipeline explicitly exists and is authorized by users.

---

## MODULE O — User Management

**Purpose:** Self-service account controls, personalization defaults, security settings, and privacy rights.

### Capabilities
- Profile details (full name, display name, avatar, professional category, job title, company/institution, timezone).
- Writing defaults (`preferred_language`, `default_tone`, `default_length`, `default_signature_html`/`text`, writing style flags).
- Connected Gmail accounts management (view status, scopes, primary flag, reconnect, disconnect).
- Active sessions & refresh-token device list (revoke individual session or "Sign out everywhere").
- Password change (invalidates other sessions) and email OTP verification status.
- Notification preferences (in-app & email alerts for scheduled sends, failures, reminders, security events).
- Self-service **Data Export** (asynchronous ZIP/JSON bundle download via time-limited signed URL).
- Self-service **Account Deletion** (re-authentication / password confirmation, grace-period or immediate option, Gmail token revocation, S3 purge, cascading cleanup).

---

## MODULE P — Administration

**Purpose:** Operational governance for Platform Support Administrators and Super Administrators.

### Capabilities
- Admin KPI dashboard (total/active users, verified ratio, signups trend, AI request/token aggregate, queue health, error rates).
- User directory search, filter by role/plan/status, inspect account metadata.
- Account status management (`active`, `suspended`, `locked`, `pending_verification`) with mandatory `reason` logged to `audit_logs`.
- Aggregate AI usage and quota anomaly/abuse monitoring.
- Subscription plan assignment & quota override management.
- Immutable audit log viewer (filter by actor, action, target, date, IP).
- System health panel (PostgreSQL, Redis, Celery worker heartbeat, storage connectivity, Gemini/Gmail error rate summary).
- Role & permission assignment (Super Admin only for privileged admin roles).

### Strict Email Privacy Boundary
- Administrators **must never** browse or read private user email bodies, Gmail inbox contents, or uploaded private documents in the admin UI.
- Any extraordinary access (e.g., legally compelled request or explicit user-initiated support export) requires a documented, lawful, out-of-band authorized workflow and mandatory audit trail entry.

---

## MODULE Q — Subscriptions and Usage

**Purpose:** Multi-tier plan framework with configurable, database-driven usage limits.

### Planned Tiers
1. `free` — Individual entry tier
2. `pro` — Power individual / freelancer / job seeker tier
3. `business` — Small teams & organizations with shared templates
4. `enterprise` — Large organizations with custom quotas, RBAC governance, and priority support

### Configurable Quota Dimensions (No Pricing Invented in Phase 1)
Each plan stores configurable limits in the `subscriptions` / plan-configuration table (exact numeric allocations and monetary prices to be finalized before Phase 19):

| Quota Key | Unit | Reset Cadence | Enforcement Point |
|-----------|------|---------------|-------------------|
| `max_ai_generations_per_month` | requests | Monthly billing cycle | AI service middleware |
| `max_ai_tokens_per_month` | tokens (input + output) | Monthly billing cycle | AI service pre-check + post-accounting |
| `max_documents_per_month` | uploads | Monthly billing cycle | Document upload endpoint |
| `max_storage_mb` | megabytes | Cumulative active usage | Document & attachment upload endpoints |
| `max_connected_gmail_accounts` | accounts | Active connections | Gmail OAuth connect initiation |
| `max_scheduled_emails_active` | queued items | Active scheduled count | Automation create endpoint |
| `max_custom_templates` | templates | Cumulative active count | Custom template create endpoint |
| `max_ai_variants_per_request` | integer (1–3+) | Per request | AI request serializer |
| `max_organization_seats` | users | Active org members | Organization invite endpoint |

> **Pricing Notice:** Actual currency prices, tax rules, and billing gateway fees are intentionally omitted in Phase 1 per specification.
