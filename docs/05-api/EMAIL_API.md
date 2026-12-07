# MailGenius AI — Email Workspace & Demo Login API Specification (Phase 08)

**Base Prefix:** `/api/v1/`  
**Authentication:** HttpOnly JWT Cookies (`CookieJWTAuthentication`) + `IsVerifiedActiveUser` + Django CSRF token (`X-CSRFToken`) on unsafe methods (`POST`, `PATCH`, `DELETE`).  
**Response Envelope:** Standard `{ "success": true|false, "message": "...", "data": ..., "errors": ... }`.

---

## 1. Local Email Draft Endpoints

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| `GET` | `/api/v1/emails/drafts/` | Verified User | Paginated list of caller's local drafts with search (`q`), status (`draft\|ready\|archived`), `is_starred`, `has_attachments`, and `ordering` (`updated_desc\|updated_asc\|created_desc\|subject_asc`). |
| `POST` | `/api/v1/emails/drafts/` | Verified User | Create a new local draft for the authenticated user. Sanitizes `body_html` and computes `body_text`, `word_count`, and `character_count`. |
| `GET` | `/api/v1/emails/drafts/<uuid:draft_id>/` | Owner Only | Retrieve full details and attachment metadata for a single local draft. Returns `404` for drafts owned by another user. |
| `PATCH` | `/api/v1/emails/drafts/<uuid:draft_id>/` | Owner Only | Partially update draft fields (`from_email`, `to_recipients`, `cc_recipients`, `bcc_recipients`, `subject`, `body_html`, `status`, `is_starred`). Re-sanitizes HTML and increments `version`. |
| `DELETE` | `/api/v1/emails/drafts/<uuid:draft_id>/` | Owner Only | Permanently delete a local draft and clean up all associated attachment files from storage. |
| `GET` | `/api/v1/emails/search/` | Verified User | Dedicated search endpoint across caller's drafts (`q`, `status`, `is_starred`, `has_attachments`, `ordering`, `page`, `page_size`). |

### Draft Payload Schema (`POST` / `PATCH`)
```json
{
  "from_email": "maya@mailgenius.local",
  "to_recipients": ["client@acme.com"],
  "cc_recipients": ["lead@acme.com"],
  "bcc_recipients": [],
  "subject": "Q4 Product Roadmap Update",
  "body_html": "<p>Hello team, here is the <strong>Q4 roadmap</strong>.</p>",
  "status": "draft",
  "is_starred": false
}
```

### Validation & Sanitization Rules
- All recipient addresses are trimmed, lowercased, deduplicated, checked for CRLF injection, validated via Django `EmailValidator`, and capped at `50` per field (`to_recipients`, `cc_recipients`, `bcc_recipients`).
- `subject` is capped at `255` characters with CRLF rejected.
- `body_html` is sanitized server-side via an allowlist HTML parser stripping `<script>`, `<style>`, `<iframe>`, `<object>`, `<embed>`, `<svg>`, `<form>`, `on*` event attributes, `javascript:`/`vbscript:`/`data:` URLs, and unsafe CSS (`url()`, `expression()`).

---

## 2. Local Draft Attachment Endpoints

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| `POST` | `/api/v1/emails/drafts/<uuid:draft_id>/attachments/` | Owner Only | Upload a validated file (`multipart/form-data`, field `file`) to the specified local draft. |
| `DELETE` | `/api/v1/emails/attachments/<uuid:attachment_id>/` | Owner Only | Delete an attachment record and remove its stored file from disk/storage. |
| `GET` | `/api/v1/emails/attachments/<uuid:attachment_id>/download/` | Owner Only | Stream the attachment safely to its owner with `Content-Disposition: attachment`, `X-Content-Type-Options: nosniff`, and `Cache-Control: private, no-store`. |

### Attachment Security Constraints
- **Allowed extensions:** `.pdf`, `.doc`, `.docx`, `.txt`, `.rtf`, `.csv`, `.xls`, `.xlsx`, `.ppt`, `.pptx`, `.png`, `.jpg`, `.jpeg`, `.gif`, `.webp`, `.zip`.
- **Blocked extensions:** Executables, shell scripts, dynamic code, HTML, and SVG (`.exe`, `.bat`, `.sh`, `.js`, `.php`, `.py`, `.html`, `.svg`, etc.).
- **Magic-byte inspection:** Rejects PE (`MZ`), ELF (`\x7fELF`), Mach-O, `#!` scripts, disguised HTML/SVG markup, and malformed PDF/image signatures.
- **Configurable Limits (`backend/.env`):**
  - `EMAIL_ATTACHMENT_MAX_FILE_SIZE_BYTES` (default `10485760` = 10 MB)
  - `EMAIL_ATTACHMENT_MAX_TOTAL_SIZE_BYTES` (default `26214400` = 25 MB per draft)
  - `EMAIL_ATTACHMENT_MAX_COUNT` (default `10` per draft)

---

## 3. Hardened Demo Authentication Endpoints

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| `GET` | `/api/v1/auth/demo-config/` | Public | Returns `{ "enabled": bool, "account_ready": bool }`. **Never** exposes demo email or password. |
| `POST` | `/api/v1/auth/demo-login/` | Public (Throttled) | Server-side demo login authenticating the environment-configured demo account through `login_user()` (Argon2id + HttpOnly JWT cookies). Returns `403` when `DEMO_ACCOUNT_ENABLED=False` (default in production) and `503` if demo user has not been seeded via `manage.py seed_demo_account`. |
