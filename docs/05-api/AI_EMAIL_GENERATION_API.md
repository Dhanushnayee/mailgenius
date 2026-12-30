# AI Email Generation REST API (`/api/v1/ai/email/`)

All endpoints require verified JWT authentication (`CookieJWTAuthentication` + `CanUseAIEngine`). State-changing `POST` endpoints additionally require Django CSRF protection (`X-CSRFToken`) and enforce `AIGenerateThrottle` plus Phase 9 daily request and monthly token quotas.

---

## 1. `POST /api/v1/ai/email/generate/`

Generates 1 to 3 personalized email body variations via the Phase 9 `AIService` and `GeminiProvider`.

### Headers
- `X-CSRFToken`: Required
- `Idempotency-Key` (optional, max 128 chars): Prevents duplicate Gemini requests on retries within a 10-minute user-scoped window.

### Request Body
```json
{
  "category": "meeting_request",
  "communication_style": "professional",
  "variation_count": 2,
  "purpose": "Schedule a 20-minute Q3 rollout alignment call next Tuesday.",
  "background_context": "We completed Phase 1 milestones yesterday.",
  "key_points": [
    "Review remaining design sign-offs",
    "Confirm deployment window"
  ],
  "additional_instructions": "Keep it concise and under 140 words.",
  "sender_name": "Alex Rivera",
  "sender_role": "Product Lead",
  "sender_organization": "Northstar Labs",
  "recipient_name": "Jordan Lee",
  "recipient_role": "Engineering Director",
  "recipient_organization": "Acme Corp",
  "relationship": "Client",
  "draft_id": null
}
```
*At least one of `purpose`, `background_context`, `additional_instructions`, or a non-empty `key_points` entry is required. All personalization fields are optional.*

### Response (`200 OK`)
```json
{
  "success": true,
  "message": "Email content generated successfully.",
  "data": {
    "generation_id": "uuid",
    "ai_request_id": "uuid",
    "draft_id": null,
    "parent_record_id": null,
    "is_regeneration": false,
    "category": "meeting_request",
    "category_group": "professional",
    "category_label": "Meeting Request",
    "communication_style": "professional",
    "provider": "gemini",
    "model": "gemini-4-hydrogen",
    "prompt_name": "email_generation_variations",
    "prompt_version": "1.0.0",
    "duration_ms": 420,
    "usage": {
      "input_tokens": 130,
      "output_tokens": 92,
      "total_tokens": 222
    },
    "idempotent_replay": false,
    "variations": [
      {
        "index": 0,
        "label": "Option 1 — Direct",
        "body_text": "Hi Jordan,\n\n...",
        "body_html": "<p>Hi Jordan,</p><p>...</p>",
        "word_count": 48,
        "char_count": 284,
        "generation_notes": "Balanced professional structure.",
        "missing_information": ["Preferred time zone"],
        "used_personalization": ["sender_name", "recipient_name"]
      }
    ]
  }
}
```

### Error Status Codes
- `400 Bad Request`: Validation error (empty brief, unsupported category/style, `variation_count` outside `1..3`, foreign `draft_id`, oversized fields)
- `401 Unauthorized`: Unauthenticated request
- `403 Forbidden`: Unverified email or inactive account
- `429 Too Many Requests`: DRF throttle or Phase 9 daily/monthly AI quota exceeded
- `502 Bad Gateway` / `503 Service Unavailable`: Provider error or unconfigured Gemini key
- `504 Gateway Timeout`: Upstream Gemini timeout

---

## 2. `POST /api/v1/ai/email/regenerate/`

Generates a fresh alternative email body while preserving all user-supplied facts and linking to an optional caller-owned `parent_record_id`. Accepts the same fields as `/generate/` plus optional `parent_record_id` (UUID) and `alternative_angle` (string, max 240 chars).

---

## 3. `GET /api/v1/ai/email/generation-history/`

Returns paginated, strictly user-scoped (`user=request.user`) Phase 10 generation metadata records.

### Query Parameters
- `page` (default `1`), `page_size` (default `20`)
- `category` (optional category ID filter)
- `category_group` (optional group ID filter: `general`, `professional`, `academic`, `career`, `personal`, `customer_communication`)

---

## 4. `GET /api/v1/ai/email/generation-history/<uuid:record_id>/`

Returns a single caller-owned `AIEmailGenerationRecord` with linked token and latency metadata. Accessing another user's record returns `404 Not Found`.
