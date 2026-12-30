# MailGenius AI — API Integration Reference

**Base URL:** `/api/v1` (production) · `http://localhost:8000/api/v1` (local development)  
**OpenAPI / Swagger UI (when `ENABLE_API_DOCS=True`):** `/api/v1/schema/`, `/api/v1/docs/`, `/api/v1/redoc/`  
**Health Probes (unauthenticated):** `GET /health/`, `GET /health/ready/`  
**Last Updated:** 2026-12-06

---

## 1. Standard JSON Response & Error Envelopes

### Success Envelope
```json
{
  "success": true,
  "message": "Optional human-readable summary",
  "data": { "...": "..." }
}
```

### Error Envelope (`core/exceptions.py`)
```json
{
  "success": false,
  "error": {
    "code": "permission_denied",
    "message": "You do not have permission to perform this action.",
    "details": {},
    "request_id": "9f1a..."
  }
}
```

### Canonical HTTP Status & Error Codes
| Status | Error `code` | Meaning |
|---|---|---|
| `400` | `validation_error` | Invalid request payload or query parameters |
| `401` | `authentication_failed`, `not_authenticated` | Missing/expired JWT cookie, invalid credentials, or suspended account |
| `403` | `permission_denied` | Insufficient role (`IsPlatformAdmin`, `HasRequiredRole`) or unverified/suspended account |
| `404` | `not_found` | Record missing or belongs to another user (object-level isolation returns `404` rather than leaking existence) |
| `409` | `conflict` | Optimistic concurrency version mismatch (`expected_version`) or in-flight attachment delete lock |
| `429` | `throttled`, `ai_quota_exceeded` | DRF rate limit exceeded or configured daily/monthly AI safety quota reached |
| `503` | `ai_not_configured`, `email_provider_unconfigured`, `service_unavailable` | External provider intentionally fails closed until configured |

---

## 2. Backend Prefix ↔ Frontend Service Contract Map

| Domain | Backend Prefix | Frontend Service (`src/services/`) | Auth / Guard |
|---|---|---|---|
| **Health** | `/health/`, `/health/ready/` | `healthService.js` | Public |
| **Auth & Session** | `/api/v1/auth/{csrf,register,verify-email,resend-otp,login,demo-config,demo-login,refresh,logout,me,forgot-password,reset-password,change-password}/` | `authService.js`, `apiClient.js` | Public entry; `me`/`logout`/`change-password` require verified active JWT cookie |
| **Profile, Onboarding & Account** | `/api/v1/profile/*`, `/api/v1/onboarding/*`, `/api/v1/preferences/*`, `/api/v1/account/*` | `profileService.js`, `onboardingService.js`, `preferencesService.js`, `accountService.js` | `IsVerifiedActiveUser` |
| **Dashboard** | `/api/v1/dashboard/{summary,activity,getting-started,admin-summary}/` | `dashboardService.js` | `IsVerifiedActiveUser` (`admin-summary`: `admin` role) |
| **Email Drafts, Templates, History & Search** | `/api/v1/email/drafts/*`, `/api/v1/email/templates/*`, `/api/v1/email/history/*`, `/api/v1/email/search/*` | `emailService.js`, `templateService.js`, `historyService.js`, `searchService.js` | `IsVerifiedActiveUser` |
| **Gemini AI Engine & Writing Tools** | `/api/v1/ai/{status,test-connection,usage,email/*,writing/*,smart-reply/*,summarize/,translate/,subject/*,phase12/history/}` | `aiService.js`, `aiEmailService.js`, `aiWritingService.js`, `aiIntelligenceService.js` | `CanUseAIEngine` + configured `AIUsageTracker` safety quota (`test-connection` admin-gated) |
| **Google OAuth 2.0** | `/api/v1/integrations/google/{connect,callback,status,account,verify,disconnect}/` | `googleIntegrationService.js` | `IsVerifiedActiveUser` |
| **Gmail Inbox, Sync & Sending** | `/api/v1/gmail/{labels,messages,threads,drafts,sync/*,send/*,attachments/*,sent/*}` | `gmailService.js`, `gmailSendService.js` | `IsVerifiedActiveUser` + incremental `gmail.readonly`/`gmail.send` scope |
| **Resume AI, Document AI & Voice** | `/api/v1/resume/*`, `/api/v1/documents/*`, `/api/v1/voice/*` | `resumeService.js`, `documentService.js`, `voiceService.js` | `IsVerifiedActiveUser` |
| **Scheduling, Follow-ups & Automation** | `/api/v1/scheduled-emails/*`, `/api/v1/follow-ups/*`, `/api/v1/automations/*` | `schedulingService.js`, `followUpService.js`, `automationService.js` | `IsVerifiedActiveUser` |
| **Notifications** | `/api/v1/notifications/*` | `notificationService.js` | `IsVerifiedActiveUser` |
| **Analytics & CSV Export** | `/api/v1/analytics/{overview,emails,ai-usage,templates,automation,usage-summary,export}/` | `analyticsService.js` | `IsVerifiedActiveUser` |
| **Platform Admin Console** | `/api/v1/admin/{dashboard,users/*,usage,audit-logs,system-health}/` | `adminService.js` | `IsPlatformAdmin` (`admin` role or `is_staff`/`is_superuser`) |

---

## 3. Cookie, CSRF & Single-Flight Refresh Contract

- All authenticated browser requests send `withCredentials: true` (`src/services/apiClient.js`).
- State-changing requests (`POST`, `PUT`, `PATCH`, `DELETE`) attach the `X-CSRFToken` header obtained from `GET /api/v1/auth/csrf/`.
- When an access cookie expires (`401`), `apiClient.js` executes a single-flight `POST /api/v1/auth/refresh/` request and replays queued callers; if refresh fails, `AuthContext` clears the user session and purges `queryClient` cache cleanly.
