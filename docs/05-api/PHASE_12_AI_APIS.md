# MailGenius AI — Phase 12 AI Email Intelligence REST APIs

**Base Prefix:** `/api/v1/ai/`  
**Authentication:** HttpOnly JWT cookie + CSRF header (`CanUseAIEngine` — authenticated, active, verified user)  
**Throttling:** `AIGenerateThrottle` on POST generation endpoints; `AIUsageThrottle` on GET history endpoints  
**Idempotency:** Optional `Idempotency-Key` request header (or `idempotency_key` body field), cached per `(user_id, operation, key)` for 10 minutes (`600s`).

---

## 1. `POST /api/v1/ai/smart-reply/generate/`

Generates 1–3 context-aware reply variations for an incoming email.

### Request Body
```json
{
  "email_content": "Hi Avery, can we meet Thursday at 3 PM to review the Q3 roadmap?",
  "objective": "positive_response",
  "variation_count": 2,
  "conversation_context": "Optional prior thread summary",
  "additional_instructions": "Optional guidance (required when objective='custom')",
  "sender_name": "Avery Patel",
  "sender_role": "Product Lead",
  "sender_organization": "Northstar Labs",
  "recipient_name": "Maya",
  "relationship": "Colleague",
  "alternative_angle": "",
  "draft_id": null
}
```
- **Supported `objective` values (14):** `positive_response`, `polite_decline`, `neutral_response`, `request_more_info`, `confirm_meeting`, `reschedule_meeting`, `thank_you`, `follow_up`, `acknowledgement`, `apology_resolution`, `escalate_professionally`, `ask_clarification`, `brief_confirmation`, `custom`.

### Response (`200 OK`)
```json
{
  "success": true,
  "message": "Smart replies generated successfully.",
  "data": {
    "record_id": "uuid",
    "ai_request_id": "uuid",
    "draft_id": null,
    "objective": "positive_response",
    "replies": [
      {
        "index": 0,
        "approach": "Concise Confirmation",
        "body_text": "Hi Maya,\n\nThursday at 3 PM works well for me...",
        "body_html": "<p>Hi Maya,</p><p>Thursday at 3 PM works well for me...</p>",
        "notes": "Confirms availability and requests meeting link.",
        "word_count": 16,
        "char_count": 89
      }
    ],
    "missing_information": ["Video call link"],
    "used_personalization": ["sender_name"],
    "provider": "gemini",
    "model": "gemini-4-hydrogen",
    "prompt_name": "smart_reply",
    "prompt_version": "1.0.0",
    "duration_ms": 310,
    "usage_metadata": { "input_tokens": 120, "output_tokens": 90, "total_tokens": 210 },
    "idempotent_replay": false
  }
}
```

---

## 2. `POST /api/v1/ai/summarize/`

Summarizes email content into structured insights and explicit action items.

### Request Body
```json
{
  "email_content": "Full email or thread content (5–15000 chars)",
  "conversation_context": "Optional context",
  "summary_format": "executive",
  "summary_length": "short",
  "draft_id": null
}
```
- **`summary_format` (6):** `short`, `bullet_points`, `executive`, `action_items`, `key_decisions`, `timeline`.
- **`summary_length` (4):** `ultra_short`, `short`, `medium`, `detailed`.

### Response (`200 OK`)
Returns `summary`, `summary_html`, `key_points[]`, `important_dates[]`, `people[]`, `decisions[]`, `action_items[]` (`{ description, owner, due_date, status }`), `pending_questions[]`, `warnings[]`, word counts, and usage metadata.

---

## 3. `POST /api/v1/ai/translate/`

Translates email content across 20 supported languages with optional automatic source detection.

### Request Body
```json
{
  "email_content": "Hi Priya, invoice #4421 ($1,250) is due May 10.",
  "source_language": "auto",
  "target_language": "te",
  "translation_mode": "professional",
  "preserve_formatting": true,
  "preserve_names_and_terms": true,
  "preserve_links_and_numbers": true,
  "additional_instructions": "",
  "draft_id": null
}
```
- **Supported languages (20):** `en` (English), `te` (Telugu), `hi` (Hindi), `ta` (Tamil), `kn` (Kannada), `ml` (Malayalam), `bn` (Bengali), `mr` (Marathi), `gu` (Gujarati), `pa` (Punjabi), `ur` (Urdu, RTL), `es` (Spanish), `fr` (French), `de` (German), `pt` (Portuguese), `ja` (Japanese), `ko` (Korean), `zh` (Chinese), `ar` (Arabic, RTL), `ru` (Russian). `source_language` also accepts `auto`.
- **`translation_mode` (5):** `natural`, `formal`, `professional`, `simple`, `literal`.

### Response (`200 OK`)
Returns `source_language`, `source_language_code`, `auto_detected`, `target_language`, `target_language_code`, `target_language_rtl`, `translation_mode`, `original_text`, `translated_text`, `translated_html`, word/char counts, `warnings[]`, and usage metadata.

---

## 4. `POST /api/v1/ai/subject/generate/`

Generates 3–5 concise, content-grounded subject-line suggestions from email body text alone.

### Request Body
```json
{
  "email_body": "Hi Maya, confirming our Q3 roadmap review on Thursday at 3 PM.",
  "email_purpose": "Optional purpose",
  "category": "professional",
  "suggestion_count": 4,
  "recipient_name": "",
  "recipient_role": "",
  "additional_instructions": "",
  "alternative_angle": "",
  "draft_id": null
}
```
- **`category` (10):** `general`, `professional`, `sales_outreach`, `job_application`, `follow_up`, `meeting_request`, `support`, `academic`, `announcement`, `urgent_clear`.

### Response (`200 OK`)
Returns `category` and `subjects[]` (3–5 items with `{ index, text, reason, char_count, mobile_friendly }`), plus usage metadata.

---

## 5. `GET /api/v1/ai/phase12/history/` & `GET /api/v1/ai/phase12/history/<uuid:record_id>/`

Returns paginated, strictly user-scoped, privacy-minimized `AIEmailIntelligenceRecord` metadata (supports optional `?operation=smart_reply|email_summarize|email_translate|subject_generation`). Cross-user detail lookups return `404 Not Found`.

---

## 6. Error Status Mapping

- `400 Bad Request` — Invalid payload, unsupported option/language, same source/target language, invalid `draft_id`, or missing custom instructions.
- `401 Unauthorized` / `403 Forbidden` — Missing authentication or unverified/inactive account.
- `429 Too Many Requests` — Rate limit (`Retry-After` header) or daily/monthly AI quota exceeded.
- `502 Bad Gateway` / `503 Service Unavailable` / `504 Gateway Timeout` — Malformed AI output, unconfigured `GEMINI_API_KEY`/upstream outage, or request timeout (never exposes secrets or stack traces).
