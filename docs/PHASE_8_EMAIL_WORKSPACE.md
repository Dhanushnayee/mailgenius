# Phase 08 — Email Workspace, Rich Text Editor, Draft Management & Hardened Demo Account

**Status:** `PARTIALLY COMPLETED` *(All frontend and backend Phase 08 features, tests, sanitization, attachments, autosave, and hardened server-side demo login are implemented and verified via Vitest, ESLint, Vite build, and Python `py_compile`; Django/PostgreSQL runtime migrations/tests and interactive real-browser viewport checks require a local/CI environment with Python virtualenv, PostgreSQL, and Chromium.)*  
**Date:** 2026-12-05  
**Scope:** Strictly Phase 08 of the 20-phase MailGenius AI roadmap. Zero Phase 09–20 features (Gemini AI generation/rewriting, Gmail OAuth/sync/sending, templates backend, scheduling/Celery) were introduced.

---

## 1. Objectives Delivered

1. **Complete Email Workspace (`/app/email/drafts` & `/app/email/compose`):**
   - Responsive master-detail workspace hosted inside the single shared `AppShell` (no duplicate sidebars or navbars, independent scroll regions preserved).
   - Search bar, status category tabs (`All`, `Drafts`, `Ready`, `Archived`), attribute toggles (`Starred`, `Has files`), sort controls (`Recently modified`, `Oldest modified`, `Newest created`, `Subject A–Z`), pagination, skeleton loading states, error retry states, and honest empty states.
2. **Advanced Rich Text Editor (`RichTextEditor.jsx` + `EditorToolbar.jsx` + `indentExtension.js`):**
   - Powered by **TipTap v3** (`^3.35.1`) with `StarterKit`, `Underline`, `TextAlign`, `Link`, `TextStyle`, `FontSize`, `Color`, `FontFamily`, `Highlight`, `Placeholder`, `CharacterCount`, and custom `IndentExtension`.
   - Formatting: Bold, Italic, Underline, Strikethrough, Text Color palette, Highlight palette, Font Family, Font Size (`12px`–`24px`), Headings (H1–H3) & Paragraph, Ordered/Unordered Lists, Blockquotes, Left/Center/Right/Justify Alignment, Indent/Outdent (`Tab` / `Shift+Tab`), Insert/Edit/Remove Hyperlinks (`https://`, `http://`, `mailto:` validated), Horizontal Divider, Undo, Redo, Clear Formatting, Copy/Paste, keyboard shortcuts, and live `tabular-nums` Word & Character count.
   - Dual-layer XSS protection: client-side **DOMPurify** (`sanitizeEmailContent.js`) + server-side allowlist `HTMLParser` sanitizer (`backend/apps/emails/sanitizer.py`).
3. **Recipient Management (`RecipientInput.jsx`):**
   - Supports From, To, toggleable CC, and toggleable BCC fields.
   - Multiple recipients, individual & comma/semicolon/paste entry, RFC-safe email validation, inline error feedback, duplicate prevention, chip display, remove button, and Backspace removal.
4. **Local Email Draft Persistence & Debounced Autosave (`useDraftAutosave.js`, `apps/emails/`):**
   - PostgreSQL tables `emails_draft` and `emails_attachment` strictly scoped to the authenticated owner (`user = request.user`).
   - Single-flight debounced (`1200ms`) autosave queue preventing duplicate `POST /emails/drafts/` creation before the first UUID is returned.
   - Clear visual states (`Saving...`, `Saved`, `Unsaved changes`, `Save failed · Retry`) and `beforeunload` unsaved-changes warning.
   - Manual Save Draft, Reopen via `/app/email/compose?draft=<uuid>`, Preview Modal, Expand/Collapse full-width mode, and confirmation-gated Discard/Delete.
   - Explicitly distinguished as **local MailGenius AI workspace drafts** (Gmail draft sync arrives in Phase 15; Gmail sending arrives in Phase 16).
5. **Secure Local Attachments (`AttachmentUploader.jsx`, `AttachmentList.jsx`, `attachment_service.py`):**
   - Multi-file browse & drag-and-drop upload with live progress percentage (`0–100%`).
   - Extension allowlist + executable/script/HTML/SVG denylist + MIME check + magic-byte signature verification (blocks PE `MZ`, ELF, Mach-O, shebang scripts, disguised HTML/SVG, and invalid PDF headers).
   - UUID-based storage inside `email_attachments/<user_id>/<draft_id>/` with path-traversal confinement (`Path.resolve()`).
   - Environment-configurable limits (`EMAIL_ATTACHMENT_MAX_FILE_SIZE_BYTES`, `EMAIL_ATTACHMENT_MAX_TOTAL_SIZE_BYTES`, `EMAIL_ATTACHMENT_MAX_COUNT`).
   - Owner-only authenticated download endpoint (`GET /api/v1/emails/attachments/<id>/download/`) with `Content-Disposition: attachment` and `X-Content-Type-Options: nosniff`.
6. **Hardened Demo Account & Login with Demo Account Button:**
   - Dedicated server-side endpoint `POST /api/v1/auth/demo-login/` authenticating the seeded demo account through the real `login_user()` Argon2id + HttpOnly JWT cookie pipeline.
   - `GET /api/v1/auth/demo-config/` hardened so it returns ONLY `{ enabled, account_ready }` and **never** exposes demo email or password on any public API.
   - Disabled by default in production (`DEMO_ACCOUNT_ENABLED=False`).
   - Clean **"Login with Demo Account"** button placed directly below the normal **Sign in** button on `/login`, separated by an **"OR"** divider.

---

## 2. Backend Architecture (`backend/apps/emails/`)

- `models.py`: `EmailDraft`, `EmailAttachment`
- `migrations/0001_initial.py`: Additive initial migration for `emails_draft` and `emails_attachment`
- `sanitizer.py`: Allowlist HTML sanitizer + plain-text/word/character extractor
- `services/draft_service.py`: Owner-scoped CRUD, search, filtering, and sorting
- `services/attachment_service.py`: Multi-layer upload validation, UUID storage, owner-only streaming, and safe file cleanup
- `serializers.py`: Strict recipient list validation, CRLF header injection guard, and attachment metadata serialization
- `views.py` & `urls.py`: REST endpoints under `/api/v1/emails/`
- `tests.py`: Django test suite covering draft CRUD, ownership isolation, XSS sanitization, attachment security/download, search/filter/sort, and hardened demo login

---

## 3. Frontend Architecture

- **Utilities:** `src/utils/emailValidation.js`, `src/utils/sanitizeEmailContent.js`
- **Services:** `src/services/emailService.js`, updated `src/services/authService.js` & `src/services/apiClient.js`
- **Hooks:** `src/hooks/useEmailDrafts.js`, `src/hooks/useDraftAutosave.js`
- **Components (`src/components/email/`):** `RecipientInput.jsx`, `indentExtension.js`, `EditorToolbar.jsx`, `RichTextEditor.jsx`, `AttachmentList.jsx`, `AttachmentUploader.jsx`, `EmailPreview.jsx`, `EmailSearch.jsx`, `EmailFilters.jsx`, `DraftCard.jsx`, `DraftList.jsx`, `ComposeEmail.jsx`, `EmailWorkspace.jsx`, `EmailSubNav.jsx`
- **Pages:** `src/pages/app/email/ComposeEmailPage.jsx`, `src/pages/app/email/DraftsPage.jsx`, updated `src/pages/app/email/EmailWorkspacePage.jsx` & `src/pages/auth/LoginPage.jsx`
- **Tests:** `src/test/phase8.test.jsx` (and updated `src/test/phase7.test.jsx`)

---

## 4. Local Setup & Verification Commands (Developer / CI)

```bash
# Backend migrations, demo account seed & test suite (requires Python venv + PostgreSQL)
cd backend
python manage.py migrate
python manage.py seed_demo_account
python manage.py test apps.emails apps.workspace apps.accounts

# Frontend automated tests, lint & production build
npm test
npm run lint
npm run build
```
