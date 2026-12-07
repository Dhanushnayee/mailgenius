# MailGenius AI — Phase 17: Resume AI, Document Intelligence & Voice-to-Email

**Status:** `[PARTIALLY COMPLETED — CODE & PURE-PYTHON/FRONTEND TESTS VERIFIED; DJANGO/POSTGRESQL & LIVE GEMINI RUNTIME PENDING]`  
**Date:** 2026-12-05  
**Scope:** Phase 17 only (no Phase 18–20 scheduling, follow-ups, campaigns, automation, billing, or deployment features).

---

## 1. Architecture Overview

Phase 17 adds a dedicated Django application (`backend/apps/document_ai`) and pure-JavaScript React modules (`src/pages/app/{resume,documents,voice}`, `src/components/{resume,documents,voice}`, `src/hooks/use{ResumeAI,DocumentAI,VoiceTranscription,VoiceEmail}.js`, `src/services/{resume,documentAI,voiceEmail}Service.js`) while strictly reusing existing infrastructure:

- **Single AI Client (Phase 9):** All text intelligence reuses `apps.ai_engine.services.ai_service.AIService` and `GeminiProvider` (`gemini-4-hydrogen`). Optional server-side audio transcription extends `GeminiProvider` with `transcribe_audio(...)` using `gemini-3.5-transcribe` over the exact same official `google.genai.Client`, quota tracking, and `AIFeatureCategory.DOCUMENT_AI` / `AIFeatureCategory.VOICE_AI` counters.
- **Versioned Prompt Registry:** 9 versioned (`1.0.0`) prompts registered in `default_prompt_registry` with XML boundary delimiting and untrusted-input prompt-injection guardrails (`resume_parse`, `resume_analyze`, `resume_match_job`, `resume_improve`, `document_summarize`, `document_qa`, `document_extract`, `document_compare`, `voice_email_generate`).
- **Existing Compose Editor (Phases 8 & 16):** Voice-to-Email hands reviewed drafts directly into `/app/email/compose` via `location.state` (`generatedSubject`, `generatedBodyHtml`, `generatedBodyText`). **Zero auto-sending** — sending still requires explicit user confirmation in Phase 16 `ComposeEmail`.
- **Existing Auth, Audit & Logging (Phases 5–6):** Uses `CanUseAIEngine` (`IsVerifiedActiveUser`), HttpOnly JWT cookies + CSRF tokens, 16 additive `AuditAction` entries (`accounts.0008_phase17_document_voice_audit_actions`), and sensitive-key log redaction (`resume_text`, `document_text`, `transcript`, `raw_audio`, `audio_bytes`, `job_description_text`).

---

## 2. Module Summary

### Module A — Resume AI (`/app/resume-ai*`, `/api/v1/resume/*`)
- Private upload (`PDF`, `DOCX`, `TXT`, up to `10 MB` default) with magic-byte validation, SHA-256 duplicate notice, double-extension blocking, and OOXML macro/XXE/ZIP-bomb defenses.
- Pure-Python extraction (optional `pypdf` when installed + stdlib PDF fallback supporting `FlateDecode`, `DOCX` paragraphs + tables, `TXT`). Scanned PDFs return `ocr_required`; encrypted PDFs return `password_protected`.
- Structured profile parsing with non-destructive user corrections (`structured_profile_corrections`) and `uncertain_fields` tracking.
- Quality and ATS-oriented analysis with mandatory `is_estimate: true` flag and explicit disclaimer (*application-generated estimate only — not real employer ATS output or interview guarantee*).
- Multi-JD matching, non-destructive improvement suggestions (`auto_applied: false`), versioned history (`parent_resume` + `version_number`), version/analysis comparison, and Markdown/JSON report exports.

### Module B — Document AI (`/app/document-ai*`, `/app/documents`, `/api/v1/documents/*`)
- Private upload (`PDF`, `DOCX`, `TXT`, `CSV`, `XLSX`, up to `15 MB` default) with optional per-document retention window (`retention_expires_at`) and purge task (`apps.document_ai.tasks.purge_expired_phase17_documents`).
- Overlapping `DocumentChunk` generation with heading detection & BM25 lexical retrieval (`chunking.py`).
- 6 summary styles (`short`, `detailed`, `bullet`, `executive`, `key_points`, `section_wise`) with honest sampling disclosure when large documents exceed the AI character budget.
- Grounded single-document Q&A returning verified chunk citations (invalid chunk indices stripped) and explicit `found_in_document: false` responses instead of guessing.
- Structured data extraction + user-requested custom fields (absent fields returned as `null`).
- Two-document comparison combining deterministic line diffs with Gemini analysis and a mandatory non-legal disclaimer (`is_legal_review: false`).
- Server-side search (`GET /api/v1/documents/search/`), type/status filters, and pagination.

### Module C — Voice-to-Email (`/app/voice-email`, `/app/voice`, `/api/v1/voice/*`)
- Browser-native Web Speech API (`SpeechRecognition` / `webkitSpeechRecognition`) with honest capability/permission detection, pause/resume/stop, elapsed timer, interim vs final transcript separation, and automatic unmount cleanup.
- 12 BCP-47 speech languages (`en-US`, `en-IN`, `te-IN`, `hi-IN`, `ta-IN`, `kn-IN`, `ml-IN`, `bn-IN`, `mr-IN`, `gu-IN`, `pa-IN`, `ur-IN` RTL) with manual typing/paste fallback when unsupported or denied.
- Clear privacy disclosure explaining that browser speech recognition may send audio to the browser vendor's cloud service.
- Optional server-side audio transcription (`POST /api/v1/voice/transcribe/`) **disabled by default** (`VOICE_SERVER_TRANSCRIPTION_ENABLED=False`), failing closed with `HTTP 503`, validating audio magic headers, and persisting **zero** audio files.
- Transcript-to-email drafting with purpose, tone, formality (`very_formal`, `formal`, `balanced`, `relaxed`), length, optional recipient/extra notes, and `Insert into Compose` handoff (`auto_sent: false`).

---

## 3. PostgreSQL Models & Migrations

| App | Migration | Models / Changes |
|---|---|---|
| `document_ai` | `0001_initial.py` | `ResumeDocument`, `ResumeAnalysis`, `AIDocument`, `DocumentChunk`, `DocumentAIInteraction` |
| `accounts` | `0008_phase17_document_voice_audit_actions.py` | Adds 16 `AuditAction` choices for Resume, Document, and Voice events |

All uploaded files use private UUID paths confined via `Path.resolve()` + `os.sep` boundary checks and are deleted inside `transaction.on_commit(...)` hooks on record deletion. `private_storage_path` is strictly excluded from all serializers and Django Admin views.

---

## 4. Environment Variables (`backend/.env.example`)

- `GEMINI_TRANSCRIBE_MODEL=gemini-3.5-transcribe`
- `RESUME_AI_MAX_FILE_SIZE_MB=10`, `RESUME_AI_MAX_PAGES=20`, `RESUME_AI_MAX_TEXT_CHARS=80000`, `RESUME_AI_DEFAULT_RETENTION_DAYS=180`
- `DOCUMENT_AI_MAX_FILE_SIZE_MB=15`, `DOCUMENT_AI_MAX_PAGES=80`, `DOCUMENT_AI_MAX_TEXT_CHARS=180000`, `DOCUMENT_AI_CHUNK_SIZE=1400`, `DOCUMENT_AI_CHUNK_OVERLAP=200`, `DOCUMENT_AI_OCR_MIN_CHARS_PER_PAGE=25`, `DOCUMENT_AI_DEFAULT_RETENTION_DAYS=90`
- `VOICE_SERVER_TRANSCRIPTION_ENABLED=False`, `VOICE_MAX_AUDIO_MB=10`, `VOICE_MAX_DURATION_SECONDS=300`
- Scoped DRF throttles: `resume_upload`, `resume_ai`, `document_upload`, `document_ai`, `voice_ai`

---

## 5. Local / CI Runtime Commands

```bash
cd backend
python manage.py migrate
python manage.py test apps.document_ai apps.ai_engine apps.accounts
```
