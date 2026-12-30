# MailGenius AI — Phase 9: Gemini API Integration & Core AI Engine

**Phase:** PHASE 09 — Gemini API Integration & Core AI Engine (Production-Oriented Backend AI Foundation)  
**Scope:** Reusable server-side Google Gemini integration, provider abstraction, centralized model configuration, versioned prompt foundation, structured output validation, PostgreSQL usage tracking & quota foundation, bounded retries, rate-limited `/api/v1/ai/*` REST APIs, and frontend AI Engine Status diagnostics.  
**Out of Scope (Deferred to Phases 10–20):** AI Email Generator, Rewrite, Grammar, Tone, Smart Reply, Summarize, Translate, Subject Generator workflows, Template/History backends, Gmail OAuth/sync/sending, Resume/Voice AI, Celery scheduling, full Analytics dashboard, and Billing.

---

## 1. Architecture Overview

All Gemini API communication executes **strictly on the Django backend** inside `backend/apps/ai_engine/`. The React frontend never imports any Gemini SDK, never stores or transmits `GEMINI_API_KEY`, and never renders an API key input field.

```text
React Frontend (/app/ai/status)
   │  HttpOnly JWT Cookie + X-CSRFToken
   ▼
Django REST API (/api/v1/ai/*)
   │  CanUseAIEngine / CanViewAIAdminConfig + DRF Throttles
   ▼
AIService (apps/ai_engine/services/ai_service.py)
   ├── PromptManager + PromptRegistry (versioned templates, single-pass substitution, input delimiters)
   ├── AIUsageTracker (daily/monthly limits, 1 AIRequest per logical request, atomic AIUsage rollup)
   └── BaseAIProvider -> GeminiProvider (official `google-genai` SDK, bounded retries, secret redaction)
                           │
                           ▼
                    Google Gemini API
```

---

## 2. Official SDK & Installation

MailGenius AI uses the official Google Gen AI SDK for Python (`google-genai`), pinned in `backend/requirements/base.txt`:

```text
google-genai==1.20.0
```

> The deprecated legacy `google-generativeai` package is **not** used anywhere in the codebase.
>
> **Phase 10 SDK Compatibility Audit:** `google-genai==1.20.0` remains intentionally pinned. Major version `3.x` introduced breaking defaults (shifting the default Developer API version from `v1beta` to `v1` and replacing `httpx` with `httpx2`), so upgrades must never jump blindly to `3.x` and any `2.x` bump must be verified inside a live Python virtualenv first.

Install backend dependencies inside your Python virtual environment:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements/development.txt
```

---

## 3. Environment Configuration & Model Management

Configure Gemini strictly via server-side environment variables in `backend/.env` (see `backend/.env.example`):

| Variable | Default | Purpose |
|---|---|---|
| `AI_ENGINE_ENABLED` | `True` | Master feature flag to disable AI calls cleanly without removing code. |
| `GEMINI_API_KEY` | *(empty)* | Server-side Gemini API key from Google AI Studio. Never commit or expose to frontend. |
| `GEMINI_MODEL` | `gemini-4-hydrogen` | Centralized active Gemini model ID. |
| `GEMINI_TIMEOUT_SECONDS` | `30` | Hard per-request timeout in seconds passed via `HttpOptions(timeout=...)`. |
| `GEMINI_MAX_RETRIES` | `2` | Maximum retry attempts for transient network/timeout/5xx/429 errors. |
| `GEMINI_RETRY_BACKOFF_SECONDS` | `1.0` | Base exponential backoff interval (respects `Retry-After` headers). |
| `GEMINI_MAX_OUTPUT_TOKENS` | `1024` | Default maximum response tokens. |
| `GEMINI_TEMPERATURE` | `0.4` | Applied only to non-`gemini-4-*` models; omitted automatically for `gemini-4-*` series. |
| `GEMINI_MAX_INPUT_CHARS` | `20000` | Maximum combined prompt character limit enforced before external calls. |
| `AI_DAILY_REQUEST_LIMIT` | `100` | Per-user daily AI request ceiling (`0` disables limit). |
| `AI_MONTHLY_TOKEN_LIMIT` | `250000` | Per-user monthly provider-reported token ceiling (`0` disables limit). |
| `THROTTLE_AI_STATUS_RATE` | `60/min` | Rate limit for `GET /api/v1/ai/status/`. |
| `THROTTLE_AI_TEST_CONNECTION_RATE` | `5/min` | Strict rate limit protecting `POST /api/v1/ai/test-connection/`. |
| `THROTTLE_AI_USAGE_RATE` | `60/min` | Rate limit for `/api/v1/ai/usage/*` and `/api/v1/ai/requests/`. |
| `THROTTLE_AI_GENERATE_RATE` | `20/min` | Reusable throttle for Phase 10+ AI generation endpoints. |

### Upgrading or Changing the Active Gemini Model
1. Set `GEMINI_MODEL` in `backend/.env` to a supported current model (for example `gemini-4-hydrogen`, `gemini-4-neon`, `gemini-4-argon`, `gemini-2.5-flash`, or `gemini-2.5-pro`).
2. Deprecated/retired models (`gemini-pro`, `gemini-1.0-*`, `gemini-1.5-*`, `gemini-2.0-*`) are explicitly rejected by `GeminiProvider.validate_config()` with `ai_deprecated_model` (`HTTP 503`).
3. `GeminiProvider` **never** silently swaps models when a configured model fails.

---

## 4. Database Models & Migrations

Migration `apps.ai_engine.0001_initial` creates three PostgreSQL tables:
- `ai_engine_request` (`AIRequest`): One row per **logical** AI request (never duplicated per retry). Stores provider, model, feature, status, prompt name/version, nullable token counts (`input_token_count`, `output_token_count`, `total_token_count`), latency (`request_duration_ms`), safe `error_code`, and timestamps. **Never stores API keys or raw user prompts/email bodies.**
- `ai_engine_usage` (`AIUsage`): Daily atomic per-user aggregation keyed by `(user, provider, model, feature, usage_date)`. Nullable token totals stay `NULL` until real provider token telemetry is returned.
- `ai_engine_prompt_template` (`AIPromptTemplate`): Optional database-backed versioned prompt template catalog for future phases.

Apply migrations on PostgreSQL:

```bash
cd backend
python manage.py migrate
```

---

## 5. Error Handling, Retries & Security Safeguards

- **Retry Policy:** Retries only transient timeouts, network errors, retryable `429` rate limits (respecting `Retry-After`), and `5xx` upstream errors up to `GEMINI_MAX_RETRIES`. Never retries `400`, `401`, `403`, `404`, quota exhaustion, or configuration errors.
- **Secret Protection:** `GEMINI_API_KEY` is read strictly on the server, excluded from every serializer and API response, and stripped by both `sanitize_error_message()` and `core.logging.redact_sensitive_text()` (`AIza...` and `x-goog-api-key` patterns).
- **Prompt Injection Containment:** `PromptManager` strictly separates `system_instruction` from untrusted user content wrapped in `<user_input>` / `<context>` tags and uses single-pass literal `{{variable}}` replacement to block nested template expansion.
- **Response Parsing:** `response_parser.py` uses Python stdlib `json.loads` and declarative schema validation with zero `eval`/`exec` calls.

---

## 6. Testing Strategy (Mocked vs. Real Connectivity)

### Automated Tests (Mocked Provider — Safe for CI)
```bash
# Pure-Python core tests (runs with stdlib Python 3.11+ even without Django/PostgreSQL)
python3 -m unittest discover -s backend/apps/ai_engine/tests -p "test_pure_*.py" -v

# Full Django + PostgreSQL test suite (requires backend/.venv + PostgreSQL)
cd backend
python manage.py test apps.ai_engine

# Frontend Vitest suite
npm test
```

### Real Gemini Connectivity Verification (Manual / Staging with Valid Key)
1. Set a real `GEMINI_API_KEY` and `GEMINI_MODEL=gemini-4-hydrogen` in `backend/.env`.
2. Start PostgreSQL, run `python manage.py migrate`, and start the Django & Vite dev servers.
3. Sign in with a verified user account, open `/app/ai/status`, and click **Test Gemini Connection** (which sends `POST /api/v1/ai/test-connection/` with CSRF protection).
4. Confirm real latency, model name, and a new `AIRequest` row appear in Recent AI Requests.

---

## 7. Troubleshooting

| Symptom / Error Code | Cause | Fix |
|---|---|---|
| `ai_not_configured` (HTTP 503) | `GEMINI_API_KEY` is blank or still set to a placeholder. | Set a valid `GEMINI_API_KEY` in `backend/.env` and restart Django. |
| `ai_engine_disabled` (HTTP 503) | `AI_ENGINE_ENABLED=False`. | Set `AI_ENGINE_ENABLED=True` in `backend/.env`. |
| `ai_deprecated_model` (HTTP 503) | `GEMINI_MODEL` points to a retired `1.5`/`2.0`/`gemini-pro` model. | Set `GEMINI_MODEL=gemini-4-hydrogen` (or `gemini-2.5-flash`). |
| `ai_authentication_failed` (HTTP 502) | Gemini API rejected the server API key (`401`/`403`). | Rotate or verify the key in Google AI Studio and update `backend/.env`. |
| `ai_usage_limit_exceeded` (HTTP 429) | User reached `AI_DAILY_REQUEST_LIMIT` or `AI_MONTHLY_TOKEN_LIMIT`. | Wait for the daily/monthly reset or adjust limits in `backend/.env`. |
| `429 Too Many Requests` on test button | Exceeded `THROTTLE_AI_TEST_CONNECTION_RATE` (`5/min`). | Wait for the `Retry-After` window before retesting. |
