# MailGenius AI — Phase 14: Google OAuth 2.0 & Gmail Account Integration

**Status:** `[PARTIALLY COMPLETED — CODE, MOCKED TESTS, BUILD & DOCS VERIFIED; LIVE GOOGLE CLOUD OAUTH & DJANGO/POSTGRESQL RUNTIME EXECUTION PENDING EXTERNAL ENV/CREDENTIALS]`  
**Scope:** Official server-side Google OAuth 2.0 Authorization Code flow, encrypted refresh-token vault, verified Google identity linking, account verification, safe disconnection, and Connected Accounts management UI.  
**Cross-References:** [`05-api/PHASE_14_GOOGLE_OAUTH_API.md`](./05-api/PHASE_14_GOOGLE_OAUTH_API.md) | [`04-database/DATABASE_DESIGN.md`](./04-database/DATABASE_DESIGN.md) | [`PHASE_STATUS.md`](./PHASE_STATUS.md) | [`KNOWN_LIMITATIONS.md`](./KNOWN_LIMITATIONS.md) | [`DEVELOPMENT_ENVIRONMENT.md`](./DEVELOPMENT_ENVIRONMENT.md)

---

## 1. Phase 14 Objectives & Strict Scope Boundaries

Phase 14 establishes a production-oriented **Google OAuth 2.0 identity & account-linking foundation** so verified MailGenius AI users can securely link, inspect, verify, reauthorize, switch, and disconnect their Google / Gmail account.

### Implemented in Phase 14
- **Backend (`backend/apps/integrations/`):**
  - Official server-side Google OAuth 2.0 Authorization Code flow (`GoogleOAuthService`).
  - Least-privilege identity scopes **only**: `openid`, `email`, `profile` (strictly rejecting any Gmail mailbox scopes in Phase 14).
  - Cryptographic, HMAC-SHA256-hashed, single-use, TTL-enforced, user-bound OAuth `state` (`GoogleOAuthState`) to prevent CSRF, replay attacks, and cross-user login/link CSRF.
  - Cryptographic Google ID token signature, issuer (`accounts.google.com` / `https://accounts.google.com`), audience (`GOOGLE_CLIENT_ID`), expiration, and verified-email verification using `google-auth`.
  - Authenticated symmetric encryption (`cryptography.fernet.Fernet` / `MultiFernet` with key rotation) for refresh tokens at rest (`GoogleTokenService`), fail-closed when keys are missing or invalid.
  - PostgreSQL models (`GoogleAccountConnection`, `GoogleOAuthState`) with partial unique constraints preventing duplicate active links per user and preventing a single Google account (`google_subject_id`) from being actively linked to two MailGenius AI users.
  - Six authenticated, rate-limited REST endpoints under `/api/v1/integrations/google/*` with OpenAPI (`drf-spectacular`) schemas.
  - Audit logging (`AccountAuditLog`) with strict metadata redaction and global log redaction for OAuth query parameters (`code`, `state`, `id_token`, `access_token`, `refresh_token`) and secrets.
  - Live integration of `connected_gmail_accounts` count and `connect_gmail` Getting Started step in `apps.workspace.services`.
- **Frontend (`src/` — Pure JavaScript / JSX, 0 `.ts`/`.tsx` files):**
  - Dedicated **Connected Accounts** settings route (`/app/settings/connected-accounts`) integrated into `SettingsLayout.jsx`.
  - Upgraded `/app/integrations/gmail` and `/app/integrations/apps` views powered by real API state.
  - Reusable integration components in `src/components/integrations/`: `GoogleAccountCard`, `GoogleConnectionStatus`, `GoogleConnectButton`, `GoogleDisconnectDialog`, `GoogleReauthorizationDialog`, `GooglePermissionDetails`, `GoogleConnectionError`, and `GoogleLogo`.
  - Custom hook `useGoogleConnection` with single-run OAuth callback query parameter handling and immediate URL sanitization (preventing refresh replay banners).
  - Zero tokens, refresh tokens, authorization codes, or client secrets stored in frontend memory, `localStorage`, `sessionStorage`, or API responses.

### Strictly Deferred to Future Phases (NOT Implemented in Phase 14)
- **Phase 15:** Gmail API inbox listing, message reading, thread viewing, labels, and draft sync (`gmail.readonly`, `gmail.modify`, `gmail.compose` via incremental authorization).
- **Phase 16:** Real Gmail API email sending, reply-in-thread, and attachment MIME delivery (`gmail.send`).
- **Phases 17–20:** Document/resume parsing, voice dictation, Celery scheduling, follow-up automation, billing, and full production deployment automation.

---

## 2. OAuth 2.0 Architecture & Sequence Flow

All sensitive OAuth steps execute exclusively on the Django backend. The browser only initiates the request via an authenticated `POST` with CSRF protection, follows Google's official authorization URL, and receives safe non-sensitive status query flags after the backend completes the callback.

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant SPA as React SPA (/app/settings/connected-accounts)
    participant API as Django Backend (/api/v1/integrations/google/*)
    participant DB as PostgreSQL (integrations_*)
    participant Google as Google OAuth 2.0 / OIDC

    User->>SPA: Click "Connect Google Account"
    SPA->>API: POST /connect/ (HttpOnly JWT + X-CSRFToken)
    API->>API: Verify OAuth & Fernet config; enforce least-privilege scopes
    API->>DB: Insert GoogleOAuthState(user, HMAC(state), ttl, mode, return_target)
    API-->>SPA: 200 { authorization_url: "https://accounts.google.com/o/oauth2/v2/auth?..." }
    SPA->>SPA: Validate authorization_url origin (accounts.google.com/o/oauth2/)
    SPA->>Google: Top-level browser redirect to authorization_url

    User->>Google: Choose Google account & approve openid/email/profile
    Google->>API: GET /callback/?code=...&state=... (with HttpOnly JWT cookie)
    API->>DB: Atomic select_for_update() lookup by HMAC(state); verify owner, TTL, unconsumed
    API->>DB: Mark GoogleOAuthState.consumed_at = now()
    API->>Google: POST oauth2.googleapis.com/token (code + client_id + client_secret + redirect_uri)
    Google-->>API: { access_token, refresh_token, id_token, expires_in, scope }
    API->>Google: Verify ID token signature/iss/aud/exp via google-auth
    API->>API: Encrypt refresh_token with Fernet/MultiFernet
    API->>DB: Upsert GoogleAccountConnection (keyed by google_subject_id) + AccountAuditLog
    API-->>User: 302 Redirect -> FRONTEND_URL/app/settings/connected-accounts?oauth_status=connected

    User->>SPA: Load Connected Accounts page
    SPA->>SPA: Consume query params once & strip them from browser URL
    SPA->>API: GET /status/ (HttpOnly JWT)
    API-->>SPA: 200 Safe account metadata + granted scopes (zero tokens)
```

---

## 3. Google Cloud Console Setup (Google Auth Platform)

To test or deploy real Google OAuth 2.0 connections, create and configure an OAuth 2.0 Web Client in Google Cloud Console:

1. **Create or Select a Google Cloud Project:**
   - Open [Google Cloud Console](https://console.cloud.google.com/) and select or create a dedicated project (e.g., `mailgenius-ai-dev` for local development, `mailgenius-ai-prod` for production).
2. **Configure Google Auth Platform (OAuth Consent Screen):**
   - Navigate to **APIs & Services → OAuth consent screen** (also accessible under **Google Auth Platform → Branding / Audience / Data Access**).
   - Select **External** user type (unless restricted strictly to an internal Google Workspace organization).
   - Fill in App Name (`MailGenius AI`), User Support Email, Authorized Domains (for production), and Developer Contact Information.
   - Under **Data Access / Scopes**, add only the Phase 14 non-sensitive identity scopes:
     - `openid`
     - `.../auth/userinfo.email` (`email`)
     - `.../auth/userinfo.profile` (`profile`)
   - Under **Audience / Test Users** (while publishing status is **Testing**), add the Gmail addresses you will use during local testing (up to 100 test users).
3. **Create OAuth 2.0 Client Credentials:**
   - Navigate to **Google Auth Platform → Clients** (or **APIs & Services → Credentials → Create Credentials → OAuth client ID**).
   - Choose Application Type: **Web application**.
   - **Authorized JavaScript origins:** Not required for the backend Authorization Code flow (leave empty or include only your verified SPA origin if needed later).
   - **Authorized redirect URIs (exact match required, no wildcards):**
     - Local Development: `http://localhost:8000/api/v1/integrations/google/callback/`
     - Production: `https://api.<your-domain>/api/v1/integrations/google/callback/`
   - Copy the generated **Client ID** and **Client Secret** directly into `backend/.env` (never into frontend `.env.local` or Git).

### Google Consent Policy & Publishing Notes (Verified)
- **Phase 14 Identity Scopes (`openid`, `email`, `profile`):** These are **non-sensitive** scopes. Per Google's OAuth 2.0 policy, refresh tokens issued strictly for non-sensitive identity scopes are exempt from Google's 7-day Testing-mode expiration rule, and do not require Restricted Scope CASA audits.
- **Future Phases 15–16 (Gmail Mailbox Scopes):** When MailGenius AI requests Gmail Restricted Scopes (`gmail.readonly`, `gmail.compose`, `gmail.send`) in Phases 15–16 via incremental authorization:
  - Apps in **Testing** mode will be capped at 100 test users and their refresh tokens will expire every **7 days**.
  - Moving to **In Production** for public users will require Google Trust & Safety verification (privacy policy with Google API Services User Data Policy Limited Use disclosure, verified domain, scope justification demo video) and an annual third-party **CASA Tier 2/3** security assessment.

---

## 4. Environment Variables Reference

Configure these variables in `/backend/.env` (see `/backend/.env.example` for placeholders). **Never** expose any of these with a `VITE_` prefix.

| Variable | Required When Enabled | Local Development Example | Production Requirement |
|---|---|---|---|
| `GOOGLE_OAUTH_ENABLED` | Yes | `True` (default `False`) | Set `True` only after all credentials & HTTPS redirect URI are configured |
| `GOOGLE_CLIENT_ID` | Yes | `your-google-client-id.apps.googleusercontent.com` | Production Google OAuth Web Client ID |
| `GOOGLE_CLIENT_SECRET` | Yes | `replace-with-google-client-secret` | Secret manager / Render env var only |
| `GOOGLE_REDIRECT_URI` | Yes | `http://localhost:8000/api/v1/integrations/google/callback/` | Must be exact `https://` URI; no `*` wildcards; enforced in `production.py` |
| `GOOGLE_TOKEN_ENCRYPTION_KEY` | Yes | Generated 32-byte URL-safe base64 Fernet key | Required in `production.py` when enabled; supports comma-separated keys for rotation |
| `GOOGLE_OAUTH_STATE_TTL` | Optional | `600` (seconds; clamped `60..1800`) | Default `600` (10 minutes) |
| `GOOGLE_OAUTH_TIMEOUT_SECONDS` | Optional | `15` (seconds; clamped `3..60`) | Default `15` |
| `THROTTLE_INTEGRATIONS_GOOGLE_CONNECT` | Optional | `10/min` | Scoped per-user rate limit |
| `THROTTLE_INTEGRATIONS_GOOGLE_CALLBACK` | Optional | `20/min` | Scoped per-user/IP rate limit |
| `THROTTLE_INTEGRATIONS_GOOGLE_VERIFY` | Optional | `10/min` | Scoped per-user rate limit |
| `THROTTLE_INTEGRATIONS_GOOGLE_DISCONNECT` | Optional | `10/min` | Scoped per-user rate limit |

### Generating a Valid `GOOGLE_TOKEN_ENCRYPTION_KEY`
Run inside your activated backend Python virtualenv:
```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

### Rotating Encryption Keys Zero-Downtime
`GoogleTokenService` uses `cryptography.fernet.MultiFernet` when `GOOGLE_TOKEN_ENCRYPTION_KEY` contains comma-separated Fernet keys:
```text
GOOGLE_TOKEN_ENCRYPTION_KEY=<new-primary-key>,<previous-key>
```
- The **first** key encrypts all newly stored or refreshed tokens.
- All listed keys can decrypt existing ciphertext.
- Once old tokens are re-encrypted (via `GoogleTokenService.rotate_ciphertext()`), remove the retired key.

---

## 5. Redirect URI & Local Same-Site Cookie Rules

1. **Exact Match:** `GOOGLE_REDIRECT_URI` must match the entry in Google Cloud Console character-for-character, including scheme (`http` vs `https`), port, and trailing slash (`/api/v1/integrations/google/callback/`).
2. **Matching Local Hostname (`SameSite=Lax`):** MailGenius AI uses `HttpOnly` `SameSite=Lax` JWT cookies. During top-level `GET` redirects back from `accounts.google.com`, browsers send `SameSite=Lax` cookies only when the backend hostname matches the hostname that issued the session cookie.
   - **Use `localhost` consistently** for both frontend (`http://localhost:3000` or `http://localhost:5173`) and backend (`http://localhost:8000`).
   - Do **not** mix `localhost` with `127.0.0.1`.
3. **Production HTTPS Enforcement:** `backend/config/settings/production.py` raises `ImproperlyConfigured` on startup if `GOOGLE_OAUTH_ENABLED=True` and either `GOOGLE_REDIRECT_URI` is not an explicit `https://` URL (without wildcards) or `GOOGLE_TOKEN_ENCRYPTION_KEY` is blank.

---

## 6. Database Models & Migrations

Implemented in `backend/apps/integrations/models.py` with forward migration `backend/apps/integrations/migrations/0001_initial.py` and audit-action migration `backend/apps/accounts/migrations/0005_phase14_google_audit_actions.py`.

### `GoogleAccountConnection` (`integrations_google_account_connection`)
- **Primary Key:** `id UUID` (UUIDv4 from `core.models.BaseModel`).
- **Foreign Key:** `user -> accounts_user(id)` (`ON DELETE CASCADE`).
- **Identity Fields:** `provider` (`google`), `google_subject_id` (stable OIDC `sub`, indexed), `google_email`, `google_email_verified`, `google_display_name`, `google_profile_picture_url`.
- **Credential & Scope Fields:** `encrypted_refresh_token` (`TEXT`, nullable — Fernet/MultiFernet ciphertext only; never plaintext), `token_expires_at`, `granted_scopes` (`JSONB` list).
- **Lifecycle Fields:** `connection_status` (`connected`, `expired`, `revoked`, `disconnected`, `error`, `reauthorization_required`), `is_active`, `connected_at`, `last_verified_at`, `last_error_code`, `disconnected_at`, `created_at`, `updated_at`.
- **PostgreSQL Constraints:**
  - `uq_google_conn_active_user_provider`: Partial `UNIQUE(user, provider) WHERE is_active = TRUE` — enforces single active Google account per user.
  - `uq_google_conn_active_subject`: Partial `UNIQUE(provider, google_subject_id) WHERE is_active = TRUE` — prevents one Google account from being linked to two different MailGenius AI users simultaneously.
  - `ck_google_conn_valid_status`: Check constraint restricting `connection_status` to valid enum values.
  - `ck_google_conn_active_has_subject`: Check constraint ensuring active rows always carry a non-empty `google_subject_id`.

### `GoogleOAuthState` (`integrations_google_oauth_state`)
- Stores `state_hash` (`UNIQUE`, HMAC-SHA256 digest of raw cryptographic state — plaintext state is never persisted), `user`, `action_mode` (`connect` | `reauthorize` | `switch`), `return_target` (allowlisted key: `settings` | `integrations` | `apps`), `requested_scopes`, `expires_at`, `consumed_at`, and `ip_address`.

---

## 7. Security Safeguards

1. **Zero Browser Credential Exposure:** `GOOGLE_CLIENT_SECRET`, authorization `code` exchanges, `id_token` verification, and `refresh_token` encryption/decryption stay strictly inside Django services. Serializers and views never return tokens or `google_subject_id`.
2. **CSRF, Replay & Session-Binding Defense:** `GoogleOAuthService.initiate_oauth()` generates 256-bit random state (`secrets.token_urlsafe(32)`), stores only its HMAC-SHA256 digest bound to `request.user`, and `handle_callback()` consumes it atomically inside `transaction.atomic()` with `select_for_update()`. Reused, expired, missing, or cross-user states are rejected.
3. **Fail-Closed Encryption:** `GoogleTokenService` validates every configured Fernet key before encrypting or decrypting; misconfigured keys fail closed with HTTP `503` (`google_encryption_not_configured`) and never fall back to plaintext or base64.
4. **Atomic Token Refresh & Revocation Handling:** `GoogleTokenService.refresh_access_token()` locks the connection row (`select_for_update()`), decrypts the stored refresh token, calls Google's token endpoint with a hard timeout, stores any rotated refresh token encrypted, and immediately transitions the connection to `reauthorization_required` (clearing invalid tokens) if Google returns `invalid_grant`.
5. **Allowlisted Redirects:** Post-callback browser redirects only target static SPA paths mapped from `ALLOWED_RETURN_TARGETS` (`settings` → `/app/settings/connected-accounts`, `integrations` → `/app/integrations/gmail`, `apps` → `/app/integrations/apps`), eliminating open redirects.
6. **Log & Audit Redaction:** `core/logging.py` redacts OAuth query parameters (`code`, `state`, `id_token`, `access_token`, `refresh_token`) and secrets; `apps/accounts/services/audit_service.py` blocks OAuth token/secret keys from audit metadata; `apps/integrations/admin.py` masks `encrypted_refresh_token` in Django Admin.
7. **Safe Disconnection:** `POST /api/v1/integrations/google/disconnect/` attempts best-effort revocation against Google's `/revoke` endpoint, clears `encrypted_refresh_token`, sets `is_active=False` and `connection_status="disconnected"`, and leaves the user's MailGenius AI account, drafts, templates, and AI history completely untouched.

---

## 8. Frontend Routes & Components

- **Routes:**
  - `/app/settings/connected-accounts` (`ConnectedAccountsPage.jsx`, linked inside `SettingsLayout.jsx`)
  - `/app/integrations/gmail` and `/app/integrations/apps` (`IntegrationsPage.jsx`, upgraded to live `GoogleAccountCard`)
- **Components (`src/components/integrations/`):**
  - `GoogleAccountCard.jsx` — Master card displaying linked profile, verified email, status badge, timestamps, granted scopes disclosure, Verify / Reauthorize / Switch Account / Disconnect actions, and Phase 15–16 roadmap notice.
  - `GoogleConnectionStatus.jsx` — Semantic status badge (`connected`, `reauthorization_required`, `expired`, `revoked`, `error`, `disconnected`, `not_connected`, `not_configured`).
  - `GoogleConnectButton.jsx` — Primary Google OAuth action button with loading state and `GoogleLogo`.
  - `GooglePermissionDetails.jsx` — Human-readable scope breakdown (`openid`, `email`, `profile`) clearly noting that Gmail mailbox read/send access is **not** requested in Phase 14.
  - `GoogleConnectionError.jsx` — Dismissible banner mapping safe server error codes to user-friendly guidance.
  - `GoogleDisconnectDialog.jsx` — Explicit confirmation modal reassuring users that local drafts, templates, and AI history remain safe.
  - `GoogleReauthorizationDialog.jsx` — Guided reconnect/switch modal explaining why reauthorization is needed.

---

## 9. Troubleshooting

| Symptom / Error Code | Cause | Resolution |
|---|---|---|
| `google_oauth_not_configured` (HTTP 503) | `GOOGLE_OAUTH_ENABLED=False` or missing `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` / `GOOGLE_REDIRECT_URI` | Populate values in `backend/.env` and restart Django |
| `google_encryption_not_configured` (HTTP 503) | `GOOGLE_TOKEN_ENCRYPTION_KEY` missing or invalid Fernet key | Generate a valid Fernet key (`Fernet.generate_key()`) and set in `backend/.env` |
| `redirect_uri_mismatch` on Google consent screen | `GOOGLE_REDIRECT_URI` does not exactly match Google Cloud Console | Match scheme, host, port, and trailing slash in Google Auth Platform Clients |
| `authentication_required` or `invalid_oauth_state` after Google redirect locally | Mixed `localhost` and `127.0.0.1` caused browser to drop `SameSite=Lax` session cookie, or state expired (>10 min) | Use `localhost` for both frontend and backend URLs, sign in again, and restart Connect |
| `access_denied` | User clicked Cancel on Google's consent screen | Expected safe flow — user can click **Connect Google Account** again anytime |
| `google_account_already_linked` (HTTP 409) | That Google account is actively linked to another MailGenius AI user | Disconnect it from the other MailGenius AI account first, or choose a different Google account |
| `reauthorization_required` (HTTP 401) | User revoked MailGenius AI access in Google Account security settings or refresh token expired | Click **Reconnect Google Account** to grant fresh authorization |

---

## 10. Phase 15 Incremental Authorization Readiness

Phase 14 is architected so Phase 15 can introduce Gmail mailbox access cleanly without breaking existing users or schemas:
- `GoogleAccountConnection.granted_scopes` already persists the exact canonical scope list approved by the user.
- `GoogleOAuthService` sets `include_granted_scopes=true` on authorization requests so future incremental scope requests preserve previously approved identity scopes.
- `GoogleTokenService.refresh_access_token()` provides an atomic, reusable server-side access-token provider for future `apps.gmail` API clients.
- No database drop or destructive migration is needed to add Gmail scopes in Phase 15.
