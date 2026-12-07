# MailGenius AI — AI Engine REST API Specification (Phase 09)

**Base Prefix:** `/api/v1/ai/`  
**Authentication:** Existing Phase 05 HttpOnly JWT cookies (`CookieJWTAuthentication`) + verified active account (`CanUseAIEngine`). Unsafe methods (`POST`) enforce Django CSRF (`X-CSRFToken`).  
**Response Envelope:** All endpoints follow the standard MailGenius AI envelope `{ success, message, data, errors }`.  
**Security Guarantee:** `GEMINI_API_KEY` is **never** returned in any response, error body, or header.

---

## 1. `GET /api/v1/ai/status/`

Returns server-side Gemini readiness, active model configuration, limits, and the caller's most recent connectivity check metadata. **Does NOT call the external Gemini API.**

- **Permission:** `CanUseAIEngine` (authenticated, active, email-verified user)
- **Throttle:** `ai_status` (`60/min`)
- **Success Response (`200 OK`):**

```json
{
  "success": true,
  "message": "AI engine status retrieved successfully.",
  "data": {
    "provider": "gemini",
    "enabled": true,
    "configured": true,
    "status": "ready",
    "model": "gemini-4-hydrogen",
    "sdk_available": true,
    "configuration_issue": null,
    "timeout_seconds": 30,
    "max_retries": 2,
    "max_output_tokens": 1024,
    "max_input_chars": 20000,
    "limits": {
      "daily_request_limit": 100,
      "monthly_token_limit": 250000
    },
    "last_connection_test": null
  },
  "errors": null
}
```

Possible `status` values: `ready`, `not_configured`, `disabled`, `sdk_missing`, `invalid_configuration`.

---

## 2. `POST /api/v1/ai/test-connection/`

Executes a real, minimal structured connectivity check (`connectivity_ping` v1.0.0) against the configured Gemini model and records exactly one `AIRequest` + `AIUsage` entry for the caller.

- **Permission:** `CanUseAIEngine` + CSRF token required
- **Throttle:** `ai_test_connection` (`5/min`)
- **Request Body:** None required
- **Success Response (`200 OK`):**

```json
{
  "success": true,
  "message": "Gemini API connectivity verified successfully.",
  "data": {
    "connected": true,
    "provider": "gemini",
    "model": "gemini-4-hydrogen",
    "duration_ms": 412,
    "attempt_count": 1,
    "finish_reason": "STOP",
    "usage": {
      "input_tokens": 18,
      "output_tokens": 7,
      "total_tokens": 25
    },
    "request_id": "5b7c1b3e-...",
    "response_status": "ok"
  },
  "errors": null
}
```

- **Error Responses:**
  - `401 Unauthorized` — Missing/expired session
  - `403 Forbidden` — Unverified account or missing/invalid CSRF token
  - `429 Too Many Requests` — Rate limit or user quota exceeded (`Retry-After` header included when applicable)
  - `502 Bad Gateway` — Provider authentication failure or malformed provider response
  - `503 Service Unavailable` — Server not configured, disabled, deprecated model, or network error
  - `504 Gateway Timeout` — Gemini request timed out after bounded retries

---

## 3. `GET /api/v1/ai/usage/`

Returns paginated daily AI usage aggregation rows owned strictly by the authenticated caller.

- **Permission:** `CanUseAIEngine`
- **Throttle:** `ai_usage` (`60/min`)
- **Query Parameters:** `page`, `page_size` (max `100`), `feature`, `model`, `date_from` (`YYYY-MM-DD`), `date_to` (`YYYY-MM-DD`)
- **Success Response (`200 OK`):** Standard `StandardResultsSetPagination` envelope (`items` + `pagination`).

---

## 4. `GET /api/v1/ai/usage/summary/`

Returns aggregated real usage counts (`today`, `current_month`, `all_time`), configured limits/remaining allowances, feature breakdown, and last connection test metadata strictly for the caller.

- **Permission:** `CanUseAIEngine`
- **Throttle:** `ai_usage` (`60/min`)
- **Note on Nullable Tokens:** When no provider token telemetry was reported for a window, token fields return `null` rather than fabricated `0`.

---

## 5. `GET /api/v1/ai/requests/`

Returns paginated logical AI request metadata history owned strictly by the authenticated caller. Raw prompts and raw email bodies are never stored or returned.

- **Permission:** `CanUseAIEngine`
- **Throttle:** `ai_usage` (`60/min`)
- **Query Parameters:** `page`, `page_size`, `feature`, `status`

---

## 6. `GET /api/v1/ai/admin/config/`

Returns non-secret server AI engine diagnostics for administrators (`role == "admin"` or `is_staff == True`).

- **Permission:** `CanUseAIEngine` + `CanViewAIAdminConfig` (`allowed_roles = ("admin",)`)
- **Throttle:** `ai_status` (`60/min`)
- **Security Note:** Returns `api_key_configured` boolean only; never exposes `GEMINI_API_KEY`. Returns `403 Forbidden` to non-admin users.
