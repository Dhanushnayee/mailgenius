# Phase 11 — AI Writing Improvement Toolkit REST API

**Base Path:** `/api/v1/ai/writing/`  
**Authentication:** HttpOnly JWT cookie (`CookieJWTAuthentication`) + verified account (`CanUseAIEngine`) + CSRF header (`X-CSRFToken`) on all `POST` requests.  
**Throttling:** `AIGenerateThrottle` on `POST` endpoints; `AIUsageThrottle` on `GET` history endpoints; Phase 9 daily request & monthly token quotas enforced via `AIUsageTracker`.  
**Idempotency:** Optional `Idempotency-Key` request header (or `idempotency_key` field) replays cached user-scoped responses for 10 minutes without incurring duplicate Gemini calls.

---

## 1. Endpoints Overview

| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/api/v1/ai/writing/rewrite/` | Rewrite email across 11 objectives or custom instructions |
| `POST` | `/api/v1/ai/writing/grammar/` | Correct grammar, spelling, punctuation, and clarity (4 modes) |
| `POST` | `/api/v1/ai/writing/tone/` | Adjust email tone across 18 presets and 3 intensities |
| `POST` | `/api/v1/ai/writing/shorten/` | Shorten email across 5 levels with optional tone preservation |
| `POST` | `/api/v1/ai/writing/expand/` | Expand email across 6 styles without fabricating facts |
| `POST` | `/api/v1/ai/writing/improve/` | Targeted improvement (`improve_professionalism`, `improve_clarity`, `improve_readability`, `simplify_language`, `improve_sentence_structure`) |
| `GET` | `/api/v1/ai/writing/history/` | Paginated user-owned privacy-minimized metadata log (`?operation=...`) |
| `GET` | `/api/v1/ai/writing/history/<uuid:record_id>/` | Single user-owned writing metadata record (`404` for other users) |

---

## 2. Shared Request Fields (`POST`)

- `email_text` *(string, required, 5–12,000 chars)* — Source email body or selected passage.
- `additional_instructions` *(string, optional, max 1,500 chars)* — Optional constraints (required when `objective: "custom"`).
- `draft_id` *(UUID, optional)* — Must belong to the authenticated user.
- `idempotency_key` *(string, optional, max 128 chars)* — Alternative to `Idempotency-Key` header.

### Operation-Specific Parameters

- **Rewrite:** `objective` (`professional`, `natural`, `clearer`, `concise`, `polite`, `confident`, `formal`, `friendly`, `sentence_flow`, `readability`, `custom`)
- **Grammar:** `mode` (`grammar_only`, `grammar_punctuation`, `grammar_clarity`, `complete_proofreading`)
- **Tone:** `target_tone` (required; 18 presets) & `tone_intensity` (`subtle`, `balanced`, `strong`)
- **Shorten:** `mode` (`slightly_shorter`, `shorter_25`, `shorter_50`, `very_concise`, `executive_summary`) & `preserve_tone` (optional tone preset)
- **Expand:** `mode` (`slightly_expand`, `more_explanation`, `professional_details`, `improve_context`, `more_descriptive`, `complete_email`)
- **Improve:** `action` (required; `improve_professionalism`, `improve_clarity`, `improve_readability`, `simplify_language`, `improve_sentence_structure`)

---

## 3. Unified Response Contract (`200 OK`)

```json
{
  "success": true,
  "message": "Email tone adjusted successfully.",
  "data": {
    "record_id": "2c2b6bc4-8dc2-4f95-a7f1-8f9e4d3a2f11",
    "ai_request_id": "9a1c17e2-3a15-4a2b-82d2-0c5b6e2f0a01",
    "draft_id": null,
    "operation": "tone",
    "original_text": "This deadline won't work for us.",
    "improved_text": "Thank you for sharing the proposed timeline. Given our current deliverables, we will need a brief adjustment to the deadline to ensure quality.",
    "improved_html": "<p>Thank you for sharing the proposed timeline. Given our current deliverables, we will need a brief adjustment to the deadline to ensure quality.</p>",
    "original_word_count": 6,
    "original_char_count": 31,
    "improved_word_count": 23,
    "improved_char_count": 144,
    "selected_mode": "balanced",
    "selected_tone": "diplomatic",
    "tone_intensity": "balanced",
    "correction_summary": "Softened phrasing into a diplomatic, constructive register while preserving the scheduling constraint.",
    "corrections": [],
    "changes_made": ["Reframed refusal constructively", "Preserved core scheduling concern"],
    "warnings": [],
    "missing_information": [],
    "provider": "gemini",
    "model": "gemini-4-hydrogen",
    "prompt_name": "writing_tone",
    "prompt_version": "1.0.0",
    "duration_ms": 410,
    "usage_metadata": {
      "input_tokens": 112,
      "output_tokens": 68,
      "total_tokens": 180
    },
    "idempotent_replay": false
  }
}
```

---

## 4. Error Status Codes

- `400 Bad Request` — Empty/oversized text, invalid tone/mode/action, missing custom instructions, or unowned `draft_id`.
- `401 Unauthorized` — Missing or expired JWT session.
- `403 Forbidden` — Unverified account or CSRF failure.
- `404 Not Found` — History record not found or owned by another user.
- `429 Too Many Requests` — DRF throttle, user daily/monthly quota exceeded, or Gemini rate limit (includes `Retry-After` when applicable).
- `502 / 503 / 504` — Safe, sanitized provider error or timeout without leaking raw provider traces or keys.
