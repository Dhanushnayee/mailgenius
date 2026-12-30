# MailGenius AI — Complete End-to-End User Workflows (25 Journeys)

**Status:** `[DOCUMENTED]` (Phase 01 Specification — Workflows are **not** yet implemented)  
**Cross-References:** [`../01-product/PAGE_INVENTORY.md`](../01-product/PAGE_INVENTORY.md) | [`../05-api/API_SPECIFICATION.md`](../05-api/API_SPECIFICATION.md) | [`../04-database/DATABASE_DESIGN.md`](../04-database/DATABASE_DESIGN.md)

Every journey below covers all **8 required operational layers**:
1. **User Action** | 2. **Frontend Response** | 3. **Backend Operation** | 4. **Database Changes** | 5. **External Service Interactions** | 6. **Success State** | 7. **Failure State** | 8. **Security Requirements**.

---

## 1. New User Registration
1. **User Action:** Navigates to `/register`, enters full name, email, strong password + confirmation, checks Terms & Privacy box, clicks **Create Account**.
2. **Frontend Response:** Validates fields inline (email format, password rules, match, checkbox), disables button with spinner, submits `POST /api/v1/auth/register/`.
3. **Backend Operation:** Checks `auth_otp` throttle, validates payload, normalizes lowercase email, hashes password with Argon2id, assigns base role & default Free plan, generates CSPRNG 6-digit OTP + HMAC hash (10m TTL), queues OTP email task.
4. **Database Changes:** Inserts `users` (`is_email_verified=false`, `status='pending_verification'`), `profiles`, `user_roles`, `subscriptions` (`free`), `otp_records` (`email_verification`), `audit_logs` (`auth.register`).
5. **External Service Interactions:** Celery worker calls Transactional Email OTP provider (separate from Gmail OAuth) to send verification code.
6. **Success State:** `201 Created`; frontend shows toast and routes to `/verify-email` carrying non-sensitive email state.
7. **Failure State:** `400` highlights invalid/weak password; duplicate email returns safe non-leaky guidance; `429` shows throttle countdown; mailer failure logs alert & allows resend.
8. **Security Requirements:** Argon2id hashing, no plaintext password in logs, HTTPS only, explicit terms version recorded, rate limiting.

## 2. Email Verification (OTP)
1. **User Action:** Reads 6-digit code from inbox, types or pastes it on `/verify-email`, clicks **Verify Code** (or clicks **Resend OTP** after 60s).
2. **Frontend Response:** Auto-advances numeric inputs, submits `POST /api/v1/auth/verify-otp/` with loading spinner.
3. **Backend Operation:** Locates latest active unconsumed `otp_records` for user/purpose, verifies expiry & `attempt_count < 5`, performs constant-time HMAC hash comparison.
4. **Database Changes:** On match: sets `otp_records.consumed_at=now`, `users.is_email_verified=true`, `users.status='active'`, inserts `audit_logs` (`auth.otp.verified`). On mismatch: increments `attempt_count` (invalidates at 5).
5. **External Service Interactions:** None on verify; Email OTP provider called on resend.
6. **Success State:** `200 OK`; toast `"Email verified"`, redirects to `/onboarding/welcome` (or `/login` if unauthenticated).
7. **Failure State:** `400` `"Invalid or expired verification code"`; max-attempt error prompts clicking **Resend OTP**.
8. **Security Requirements:** Constant-time comparison, single-use OTP, 10m TTL, resend cooldown (`60s`), `auth_otp` rate limit.

## 3. Login
1. **User Action:** Opens `/login`, enters email + password, clicks **Sign In**.
2. **Frontend Response:** Inline presence check, disables submit, calls `POST /api/v1/auth/login/`.
3. **Backend Operation:** Checks `auth_login` throttle, looks up lowercase email, checks `locked_until` and `status`, verifies Argon2id password (dummy hash check when email unknown to resist timing attacks), mints 15m access JWT + 7d refresh JWT in a new `token_family_id`.
4. **Database Changes:** Resets `failed_login_attempts=0`, updates `users.last_login_at`, inserts `authentication_sessions`, inserts `audit_logs` (`auth.login.success`). On failure: increments `failed_login_attempts` (locks progressively after threshold) + `audit_logs` (`auth.login.failed`).
5. **External Service Interactions:** Optional security alert email on repeated lockouts.
6. **Success State:** Access JWT stored in React memory (`AuthContext`); refresh JWT set in `HttpOnly; Secure; SameSite=Lax` cookie; routes to `/verify-email` (if unverified), `/onboarding/welcome` (if incomplete), safe same-origin `?next=`, or `/app/dashboard`.
7. **Failure State:** `401` generic `"Invalid email or password"`; `423` lockout notice; `403` suspended account notice.
8. **Security Requirements:** Anti-enumeration generic error, open-redirect validation on `?next=`, secure cookie flags, no tokens in `localStorage`.

## 4. Onboarding (7-Step Wizard)
1. **User Action:** Progresses through Welcome → User Info → Professional Category → Preferred Language → Default Tone → Email Signature → Completion (`/onboarding/*`).
2. **Frontend Response:** Updates progress bar (`Step X of 7`), validates each step inline, calls `PATCH /api/v1/users/profile/` or `/preferences/`, finally `POST /api/v1/users/onboarding/complete/`.
3. **Backend Operation:** Validates IANA timezone, language code against registry, tone enum, and sanitizes `default_signature_html`.
4. **Database Changes:** Updates `profiles` fields & `onboarding_step`; sets `onboarding_completed_at=now` on completion.
5. **External Service Interactions:** None.
6. **Success State:** Redirects to chosen launchpad (`/app/generate`, `/app/gmail/connect`, or `/app/dashboard`) with welcome toast.
7. **Failure State:** Step-level validation highlight or retry alert while retaining previously entered values.
8. **Security Requirements:** Requires verified JWT; HTML signature sanitized against XSS; unsafe URL schemes rejected.

## 5. Generate First Email (Module A)
1. **User Action:** Opens `/app/generate`, enters prompt (plus optional recipient, purpose, tone, length, language, key points, variant count), clicks **Generate**.
2. **Frontend Response:** Validates prompt length (`10–4,000`), renders structured skeleton in right pane, calls `POST /api/v1/ai/generate/`.
3. **Backend Operation:** Checks `IsEmailVerified`, `ai_burst` throttle, monthly generation & token quotas; loads user profile defaults; builds guarded prompt wrapping user input; calls centralized Gemini client (`response_schema` JSON); validates & sanitizes HTML output.
4. **Database Changes:** Inserts `generated_emails` (`status='generated'`), `email_versions` (`v1`, `ai_generate`), `email_history`, and `ai_usage_logs` (token counts only, no body).
5. **External Service Interactions:** Google Gemini API (`google-genai` Python SDK).
6. **Success State:** Displays 1–3 selectable variant tabs with subject, body, word count, highlighted `[placeholders]`, and quick actions (`Copy`, `Save`, `Open in Composer`).
7. **Failure State:** `429` quota banner, `504` timeout, `422` safety block, or `502` invalid schema — **never** clears user's prompt.
8. **Security Requirements:** Untrusted input delimiting, output schema + HTML sanitization, zero raw prompt logging, centralized model config.

## 6. Edit Generated Email (Module B — 12 Operations)
1. **User Action:** Loads draft into `/app/editor` (or clicks quick refine), chooses an operation (e.g., `grammar_fix`, `change_tone`, `shorten`, `proofread`), sets options, clicks **Apply Operation**.
2. **Frontend Response:** Locks source pane briefly, shows target skeleton, posts `POST /api/v1/ai/edit/`.
3. **Backend Operation:** Validates operation enum & required sub-params (`target_tone`), verifies quota, runs dedicated Module B service, sanitizes edited HTML, computes word delta.
4. **Database Changes:** Inserts `ai_usage_logs`; if accepted & linked to `email_id`, inserts next immutable `email_versions` snapshot (`change_source='ai_edit'`).
5. **External Service Interactions:** Google Gemini API.
6. **Success State:** Renders side-by-side or `<ins>`/`<del>` diff, `changes_summary[]`, and proofread annotations; user chooses **Accept**, **Try Again**, or **Discard**.
7. **Failure State:** `<10` or `>15,000` char validation error; quota/AI errors preserve original text untouched.
8. **Security Requirements:** User owns `email_id` if provided; sanitized output; expand operation instructed not to invent facts.

## 7. Save Email Draft (Workspace)
1. **User Action:** Edits recipients (`To`/`CC`/`BCC`), subject, formatting (TipTap or plain text), and attachments in `/app/compose`; clicks **Save** (or triggers debounced autosave).
2. **Frontend Response:** Displays `Saving...` badge, sends `POST` or `PATCH /api/v1/emails/:id/`.
3. **Backend Operation:** Validates email syntax, sanitizes `body_html`, verifies ownership of linked attachments.
4. **Database Changes:** Inserts/updates `generated_emails`; creates `email_versions` snapshot on explicit checkpoint save; appends `email_history`.
5. **External Service Interactions:** S3-compatible storage only if new attachments were uploaded.
6. **Success State:** Displays `Saved at HH:MM` indicator and clears dirty unsaved-changes flag.
7. **Failure State:** Preserves edits in editor memory; displays non-blocking retry banner on network/server failure.
8. **Security Requirements:** Owner isolation, RFC-5322 recipient validation, HTML XSS sanitization.

## 8. Create Custom Template (Module G)
1. **User Action:** Opens `/app/my-templates`, clicks **New Template**, enters title, category (1 of 14), tone, subject, body with `{{placeholders}}`, submits.
2. **Frontend Response:** Highlights detected `{{variable}}` tokens live, posts `POST /api/v1/custom-templates/`.
3. **Backend Operation:** Checks `max_custom_templates` quota, validates placeholder regex (`^[a-zA-Z0-9_]{1,40}$`), parses placeholder metadata, verifies `OrgAdmin` permission if `visibility='organization'`.
4. **Database Changes:** Inserts `custom_templates`.
5. **External Service Interactions:** None.
6. **Success State:** Toast `"Template created"`, card appears immediately in My Templates.
7. **Failure State:** `400` malformed placeholder hint; `403`/`429` template quota reached.
8. **Security Requirements:** HTML sanitization; template rendering later HTML-escapes substituted placeholder values to block XSS.

## 9. Translate an Email (Module D)
1. **User Action:** Opens `/app/translator`, selects source (`auto` or language) and target (e.g., Telugu, Hindi, English), pastes email, toggles formal register if desired, clicks **Translate**.
2. **Frontend Response:** Shows loading shimmer in target pane, sends `POST /api/v1/ai/translate/`.
3. **Backend Operation:** Confirms `target_language` is in verified registry and differs from explicit `source_language`, checks quota, invokes translator service preserving tone & `[placeholders]`.
4. **Database Changes:** Inserts `ai_usage_logs` (optional `generated_emails` if user clicks Save).
5. **External Service Interactions:** Google Gemini API.
6. **Success State:** Displays detected source language badge + editable translated output with correct `lang`/`dir` attributes and native font rendering.
7. **Failure State:** `400` same source/target warning; unsupported language error; timeout retry preserving input.
8. **Security Requirements:** Untrusted text delimiting; sanitized HTML output; no misleading support claims for unverified languages.

## 10. Summarize an Email or Thread (Module E)
1. **User Action:** Opens `/app/summarizer` (or clicks **Summarize** inside a Gmail thread), chooses summary mode (`Brief`/`Standard`/`Detailed`/`Executive`), clicks **Summarize**.
2. **Frontend Response:** Displays section skeletons, calls `POST /api/v1/ai/summarize/`.
3. **Backend Operation:** If `gmail_thread_id` passed, loads owned thread via Gmail proxy; trims overly long threads chronologically within token budget setting `truncation_warning=true`; calls summarizer service.
4. **Database Changes:** Inserts `ai_usage_logs`.
5. **External Service Interactions:** Google Gemini API (+ Gmail API if summarizing live thread).
6. **Success State:** Renders structured `Summary`, `Key Points`, `Action Items`, `Dates/Deadlines`, and `Explicit Requests` cards.
7. **Failure State:** `<50` chars hint; revoked Gmail token banner; AI timeout retry.
8. **Security Requirements:** Strict owner verification on `gmail_thread_id`; prompt-injection wrapper around incoming thread text.

## 11. Connect Gmail Account (OAuth 2.0)
1. **User Action:** Visits `/app/gmail/connect`, chooses scope tier (`Compose & Send` or `Compose + Read Inbox`), clicks **Continue with Google**, approves consent on Google's screen.
2. **Frontend Response:** Calls `POST /api/v1/gmail/oauth/start/` → redirects browser to returned `authorization_url`.
3. **Backend Operation:** Checks `max_connected_gmail_accounts` quota; stores CSPRNG `state` + PKCE `code_verifier` + `user_id` in Redis (`10m` TTL). On `/callback/`, verifies & consumes `state`, exchanges `code` + `client_secret` + `code_verifier` server-side, inspects granted scopes & Google `userinfo`, encrypts access & refresh tokens with `MultiFernet`.
4. **Database Changes:** Upserts `connected_accounts` & `oauth_credentials` (ciphertext only); appends `audit_logs` (`gmail.oauth.connected`).
5. **External Service Interactions:** Google OAuth 2.0 authorization, token, and userinfo endpoints.
6. **Success State:** `302` redirect to `/app/gmail/accounts?connected=1` (zero tokens in URL); active account card shown.
7. **Failure State:** User clicked Cancel (`access_denied`), invalid/expired `state`, duplicate link, or quota reached → clean message with retry button; zero partial tokens stored.
8. **Security Requirements:** Strict allowlisted redirect URI, PKCE `S256`, CSRF `state`, encrypted token storage, never exposes raw tokens to browser.

## 12. Retrieve Gmail Inbox
1. **User Action:** Opens `/app/gmail/inbox`, selects connected account, optionally enters search query `q` or label filter.
2. **Frontend Response:** Renders 12 row skeletons, calls `GET /api/v1/gmail/messages/?account_id=...`.
3. **Backend Operation:** Confirms account belongs to `request.user` and holds `gmail.readonly` scope; decrypts token in memory (refreshes under Redis lock if expiring <5m); calls Gmail API `users.messages.list` + metadata batch.
4. **Database Changes:** Updates `connected_accounts.last_synced_at` (no permanent bulk mirror of full inbox bodies).
5. **External Service Interactions:** Google Gmail API v1 (+ Google token endpoint on auto-refresh).
6. **Success State:** Clean cursor-paginated inbox message list.
7. **Failure State:** Missing `gmail.readonly` prompts incremental scope upgrade; `401` revoked marks `requires_reconnect`; `429` shows Gmail quota wait hint.
8. **Security Requirements:** Owner isolation, in-memory transient decryption, no raw query injection.

## 13. Open a Conversation (Thread)
1. **User Action:** Clicks a conversation in `/app/gmail/conversations` or message in inbox.
2. **Frontend Response:** Loads detail pane skeleton, calls `GET /api/v1/gmail/threads/:threadId/`.
3. **Backend Operation:** Verifies account ownership; fetches thread from Gmail API; decodes MIME parts; strips unsafe scripts/tags server-side (`nh3`/`bleach`); strips external image URLs if `block_remote_images=true`.
4. **Database Changes:** None (read-only proxy; optional lightweight operation log on error).
5. **External Service Interactions:** Google Gmail API v1 (`users.threads.get`).
6. **Success State:** Chronological thread rendered safely (older collapsed, newest expanded) with `Smart Reply` & `Summarize` buttons.
7. **Failure State:** `404` deleted message notice; `401` reconnect prompt.
8. **Security Requirements:** Server + client HTML sanitization, remote tracking pixel blocking by default, attachment downloads streamed with `nosniff`.

## 14. Generate Contextual Smart Reply (Module C)
1. **User Action:** Inside an open thread (or `/app/smart-reply`), chooses intent (`Accept`/`Reject`/`Clarify`/`Apologize`/`Follow-up`/`Custom`), optional instructions, clicks **Generate Replies**.
2. **Frontend Response:** Shows reply card skeletons, sends `POST /api/v1/ai/smart-reply/`.
3. **Backend Operation:** Fetches thread messages (capped to token budget), encapsulates incoming body in `<untrusted_email_content>`, checks quota, runs Smart Reply Gemini service returning 1–3 structured variants.
4. **Database Changes:** Inserts `ai_usage_logs`.
5. **External Service Interactions:** Google Gmail API (if thread ID) + Google Gemini API.
6. **Success State:** Editable reply variants loaded with `Re:` subject, detected sender intent, and **Open in Composer / Save Gmail Draft** button. **Never auto-sent.**
7. **Failure State:** Quota/timeout/safety errors preserve instructions & thread view.
8. **Security Requirements:** Indirect prompt-injection defense; strict human-in-the-loop requirement preventing autonomous sending.

## 15. Create or Update Gmail Draft
1. **User Action:** From `/app/compose` (with email finalized), clicks **Save to Gmail Drafts**.
2. **Frontend Response:** Shows spinner, calls `POST /api/v1/gmail/drafts/` (or `PUT` if updating existing linked draft).
3. **Backend Operation:** Verifies ownership of account, email, and attachments; checks `gmail.compose` scope; validates total MIME size `<= 25 MB`; downloads attachments from private S3; constructs base64url RFC-2822 MIME message; calls Gmail API `drafts.create` / `drafts.update`.
4. **Database Changes:** Updates `generated_emails.external_gmail_draft_id` & `status='gmail_draft'`; inserts `email_operation_logs`.
5. **External Service Interactions:** Private S3 + Google Gmail API v1.
6. **Success State:** `"Synced with Gmail Drafts"` badge + link to `/app/gmail/drafts`.
7. **Failure State:** Draft deleted externally (`404`) → offers recreating as new draft; reconnect banner if revoked; local workspace draft stays intact.
8. **Security Requirements:** RFC-2822 header CRLF injection prevention; sanitized HTML; encrypted token handling.

## 16. Send Email With Explicit Confirmation
1. **User Action:** Clicks **Send Email** in `/app/compose` → reviews mandatory Confirmation Modal (From account, To/CC/BCC count, Subject, attachments list) → clicks **Confirm & Send**.
2. **Frontend Response:** Generates fresh UUID `Idempotency-Key` per send intent, disables button while submitting `POST /api/v1/gmail/send/` with `user_confirmed: true`.
3. **Backend Operation:** Checks `gmail_send` throttle; checks `email_operation_logs` for existing `(user_id, idempotency_key)`; verifies `user_confirmed===true`, recipients valid, and `gmail.compose` scope; snapshots `pre_send` version; constructs RFC-2822 MIME (with `In-Reply-To`/`References`/`threadId` for replies); invokes `users.messages.send`.
4. **Database Changes:** Inserts `email_versions` (`pre_send`), `email_operation_logs` (`pending` → `succeeded`), updates `generated_emails` (`status='sent'`, `external_gmail_message_id`, `sent_at`), inserts `email_history` & `audit_logs` (`gmail.message.sent`).
5. **External Service Interactions:** Private S3 (attachments) + Google Gmail API v1.
6. **Success State:** Modal closes; toast `"Email accepted by Gmail for sending"` with optional **Set Follow-Up Reminder** shortcut.
7. **Failure State:** Duplicate retry returns original response without second send; Gmail error marks operation `failed`, preserves editable draft, shows actionable recovery.
8. **Security Requirements:** Mandatory confirmation, idempotency key duplicate prevention, CRLF header injection protection, `gmail_send` anti-spam cap.

## 17. Upload Resume / Document (Module K)
1. **User Action:** Opens `/app/documents`, selects document type (`resume`), drags/drops `.pdf`, `.docx`, or `.txt` file.
2. **Frontend Response:** Pre-checks extension & size, uploads `POST /api/v1/documents/` with progress bar, begins polling `GET /api/v1/documents/:id/`.
3. **Backend Operation:** Validates extension + magic-byte MIME (`python-magic`), file size (`<=10 MB`/`2 MB`), monthly upload & cumulative storage quotas; writes to private S3 UUID key; dispatches Celery extraction task (`pypdf`/`python-docx` + optional Gemini structured resume parse).
4. **Database Changes:** Inserts `documents` (`pending` → `processing` → `ready`/`failed`); worker inserts `document_extractions` + `ai_usage_logs` (if resume parsed).
5. **External Service Interactions:** S3-compatible private bucket; Google Gemini API (resume JSON structuring).
6. **Success State:** Document flips to `Ready`; user can inspect & edit extracted text / resume JSON fields.
7. **Failure State:** Spoofed MIME (`415`), oversized (`413`), storage full (`429`), or scanned image-only PDF (`extraction_empty` status with clear guidance).
8. **Security Requirements:** Magic-byte verification, XXE/zip-bomb protection, private non-public S3 key, untrusted-text wrapping during parsing.

## 18. Generate Career Email Grounded in Resume (Module J)
1. **User Action:** Opens `/app/career`, chooses scenario (e.g., `job_application`), selects parsed resume, enters role, company & job description, clicks **Generate**.
2. **Frontend Response:** Shows loading state with factual-grounding notice, submits `POST /api/v1/ai/career/`.
3. **Backend Operation:** Loads owned `document_extractions` (fails if not `ready`), verifies quota, injects non-fabrication system instructions wrapping both resume & JD as untrusted data, calls Gemini `career_assistant` service.
4. **Database Changes:** Inserts `generated_emails` (`source_module='career'`, `source_document_id`), `email_versions`, `ai_usage_logs`.
5. **External Service Interactions:** Google Gemini API.
6. **Success State:** Displays tailored email + interactive `grounding_checklist[]` + explicit `[Add ...]` placeholders where JD skills were absent from resume.
7. **Failure State:** Unowned/unready doc (`404`/`409`), quota/AI errors preserve inputs.
8. **Security Requirements:** Strict owner verification on `document_id`, indirect prompt-injection defense against malicious job descriptions/resumes, zero credential fabrication.

## 19. Convert Voice to Email (Module L)
1. **User Action:** Opens `/app/voice`, grants microphone permission, picks spoken language, records instructions (up to 3 min), stops, edits transcript typos, selects tone/length, clicks **Convert to Email**.
2. **Frontend Response:** Handles browser permission prompt, shows live timer/waveform, renders editable transcript box, posts `POST /api/v1/ai/voice-to-email/`.
3. **Backend Operation:** Validates non-empty transcript (`10–8,000` chars), checks quota, runs structured Gemini generation from spoken instructions.
4. **Database Changes:** Inserts `generated_emails` (`source_module='voice'`), `email_versions`, `ai_usage_logs`.
5. **External Service Interactions:** Browser Web Speech API (or future Phase 17 audio transcription option) + Google Gemini API.
6. **Success State:** Clean formatted email with subject ready to copy, save, or open in workspace.
7. **Failure State:** Mic denied → displays browser settings guide + fallback to type/paste; empty silence warning; unsupported browser graceful fallback.
8. **Security Requirements:** Mic permission scoped via `Permissions-Policy: microphone=(self)`; no background recording once stopped; editable transcript checkpoint before generation.

## 20. Schedule an Email (Module M)
1. **User Action:** In `/app/compose` or `/app/automation/scheduled`, clicks **Schedule Send**, picks future date, time, and verifies IANA timezone, confirms recipient/account summary, submits.
2. **Frontend Response:** Converts & previews both local & UTC time, generates `Idempotency-Key`, posts `POST /api/v1/automation/scheduled/`.
3. **Backend Operation:** Confirms timestamp is in the future (e.g., `>= 2 min` ahead), checks active scheduled quota, checks `connected_account` is active with `gmail.compose`, persists queued record. Later, Celery Beat picks it up via `SELECT FOR UPDATE SKIP LOCKED` and dispatches Celery worker.
4. **Database Changes:** Inserts `scheduled_emails` (`status='scheduled'`, `user_confirmed_at=now`), updates `generated_emails.status='scheduled'`. On execution: inserts `automation_executions` & `email_operation_logs`, emits `notifications`.
5. **External Service Interactions:** Redis (Celery broker) + Google Gmail API v1 at scheduled send time.
6. **Success State:** Confirmed schedule row shown with explicit timezone; notification sent once accepted by Gmail.
7. **Failure State:** Past timestamp (`400`); quota exceeded (`429`); disconnected account (`409`); runtime failure retries up to 3x on transient errors else notifies user with manual retry option.
8. **Security Requirements:** Explicit prior user authorization recorded (`user_confirmed_at`); `SKIP LOCKED` + unique `idempotency_key` guarantees zero duplicate sends.

## 21. Cancel Scheduled Email
1. **User Action:** Opens `/app/automation/scheduled`, clicks **Cancel** on a queued item, confirms modal.
2. **Frontend Response:** Submits `POST /api/v1/automation/scheduled/:id/cancel/`.
3. **Backend Operation:** Runs atomic conditional update `WHERE id=:id AND user_id=:uid AND status IN ('scheduled','queued')`.
4. **Database Changes:** Sets `scheduled_emails.status='canceled'`, `canceled_at=now`; returns `generated_emails.status='draft'`; inserts `automation_executions` (`canceled`).
5. **External Service Interactions:** Best-effort Celery task revoke if already enqueued (worker also double-checks DB status before calling Gmail!).
6. **Success State:** Toast `"Scheduled send canceled — returned to drafts"`.
7. **Failure State:** `409 Conflict` `"This email is already sending or has been sent and can no longer be canceled."`
8. **Security Requirements:** Owner isolation + atomic transactional state guard prevents race conditions.

## 22. Review Analytics (Module N)
1. **User Action:** Navigates to `/app/account/usage` (or `/app/dashboard`), picks date range (`7d`/`30d`/`90d`/custom), optionally exports CSV.
2. **Frontend Response:** Renders KPI & Recharts skeletons, fetches `GET /api/v1/analytics/usage/?from=...&to=...`.
3. **Backend Operation:** Runs indexed aggregate queries scoped strictly to `request.user` (or active org for `org_owner`/`org_admin` with `?scope=org`).
4. **Database Changes:** Read-only.
5. **External Service Interactions:** None.
6. **Success State:** Accurate charts (generated, drafts, Gmail-accepted sent, AI tokens by module, tone distribution, top templates) + optional CSV download.
7. **Failure State:** Invalid date range (`from > to` or `> 365d` span) returns `400`; retry banner on server error.
8. **Security Requirements:** Strictly verified metrics (no fake open/click stats); CSV formula-injection neutralization (`=`, `+`, `-`, `@` prefixed).

## 23. Manage Subscription & Quotas (Module Q)
1. **User Action:** Opens `/app/account/subscription`, reviews active plan, cycle dates, live quota utilization bars, and compares tiers (`Free`, `Pro`, `Business`, `Enterprise`).
2. **Frontend Response:** Fetches `GET /api/v1/subscriptions/current/` and `/plans/`.
3. **Backend Operation:** Evaluates effective quota limits (plan defaults + any active `quota_overrides`) against current billing-period usage aggregates.
4. **Database Changes:** Read-only (plan change/checkout integration deferred to Phase 19 once pricing & payment provider are confirmed).
5. **External Service Interactions:** Future payment processor in Phase 19 (none in Phase 1).
6. **Success State:** Transparent quota breakdown and accurate role-appropriate actions.
7. **Failure State:** Non-owner org members see read-only view noting only the `Org Owner` may modify the organization subscription.
8. **Security Requirements:** RBAC `subscription.change_plan` enforcement; zero client-side quota trust.

## 24. Disconnect Gmail Account
1. **User Action:** Opens `/app/gmail/accounts`, clicks **Disconnect** on an account, reviews warning (active scheduled emails for that account will pause/cancel; MailGenius drafts stay intact), confirms.
2. **Frontend Response:** Submits `DELETE /api/v1/gmail/accounts/:id/`.
3. **Backend Operation:** Verifies ownership; cancels or pauses `scheduled_emails` tied to that account; decrypts refresh token momentarily to call Google's revocation endpoint; wipes ciphertext immediately.
4. **Database Changes:** Hard-deletes `oauth_credentials`; updates `connected_accounts.status='disconnected'`; updates affected `scheduled_emails`; inserts `audit_logs` (`gmail.oauth.disconnected`).
5. **External Service Interactions:** `POST https://oauth2.googleapis.com/revoke`.
6. **Success State:** Account removed from active connections; toast confirms local tokens wiped and Google notified.
7. **Failure State:** If Google's revoke endpoint is temporarily unreachable, local `oauth_credentials` is **still deleted immediately** and user is advised they can also confirm removal in their Google Account Security page.
8. **Security Requirements:** Fail-safe local deletion regardless of upstream status; audited revocation event.

## 25. Delete User Account
1. **User Action:** Opens `/app/account/delete`, reads data deletion summary, enters current password + types `DELETE`, clicks **Permanently Delete Account**.
2. **Frontend Response:** Confirms modal, sends `POST /api/v1/users/delete-account/`.
3. **Backend Operation:** Verifies password; checks user is not the sole `org_owner` of an active org (and not last `super_admin`); revokes all connected Gmail OAuth tokens; revokes all `authentication_sessions`; queues S3 blob purge (documents, attachments, avatars, exports); deletes/anonymizes personal records.
4. **Database Changes:** Deletes `oauth_credentials`, `authentication_sessions`, `otp_records`, `documents`, `document_extractions`, `attachments`, `generated_emails`, `email_versions`, `custom_templates`, `favorites`, `scheduled_emails`, `automation_workflows`, `notifications`, `profiles`; anonymizes/deletes `users`; writes final anonymized `audit_logs` (`account.deleted`).
5. **External Service Interactions:** Google OAuth revocation endpoint + S3 `DeleteObjects` + confirmation email via transactional mailer.
6. **Success State:** Clears refresh cookie & in-memory JWT; redirects to `/` with confirmation banner.
7. **Failure State:** Wrong password (`400`); sole `org_owner` (`409` prompting ownership transfer first).
8. **Security Requirements:** Password re-authentication required; full upstream OAuth revocation; complete private storage wipe; immutable anonymized deletion record retained.
