# Phase 17 REST API Reference — Resume AI, Document AI & Voice-to-Email

**Base Prefix:** `/api/v1/`  
**Authentication:** HttpOnly JWT cookie + CSRF (`CanUseAIEngine` / verified active user) on all endpoints.  
**Envelope:** Standardized `{ success, message, data, meta }` / `{ success: false, error: { code, message, details } }`.  
**Security:** Strict owner-only isolation (cross-user UUIDs return `404 Not Found`); `private_storage_path` is never serialized.

---

## 1. Resume AI Endpoints (`/api/v1/resume/`)

| Method | Endpoint | Throttle | Description |
|---|---|---|---|
| `POST` | `/api/v1/resume/upload/` | `resume_upload` | Multipart upload (`file`, optional `title`, `parent_resume_id`, `retention_days`). Validates magic bytes/OOXML safety, extracts text, returns SHA-256 `duplicate_warning` if matching prior upload exists. |
| `GET` | `/api/v1/resume/` | default | List caller's uploaded resumes (newest first). |
| `GET` | `/api/v1/resume/<uuid:resume_id>/` | default | Fetch single resume detail + extracted text + recent analyses. |
| `PATCH` | `/api/v1/resume/<uuid:resume_id>/` | default | Update `title`, `structured_profile_corrections`, or `retention_days`. |
| `DELETE` | `/api/v1/resume/<uuid:resume_id>/` | default | Permanently delete DB record, analyses, and private stored file (`on_commit`). |
| `POST` | `/api/v1/resume/<uuid:resume_id>/parse/` | `resume_ai` | Parse resume text into structured profile via Gemini (`{ force_refresh?: bool }`). |
| `POST` | `/api/v1/resume/<uuid:resume_id>/analyze/` | `resume_ai` | Generate quality & ATS-oriented estimate (`is_estimate: true`, mandatory `ats_disclaimer`). |
| `POST` | `/api/v1/resume/<uuid:resume_id>/match-job/` | `resume_ai` | Match resume against `job_description` (+ optional `job_title`). |
| `POST` | `/api/v1/resume/<uuid:resume_id>/improve/` | `resume_ai` | Generate non-destructive improvement suggestions (`auto_applied: false`). |
| `GET` | `/api/v1/resume/<uuid:resume_id>/history/` | default | List saved analyses and version lineage for a resume. |
| `POST` | `/api/v1/resume/<uuid:resume_id>/compare/` | `resume_ai` | Compare against `other_resume_id` or compare prior analysis revisions. |
| `GET` | `/api/v1/resume/<uuid:resume_id>/export/` | default | Export structured analysis report (`?format=markdown|json`, optional `analysis_id`). |

---

## 2. Document AI Endpoints (`/api/v1/documents/`)

| Method | Endpoint | Throttle | Description |
|---|---|---|---|
| `POST` | `/api/v1/documents/upload/` | `document_upload` | Multipart upload (`file` — PDF/DOCX/TXT/CSV/XLSX, optional `title`, `retention_days`). Sets honest `processing_status` (`completed`, `ocr_required`, `password_protected`, `extraction_insufficient`, `failed`). |
| `GET` | `/api/v1/documents/` | default | Paginated list of caller's documents (`?document_type=&status=&page=&page_size=`). |
| `GET` | `/api/v1/documents/search/` | default | Server-side search across title, filename, and extracted text with snippet highlights (`?q=&document_type=&status=&page=&page_size=`). |
| `POST` | `/api/v1/documents/compare/` | `document_ai` | Compare two ready documents (`document_a_id`, `document_b_id`). Always returns `is_legal_review: false` + non-legal disclaimer. |
| `GET` | `/api/v1/documents/<uuid:document_id>/` | default | Fetch document detail + extracted text + interaction history. |
| `DELETE` | `/api/v1/documents/<uuid:document_id>/` | default | Permanently delete document, chunks, interactions, and private file. |
| `GET` | `/api/v1/documents/<uuid:document_id>/status/` | default | Lightweight extraction status poll. |
| `POST` | `/api/v1/documents/<uuid:document_id>/summarize/` | `document_ai` | Generate summary (`style`: `short`, `detailed`, `bullet`, `executive`, `key_points`, `section_wise`; `force_refresh?: bool`). |
| `POST` | `/api/v1/documents/<uuid:document_id>/ask/` | `document_ai` | Grounded single-document Q&A (`question`). Retrieves top chunks via BM25, filters invalid citation indices, returns `found_in_document: false` when unsupported. |
| `POST` | `/api/v1/documents/<uuid:document_id>/extract/` | `document_ai` | Extract structured facts + optional `custom_fields` (absent fields returned as `null`). |

---

## 3. Voice-to-Email Endpoints (`/api/v1/voice/`)

| Method | Endpoint | Throttle | Description |
|---|---|---|---|
| `GET` | `/api/v1/voice/languages/` | default | Returns 12 supported BCP-47 speech languages, `server_transcription` capability flag, and vendor audio privacy disclosure. |
| `POST` | `/api/v1/voice/transcribe/` | `voice_ai` | Optional server audio transcription (`audio`, optional `language_code`) using `gemini-3.5-transcribe`. Returns `503` when `VOICE_SERVER_TRANSCRIPTION_ENABLED=False`. Never persists uploaded audio. |
| `POST` | `/api/v1/voice/email/generate/` | `voice_ai` | Convert edited transcript into structured email draft (`transcript`, `language_code`, `purpose`, `tone`, `formality`, `length`, `recipient_context`, `additional_instructions`, `include_subject`). Always returns `auto_sent: false`. |

---

## 4. Notable Status Codes

- `201 Created` — Successful private file upload (including honest `ocr_required` / `password_protected` extraction states).
- `400 Bad Request` — Invalid/unsafe file (disguised executable, macro, XXE, ZIP-bomb, oversized file, invalid form fields).
- `401 Unauthorized` — Unauthenticated caller.
- `404 Not Found` — Missing resource or resource owned by another user.
- `429 Too Many Requests` — DRF scoped throttle exceeded or Phase 9 `AIQuotaExceededError`.
- `503 Service Unavailable` — `GEMINI_API_KEY` unconfigured or `VOICE_SERVER_TRANSCRIPTION_ENABLED=False`.
