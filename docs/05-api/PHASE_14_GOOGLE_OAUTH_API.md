# MailGenius AI — Phase 14 Google OAuth 2.0 & Connected Accounts API Specification

**Status:** `[IMPLEMENTED — PHASE 14]`  
**Base Prefix:** `/api/v1/integrations/google/`  
**OpenAPI Tag:** `Integrations — Google OAuth` (exposed at `/api/v1/schema/`, `/api/v1/docs/`, `/api/v1/redoc/`)  
**Authentication:** HttpOnly JWT cookie (`CookieJWTAuthentication`, `IsVerifiedActiveUser`) + CSRF (`X-CSRFToken` header on all `POST` endpoints).  
**Cross-References:** [`../PHASE_14_GOOGLE_OAUTH.md`](../PHASE_14_GOOGLE_OAUTH.md) | [`API_SPECIFICATION.md`](./API_SPECIFICATION.md)

---

## 1. Security & Response Envelope Rules

All JSON endpoints conform to MailGenius AI's standardized response envelope:

```json
{
  "success": true,
  "message": "...",
  "data": { ... },
  "errors": null
}
```

### Hard Security Invariants
- **Never Exposed:** `encrypted_refresh_token`, raw `refresh_token`, raw `access_token`, `id_token`, `authorization_code`, `GOOGLE_CLIENT_SECRET`, raw OAuth `state`, and `google_subject_id` are **never** returned in any response body, redirect URL, or error payload.
- **User Isolation:** Every query is strictly scoped to `request.user`. Cross-user connection lookup or disconnect is impossible.
- **Least-Privilege Scopes:** Phase 14 requests only `openid`, `email`, and `profile`.

---

## 2. Endpoint Summary

| Method | Endpoint | Auth | CSRF | Throttle Scope (Default) | Purpose |
|---|---|---|---|---|---|
| `POST` | `/api/v1/integrations/google/connect/` | Verified User | Required | `integrations_google_connect` (`10/min`) | Create single-use OAuth state and return Google authorization URL |
| `GET` | `/api/v1/integrations/google/callback/` | Session Cookie* | N/A | `integrations_google_callback` (`20/min`) | Validate state, exchange code, verify ID token, encrypt token, link account |
| `GET` | `/api/v1/integrations/google/status/` | Verified User | N/A | Global user throttle | Retrieve current connection status, configuration flag, and granted scopes |
| `GET` | `/api/v1/integrations/google/account/` | Verified User | N/A | Global user throttle | Retrieve safe profile metadata of the active connected Google account |
| `POST` | `/api/v1/integrations/google/verify/` | Verified User | Required | `integrations_google_verify` (`10/min`) | Verify live credentials with Google (refresh token + OIDC userinfo) |
| `POST` | `/api/v1/integrations/google/disconnect/` | Verified User | Required | `integrations_google_disconnect` (`10/min`) | Revoke token (best-effort) and safely disconnect Google account |

*\*Note on `/callback/`: DRF permission gate uses `AllowAny` solely so top-level browser redirects without an active session cookie receive a clean `302` redirect to the allowlisted SPA route with `?oauth_status=error&oauth_error=authentication_required` instead of a raw JSON error page. `GoogleOAuthService.handle_callback()` strictly enforces authenticated user presence and state-to-user ownership binding before any code exchange.*

---

## 3. Endpoint Contracts

### 3.1 `POST /api/v1/integrations/google/connect/`

Initializes a short-lived, single-use, user-bound OAuth 2.0 state record and returns Google's official authorization URL.

**Request Body (JSON, all fields optional):**
```json
{
  "mode": "connect",
  "return_target": "settings"
}
```
- `mode`: `"connect"` (default) | `"reauthorize"` | `"switch"`
- `return_target`: `"settings"` (default → `/app/settings/connected-accounts`) | `"integrations"` (`/app/integrations/gmail`) | `"apps"` (`/app/integrations/apps`)

**Success Response (`200 OK`):**
```json
{
  "success": true,
  "message": "Google authorization URL generated.",
  "data": {
    "authorization_url": "https://accounts.google.com/o/oauth2/v2/auth?client_id=...&redirect_uri=...&response_type=code&scope=openid+email+profile&access_type=offline&include_granted_scopes=true&prompt=consent+select_account&state=...",
    "provider": "google",
    "mode": "connect",
    "expires_in_seconds": 600,
    "requested_scopes": ["openid", "email", "profile"],
    "scope_details": [
      {
        "scope": "openid",
        "label": "Google Account Identity",
        "description": "Verifies your unique Google account identifier to securely link your account.",
        "category": "identity"
      },
      {
        "scope": "email",
        "label": "Email Address",
        "description": "Reads your verified Google email address so MailGenius AI displays which account is linked.",
        "category": "identity"
      },
      {
        "scope": "profile",
        "label": "Basic Profile Info",
        "description": "Reads your Google display name and profile picture for your Connected Accounts card.",
        "category": "identity"
      }
    ]
  },
  "errors": null
}
```

**Error Responses:**
- `400 Bad Request` — Invalid `mode` or `return_target`.
- `401 Unauthorized` / `403 Forbidden` — Unauthenticated or unverified user, or missing CSRF token.
- `429 Too Many Requests` — Rate limit exceeded.
- `503 Service Unavailable` — `google_oauth_not_configured` or `google_encryption_not_configured`.

---

### 3.2 `GET /api/v1/integrations/google/callback/`

Handles Google's OAuth 2.0 authorization redirect.

**Query Parameters:**
- `state` (required): Cryptographic single-use state generated by `/connect/`.
- `code` (conditional): Authorization code issued by Google on user approval.
- `error` (conditional): Provider error code (e.g., `access_denied`) when user cancels consent.
- `response_mode=json` (optional): Forces JSON envelope response instead of browser `302` redirect (useful for API clients and automated tests).

**Browser Mode Behavior (`Accept: text/html` and not `response_mode=json`):**
Returns `302 Found` to the allowlisted SPA route with safe status flags only:
- Connected: `{FRONTEND_URL}{target_path}?oauth_status=connected`
- Reauthorized: `{FRONTEND_URL}{target_path}?oauth_status=reauthorized`
- Cancelled: `{FRONTEND_URL}{target_path}?oauth_status=cancelled&oauth_error=access_denied`
- Error: `{FRONTEND_URL}{target_path}?oauth_status=error&oauth_error=<safe_error_code>`

**JSON Mode Success Response (`200 OK`):**
```json
{
  "success": true,
  "message": "Google account connected successfully.",
  "data": {
    "connected": true,
    "is_reauthorization": false,
    "account": {
      "id": "uuid",
      "provider": "google",
      "google_email": "user@gmail.com",
      "google_email_verified": true,
      "google_display_name": "Alex Morgan",
      "google_profile_picture_url": "https://lh3.googleusercontent.com/...",
      "connection_status": "connected",
      "is_active": true,
      "connected_at": "2026-12-05T10:00:00Z",
      "last_verified_at": "2026-12-05T10:00:00Z",
      "disconnected_at": null,
      "granted_scopes": ["openid", "email", "profile"],
      "scope_details": [ ... ],
      "gmail_mailbox_access_granted": false,
      "requires_reauthorization": false,
      "last_error_code": null
    }
  },
  "errors": null
}
```

**Error Codes (JSON mode status / redirect `oauth_error`):**
- `401` `authentication_required` — No active MailGenius AI session cookie.
- `400` `invalid_oauth_state` / `oauth_state_expired` / `oauth_state_already_used` — Invalid, expired, replayed, or cross-user state.
- `400` `access_denied` — User declined Google consent.
- `400` `missing_authorization_code` — Neither `code` nor `error` supplied.
- `400` `identity_verification_failed` / `email_not_verified` — Google ID token signature, issuer, audience, or verified-email validation failed.
- `409` `google_account_already_linked` — Verified Google account is already actively linked to a different MailGenius AI user.
- `502` `token_exchange_failed` — Upstream Google token exchange failed or timed out.
- `503` `google_oauth_not_configured` / `google_encryption_not_configured` — Server configuration missing.

---

### 3.3 `GET /api/v1/integrations/google/status/`

Returns the current user's Google integration configuration status and active connection state (safe even when no account is connected).

**Success Response (`200 OK` — Connected Example):**
```json
{
  "success": true,
  "message": "Google connection status retrieved.",
  "data": {
    "provider": "google",
    "connected": true,
    "connection_status": "connected",
    "oauth_enabled": true,
    "oauth_configured": true,
    "requires_reauthorization": false,
    "connection_id": "uuid",
    "google_email": "user@gmail.com",
    "google_display_name": "Alex Morgan",
    "google_profile_picture_url": "https://lh3.googleusercontent.com/...",
    "connected_at": "2026-12-05T10:00:00Z",
    "last_verified_at": "2026-12-05T10:05:00Z",
    "granted_scopes": ["openid", "email", "profile"],
    "scope_details": [ ... ],
    "requested_phase_scopes": [ ... ],
    "gmail_mailbox_access_granted": false,
    "last_error_code": null
  },
  "errors": null
}
```

When disconnected/not connected, `connected` is `false`, `connection_status` is `"not_connected"` (or `"disconnected"` if previously linked), and `google_email` is `null`.

---

### 3.4 `GET /api/v1/integrations/google/account/`

Returns detailed safe metadata for the authenticated user's active Google account connection.

- **`200 OK`:** `{ "data": { "account": { ...GoogleAccountSafeSerializer } } }`
- **`404 Not Found`:** `{ "errors": { "code": "google_account_not_connected" } }` when no active connection exists.

---

### 3.5 `POST /api/v1/integrations/google/verify/`

Actively verifies the user's connected Google account by refreshing an access token server-side and calling Google's OIDC `userinfo` endpoint, confirming subject ID continuity and updating `last_verified_at` and profile metadata.

- **`200 OK`:** Updated `GoogleStatusResponseSerializer` payload.
- **`401 Unauthorized`:** `reauthorization_required` when Google reports the refresh token expired or was revoked (`invalid_grant`); the connection status is automatically updated in PostgreSQL.
- **`404 Not Found`:** `google_account_not_connected`.
- **`502 Bad Gateway`:** Upstream Google network or token refresh failure.
- **`503 Service Unavailable`:** OAuth or encryption not configured.

---

### 3.6 `POST /api/v1/integrations/google/disconnect/`

Safely disconnects the user's linked Google account. Attempts best-effort revocation with Google's `/revoke` endpoint, removes `encrypted_refresh_token`, marks the connection inactive (`connection_status="disconnected"`, `is_active=False`), records an audit entry, and preserves all MailGenius AI user data.

**Success Response (`200 OK`):**
```json
{
  "success": true,
  "message": "Google account disconnected.",
  "data": {
    "provider": "google",
    "connected": false,
    "connection_status": "disconnected",
    "oauth_enabled": true,
    "oauth_configured": true,
    "requires_reauthorization": false,
    "google_email": null,
    "google_display_name": null,
    "google_profile_picture_url": null,
    "connected_at": null,
    "last_verified_at": null,
    "granted_scopes": [],
    "scope_details": [],
    "requested_phase_scopes": [ ... ],
    "gmail_mailbox_access_granted": false,
    "last_error_code": null,
    "disconnected": true,
    "provider_revoked": true,
    "already_disconnected": false
  },
  "errors": null
}
```
Idempotent: Calling `/disconnect/` when no active connection exists still returns `200 OK` with `already_disconnected: true`.
