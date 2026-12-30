# Phase 10 — Advanced AI Email Generation & Personalization

## Overview

Phase 10 delivers MailGenius AI's real, user-facing **AI Email Generation & Personalization** system built directly on top of the Phase 9 Gemini AI Engine (`AIService`, `GeminiProvider`, `PromptRegistry`, `PromptManager`, `response_parser`, and `AIUsageTracker`) and integrated cleanly with the Phase 8 TipTap email workspace.

## Key Architectural Decisions

1. **Single Gemini Provider Path (No Duplicate Client):**
   - `EmailGenerationService` (`backend/apps/ai_engine/services/email_generation_service.py`) delegates all model invocations to `AIService.execute_prompt(...)`.
   - Phase 9 daily request limits, monthly token limits, timeouts, retries, structured JSON parsing, and `AIRequest`/`AIUsage` telemetry apply automatically to every email generation request.

2. **SDK Compatibility Audit (`google-genai`):**
   - Audited `google-genai==1.20.0` (pinned in `backend/requirements/base.txt`) against newer PyPI releases.
   - Major version `3.x` introduced breaking defaults (shifting the default Gemini Developer API version from `v1beta` to `v1` and switching the default HTTP client from `httpx` to `httpx2`).
   - Because this build container does not include `pip`, a Python virtualenv, or live network package installation for runtime verification, `google-genai==1.20.0` remains pinned. When upgrading to a newer `2.x` release in a full Python/CI environment, verify `GeminiProvider`, `types.GenerateContentConfig`, and `test_ai_service.py` / `test_email_generation_service.py` before updating the pin.

3. **Strict Scope Adherence (No Premature Phase 11–20 Features):**
   - Generates **email body content only** (`body_text` + strictly sanitized `body_html`).
   - Never invents or overwrites the user's `subject` line (Subject Generator belongs to Phase 12).
   - Does not implement rewrite, grammar checking, tone transformation, smart reply, translation, summarization, templates CRUD, or Gmail OAuth/sending.

4. **Predefined Category Guidance + Free-Form Natural Language:**
   - Supports **28 predefined categories** across 5 groups (`Professional`, `Academic`, `Career`, `Personal`, `Customer Communication`) plus `General Email` for free-form natural-language instructions.
   - Users can generate with a single plain-language goal; all context and personalization fields remain optional.

5. **Privacy-Minimized Personalization & Payload Preview:**
   - Optional Phase 6 profile fields (`full_name`, `job_title`, `company`) are loaded purely as **explicit opt-in checkboxes** (unchecked by default).
   - Users can edit or remove any optional field and inspect the exact JSON payload sent to the backend and Gemini via **"Preview data sent to Gemini"** before generating.
   - Passwords, authentication tokens, private settings, and unrequested profile attributes are never included.

6. **Safe HTML Conversion & TipTap Editor Integration:**
   - Gemini returns plain-text email bodies inside a validated JSON schema; the backend escapes HTML entities, builds paragraph-preserving `<p>` / `<br>` HTML, and sanitizes through Phase 8's `apps.emails.sanitizer.sanitize_email_html`.
   - `RichTextEditor` exposes imperative `replaceContent(html)` and `insertAtCursor(html)` handles via `forwardRef` + `useImperativeHandle`, emitting updates so `useDraftAutosave` preserves the existing draft UUID without creating duplicate drafts.
   - Replacing non-empty editor content always requires explicit confirmation in a `Dialog`.

7. **Single-Call Multi-Variation Generation & Idempotency:**
   - Requesting 2 or 3 variations executes a **single** structured Gemini call (`email_generation_variations` v1.0.0) to avoid extra provider requests while maintaining identical factual accuracy across options.
   - Optional `Idempotency-Key` header / payload field replays cached results on accidental retries without duplicating Gemini calls.

## Database Changes

- Added `AIEmailGenerationRecord` (`db_table = "ai_engine_email_generation"`) via additive migration `backend/apps/ai_engine/migrations/0002_aiemailgenerationrecord.py`.
- Stores privacy-minimized metadata only (`category`, `category_group`, `communication_style`, `variation_count`, `prompt_name`, `prompt_version`, `model`, truncated `purpose_summary`, `personalization_fields_used`, `missing_information_count`, and optional FKs to `AIRequest`, `EmailDraft` with `SET_NULL`, and `parent_record`). Full generated email bodies are not persisted in generation history logs.
