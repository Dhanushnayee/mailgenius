# MailGenius AI — User Roles & Permissions Specification

**Status:** `[DOCUMENTED]` (Phase 01 Specification — Not Yet Implemented)  
**Access Control Model:** Role-Based Access Control (RBAC) combined with Ownership-Based Object Permissions (ABAC/owner checks) and Plan-Based Feature Entitlements.  
**Core Principle:** **Least Privilege** — deny by default unless explicitly permitted by role, ownership, active account status, and subscription entitlement.

---

## 1. Role Definitions (10 Roles)

| Code | Role Name | Scope | Inheritance / Notes |
|------|-----------|-------|---------------------|
| `guest` | Guest | Unauthenticated | Public marketing, legal, FAQ, contact form, registration/login/reset flows only. |
| `registered_user` | Registered User | Global (Unverified / Base) | Authenticated user prior to email verification or completing onboarding; restricted from Gmail OAuth, sending, and high-cost AI until email is verified. |
| `free_subscriber` | Free Subscriber | Personal | Verified user on the Free plan; full access to base quota-capped AI, workspace, and single/limited Gmail connection. |
| `pro_subscriber` | Pro Subscriber | Personal | Verified user on the Pro plan; expanded AI/token/document/automation quotas and multiple Gmail accounts. |
| `business_user` | Business User | Personal + Organization | Member of a Business-tier organization; can use shared org templates alongside private personal mailbox data. |
| `enterprise_member` | Enterprise Member | Personal + Organization | Member of an Enterprise-tier organization; subject to org-level policies and higher enterprise quotas. |
| `org_owner` | Organization Owner | Organization | Primary accountable owner of a Business/Enterprise organization; holds billing, plan changes, ownership transfer, and org deletion rights. |
| `org_admin` | Organization Administrator | Organization | Manages organization members, invites, shared templates, and aggregate org usage; **cannot** delete org, transfer ownership, or read members' private emails. |
| `support_admin` | Platform Support Administrator | Platform | Internal support operator; views aggregate dashboards, user metadata (non-content), status actions (suspend/unlock), and audit logs. **Cannot** read private emails or assign Super Admin roles. |
| `super_admin` | Super Administrator | Platform | Highest platform governance role; manages roles/permissions, plan definitions, system config, and support admins. Still bound by the **private email non-access policy** unless an authorized lawful workflow applies. |

> **Architectural Distinction:** Notice that subscription tiers (`free_subscriber`, `pro_subscriber`, `business_user`, `enterprise_member`) interact with RBAC cleanly by separating **System/Org Role** (`roles` + `organization_memberships`) from **Active Subscription Tier** (`subscriptions.plan_code`). The matrix below models all 10 conceptual roles required by the product specification.

---

## 2. Permission Legend

- **✓** — Allowed globally or within scope
- **Own** — Allowed **only** on records strictly owned by the authenticated user (`record.user_id == request.user.id`)
- **Org** — Allowed on records belonging to the user's active organization (`record.organization_id == active_org.id`)
- **Quota** — Allowed for own records, subject to active subscription plan limits
- **Meta** — Metadata/aggregates only (**never** private email bodies, Gmail messages, or uploaded file contents)
- **Read** — Read-only access
- **✗** — Explicitly denied (`401 Unauthorized` for Guest, `403 Forbidden` for authenticated roles)

---

## 3. Master Role-to-Permission Matrix

### 3.1 Authentication & Account Permissions

| Permission Key | Guest | Registered (Unverified) | Free | Pro | Business User | Enterprise Member | Org Owner | Org Admin | Support Admin | Super Admin |
|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| `auth.view_public_pages` | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| `auth.register` | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| `auth.login` | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| `auth.verify_email_otp` | ✗ | Own | Own | Own | Own | Own | Own | Own | Own | Own |
| `auth.reset_password` | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| `auth.manage_own_sessions` | ✗ | Own | Own | Own | Own | Own | Own | Own | Own | Own |
| `account.complete_onboarding` | ✗ | Own* | Own | Own | Own | Own | Own | Own | Own | Own |
| `account.edit_own_profile` | ✗ | Own | Own | Own | Own | Own | Own | Own | Own | Own |
| `account.export_own_data` | ✗ | ✗ | Own | Own | Own | Own | Own | Own | Own | Own |
| `account.delete_own_account` | ✗ | Own | Own | Own | Own | Own | Own† | Own | Own | ✗‡ |

*\*Requires verified email before activating full workspace. †Org Owner must transfer ownership or close the organization before deleting their account. ‡Super Admin account deletion requires another Super Admin to prevent platform lockout.*

### 3.2 AI Engine & Email Ownership Permissions

| Permission Key | Guest | Registered (Unverified) | Free | Pro | Business User | Enterprise Member | Org Owner | Org Admin | Support Admin | Super Admin |
|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| `ai.generate_email` | ✗ | ✗ | Quota | Quota | Quota | Quota | Quota | Quota | ✗* | ✗* |
| `ai.edit_email` | ✗ | ✗ | Quota | Quota | Quota | Quota | Quota | Quota | ✗* | ✗* |
| `ai.smart_reply` | ✗ | ✗ | Quota | Quota | Quota | Quota | Quota | Quota | ✗* | ✗* |
| `ai.translate_email` | ✗ | ✗ | Quota | Quota | Quota | Quota | Quota | Quota | ✗* | ✗* |
| `ai.summarize_email` | ✗ | ✗ | Quota | Quota | Quota | Quota | Quota | Quota | ✗* | ✗* |
| `ai.generate_subjects` | ✗ | ✗ | Quota | Quota | Quota | Quota | Quota | Quota | ✗* | ✗* |
| `ai.career_assistant` | ✗ | ✗ | Quota | Quota | Quota | Quota | Quota | Quota | ✗* | ✗* |
| `ai.voice_to_email` | ✗ | ✗ | Quota | Quota | Quota | Quota | Quota | Quota | ✗* | ✗* |
| `email.create_edit_draft` | ✗ | ✗ | Own | Own | Own | Own | Own | Own | ✗ | ✗ |
| `email.read_private_content` | ✗ | ✗ | Own | Own | Own | Own | Own | Own | **✗** | **✗** |
| `email.view_versions_history` | ✗ | ✗ | Own | Own | Own | Own | Own | Own | ✗ | ✗ |
| `email.delete_email` | ✗ | ✗ | Own | Own | Own | Own | Own | Own | ✗ | ✗ |
| `email.view_other_users_emails` | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | **✗** | **✗** | **✗** | **✗** |

*\*Platform admins use separate standard subscriber accounts if they want personal AI email workspace access; admin sessions remain scoped to governance.*

### 3.3 Gmail Account & Automation Permissions

| Permission Key | Guest | Registered (Unverified) | Free | Pro | Business User | Enterprise Member | Org Owner | Org Admin | Support Admin | Super Admin |
|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| `gmail.connect_account` | ✗ | ✗ | Quota | Quota | Quota | Quota | Quota | Quota | ✗ | ✗ |
| `gmail.disconnect_own_account` | ✗ | ✗ | Own | Own | Own | Own | Own | Own | ✗ | ✗ |
| `gmail.read_inbox_threads` | ✗ | ✗ | Own | Own | Own | Own | Own | Own | **✗** | **✗** |
| `gmail.manage_drafts` | ✗ | ✗ | Own | Own | Own | Own | Own | Own | ✗ | ✗ |
| `gmail.send_email` | ✗ | ✗ | Own | Own | Own | Own | Own | Own | ✗ | ✗ |
| `gmail.view_raw_oauth_tokens` | ✗ | ✗ | **✗** | **✗** | **✗** | **✗** | **✗** | **✗** | **✗** | **✗** |
| `automation.schedule_email` | ✗ | ✗ | Quota | Quota | Quota | Quota | Quota | Quota | ✗ | ✗ |
| `automation.edit_cancel_own` | ✗ | ✗ | Own | Own | Own | Own | Own | Own | ✗ | ✗ |
| `automation.manage_reminders` | ✗ | ✗ | Quota | Quota | Quota | Quota | Quota | Quota | ✗ | ✗ |
| `automation.manage_workflows` | ✗ | ✗ | Quota | Quota | Quota | Quota | Quota | Quota | ✗ | ✗ |
| `automation.view_execution_logs` | ✗ | ✗ | Own | Own | Own | Own | Own | Own | Meta | Meta |

> **Absolute Rule:** `gmail.view_raw_oauth_tokens` is denied to **every** role in the API and UI. Decrypted OAuth tokens exist transiently only in backend worker/API server memory during upstream Gmail API calls.

### 3.4 Document & Attachment Permissions

| Permission Key | Guest | Registered (Unverified) | Free | Pro | Business User | Enterprise Member | Org Owner | Org Admin | Support Admin | Super Admin |
|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| `document.upload` | ✗ | ✗ | Quota | Quota | Quota | Quota | Quota | Quota | ✗ | ✗ |
| `document.view_own_extraction` | ✗ | ✗ | Own | Own | Own | Own | Own | Own | **✗** | **✗** |
| `document.delete_own` | ✗ | ✗ | Own | Own | Own | Own | Own | Own | ✗ | ✗ |
| `document.view_other_users_docs` | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | **✗** | **✗** | **✗** | **✗** |
| `document.view_storage_metadata` | ✗ | ✗ | Own | Own | Own | Own | Org Meta | Org Meta | Meta | Meta |

### 3.5 Template Permissions

| Permission Key | Guest | Registered (Unverified) | Free | Pro | Business User | Enterprise Member | Org Owner | Org Admin | Support Admin | Super Admin |
|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| `template.view_system` | Read* | Read | Read | Read | Read | Read | Read | Read | Read | Read |
| `template.manage_system` | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✓ |
| `template.create_custom` | ✗ | ✗ | Quota | Quota | Quota | Quota | Quota | Quota | ✗ | ✗ |
| `template.edit_delete_custom` | ✗ | ✗ | Own | Own | Own | Own | Own | Own | ✗ | ✗ |
| `template.favorite` | ✗ | ✗ | Own | Own | Own | Own | Own | Own | ✗ | ✗ |
| `template.use_org_shared` | ✗ | ✗ | ✗ | ✗ | Org | Org | Org | Org | ✗ | ✗ |
| `template.manage_org_shared` | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | Org | Org | ✗ | ✗ |

*\*Public landing/features pages may showcase selected curated template titles/previews without user persistence.*

### 3.6 Subscription & Billing Permissions

| Permission Key | Guest | Registered (Unverified) | Free | Pro | Business User | Enterprise Member | Org Owner | Org Admin | Support Admin | Super Admin |
|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| `subscription.view_plans` | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| `subscription.view_own` | ✗ | Own | Own | Own | Read Org | Read Org | Org | Org | Meta | ✓ |
| `subscription.change_plan` | ✗ | ✗ | Own | Own | ✗ | ✗ | Org | ✗ | ✗ | Override |
| `billing.view_invoices` | ✗ | ✗ | Own | Own | ✗ | ✗ | Org | Read* | Meta | Meta |
| `billing.manage_payment_method` | ✗ | ✗ | Own | Own | ✗ | ✗ | Org | ✗ | ✗ | ✗ |
| `analytics.view_own_usage` | ✗ | ✗ | Own | Own | Own | Own | Own | Own | ✗ | ✗ |
| `analytics.view_org_usage` | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | Org Meta | Org Meta | Meta | Meta |

*\*Optional delegable billing-read permission configured by Org Owner.*

### 3.7 Organization Governance Permissions

| Permission Key | Guest | Registered | Free | Pro | Business User | Enterprise Member | Org Owner | Org Admin | Support Admin | Super Admin |
|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| `org.create` | ✗ | ✗ | ✓* | ✓* | ✓* | ✗ | ✓ | ✗ | ✗ | ✓ |
| `org.view_members` | ✗ | ✗ | ✗ | ✗ | Org Read | Org Read | Org | Org | Meta | Meta |
| `org.invite_remove_members` | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | Org | Org† | ✗ | ✗ |
| `org.assign_org_admin` | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | Org | ✗ | ✗ | ✗ |
| `org.update_settings` | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | Org | Org | ✗ | ✗ |
| `org.transfer_ownership` | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | Org | ✗ | ✗ | Assist |
| `org.delete` | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | Org | ✗ | ✗ | ✗ |

*\*Creates org when starting a Business/Enterprise upgrade flow. †Org Admin cannot remove the Org Owner or another Org Admin.*

### 3.8 Platform Administrative Permissions

| Permission Key | Guest–Org Admin | Support Admin | Super Admin |
|---|:---:|:---:|:---:|
| `admin.access_dashboard` | ✗ | ✓ | ✓ |
| `admin.list_search_users` | ✗ | Meta | Meta |
| `admin.update_user_status` (suspend/unlock) | ✗ | ✓* | ✓ |
| `admin.force_logout_user_sessions` | ✗ | ✓* | ✓ |
| `admin.view_aggregate_ai_usage` | ✗ | ✓ | ✓ |
| `admin.view_abuse_flags` | ✗ | ✓ | ✓ |
| `admin.override_user_quota` | ✗ | ✗ | ✓ |
| `admin.manage_roles_permissions` | ✗ | ✗ | ✓ |
| `admin.manage_plan_catalog` | ✗ | ✗ | ✓ |
| `admin.view_system_health` | ✗ | ✓ | ✓ |
| `admin.view_audit_logs` | ✗ | Read | Read |
| `admin.export_audit_logs` | ✗ | ✗ | ✓ |
| `admin.delete_audit_logs` | ✗ | **✗** | **✗** |

*\*Support Admin cannot suspend, unlock, or modify `support_admin` or `super_admin` accounts. Audit logs are strictly append-only (no UI/API deletion).*

---

## 4. Enforcement Layers

1. **Django REST Framework Authentication (`SimpleJWT`):** Verifies signature, expiry, token type (`access`), blacklist/revocation, and active user status (`is_active == True`, `status == 'active'`).
2. **Email Verification Guard (`IsEmailVerified`):** Blocks unverified `registered_user` accounts from AI, document, Gmail, and automation routes.
3. **RBAC Permission Classes (`HasPermission('key')`):** Maps endpoint actions to canonical permission keys backed by `roles` and `permissions` tables.
4. **Object-Level Ownership Guard (`IsOwnerOrDeny`):** Always scopes querysets with `.filter(user=request.user)` (returns `404` rather than `403` when appropriate to prevent ID enumeration).
5. **Organization Tenant Guard (`IsActiveOrgMember` / `IsOrgAdmin`):** Verifies membership status (`active`) for organization-scoped endpoints.
6. **Quota Entitlement Guard (`WithinPlanQuota`):** Validates monthly AI generation, token, storage, connected account, and scheduled email limits atomically before executing billable operations.
7. **Frontend Route Guards (UX Only):** Hide disallowed nav items and redirect unauthorized routes cleanly, never relied upon as a security boundary.
