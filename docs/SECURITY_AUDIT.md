# MailGenius AI — Security Audit & Hardening Report

**Phase:** Phase 20 Security Review  
**Date:** 2026-12-06  
**Scope:** Full-stack backend (`backend/`) and frontend (`src/`) security review across authentication, authorization, data isolation, input/output handling, file uploads, external integrations, billing webhooks, and deployment configuration.

---

## 1. Security Architecture Summary

| Control Domain | Implemented Defense | Verification Status |
|---|---|---|
| **Password Hashing** | Argon2id primary hasher (`Argon2PasswordHasher`) + timing-safe anti-enumeration dummy checks on login | `Implemented and tested` |
| **Session & Token Handling** | `HttpOnly`, `Secure` (prod), `SameSite=Lax` JWT cookies (`mg_access_token`, `mg_refresh_token`), refresh rotation + blacklist (`token_blacklist`), zero tokens in `localStorage`/`sessionStorage`, React Query cache purge on logout/401 | `Implemented and tested` |
| **CSRF & CORS** | Explicit allowlists (`CORS_ALLOWED_ORIGINS`, `CSRF_TRUSTED_ORIGINS` required in production), `X-CSRFToken` enforced on state-changing cookie requests | `Implemented and tested` |
| **Suspended Account Revocation** | Checked in login, `CookieJWTAuthentication`, `IsVerifiedActiveUser`, `HasRequiredRole`, `EntitlementService`, and frontend `ProtectedRoute` | `Implemented and tested` |
| **Role-Based Access Control (RBAC)** | Authoritative server-side permissions (`IsVerifiedActiveUser`, `HasRequiredRole`, `IsPlatformAdmin`, `CanViewAIAdminConfig`); role escalation blocked on profile/registration serializers; last-admin & self-suspension guards | `Implemented and tested` |
| **Object-Level Ownership Isolation** | Every user-owned model (`EmailDraft`, `EmailTemplate`, `EmailAttachment`, `GmailMessage`, `EmailSendAttempt`, `ResumeDocument`, `UploadedDocument`, `ScheduledEmail`, `FollowUpItem`, `AutomationRule`, `WorkspaceNotification`, `UserSubscription`, `BillingInvoice`) filters strictly by `user=request.user` | `Implemented and tested` (unit/code audit); `Implemented but not runtime-verified` (PostgreSQL tests) |
| **HTML & XSS Sanitization** | Dual-layer defense: server-side allowlist HTML sanitizer (`apps/emails/sanitizer.py`, `apps/gmail/sanitizer.py`) + client-side DOMPurify (`sanitizeEmailHtml`, `sanitizeGmailHtmlForDisplay`) on all 3 `dangerouslySetInnerHTML` sinks; `rel="noopener noreferrer"` enforced; remote tracking images blocked in Gmail viewer | `Implemented and tested` |
| **Private File Uploads** | Private UUID storage paths excluded from API serializers & admin; extension + MIME + magic-byte validation; double-extension blocking; EXIF strip & re-encode via Pillow (avatars); OOXML macro/XXE/ZIP-bomb blocking (DOCX/XLSX); owner-checked streaming with `X-Content-Type-Options: nosniff`; storage quota enforcement | `Implemented and tested` (pure-Python/Vitest); `Implemented but not runtime-verified` (Django/PostgreSQL) |
| **Google OAuth & Token Security** | HMAC-SHA256 single-use user-bound `state` with TTL & replay protection; Google ID token signature verification (`google-auth`); `Fernet`/`MultiFernet` fail-closed token encryption with rotation support; least-privilege incremental scopes (`openid email profile` → `gmail.readonly` → `gmail.send`) | `Implemented and tested` (pure-Python); `Pending external configuration` (live Google OAuth) |
| **Stripe Billing & Webhooks** | Constant-time HMAC-SHA256 signature verification (`Stripe-Signature`), replay timestamp tolerance (`300s`), webhook event deduplication (`PaymentWebhookEvent`), fail-closed when unconfigured, origin-allowlisted checkout redirect URLs | `Implemented and tested` (pure-Python) |
| **AI Prompt-Injection Containment** | `<user_input>` / `<context>` XML delimiter neutralization; Gemini has zero autonomous send/DB/privilege tool-calling ability; human review required before outbound sending (`auto_sent: false`); SHA-256 send-approval snapshot hash auto-revoked on rule edits | `Implemented and tested` |
| **Audit Logging & Secret Redaction** | Recursive metadata redaction across nested dicts/lists (`AdminPlatformService._redact_audit_metadata`), structured log redaction (`core/logging.py`), zero secrets in frontend `VITE_*` variables or production bundle | `Implemented and tested` |

---

## 2. Phase 20 Security Findings Resolved

1. **Billing Checkout Open Redirect (`apps/billing/services/subscription_service.py`):**
   - *Before:* `_validate_redirect_url` accepted arbitrary `http://` or `https://` URLs, allowing an attacker or crafted request to redirect post-checkout users to external phishing domains.
   - *Fix:* Implemented `validate_allowed_redirect_url()` in `apps/billing/entitlement_rules.py` allowing only configured `FRONTEND_URL` / `CORS_ALLOWED_ORIGINS` origins or safe root-relative paths (`/app/...`), rejecting external origins, protocol-relative URLs (`//evil.com`), `javascript:`, `data:`, and CRLF characters.
2. **Production Demo-Account & Offline Preview Hardening (`src/utils/env.js`, `src/context/AuthContext.jsx`, `src/pages/auth/LoginPage.jsx`):**
   - *Before:* Offline preview demo fallback could activate on network failures, and API base URL defaulted to `http://localhost:8000/api/v1` if `VITE_API_BASE_URL` was omitted.
   - *Fix:* In production builds, `getApiBaseUrl()` defaults to `/api/v1`, demo login UI is off by default (explicit opt-in only), and client-side offline preview bypass is **unconditionally disabled** in production.
3. **Suspended Account Access Gap (`apps/accounts/authentication.py`, `apps/accounts/permissions.py`, `src/components/auth/ProtectedRoute.jsx`):**
   - *Before:* Suspended users (`suspended_at != None`) were rejected on login, but existing unexpired access tokens were not checked against `suspended_at` in `CookieJWTAuthentication` or DRF permissions.
   - *Fix:* Enforced `suspended_at is None` in `CookieJWTAuthentication`, `IsVerifiedActiveUser`, `HasRequiredRole`, `EntitlementService`, and frontend `ProtectedRoute`.
4. **Centralized Plan & Storage Entitlement Bypass Prevention:**
   - *Before:* `EntitlementService` was wired into `AIUsageTracker` and Phase 18 limits, but direct upload/action endpoints (Resume, Document, Voice, Gmail OAuth/Sync/Send, Attachments, Analytics Export) did not consistently enforce feature/limit/storage caps.
   - *Fix:* Wired `enforce_feature_if_plans_seeded`, `enforce_limit_if_plans_seeded`, and `enforce_storage_if_plans_seeded` across all gated backend services and mapped `BillingError` globally in `core/exceptions.py`.
5. **Nested Audit Log Secret Leakage (`apps/analytics/services/admin_service.py`):**
   - *Before:* `_redact_audit_metadata` only checked top-level dictionary keys.
   - *Fix:* Made redaction recursive over nested dicts and lists using sensitive substring matching (`token`, `secret`, `password`, `authorization`, `cookie`, `api_key`, `private_key`, `refresh`).
6. **Production Settings Fail-Fast Checks (`backend/config/settings/production.py`):**
   - *Fix:* Added mandatory `CSRF_TRUSTED_ORIGINS`, `SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"`, and fail-fast Stripe secret validation when `PAYMENT_PROVIDER=stripe`.

---

## 3. Residual Risks & Operational Recommendations

- **Private S3 Object Storage:** Local `MEDIA_ROOT` disk must be replaced with private S3-compatible object storage before multi-replica or ephemeral-container production traffic.
- **MFA / Passkeys (Post-V1):** Password + verified email OTP + brute-force lockout is active; optional TOTP/WebAuthn MFA is recommended for Platform Admin accounts post-V1.
- **Google Restricted Scope Verification & CASA:** Required by Google before moving Gmail OAuth from Testing mode (100 allowlisted users) to public Production availability.
- **Dependency Patching:** Run `npm audit` and `pip-audit` regularly in CI against `package-lock.json` and `backend/requirements/*.txt`.
