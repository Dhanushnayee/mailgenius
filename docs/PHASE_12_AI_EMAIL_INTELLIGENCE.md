# MailGenius AI — Phase 12: Smart Reply, Email Summarization, Translation & Subject Generator

**Status:** Implemented (Code, Pure-Python Unit Tests, Frontend Vitest Suite, ESLint, Vite Build, and Python `py_compile` Complete; Django/PostgreSQL Runtime Migrations & Live Gemini API Verification Pending Local/CI Runtime Environment)  
**Roadmap Phase:** Phase 12 of 20  
**Stack Preserved:** React 19 (JavaScript only, 0 `.ts`/`.tsx`), Vite 8, Tailwind CSS v4, React Router 7, Axios, Lucide React, TipTap v3 + Python Django 5.2, DRF 3.16, PostgreSQL, existing Phase 5–11 auth/email/AI engine.

---

## 1. Architecture Overview

Phase 12 builds four complete, user-facing email intelligence tools strictly on top of the existing Phase 9 `AIService` and `GeminiProvider` foundation without creating a second Gemini client or exposing `GEMINI_API_KEY` to the browser:

1. **Smart Reply Generator (`/app/ai/smart-reply`, `POST /api/v1/ai/smart-reply/generate/`)**
   - 14 distinct reply objectives (`positive_response`, `polite_decline`, `neutral_response`, `request_more_info`, `confirm_meeting`, `reschedule_meeting`, `thank_you`, `follow_up`, `acknowledgement`, `apology_resolution`, `escalate_professionally`, `ask_clarification`, `brief_confirmation`, `custom`).
   - Generates 1–3 context-aware reply variations in a single structured Gemini call (`smart_reply` v1.0.0).
   - Supports optional sender/recipient/relationship/conversation context, explicit opt-in Phase 6 profile defaults (Name, Role, Organization), live Gemini payload preview, inline edit-before-insertion, copy, regenerate, alternative angle, and confirmation-gated Compose Email insertion/replacement.
2. **Email Summarizer (`/app/ai/summarize`, `POST /api/v1/ai/summarize/`)**
   - 6 summary formats (`short`, `bullet_points`, `executive`, `action_items`, `key_decisions`, `timeline`) and 4 length modes (`ultra_short`, `short`, `medium`, `detailed`).
   - Produces structured output (`summary`, `summary_html`, `key_points`, `important_dates`, `people`, `decisions`, `action_items` with explicit `owner`/`due_date`/`status` or `null`, `pending_questions`, `warnings`).
   - Supports Copy Summary, Copy Action Items, Regenerate, and Open/Insert in Compose Email.
3. **Email Translator (`/app/ai/translate`, `POST /api/v1/ai/translate/`)**
   - 20 supported languages (English, Telugu, Hindi, Tamil, Kannada, Malayalam, Bengali, Marathi, Gujarati, Punjabi, Urdu, Spanish, French, German, Portuguese, Japanese, Korean, Chinese, Arabic, Russian) plus automatic source language detection (`auto`).
   - 5 translation modes (`natural`, `formal`, `professional`, `simple`, `literal`), language swap button, preservation toggles (formatting, proper names/terms, links/numbers/dates), and responsive side-by-side desktop / stacked mobile comparison with automatic RTL (`dir="rtl"`) rendering for Arabic and Urdu.
4. **AI Subject Generator (`/app/ai/subject-generator`, redirect from `/app/ai/subject`, `POST /api/v1/ai/subject/generate/`)**
   - 10 communication categories (`general`, `professional`, `sales_outreach`, `job_application`, `follow_up`, `meeting_request`, `support`, `academic`, `announcement`, `urgent_clear`).
   - Generates 3–5 concise, content-grounded subject suggestions from email body alone (with optional purpose/recipient/instructions), showing relevance reason and mobile-friendly length indicator (`<= 60` chars).
   - Strictly never modifies the email body and always requests explicit user confirmation before replacing an existing Compose Email subject.

---

## 2. Prompt Architecture & Anti-Fabrication Controls

All four prompts are registered in `backend/apps/ai_engine/prompts/registry.py` (`version="1.0.0"`) with strict JSON `response_schema` definitions and explicit untrusted-data XML delimiting (`<source_email>`, `<conversation_context>`, `<personalization_data>`, `<user_instructions>`):

- `smart_reply` — Never invents commitments, availability, pricing, dates, or names; reports absent details in `missing_information[]`.
- `email_summarization` — Never fabricates owners, due dates, decisions, or unstated facts; returns `null` or empty arrays when details are absent.
- `email_translation` — Preserves proper names, numbers, dates, amounts, URLs, email addresses, and formatting without adding commentary or invented lines.
- `email_subject` — Grounds every subject line in the email body; strips `Subject:` prefixes, deduplicates, and rejects clickbait or placeholder subjects (`No Subject`, `Untitled`, `Test`, etc.).

---

## 3. Data Persistence & Privacy Minimization

Phase 12 adds `AIEmailIntelligenceRecord` (`db_table = "ai_engine_intelligence_record"`, migration `ai_engine.0004_aiemailintelligencerecord`). It stores strictly user-scoped metadata (operation, subtype, secondary option, result count, word counts, warnings count, missing-information count, prompt name/version, model, optional owned `draft` & `ai_request` links, and conditional idempotency key) without storing full incoming emails, replies, summaries, or translations.

---

## 4. Compose Email Integration

`ComposeEmail.jsx` integrates all four tools without breaking TipTap autosave, existing draft UUIDs, recipients, or attachments:
- Inline **"Generate Subject"** button in the Subject field row (updates Subject only, confirms before replacing existing subject, never alters email body).
- **Smart Reply**, **Summarize**, and **Translate** buttons in the composer action bar.
- Explicit confirmation dialogs before replacing non-empty body or subject content.
- Stale-edit revision guards (`bodyRevision`, `bodyRevision + subjectRevision`) preventing accidental overwrite if the draft changed while a modal was open.
- Direct TipTap editor updates trigger the existing debounced `useDraftAutosave` (`updateDraft` on existing drafts).

---

## 5. Verification & Environment Notes

- **Verified in container:** Pure-Python stdlib tests (`test_pure_phase12.py`), complete frontend Vitest suite (`phase5`–`phase12`, including `src/test/phase12.test.jsx`), Python `py_compile`, ESLint, Vite production build, and `0` TypeScript files in `src/`.
- **Pending local/CI runtime environment:** `python manage.py migrate` (`ai_engine.0004_aiemailintelligencerecord`), `python manage.py test apps.ai_engine.tests.test_phase12_services apps.ai_engine.tests.test_phase12_api`, live Gemini API verification with `GEMINI_API_KEY` set in `backend/.env`, and real-browser visual viewport checks (no `pip`, `backend/.venv`, PostgreSQL, Chromium, or `GEMINI_API_KEY` present in this build container).
