# Phase 11 — Rewrite, Grammar Correction, Tone Adjustment, Shortening & Expansion

**Status:** PARTIALLY COMPLETED *(All backend/frontend code, migration, versioned prompts, pure-Python unit tests, Vitest tests, ESLint, Vite build, and Python compilation verified; PostgreSQL migrations, Django runtime tests, live Gemini API verification, and interactive real-browser responsive checks await local/CI PostgreSQL + Python virtualenv + `GEMINI_API_KEY` + Chromium)*

## 1. Architecture Overview

Phase 11 builds a complete AI Email Writing Improvement Toolkit strictly on top of the Phase 9 Gemini AI engine (`AIService`, `GeminiProvider`, `PromptManager`, `PromptRegistry`, `response_parser`, and `AIUsageTracker`).

- **Zero second Gemini client:** All 10 writing improvement operations delegate through `WritingImprovementService` -> `AIService.execute_prompt(...)`.
- **SDK pin preserved:** `google-genai==1.20.0` remains pinned in `backend/requirements/base.txt`.
- **Server-side credentials only:** `GEMINI_API_KEY` is never exposed to frontend code or API responses.
- **JavaScript-only frontend:** Zero `.ts`/`.tsx` files in `src/`.

## 2. Implemented Capabilities (10 Operations across 6 Workspaces)

1. **Rewrite Email** (`/app/ai/rewrite`, `POST /api/v1/ai/writing/rewrite/`): 11 objectives (`professional`, `natural`, `clearer`, `concise`, `polite`, `confident`, `formal`, `friendly`, `sentence_flow`, `readability`, `custom` requiring custom instructions).
2. **Grammar Checker** (`/app/ai/grammar`, `POST /api/v1/ai/writing/grammar/`): 4 precision modes (`grammar_only`, `grammar_punctuation`, `grammar_clarity`, `complete_proofreading`) with honest correction explanations (`corrections[]`) and zero phantom errors on clean text.
3. **Tone Adjuster** (`/app/ai/tone`, `POST /api/v1/ai/writing/tone/`): 18 distinct tone presets (`professional`, `formal`, `friendly`, `casual`, `polite`, `confident`, `persuasive`, `assertive`, `diplomatic`, `empathetic`, `apologetic`, `appreciative`, `enthusiastic`, `direct`, `academic`, `business`, `customer_support`, `executive`) × 3 intensities (`subtle`, `balanced`, `strong`).
4. **Shorten Email** (`/app/ai/shorten`, `POST /api/v1/ai/writing/shorten/`): 5 levels (`slightly_shorter`, `shorter_25`, `shorter_50`, `very_concise`, `executive_summary`), optional tone preservation, always outputs a directly sendable email, and discloses constraint warnings if reducing further would drop critical facts.
5. **Expand Email** (`/app/ai/expand`, `POST /api/v1/ai/writing/expand/`): 6 modes (`slightly_expand`, `more_explanation`, `professional_details`, `improve_context`, `more_descriptive`, `complete_email`), zero fabrication of dates/names/promises, surfacing missing facts in `missing_information[]`.
6. **Writing Improvement** (`/app/ai/improve`, `POST /api/v1/ai/writing/improve/`): 5 dedicated quality actions (`improve_professionalism`, `improve_clarity`, `improve_readability`, `simplify_language`, `improve_sentence_structure`).

## 3. Versioned Prompt Templates (`backend/apps/ai_engine/prompts/registry.py`)

| Prompt Name | Version | Feature Category | Purpose |
|---|---|---|---|
| `writing_rewrite` | `1.0.0` | `email_rewrite` | Rewrite across 11 objectives + custom instructions |
| `writing_grammar` | `1.0.0` | `grammar_check` | 4-mode proofreading + honest correction explanations |
| `writing_tone` | `1.0.0` | `tone_change` | 18 distinct tone presets × 3 intensity levels |
| `writing_shorten` | `1.0.0` | `email_shorten` | 5 shortening targets + tone preservation |
| `writing_expand` | `1.0.0` | `email_expand` | 6 expansion targets + zero-fabrication missing info |
| `writing_improve` | `1.0.0` | `writing_improve` | Professionalism, clarity, readability, simplicity, structure |

All templates isolate untrusted content inside `<source_email>` and `<user_instructions>`, enforce single-pass `{{var}}` rendering via `PromptManager`, never concatenate user text into `system_instruction`, and validate structured JSON output.

## 4. TipTap Editor Integration & Race-Condition Protection

- `RichTextEditor` exposes `{ replaceContent, insertAtCursor, getSelectionInfo, replaceSelection, focus }` via `forwardRef` / `useImperativeHandle`, always sanitizing HTML through `sanitizeEmailHtml` and emitting TipTap updates for `useDraftAutosave`.
- `ComposeEmail` adds an **AI Improve** button opening `AIWritingWorkspace` in `compose` mode:
  - If text is highlighted in TipTap, `selectionScope = "selection"` sends only the selected range and replaces ONLY that `{ from, to }` range upon user confirmation.
  - If no text is selected, `selectionScope = "full_body"` uses the full body only after explicit review and confirmation in `EditorInsertionDialog`.
  - Subject line, recipients, CC/BCC, draft ID, and attachments are never modified.
  - `bodyRevision` increments on every editor change; if the draft changes while an AI request is running, `AIWritingResult` blocks stale replacement and surfaces a clear warning.

## 5. Security & Privacy Controls

- HttpOnly JWT cookies + CSRF protection (`CanUseAIEngine`) + `AIGenerateThrottle` / `AIUsageThrottle` + Phase 9 daily/monthly quotas.
- Strict per-user isolation on `draft_id` validation (`400` on foreign draft) and `AIWritingImprovementRecord` history (`404` on foreign UUID).
- Privacy-minimized persistence: `AIWritingImprovementRecord` stores operation metadata and word/character counts only — never full original or improved email bodies.
- Dual-layer XSS sanitization: server-side `html.escape` + Phase 8 `sanitize_email_html()`, followed by client-side DOMPurify (`sanitizeEmailHtml`) before TipTap insertion.

## 6. Testing & Pending Runtime Verification

### Executed in Container
```bash
PYTHONPATH=backend python3 -m unittest discover -s backend/apps/ai_engine/tests -p "test_pure_*.py" -v
npm test -- --run
npm run lint
npm run build
```

### Pending Local / CI Runtime Commands
```bash
cd backend && source .venv/bin/activate
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py migrate
python manage.py test apps.ai_engine apps.emails apps.workspace apps.accounts
```
Plus live Gemini API smoke testing with a real `GEMINI_API_KEY` configured in `backend/.env` and visual desktop/tablet/mobile inspection in a real browser.
