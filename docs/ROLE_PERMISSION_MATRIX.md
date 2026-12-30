# MailGenius AI — Role & Permission Matrix

**Authoritative Source:** `backend/apps/accounts/constants.py`, `backend/apps/accounts/permissions.py`, `backend/apps/analytics/permissions.py`, `backend/apps/ai_engine/permissions.py`, `backend/apps/billing/entitlement_rules.py`  
**Last Updated:** 2026-12-06

> **Security Rule:** Backend DRF permissions and `EntitlementService` checks are **always authoritative**. Frontend `ProtectedRoute` and sidebar navigation visibility improve UX only and are never relied upon as a security boundary.

---

## 1. Implemented User Roles

MailGenius AI is an AI-powered email productivity platform. The actual `User.role` choices implemented in `apps/accounts/constants.py` are:

| Role Value | Description | Default Assignment | Self-Assignable? |
|---|---|---|---|
| `individual` | Standard personal workspace user | Default on registration | Yes (default) |
| `professional` | Professional single-seat workspace user | Assigned by platform admin / plan lifecycle | No (blocked on profile/register serializers) |
| `team` | Team workspace member | Assigned by platform admin | No |
| `enterprise` | Enterprise workspace member | Assigned by platform admin | No |
| `admin` | Platform Administrator (plus Django `is_staff` / `is_superuser` flags) | Created via `createsuperuser` or promoted by existing admin | No (`create_user(role="admin")` raises `ValueError`) |

---

## 2. Feature & API Authorization Matrix

| Feature / Domain | Unauthenticated | Suspended / Unverified | `individual` / `professional` / `team` / `enterprise` | `admin` (`is_staff` / `is_superuser`) | Backend Enforcement Class |
|---|---|---|---|---|---|
| Public pages (`/`, `/features`, `/pricing`, `/health/`) | Allow | Allow | Allow | Allow | `AllowAny` |
| Auth entry (`/login`, `/register`, `/verify-email`, `/forgot-password`, `/reset-password`) | Allow | Verify/Reset only | Redirect to `/app` (UI) | Redirect to `/app` (UI) | `AllowAny` + auth throttles |
| Workspace Dashboard & Profile (`/app/dashboard`, `/app/profile*`, `/app/settings/*`) | Deny (`401`) | Deny (`401`/`403`) | Own records only | Own records only | `IsVerifiedActiveUser` |
| Email Compose, Drafts, Templates, History, Search | Deny (`401`) | Deny (`401`/`403`) | Own records only | Own records only | `IsVerifiedActiveUser` + `user=request.user` |
| Gemini AI Engine & Writing Tools (`/api/v1/ai/*`) | Deny (`401`) | Deny (`401`/`403`) | Own usage + plan feature/quota | Own usage + plan feature/quota | `CanUseAIEngine` + `EntitlementService` |
| AI Connection Test & Admin Config (`/api/v1/ai/test-connection/`) | Deny (`401`) | Deny (`401`/`403`) | Deny (`403`) | Allow | `CanViewAIAdminConfig` |
| Google OAuth & Gmail Inbox / Send | Deny (`401`) | Deny (`401`/`403`) | Own connected account + incremental scope + `gmail_integration` entitlement | Same | `IsVerifiedActiveUser` + `EntitlementService` |
| Resume AI, Document AI, Voice-to-Email | Deny (`401`) | Deny (`401`/`403`) | Own files + plan feature/count/storage entitlements | Same | `IsVerifiedActiveUser` + `EntitlementService` |
| Email Scheduling, Follow-ups, Automation | Deny (`401`) | Deny (`401`/`403`) | Own rules/jobs + plan feature/count entitlements | Same | `IsVerifiedActiveUser` + `EntitlementService` |
| User Analytics & CSV Export (`/api/v1/analytics/*`) | Deny (`401`) | Deny (`401`/`403`) | Own data (+ `analytics_export` for CSV) | Own data (+ `analytics_export`) | `IsVerifiedActiveUser` + `EntitlementService` |
| Subscriptions, Plans & Billing (`/app/billing`, `/app/plans`) | Deny (`401`) | Deny (`401`/`403`) | Own subscription, checkout & invoices | Own subscription, checkout & invoices | `IsVerifiedActiveUser` |
| Stripe Webhook (`/api/v1/billing/webhooks/stripe/`) | HMAC-SHA256 Verified | N/A | N/A | N/A | `AllowAny` + strict HMAC-SHA256 & replay check |
| Admin Dashboard Summary (`/api/v1/dashboard/admin-summary/`) | Deny (`401`) | Deny (`401`/`403`) | Deny (`403`) | Allow | `HasRequiredRole` (`allowed_roles=("admin",)`) |
| Platform Admin Console (`/admin/*`, `/api/v1/admin/*`) | Deny (`401`) | Deny (`401`/`403`) | Deny (`403`, UI shows Access Denied) | Allow (self-demote, self-suspend & last-admin guards enforced) | `IsPlatformAdmin` |

---

## 3. Plan-Driven Feature & Limit Entitlements (`apps.billing`)

When subscription plans are seeded (`python manage.py seed_subscription_plans`), `EntitlementService` enforces plan capabilities server-side across all modules:

- **Boolean Feature Flags (`403 feature_not_entitled`):** `ai_email_generation`, `ai_writing_tools`, `gmail_integration`, `resume_ai`, `document_ai`, `voice_to_email`, `email_scheduling`, `follow_ups`, `automation`, `analytics_export`.
- **Numeric Quotas (`429 plan_limit_exceeded`):** `ai_requests_per_day`, `ai_tokens_per_month`, `scheduled_emails_pending`, `active_followups`, `active_automations`, `automation_executions_per_day`, `resume_ai_resumes`, `document_ai_documents`, `storage_mb`.
- **Downgrade & Expiration Behavior:** Downgrading or expiring falls back safely to the Free plan entitlements without deleting user drafts, templates, resumes, documents, or history.
- **Suspended Account Override:** Any user with `suspended_at is not None` or `is_active=False` is immediately denied at `CookieJWTAuthentication`, `IsVerifiedActiveUser`, `HasRequiredRole`, `EntitlementService`, and frontend `ProtectedRoute`.
