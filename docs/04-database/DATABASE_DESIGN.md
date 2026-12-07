# MailGenius AI — Complete Database Architecture & Entity Inventory

**Status:** `[PARTIALLY IMPLEMENTED — UPDATED THROUGH PHASE 14]` *(Phases 03–14 implemented `accounts_*`, `emails_*`, `ai_engine_*`, and `integrations_*` PostgreSQL tables with forward migrations; remaining Phase 15–19 domain entities remain `[PLANNED]`)*  
**Target RDBMS:** PostgreSQL 15/16+ (Encoding: `UTF8`, Collation: `C.UTF-8`, Timezone: `UTC` via `DJANGO_TIME_ZONE`)  
**Cross-References:** [`ER_DIAGRAM.md`](./ER_DIAGRAM.md) | [`../PHASE_3_DATABASE_BACKEND.md`](../PHASE_3_DATABASE_BACKEND.md) | [`../PHASE_8_EMAIL_WORKSPACE.md`](../PHASE_8_EMAIL_WORKSPACE.md) | [`../PHASE_9_GEMINI_AI_ENGINE.md`](../PHASE_9_GEMINI_AI_ENGINE.md) | [`../PHASE_14_GOOGLE_OAUTH.md`](../PHASE_14_GOOGLE_OAUTH.md) | [`../01-product/USER_ROLES.md`](../01-product/USER_ROLES.md) | [`../06-security/SECURITY_ARCHITECTURE.md`](../06-security/SECURITY_ARCHITECTURE.md)

---

## 0. Current Implemented Schema vs. Planned Schema (Updated Through Phase 14)

> **Important Distinction:** Identity/profile/preferences/audit tables (`apps.accounts`), email workspace/template/version tables (`apps.emails`), AI engine/generation/improvement/intelligence tables (`apps.ai_engine`), and Google OAuth 2.0 integration tables (`apps.integrations`) are **implemented** with forward migrations. Remaining domain entities in Section 2 remain **`[PLANNED]`** for Phases 15–19.

### Implemented Tables (`accounts` + `emails` + `ai_engine` + `integrations` + Django Built-ins)

| Table Name | Status | App / Source | Primary Key | Key Columns / Notes |
|---|---|---|---|---|
| `accounts_user` | `[IMPLEMENTED]` | `apps.accounts.User` (`AUTH_USER_MODEL`) | `id UUID` (UUIDv4) | `email VARCHAR(255)` (unique + `uq_accounts_user_email_lower` + `ck_accounts_user_email_non_empty`), `password VARCHAR(128)` (Argon2id), `first_name`, `last_name`, `role`, `is_email_verified`, `is_active`, `is_staff`, `is_superuser`, lockout/deletion timestamps, `created_at`, `updated_at`. |
| `accounts_userprofile` / `accounts_userpreferences` / `accounts_accountauditlog` | `[IMPLEMENTED]` | `apps.accounts` (Phase 06) | `id UUID` | 1:1 user profiles (private avatar key, onboarding state, optimistic version), user writing/theme/notification preferences, and immutable account audit logs. |
| `emails_draft` | `[IMPLEMENTED — PHASE 08]` | `apps.emails.EmailDraft` | `id UUID` (UUIDv4) | `user_id UUID` FK (`accounts_user`), `from_email VARCHAR(254)`, `to_recipients JSONB`, `cc_recipients JSONB`, `bcc_recipients JSONB`, `subject VARCHAR(255)`, `body_html TEXT` (sanitized), `body_text TEXT`, `word_count INT`, `character_count INT`, `status VARCHAR(24)` (`draft\|ready\|archived`), `is_starred BOOLEAN`, `version INT`, `created_at TIMESTAMPTZ`, `updated_at TIMESTAMPTZ`. Indexes: `(user, -updated_at)`, `(user, status, -updated_at)`, `(user, is_starred, -updated_at)`. |
| `emails_attachment` | `[IMPLEMENTED — PHASE 08]` | `apps.emails.EmailAttachment` | `id UUID` (UUIDv4) | `draft_id UUID` FK (`emails_draft`, `CASCADE`), `user_id UUID` FK (`accounts_user`, `CASCADE`), `original_filename VARCHAR(255)`, `stored_filename VARCHAR(255)`, `storage_key VARCHAR(512)` (UNIQUE), `content_type VARCHAR(128)`, `file_size BIGINT` (CHECK > 0), `uploaded_at TIMESTAMPTZ`. Indexes: `(draft, uploaded_at)`, `(user, -uploaded_at)`. |
| `ai_engine_request` | `[IMPLEMENTED — PHASE 09]` | `apps.ai_engine.AIRequest` | `id UUID` (UUIDv4) | `user_id UUID` FK (`accounts_user`, `CASCADE`), `provider VARCHAR(32)`, `model VARCHAR(120)`, `feature VARCHAR(64)`, `request_status VARCHAR(32)` (CHECK valid enum), `prompt_name VARCHAR(120)`, `prompt_version VARCHAR(32)`, nullable `input_token_count`/`output_token_count`/`total_token_count INT`, `request_duration_ms INT`, `error_code VARCHAR(64)`, `created_at`, `completed_at`. Never stores API keys or raw prompts. |
| `ai_engine_usage` | `[IMPLEMENTED — PHASE 09]` | `apps.ai_engine.AIUsage` | `id UUID` (UUIDv4) | `user_id UUID` FK (`accounts_user`, `CASCADE`), `provider`, `model`, `feature`, `usage_date DATE`, `request_count`, `successful_request_count`, `failed_request_count`, nullable `input_tokens`/`output_tokens`/`total_tokens BIGINT`. Unique constraint: `uq_ai_usage_user_dim_date (user, provider, model, feature, usage_date)`. |
| `ai_engine_prompt_template` | `[IMPLEMENTED — PHASE 09]` | `apps.ai_engine.AIPromptTemplate` | `id UUID` (UUIDv4) | `name VARCHAR(120)`, `category VARCHAR(64)`, `version VARCHAR(32)`, `system_instruction TEXT`, `template_content TEXT`, `required_variables JSONB`, `is_active BOOLEAN`. Unique constraint: `uq_ai_prompt_name_version (name, version)`. |
| `accounts_user_groups`, `accounts_user_user_permissions` | `[IMPLEMENTED]` | Django `PermissionsMixin` M2M | `id BIGINT` | FK `user_id -> accounts_user(id)`, FK `group_id -> auth_group(id)`. |
| `auth_group`, `auth_group_permissions`, `auth_permission` | `[IMPLEMENTED]` | Django `django.contrib.auth` | `id INT/BIGINT` | Built-in Django group & permission tables supporting admin RBAC. |
| `django_admin_log`, `django_content_type`, `django_migrations`, `django_session` | `[IMPLEMENTED]` | Django built-ins | — | Standard Django admin, content-type, migration history, and session tables. |

### Migration History Snapshot

| App | Migration | Status | Summary |
|---|---|---|---|
| `accounts` | `0001_initial` .. `0005_phase14_google_audit_actions` | `[0001–0004 VERIFIED; 0005 CREATED — PHASE 14]` | Custom `User`, Phase 5 auth/OTP/reset tokens, Phase 6 profiles/preferences/audit logs, and Phase 14 Google OAuth `AuditAction` enum extension. |
| `emails` | `0001_initial`, `0002_phase13_templates_versions_history` | `[CREATED — PHASES 08 & 13]` | Creates `emails_draft`, `emails_attachment`, `emails_template`, `emails_template_variable`, `emails_draft_version`, and history metadata fields. Apply with `python manage.py migrate`. |
| `ai_engine` | `0001_initial` .. `0004_aiemailintelligencerecord` | `[CREATED — PHASES 09–12]` | Creates `ai_engine_request`, `ai_engine_usage`, `ai_engine_prompt_template`, `ai_engine_email_generation`, `ai_engine_writing_improvement`, and `ai_engine_intelligence_record`. Apply with `python manage.py migrate`. |
| `integrations` | `0001_initial` | `[CREATED — PHASE 14]` | Creates `integrations_google_account_connection` and `integrations_google_oauth_state` with UUID PKs, partial unique constraints, check constraints, and query indexes. Apply with `python manage.py migrate`. |
| `admin`, `auth`, `contenttypes`, `sessions`, `token_blacklist` | Built-in | `[VERIFIED]` | Standard Django + SimpleJWT blacklist tables. |

### Ownership & Phase 3–4 Extension Note

- **Password hashing (Phase 3 vs. planned):** Phase 3 uses Django's explicit `PASSWORD_HASHERS` (`PBKDF2PasswordHasher` default, `min_length=10`). Adding `argon2-cffi` (Argon2id) and extended `users` auth columns (`is_email_verified`, `email_verified_at`, `status`, `failed_login_attempts`, `locked_until`, `terms_accepted_*`, `deleted_at`) will happen via additive forward migrations in Phase 4+ without dropping `accounts_user`.
- **Ownership:** `accounts_user` rows represent individual accounts; privilege flags (`is_staff`, `is_superuser`) are rejected by `UserManager.create_user()` and managed only via `create_superuser()` or superuser-level Django Admin access.

---

## 1. Global Database Design Conventions

- **Primary Keys:** UUIDv4 (`UUID` native PostgreSQL type, `gen_random_uuid()` / Python `uuid4`) to prevent sequential ID enumeration in API URLs. *(Implemented in `core.models.UUIDModel`.)*
- **Timestamps:** All timestamps use `TIMESTAMPTZ` stored in UTC (`created_at`, `updated_at`). *(Implemented in `core.models.TimeStampedModel`.)*
- **Soft Delete:** User-authored records (`generated_emails`, `custom_templates`, `documents`) support nullable `deleted_at TIMESTAMPTZ` for safe deletion workflows, with permanent purge on confirmed deletion / retention expiry. *(Planned for Phase 7+.)*
- **Multilingual Support:** PostgreSQL `UTF8` cleanly stores Telugu (`తెలుగు`), Hindi (`हिन्दी`), English, Arabic, CJK, and emoji.
- **Sensitive Columns:** Passwords hashed via Django's hashing framework (Phase 3: PBKDF2-SHA256; planned upgrade to **Argon2id** via `argon2-cffi` in Phase 4). OTP codes stored as HMAC-SHA256 / Argon2 hashes. Gmail OAuth tokens stored as `MultiFernet` encrypted ciphertext (`TEXT` / `BYTEA`).
- **Privacy Separation:** `ai_usage_logs` and `audit_logs` never store raw email bodies, raw uploaded documents, passwords, OTPs, or OAuth tokens.

---

## 2. Complete Target Entity Inventory (28 Logical Entities + Join Tables — `[PLANNED]` Except Foundational `accounts_user`)

Every entity listed in Section 10 is documented with all **10 required attributes**:
*(1) Purpose, (2) Proposed Fields, (3) Data Types, (4) Primary Key, (5) Foreign Keys, (6) Unique Constraints, (7) Indexes, (8) Relationships, (9) Ownership Rules, (10) Data Retention.*

---

### Domain 1: Identity, Organizations & RBAC

#### 1. `users`
1. **Purpose:** Core authentication identity and account status record.
2. **Fields & 3. Types:** `id UUID`, `email VARCHAR(255)`, `password_hash VARCHAR(255)`, `is_email_verified BOOLEAN`, `email_verified_at TIMESTAMPTZ`, `status VARCHAR(32)` (`pending_verification`|`active`|`suspended`|`locked`|`deleted`), `is_staff BOOLEAN`, `is_active BOOLEAN`, `failed_login_attempts SMALLINT`, `locked_until TIMESTAMPTZ`, `last_login_at TIMESTAMPTZ`, `terms_accepted_version VARCHAR(32)`, `terms_accepted_at TIMESTAMPTZ`, `created_at TIMESTAMPTZ`, `updated_at TIMESTAMPTZ`, `deleted_at TIMESTAMPTZ`.
4. **PK:** `id`.
5. **FKs:** None.
6. **Unique Constraints:** `LOWER(email)` unique index (`uq_users_email_lower`).
7. **Indexes:** `idx_users_status`, `idx_users_created_at DESC`, `idx_users_verified`.
8. **Relationships:** 1:1 `profiles`; 1:N `organization_memberships`, `authentication_sessions`, `otp_records`, `connected_accounts`, `generated_emails`, `documents`, `scheduled_emails`, `notifications`, `ai_usage_logs`; M:N `roles` via `user_roles`.
9. **Ownership Rules:** Self-readable/limited self-editable; status transitions restricted to `support_admin`/`super_admin` (audited).
10. **Retention:** Active while account exists; purged or anonymized on confirmed account deletion (retaining anonymized ID reference only where legal billing/audit rules require).

#### 2. `profiles`
1. **Purpose:** Personal details, onboarding state, default writing/theme preferences, and email signature.
2. **Fields & 3. Types:** `id UUID`, `user_id UUID`, `full_name VARCHAR(150)`, `display_name VARCHAR(100)`, `avatar_storage_key VARCHAR(512)`, `professional_category VARCHAR(64)`, `job_title VARCHAR(120)`, `company_or_institution VARCHAR(150)`, `timezone VARCHAR(64)` (IANA default `UTC`), `preferred_language VARCHAR(16)` (default `en`), `default_tone VARCHAR(32)` (default `professional`), `default_length VARCHAR(16)` (default `medium`), `writing_preferences JSONB`, `default_signature_html TEXT`, `default_signature_text TEXT`, `auto_append_signature BOOLEAN`, `theme_preference VARCHAR(16)` (`light`|`dark`|`system`), `notification_preferences JSONB`, `onboarding_step SMALLINT`, `onboarding_completed_at TIMESTAMPTZ`, `created_at TIMESTAMPTZ`, `updated_at TIMESTAMPTZ`.
4. **PK:** `id`.
5. **FKs:** `user_id -> users.id (ON DELETE CASCADE)`.
6. **Unique Constraints:** `UNIQUE(user_id)`.
7. **Indexes:** `idx_profiles_category`, `idx_profiles_language`.
8. **Relationships:** 1:1 with `users`.
9. **Ownership Rules:** Strictly owned by `user_id`; admins see minimal non-private metadata (`full_name`, `professional_category`).
10. **Retention:** Deleted with parent `users` record; avatar removed from S3.

#### 3. `organizations`
1. **Purpose:** Multi-seat Business / Enterprise workspace grouping members, shared templates, and org subscriptions.
2. **Fields & 3. Types:** `id UUID`, `name VARCHAR(160)`, `slug VARCHAR(120)`, `owner_user_id UUID`, `status VARCHAR(32)` (`active`|`suspended`|`closed`), `default_language VARCHAR(16)`, `settings JSONB`, `created_at TIMESTAMPTZ`, `updated_at TIMESTAMPTZ`.
4. **PK:** `id`.
5. **FKs:** `owner_user_id -> users.id (ON DELETE RESTRICT)` (forces ownership transfer before owner deletion).
6. **Unique Constraints:** `UNIQUE(slug)`.
7. **Indexes:** `idx_orgs_owner`, `idx_orgs_status`.
8. **Relationships:** 1:N `organization_memberships`, `custom_templates` (org-shared), `subscriptions`.
9. **Ownership Rules:** Owned by `owner_user_id`; administered by `org_owner` / `org_admin`.
10. **Retention:** Retained while active; closed org records archived/purged after legal retention window.

#### 4. `organization_memberships`
1. **Purpose:** Links users to organizations with scoped role (`org_owner`, `org_admin`, `business_user`, `enterprise_member`) and invitation status.
2. **Fields & 3. Types:** `id UUID`, `organization_id UUID`, `user_id UUID`, `role_id UUID`, `invited_by_user_id UUID`, `invite_email VARCHAR(255)`, `status VARCHAR(32)` (`invited`|`active`|`suspended`|`removed`), `joined_at TIMESTAMPTZ`, `created_at TIMESTAMPTZ`, `updated_at TIMESTAMPTZ`.
4. **PK:** `id`.
5. **FKs:** `organization_id -> organizations.id (CASCADE)`, `user_id -> users.id (CASCADE, nullable while pending invite)`, `role_id -> roles.id (RESTRICT)`, `invited_by_user_id -> users.id (SET NULL)`.
6. **Unique Constraints:** `UNIQUE(organization_id, user_id)` where `user_id IS NOT NULL`; partial unique `(organization_id, LOWER(invite_email))` for `status='invited'`.
7. **Indexes:** `idx_org_mem_user`, `idx_org_mem_org_status`.
8. **Relationships:** N:1 `organizations`, `users`, `roles`.
9. **Ownership Rules:** Managed by `org_owner` / `org_admin`; users may view and leave their own membership (except sole `org_owner`).
10. **Retention:** Pending invites auto-expire after 14 days; removed memberships purged on org/user deletion.

#### 5. `roles`
1. **Purpose:** Canonical RBAC role definitions (matching the 10 roles in `USER_ROLES.md`).
2. **Fields & 3. Types:** `id UUID`, `code VARCHAR(64)`, `name VARCHAR(100)`, `scope VARCHAR(24)` (`platform`|`organization`|`personal`), `description TEXT`, `is_system BOOLEAN`, `created_at TIMESTAMPTZ`, `updated_at TIMESTAMPTZ`.
4. **PK:** `id`.
5. **FKs:** None.
6. **Unique Constraints:** `UNIQUE(code)`.
7. **Indexes:** `idx_roles_scope`.
8. **Relationships:** M:N `permissions` via join table `role_permissions(role_id, permission_id)`; M:N `users` via join table `user_roles(user_id, role_id, assigned_by, created_at)`.
9. **Ownership Rules:** System-seeded; editable only by `super_admin`.
10. **Retention:** Permanent system reference data (`is_system=true` cannot be deleted).

#### 6. `permissions`
1. **Purpose:** Granular permission keys (e.g., `ai.generate_email`, `gmail.send_email`, `admin.view_audit_logs`).
2. **Fields & 3. Types:** `id UUID`, `key VARCHAR(100)`, `module VARCHAR(64)`, `description TEXT`, `is_privileged BOOLEAN`, `created_at TIMESTAMPTZ`.
4. **PK:** `id`.
5. **FKs:** None.
6. **Unique Constraints:** `UNIQUE(key)`.
7. **Indexes:** `idx_permissions_module`.
8. **Relationships:** M:N `roles` via `role_permissions`.
9. **Ownership Rules:** System-managed; read-only for `support_admin`, assignable by `super_admin`.
10. **Retention:** Permanent reference catalog.

#### 7. `otp_records`
1. **Purpose:** Short-lived, hashed one-time passcodes for email verification and password reset (separate from Gmail OAuth).
2. **Fields & 3. Types:** `id UUID`, `user_id UUID`, `email VARCHAR(255)`, `purpose VARCHAR(32)` (`email_verification`|`password_reset`|`security_confirm`), `code_hash VARCHAR(255)`, `attempt_count SMALLINT`, `max_attempts SMALLINT` (default `5`), `expires_at TIMESTAMPTZ`, `consumed_at TIMESTAMPTZ`, `invalidated_at TIMESTAMPTZ`, `request_ip INET`, `created_at TIMESTAMPTZ`.
4. **PK:** `id`.
5. **FKs:** `user_id -> users.id (CASCADE)`.
6. **Unique Constraints:** None (previous active OTPs invalidated when a new OTP is issued).
7. **Indexes:** `idx_otp_user_purpose_active (user_id, purpose, expires_at)`, `idx_otp_expires_at`.
8. **Relationships:** N:1 `users`.
9. **Ownership Rules:** Internal auth service only; **never** exposed via API.
10. **Retention:** TTL 10 minutes; Celery cleanup task hard-deletes expired/consumed records after 24 hours.

#### 8. `authentication_sessions`
1. **Purpose:** Tracks active refresh-token families, devices, and revocation status for session management & reuse detection.
2. **Fields & 3. Types:** `id UUID`, `user_id UUID`, `refresh_jti VARCHAR(128)`, `token_family_id UUID`, `user_agent VARCHAR(512)`, `device_label VARCHAR(120)`, `ip_address INET`, `expires_at TIMESTAMPTZ`, `last_used_at TIMESTAMPTZ`, `revoked_at TIMESTAMPTZ`, `revoke_reason VARCHAR(64)`, `created_at TIMESTAMPTZ`.
4. **PK:** `id`.
5. **FKs:** `user_id -> users.id (CASCADE)`.
6. **Unique Constraints:** `UNIQUE(refresh_jti)`.
7. **Indexes:** `idx_sessions_user_active (user_id, revoked_at)`, `idx_sessions_family`, `idx_sessions_expires`.
8. **Relationships:** N:1 `users`.
9. **Ownership Rules:** Owned by `user_id` (displayed in `/app/account/security` without exposing raw token/JTI); admins may force-revoke on compromised accounts.
10. **Retention:** Expired/revoked rows pruned after 30 days (security events preserved in `audit_logs`).

---

### Domain 2: Gmail Integration & Encrypted Vault

#### 9. `connected_accounts`
1. **Purpose:** Represents a user's linked external email account (Google Gmail), status, scopes, and per-account preferences.
2. **Fields & 3. Types:** `id UUID`, `user_id UUID`, `provider VARCHAR(32)` (default `google_gmail`), `provider_account_id VARCHAR(255)` (Google `sub`), `email_address VARCHAR(255)`, `display_name VARCHAR(150)`, `avatar_url VARCHAR(512)`, `granted_scopes TEXT[]`, `is_primary BOOLEAN`, `status VARCHAR(32)` (`active`|`requires_reconnect`|`revoked`|`disconnected`|`error`), `last_synced_at TIMESTAMPTZ`, `last_error_code VARCHAR(64)`, `settings JSONB` (confirm-before-send, block remote images, signature override), `created_at TIMESTAMPTZ`, `updated_at TIMESTAMPTZ`.
4. **PK:** `id`.
5. **FKs:** `user_id -> users.id (CASCADE)`.
6. **Unique Constraints:** `UNIQUE(user_id, provider, email_address)` (prevents duplicate link by same user); partial unique index ensuring at most one `is_primary = true` per active `user_id`.
7. **Indexes:** `idx_conn_user_status (user_id, status)`.
8. **Relationships:** N:1 `users`; 1:1 `oauth_credentials`; 1:N `scheduled_emails`, `email_operation_logs`.
9. **Ownership Rules:** Strictly owned by `user_id`.
10. **Retention:** Disconnected accounts immediately drop `oauth_credentials`; metadata removed on account deletion or disconnect cleanup.

#### 10. `oauth_credentials`
1. **Purpose:** Isolated vault table storing **encrypted** OAuth access and refresh tokens for `connected_accounts`.
2. **Fields & 3. Types:** `id UUID`, `connected_account_id UUID`, `access_token_encrypted TEXT`, `refresh_token_encrypted TEXT`, `token_type VARCHAR(32)`, `expires_at TIMESTAMPTZ`, `encryption_key_version VARCHAR(32)`, `last_refreshed_at TIMESTAMPTZ`, `created_at TIMESTAMPTZ`, `updated_at TIMESTAMPTZ`.
4. **PK:** `id`.
5. **FKs:** `connected_account_id -> connected_accounts.id (CASCADE)`.
6. **Unique Constraints:** `UNIQUE(connected_account_id)`.
7. **Indexes:** `idx_oauth_expires_at`.
8. **Relationships:** 1:1 `connected_accounts`.
9. **Ownership Rules:** **Zero API/UI readability by any role** (including owners and Super Admins). Accessed strictly inside `apps.gmail_integration.services.credentials`.
10. **Retention:** Hard-deleted immediately upon Gmail disconnect, revocation, or account deletion.

---

### Domain 3: Emails, Versions, History & Attachments

#### 11. `generated_emails`
1. **Purpose:** Central workspace email entity covering AI-generated drafts, edited drafts, template-instantiated emails, and sent records.
2. **Fields & 3. Types:** `id UUID`, `user_id UUID`, `connected_account_id UUID`, `source_module VARCHAR(32)` (`generator`|`editor`|`smart_reply`|`translator`|`career`|`document`|`voice`|`template`|`manual`), `status VARCHAR(32)` (`generated`|`draft`|`gmail_draft`|`scheduled`|`sent`|`failed`|`archived`), `to_recipients JSONB` (`string[]`), `cc_recipients JSONB`, `bcc_recipients JSONB`, `subject VARCHAR(255)`, `body_text TEXT`, `body_html TEXT`, `editor_mode VARCHAR(16)` (`rich`|`plain`), `tone VARCHAR(32)`, `length VARCHAR(16)`, `language VARCHAR(16)`, `current_version_number INTEGER`, `external_gmail_draft_id VARCHAR(255)`, `external_gmail_message_id VARCHAR(255)`, `external_gmail_thread_id VARCHAR(255)`, `source_template_id UUID`, `source_document_id UUID`, `tags TEXT[]`, `sent_at TIMESTAMPTZ`, `created_at TIMESTAMPTZ`, `updated_at TIMESTAMPTZ`, `deleted_at TIMESTAMPTZ`.
4. **PK:** `id`.
5. **FKs:** `user_id -> users.id (CASCADE)`, `connected_account_id -> connected_accounts.id (SET NULL)`, `source_document_id -> documents.id (SET NULL)`.
6. **Unique Constraints:** None (partial index on `external_gmail_draft_id` per `connected_account_id` where not null).
7. **Indexes:** `idx_emails_user_created (user_id, created_at DESC)`, `idx_emails_user_status (user_id, status)`, GIN index on `tags` and optional full-text `tsvector` on `(subject, body_text)`.
8. **Relationships:** N:1 `users`, `connected_accounts`, `documents`; 1:N `email_versions`, `email_history`, `attachments`, `scheduled_emails`, `email_operation_logs`.
9. **Ownership Rules:** Strictly owned by `user_id`. **Never** readable by admins or org admins.
10. **Retention:** User-managed; soft-deleted emails purged after 30 days (or immediately on permanent delete / account deletion).

#### 12. `email_versions`
1. **Purpose:** Immutable revision snapshots enabling history comparison, audit of AI edits, pre-send capture, and non-destructive restore.
2. **Fields & 3. Types:** `id UUID`, `email_id UUID`, `user_id UUID`, `version_number INTEGER`, `change_source VARCHAR(32)` (`initial`|`manual_save`|`ai_generate`|`ai_edit`|`ai_translate`|`restore`|`pre_send`), `change_note VARCHAR(255)`, `subject VARCHAR(255)`, `body_text TEXT`, `body_html TEXT`, `metadata JSONB` (e.g., operation code, word count), `created_at TIMESTAMPTZ`.
4. **PK:** `id`.
5. **FKs:** `email_id -> generated_emails.id (CASCADE)`, `user_id -> users.id (CASCADE)`.
6. **Unique Constraints:** `UNIQUE(email_id, version_number)`.
7. **Indexes:** `idx_versions_email_num (email_id, version_number DESC)`.
8. **Relationships:** N:1 `generated_emails`, `users`.
9. **Ownership Rules:** Strictly owned by `user_id`; immutable (`UPDATE` disallowed at service layer).
10. **Retention:** Cascade-deleted when parent `generated_emails` is permanently purged.

#### 13. `email_history`
1. **Purpose:** Lightweight user activity timeline tracking lifecycle actions on emails (created, regenerated, edited, exported, copied, saved to Gmail, sent, restored).
2. **Fields & 3. Types:** `id UUID`, `user_id UUID`, `email_id UUID`, `event_type VARCHAR(48)`, `summary VARCHAR(255)` (metadata only; no full body duplication), `metadata JSONB`, `created_at TIMESTAMPTZ`.
4. **PK:** `id`.
5. **FKs:** `user_id -> users.id (CASCADE)`, `email_id -> generated_emails.id (SET NULL)`.
6. **Unique Constraints:** None.
7. **Indexes:** `idx_history_user_created (user_id, created_at DESC)`, `idx_history_email`.
8. **Relationships:** N:1 `users`, `generated_emails`.
9. **Ownership Rules:** Strictly owned by `user_id`.
10. **Retention:** Retained 12–24 months or until user account deletion.

#### 14. `attachments`
1. **Purpose:** File attachments linked to workspace/scheduled emails stored in private S3-compatible storage.
2. **Fields & 3. Types:** `id UUID`, `user_id UUID`, `email_id UUID`, `original_filename VARCHAR(255)`, `sanitized_filename VARCHAR(255)`, `mime_type VARCHAR(128)`, `size_bytes BIGINT`, `sha256_checksum VARCHAR(64)`, `storage_key VARCHAR(512)`, `scan_status VARCHAR(24)` (`pending`|`clean`|`rejected`), `created_at TIMESTAMPTZ`.
4. **PK:** `id`.
5. **FKs:** `user_id -> users.id (CASCADE)`, `email_id -> generated_emails.id (CASCADE, nullable before link)`.
6. **Unique Constraints:** `UNIQUE(storage_key)`.
7. **Indexes:** `idx_att_user`, `idx_att_email`.
8. **Relationships:** N:1 `users`, `generated_emails`.
9. **Ownership Rules:** Strictly owned by `user_id`; downloads served via short-lived signed URLs or authenticated backend stream.
10. **Retention:** Orphan unlinked uploads purged after 24 hours; linked attachments deleted when email/account is purged.

---

### Domain 4: Templates & Favorites

#### 15. `templates`
1. **Purpose:** Curated, system-seeded reusable email templates across all 14 mandatory categories.
2. **Fields & 3. Types:** `id UUID`, `slug VARCHAR(120)`, `title VARCHAR(160)`, `category VARCHAR(64)` (1 of 14 categories), `description TEXT`, `tone VARCHAR(32)`, `language VARCHAR(16)`, `subject_template VARCHAR(255)`, `body_template_text TEXT`, `body_template_html TEXT`, `placeholders JSONB` (`[{name, label, required, example}]`), `tags TEXT[]`, `target_personas TEXT[]`, `usage_count INTEGER`, `is_published BOOLEAN`, `created_at TIMESTAMPTZ`, `updated_at TIMESTAMPTZ`.
4. **PK:** `id`.
5. **FKs:** None.
6. **Unique Constraints:** `UNIQUE(slug)`.
7. **Indexes:** `idx_tpl_category_pub (category, is_published)`, `idx_tpl_language`, GIN `idx_tpl_tags`.
8. **Relationships:** 1:N `favorites`.
9. **Ownership Rules:** Global system library; readable by verified users (selected previews public), editable only by `super_admin`.
10. **Retention:** Permanent curated catalog (unpublished rather than hard-deleted if deprecated).

#### 16. `custom_templates`
1. **Purpose:** User-owned personal templates and organization-shared team templates.
2. **Fields & 3. Types:** `id UUID`, `user_id UUID`, `organization_id UUID` (nullable; set when org-shared), `title VARCHAR(160)`, `category VARCHAR(64)`, `description TEXT`, `tone VARCHAR(32)`, `language VARCHAR(16)`, `subject_template VARCHAR(255)`, `body_template_text TEXT`, `body_template_html TEXT`, `placeholders JSONB`, `tags TEXT[]`, `usage_count INTEGER`, `visibility VARCHAR(16)` (`private`|`organization`), `created_at TIMESTAMPTZ`, `updated_at TIMESTAMPTZ`, `deleted_at TIMESTAMPTZ`.
4. **PK:** `id`.
5. **FKs:** `user_id -> users.id (CASCADE)`, `organization_id -> organizations.id (CASCADE, nullable)`.
6. **Unique Constraints:** None.
7. **Indexes:** `idx_ctpl_user`, `idx_ctpl_org_vis (organization_id, visibility)`, `idx_ctpl_category`.
8. **Relationships:** N:1 `users`, `organizations`; 1:N `favorites`.
9. **Ownership Rules:** Private templates strictly accessible by `user_id`; org-shared templates usable by active org members and editable by `org_owner`/`org_admin`.
10. **Retention:** Deleted with owner/org or upon user deletion.

#### 17. `favorites`
1. **Purpose:** Bookmarks linking a user to favorite system or custom templates.
2. **Fields & 3. Types:** `id UUID`, `user_id UUID`, `template_id UUID` (nullable), `custom_template_id UUID` (nullable), `created_at TIMESTAMPTZ`.
4. **PK:** `id`.
5. **FKs:** `user_id -> users.id (CASCADE)`, `template_id -> templates.id (CASCADE)`, `custom_template_id -> custom_templates.id (CASCADE)`.
6. **Unique Constraints:** CHECK constraint `(template_id IS NOT NULL) <> (custom_template_id IS NOT NULL)`; partial uniques `(user_id, template_id)` and `(user_id, custom_template_id)`.
7. **Indexes:** `idx_fav_user`.
8. **Relationships:** N:1 `users`, `templates` / `custom_templates`.
9. **Ownership Rules:** Strictly owned by `user_id`.
10. **Retention:** Cascade-deleted on user or template removal.

---

### Domain 5: Documents & Extraction

#### 18. `documents`
1. **Purpose:** Uploaded user source files (resumes, PDFs, DOCX, TXT) used for analysis and personalized email generation.
2. **Fields & 3. Types:** `id UUID`, `user_id UUID`, `document_type VARCHAR(32)` (`resume`|`job_description`|`brief`|`general`), `original_filename VARCHAR(255)`, `sanitized_filename VARCHAR(255)`, `detected_mime_type VARCHAR(128)`, `file_extension VARCHAR(16)`, `size_bytes BIGINT`, `sha256_checksum VARCHAR(64)`, `storage_key VARCHAR(512)`, `extraction_status VARCHAR(24)` (`pending`|`processing`|`ready`|`failed`), `error_code VARCHAR(64)`, `page_count SMALLINT`, `created_at TIMESTAMPTZ`, `updated_at TIMESTAMPTZ`, `deleted_at TIMESTAMPTZ`.
4. **PK:** `id`.
5. **FKs:** `user_id -> users.id (CASCADE)`.
6. **Unique Constraints:** `UNIQUE(storage_key)`.
7. **Indexes:** `idx_docs_user_created (user_id, created_at DESC)`, `idx_docs_status`.
8. **Relationships:** N:1 `users`; 1:1 `document_extractions`; 1:N `generated_emails`.
9. **Ownership Rules:** Strictly owned by `user_id`. Never readable by admins or other org members.
10. **Retention:** User-deletable immediately (triggers synchronous/async S3 `DeleteObject`); fully purged on account deletion.

#### 19. `document_extractions`
1. **Purpose:** Extracted raw plain text and optional structured resume JSON associated with an uploaded document.
2. **Fields & 3. Types:** `id UUID`, `document_id UUID`, `user_id UUID`, `extracted_text TEXT`, `char_count INTEGER`, `word_count INTEGER`, `detected_language VARCHAR(16)`, `structured_data JSONB` (for resumes: `education`, `skills`, `experience`, `projects`, `certifications`), `extractor_version VARCHAR(32)`, `user_edited_at TIMESTAMPTZ`, `created_at TIMESTAMPTZ`, `updated_at TIMESTAMPTZ`.
4. **PK:** `id`.
5. **FKs:** `document_id -> documents.id (CASCADE)`, `user_id -> users.id (CASCADE)`.
6. **Unique Constraints:** `UNIQUE(document_id)`.
7. **Indexes:** `idx_docext_user`.
8. **Relationships:** 1:1 `documents`; N:1 `users`.
9. **Ownership Rules:** Strictly owned by `user_id`.
10. **Retention:** Cascade-deleted immediately when parent `documents` record is deleted.

---

### Domain 6: Automation & Execution Logs

#### 20. `scheduled_emails`
1. **Purpose:** Queue of explicitly user-authorized future email sends with timezone metadata and duplicate-send prevention.
2. **Fields & 3. Types:** `id UUID`, `user_id UUID`, `email_id UUID`, `connected_account_id UUID`, `send_at_utc TIMESTAMPTZ`, `original_timezone VARCHAR(64)`, `status VARCHAR(24)` (`scheduled`|`queued`|`sending`|`sent`|`canceled`|`failed`), `idempotency_key VARCHAR(128)`, `attempt_count SMALLINT`, `max_attempts SMALLINT` (default `3`), `next_retry_at TIMESTAMPTZ`, `last_error_code VARCHAR(64)`, `celery_task_id VARCHAR(128)`, `user_confirmed_at TIMESTAMPTZ`, `canceled_at TIMESTAMPTZ`, `sent_at TIMESTAMPTZ`, `created_at TIMESTAMPTZ`, `updated_at TIMESTAMPTZ`.
4. **PK:** `id`.
5. **FKs:** `user_id -> users.id (CASCADE)`, `email_id -> generated_emails.id (RESTRICT/CASCADE)`, `connected_account_id -> connected_accounts.id (RESTRICT)`.
6. **Unique Constraints:** `UNIQUE(idempotency_key)`.
7. **Indexes:** `idx_sched_due (status, send_at_utc)` (critical for Celery Beat `SKIP LOCKED` poll), `idx_sched_user_status (user_id, status)`.
8. **Relationships:** N:1 `users`, `generated_emails`, `connected_accounts`; 1:N `automation_executions`.
9. **Ownership Rules:** Strictly owned by `user_id`; editable/cancelable only while `status='scheduled'`.
10. **Retention:** History retained 12 months or until user account deletion.

#### 21. `automation_workflows`
1. **Purpose:** Reusable user-configured automation definitions & follow-up reminder rules.
2. **Fields & 3. Types:** `id UUID`, `user_id UUID`, `name VARCHAR(140)`, `workflow_type VARCHAR(32)` (`follow_up_reminder`|`template_schedule`|`draft_prep`), `is_active BOOLEAN`, `trigger_config JSONB` (e.g., `delay_days`, `business_days_only`), `action_config JSONB` (`template_id`, `connected_account_id`, `auto_prepare_draft`, `notify_channels`), `requires_explicit_send BOOLEAN` (default `true`), `last_triggered_at TIMESTAMPTZ`, `created_at TIMESTAMPTZ`, `updated_at TIMESTAMPTZ`.
4. **PK:** `id`.
5. **FKs:** `user_id -> users.id (CASCADE)`.
6. **Unique Constraints:** None.
7. **Indexes:** `idx_wf_user_active (user_id, is_active)`.
8. **Relationships:** N:1 `users`; 1:N `automation_executions`.
9. **Ownership Rules:** Strictly owned by `user_id`.
10. **Retention:** Deleted by user or on account deletion.

#### 22. `automation_executions`
1. **Purpose:** Immutable per-attempt execution log for scheduled sends, reminders, and workflows.
2. **Fields & 3. Types:** `id UUID`, `user_id UUID`, `scheduled_email_id UUID` (nullable), `workflow_id UUID` (nullable), `attempt_number SMALLINT`, `status VARCHAR(24)` (`started`|`succeeded`|`retrying`|`failed`|`canceled`), `external_gmail_message_id VARCHAR(255)`, `error_code VARCHAR(64)`, `error_message_safe VARCHAR(255)`, `started_at TIMESTAMPTZ`, `finished_at TIMESTAMPTZ`, `duration_ms INTEGER`, `created_at TIMESTAMPTZ`.
4. **PK:** `id`.
5. **FKs:** `user_id -> users.id (CASCADE)`, `scheduled_email_id -> scheduled_emails.id (SET NULL)`, `workflow_id -> automation_workflows.id (SET NULL)`.
6. **Unique Constraints:** None.
7. **Indexes:** `idx_autoexec_user_created (user_id, created_at DESC)`, `idx_autoexec_sched`.
8. **Relationships:** N:1 `users`, `scheduled_emails`, `automation_workflows`.
9. **Ownership Rules:** Full view for `user_id`; sanitized metadata/counts for platform admins.
10. **Retention:** Retained 12 months for troubleshooting & reliability audits.

#### 23. `email_operation_logs`
1. **Purpose:** Records every Gmail API write/send operation with idempotency tracking and verified API outcome.
2. **Fields & 3. Types:** `id UUID`, `user_id UUID`, `connected_account_id UUID`, `email_id UUID`, `operation_type VARCHAR(32)` (`draft_create`|`draft_update`|`draft_delete`|`message_send`|`thread_sync`), `idempotency_key VARCHAR(128)`, `status VARCHAR(24)` (`pending`|`succeeded`|`failed`), `http_status SMALLINT`, `external_gmail_id VARCHAR(255)`, `external_thread_id VARCHAR(255)`, `recipient_count SMALLINT`, `error_code VARCHAR(64)`, `created_at TIMESTAMPTZ`, `completed_at TIMESTAMPTZ`.
4. **PK:** `id`.
5. **FKs:** `user_id -> users.id (CASCADE)`, `connected_account_id -> connected_accounts.id (SET NULL)`, `email_id -> generated_emails.id (SET NULL)`.
6. **Unique Constraints:** `UNIQUE(user_id, idempotency_key)` where `idempotency_key IS NOT NULL`.
7. **Indexes:** `idx_oplog_user_created (user_id, created_at DESC)`, `idx_oplog_status`.
8. **Relationships:** N:1 `users`, `connected_accounts`, `generated_emails`.
9. **Ownership Rules:** Owned by `user_id`; contains **no email bodies**; aggregate metrics visible to admins.
10. **Retention:** 12–24 months; anonymized/purged on account deletion.

---

### Domain 7: Usage, Notifications, Billing & Audit

#### 24. `ai_usage_logs`
1. **Purpose:** Accurate accounting of Gemini API calls, token counts, latency, and quota consumption (**never** stores prompt or email text).
2. **Fields & 3. Types:** `id UUID`, `user_id UUID`, `organization_id UUID` (nullable), `module_code VARCHAR(32)` (`generator`|`editor`|`smart_reply`|`translator`|`summarizer`|`subjects`|`career`|`document`|`voice`), `operation_code VARCHAR(48)`, `model_key VARCHAR(64)`, `prompt_version VARCHAR(24)`, `input_tokens INTEGER`, `output_tokens INTEGER`, `total_tokens INTEGER`, `latency_ms INTEGER`, `status VARCHAR(24)` (`succeeded`|`safety_blocked`|`timeout`|`schema_error`|`quota_error`|`upstream_error`), `error_code VARCHAR(64)`, `billing_period_month DATE` (1st of month), `created_at TIMESTAMPTZ`.
4. **PK:** `id`.
5. **FKs:** `user_id -> users.id (SET NULL)` (if anonymized on deletion), `organization_id -> organizations.id (SET NULL)`.
6. **Unique Constraints:** None.
7. **Indexes:** `idx_ai_user_period (user_id, billing_period_month)`, `idx_ai_org_period (organization_id, billing_period_month)`, `idx_ai_created DESC`, `idx_ai_module_status`.
8. **Relationships:** N:1 `users`, `organizations`.
9. **Ownership Rules:** Users view their own logs; Org Admins view aggregate org metrics; Platform Admins view platform aggregates.
10. **Retention:** Detailed logs 18 months; rolled-up monthly counters retained for financial/capacity planning.

#### 25. `notifications`
1. **Purpose:** In-app notification inbox and email-alert dispatch tracking (scheduled sends, failures, follow-up reminders, OAuth expiry, security events).
2. **Fields & 3. Types:** `id UUID`, `user_id UUID`, `category VARCHAR(32)` (`automation`|`reminder`|`gmail`|`security`|`billing`|`system`), `severity VARCHAR(16)` (`info`|`success`|`warning`|`error`), `title VARCHAR(160)`, `body VARCHAR(500)`, `action_url VARCHAR(255)`, `is_read BOOLEAN`, `read_at TIMESTAMPTZ`, `email_sent_at TIMESTAMPTZ`, `due_at TIMESTAMPTZ` (for reminders), `metadata JSONB`, `created_at TIMESTAMPTZ`.
4. **PK:** `id`.
5. **FKs:** `user_id -> users.id (CASCADE)`.
6. **Unique Constraints:** None.
7. **Indexes:** `idx_notif_user_unread (user_id, is_read, created_at DESC)`.
8. **Relationships:** N:1 `users`.
9. **Ownership Rules:** Strictly owned by `user_id`.
10. **Retention:** Read notifications pruned after 90 days; unread kept up to 180 days or until account deletion.

#### 26. `subscriptions`
1. **Purpose:** Active subscription tier, billing cycle window, and configurable usage quota limits for a user or organization. *(Backed by `subscription_plans` reference catalog for default limits.)*
2. **Fields & 3. Types:** `id UUID`, `user_id UUID` (nullable for org plan), `organization_id UUID` (nullable for personal plan), `plan_code VARCHAR(32)` (`free`|`pro`|`business`|`enterprise`), `status VARCHAR(24)` (`active`|`trialing`|`past_due`|`canceled`|`paused`), `current_period_start TIMESTAMPTZ`, `current_period_end TIMESTAMPTZ`, `cancel_at_period_end BOOLEAN`, `seat_limit INTEGER`, `quota_limits JSONB` (configurable limits from Module Q), `quota_overrides JSONB` (temporary admin overrides with expiry), `external_customer_id VARCHAR(128)`, `external_subscription_id VARCHAR(128)`, `created_at TIMESTAMPTZ`, `updated_at TIMESTAMPTZ`.
4. **PK:** `id`.
5. **FKs:** `user_id -> users.id (CASCADE)`, `organization_id -> organizations.id (CASCADE)`.
6. **Unique Constraints:** CHECK `(user_id IS NOT NULL) <> (organization_id IS NOT NULL)`; partial unique active subscription per `user_id` or `organization_id`.
7. **Indexes:** `idx_sub_plan_status (plan_code, status)`, `idx_sub_period_end`.
8. **Relationships:** N:1 `users` / `organizations`; 1:N `billing_records`.
9. **Ownership Rules:** Owner (`user_id` or `org_owner`) may view/manage; Super Admin may apply audited overrides.
10. **Retention:** Retained across account lifetime + statutory archive period if paid.

#### 27. `billing_records`
1. **Purpose:** Invoice, payment, and adjustment ledger (populated once a billing gateway is integrated; no pricing invented in Phase 1).
2. **Fields & 3. Types:** `id UUID`, `subscription_id UUID`, `user_id UUID` (nullable), `organization_id UUID` (nullable), `invoice_number VARCHAR(64)`, `amount_minor BIGINT` (integer smallest currency unit, e.g., cents/paise), `currency VARCHAR(3)` (ISO 4217), `status VARCHAR(24)` (`draft`|`open`|`paid`|`void`|`refunded`|`failed`), `period_start TIMESTAMPTZ`, `period_end TIMESTAMPTZ`, `paid_at TIMESTAMPTZ`, `external_invoice_id VARCHAR(128)`, `receipt_url VARCHAR(512)`, `created_at TIMESTAMPTZ`.
4. **PK:** `id`.
5. **FKs:** `subscription_id -> subscriptions.id (RESTRICT)`, `user_id -> users.id (SET NULL)`, `organization_id -> organizations.id (SET NULL)`.
6. **Unique Constraints:** `UNIQUE(invoice_number)`, `UNIQUE(external_invoice_id)` where not null.
7. **Indexes:** `idx_bill_sub_created (subscription_id, created_at DESC)`, `idx_bill_status`.
8. **Relationships:** N:1 `subscriptions`, `users`, `organizations`.
9. **Ownership Rules:** Accessible strictly by subscriber or `org_owner` (and authorized billing reader) + platform admin metadata view.
10. **Retention:** Statutory tax/accounting retention (e.g., 7 years, anonymized if user deletes account).

#### 28. `audit_logs`
1. **Purpose:** **Append-only, tamper-evident** security and administrative action log (logins, OTP verifications, password resets, OAuth connect/disconnect, role changes, admin status updates, exports, account deletion).
2. **Fields & 3. Types:** `id UUID`, `actor_user_id UUID` (nullable for system/anonymous), `actor_role VARCHAR(64)`, `action_code VARCHAR(80)` (e.g., `auth.login.failed`, `gmail.oauth.connected`, `admin.user.suspended`), `target_entity_type VARCHAR(64)`, `target_entity_id VARCHAR(128)`, `organization_id UUID` (nullable), `outcome VARCHAR(16)` (`success`|`failure`|`denied`), `reason VARCHAR(500)`, `metadata JSONB` (sanitized; **zero** secrets/email bodies), `ip_address INET`, `user_agent VARCHAR(512)`, `request_id VARCHAR(64)`, `created_at TIMESTAMPTZ`.
4. **PK:** `id`.
5. **FKs:** `actor_user_id -> users.id (SET NULL)`, `organization_id -> organizations.id (SET NULL)`.
6. **Unique Constraints:** None.
7. **Indexes:** `idx_audit_created DESC`, `idx_audit_actor (actor_user_id, created_at DESC)`, `idx_audit_action (action_code, created_at DESC)`, `idx_audit_target (target_entity_type, target_entity_id)`.
8. **Relationships:** References `users` and `organizations` weakly (`SET NULL`) so history survives deletions.
9. **Ownership Rules:** **Append-only.** Readable by `support_admin` & `super_admin`; exportable by `super_admin`. `UPDATE` and `DELETE` blocked in application code and revoked at PostgreSQL role level.
10. **Retention:** Minimum 24 months (or enterprise compliance window); cold-archived after hot window.

---

### Supporting Join & Reference Tables (3)
- `role_permissions (role_id PK/FK, permission_id PK/FK)`
- `user_roles (id PK, user_id FK, role_id FK, assigned_by_user_id FK, created_at)` — `UNIQUE(user_id, role_id)`
- `subscription_plans (code PK, name, description, default_quotas JSONB, is_active, sort_order, updated_at)`

---

### Implemented Phase 10 AI Email Generation Table (`apps.ai_engine`)

#### `ai_engine_email_generation` (`AIEmailGenerationRecord`, Migration `0002_aiemailgenerationrecord`)
1. **Purpose:** Stores privacy-minimized, strictly user-scoped metadata for Phase 10 AI email body generations and regenerations without persisting full raw email bodies.
2. **Fields & Types:** `id UUID`, `user_id UUID`, `ai_request_id UUID` (nullable), `draft_id UUID` (nullable), `parent_record_id UUID` (nullable self-FK), `category VARCHAR(64)`, `category_group VARCHAR(32)`, `communication_style VARCHAR(24)`, `variation_count SMALLINT` (`1..3`), `is_regeneration BOOLEAN`, `prompt_name VARCHAR(120)`, `prompt_version VARCHAR(32)`, `model VARCHAR(120)`, `purpose_summary VARCHAR(200)`, `personalization_fields_used JSONB`, `missing_information_count SMALLINT`, `idempotency_key VARCHAR(128)`, `created_at TIMESTAMPTZ`, `updated_at TIMESTAMPTZ`.
3. **PK:** `id`.
4. **FKs:** `user_id -> accounts_user.id (CASCADE)`, `ai_request_id -> ai_engine_request.id (SET NULL)`, `draft_id -> emails_draft.id (SET NULL)`, `parent_record_id -> ai_engine_email_generation.id (SET NULL)`.
5. **Constraints & Indexes:** `CHECK (variation_count BETWEEN 1 AND 3)`, conditional `UNIQUE(user_id, idempotency_key) WHERE idempotency_key <> ''`, `idx_ai_egen_user_created`, `idx_ai_egen_user_cat_cr`, `idx_ai_egen_user_grp_cr`.
6. **Ownership Rules:** Strictly owned by `user_id`; cross-user lookups return `404 Not Found`.

---

### Implemented Phase 11 AI Writing Improvement Table (`apps.ai_engine`)

#### `ai_engine_writing_improvement` (`AIWritingImprovementRecord`, Migration `0003_aiwritingimprovementrecord`)
1. **Purpose:** Stores privacy-minimized, strictly user-scoped metadata for Phase 11 email rewrite, grammar correction, tone adjustment, shortening, expansion, and writing improvement runs without persisting full original or improved email bodies.
2. **Fields & Types:** `id UUID`, `user_id UUID`, `ai_request_id UUID` (nullable), `draft_id UUID` (nullable), `operation VARCHAR(48)`, `selected_mode VARCHAR(64)`, `selected_tone VARCHAR(48)`, `tone_intensity VARCHAR(24)`, `original_word_count INTEGER`, `improved_word_count INTEGER`, `original_char_count INTEGER`, `improved_char_count INTEGER`, `changes_count SMALLINT`, `warnings_count SMALLINT`, `missing_information_count SMALLINT`, `prompt_name VARCHAR(120)`, `prompt_version VARCHAR(32)`, `model VARCHAR(120)`, `idempotency_key VARCHAR(128)`, `created_at TIMESTAMPTZ`, `updated_at TIMESTAMPTZ`.
3. **PK:** `id`.
4. **FKs:** `user_id -> accounts_user.id (CASCADE)`, `ai_request_id -> ai_engine_request.id (SET NULL)`, `draft_id -> emails_draft.id (SET NULL)`.
5. **Constraints & Indexes:** conditional `UNIQUE(user_id, idempotency_key) WHERE idempotency_key <> ''`, `idx_ai_writ_user_created`, `idx_ai_writ_user_op_cr`.
6. **Ownership Rules:** Strictly owned by `user_id`; cross-user lookups return `404 Not Found`.

---

### Implemented Phase 12 AI Email Intelligence Table (`apps.ai_engine`)

#### `ai_engine_intelligence_record` (`AIEmailIntelligenceRecord`, Migration `0004_aiemailintelligencerecord`)
1. **Purpose:** Stores privacy-minimized, strictly user-scoped metadata for Phase 12 Smart Reply, Email Summarization, Email Translation, and Subject Generation runs without persisting full source emails, replies, summaries, or translations.
2. **Fields & Types:** `id UUID`, `user_id UUID`, `ai_request_id UUID` (nullable), `draft_id UUID` (nullable), `operation VARCHAR(48)` (`smart_reply`|`email_summarize`|`email_translate`|`subject_generation`), `subtype VARCHAR(80)`, `secondary_option VARCHAR(64)`, `result_count SMALLINT`, `input_word_count INTEGER`, `output_word_count INTEGER`, `warnings_count SMALLINT`, `missing_information_count SMALLINT`, `personalization_fields_used JSONB`, `prompt_name VARCHAR(120)`, `prompt_version VARCHAR(32)`, `model VARCHAR(120)`, `idempotency_key VARCHAR(128)`, `created_at TIMESTAMPTZ`, `updated_at TIMESTAMPTZ`.
3. **PK:** `id`.
4. **FKs:** `user_id -> accounts_user.id (CASCADE)`, `ai_request_id -> ai_engine_request.id (SET NULL)`, `draft_id -> emails_draft.id (SET NULL)`.
5. **Constraints & Indexes:** conditional `UNIQUE(user_id, idempotency_key) WHERE idempotency_key <> ''`, `idx_ai_p12_user_created`, `idx_ai_p12_user_op_cr`.
6. **Ownership Rules:** Strictly owned by `user_id`; cross-user lookups return `404 Not Found`.

---

### Implemented Phase 14 Google OAuth 2.0 Integration Tables (`apps.integrations`)

#### `integrations_google_account_connection` (`GoogleAccountConnection`, Migration `integrations.0001_initial`)
1. **Purpose:** Links a verified Google identity (`google_subject_id`) to a specific MailGenius AI user with encrypted refresh token storage, granted-scope tracking for future incremental authorization, and connection lifecycle metadata.
2. **Fields & Types:** `id UUID`, `user_id UUID`, `provider VARCHAR(32)` (`google`), `google_subject_id VARCHAR(255)` (indexed), `google_email VARCHAR(254)` (indexed), `google_email_verified BOOLEAN`, `google_display_name VARCHAR(255)`, `google_profile_picture_url VARCHAR(1024)`, `encrypted_refresh_token TEXT` (nullable Fernet/MultiFernet ciphertext — never plaintext or returned in APIs), `token_expires_at TIMESTAMPTZ` (nullable), `granted_scopes JSONB`, `connection_status VARCHAR(32)` (`connected`|`expired`|`revoked`|`disconnected`|`error`|`reauthorization_required`), `is_active BOOLEAN`, `connected_at TIMESTAMPTZ`, `last_verified_at TIMESTAMPTZ`, `last_error_code VARCHAR(64)`, `disconnected_at TIMESTAMPTZ`, `created_at TIMESTAMPTZ`, `updated_at TIMESTAMPTZ`.
3. **PK:** `id`.
4. **FKs:** `user_id -> accounts_user.id (CASCADE)`.
5. **Constraints & Indexes:**
   - Partial unique `uq_google_conn_active_user_provider` on `(user, provider) WHERE is_active = TRUE`
   - Partial unique `uq_google_conn_active_subject` on `(provider, google_subject_id) WHERE is_active = TRUE`
   - Check `ck_google_conn_valid_status` (`connection_status IN valid enum`)
   - Check `ck_google_conn_active_has_subject` (`is_active = FALSE OR google_subject_id <> ''`)
   - Indexes: `idx_gconn_user_active_upd (user, is_active, -updated_at)`, `idx_gconn_provider_subject (provider, google_subject_id)`, `idx_gconn_status_active (connection_status, is_active)`.
6. **Ownership Rules:** Strictly owned by `user_id`; `encrypted_refresh_token` and `google_subject_id` are never exposed via API serializers.

#### `integrations_google_oauth_state` (`GoogleOAuthState`, Migration `integrations.0001_initial`)
1. **Purpose:** Stores short-lived, single-use, user-bound OAuth 2.0 state digests (`HMAC-SHA256`) to protect against CSRF, replay attacks, and cross-user OAuth linking.
2. **Fields & Types:** `id UUID`, `user_id UUID`, `state_hash VARCHAR(128)` (`UNIQUE`, indexed), `action_mode VARCHAR(24)` (`connect`|`reauthorize`|`switch`), `return_target VARCHAR(32)`, `requested_scopes JSONB`, `expires_at TIMESTAMPTZ` (indexed), `consumed_at TIMESTAMPTZ` (nullable), `ip_address INET` (nullable), `created_at TIMESTAMPTZ`, `updated_at TIMESTAMPTZ`.
3. **PK:** `id`.
4. **FKs:** `user_id -> accounts_user.id (CASCADE)`.
5. **Indexes:** `idx_goauth_state_user_created (user, -created_at)`, `idx_goauth_state_exp_cons (expires_at, consumed_at)`.
6. **Ownership Rules:** Internal OAuth service only; never returned by APIs. Consumed atomically via `select_for_update()` inside `transaction.atomic()`.




---

## Phase 16 Database Additions (`apps.gmail`, `apps.integrations`, `apps.emails`, `apps.accounts`)

Implemented via additive migrations `gmail.0002_phase16_gmail_sending_and_attachments`, `integrations.0003_phase16_gmail_send_oauth_mode`, `emails.0003_phase16_draft_sent_status`, and `accounts.0007_phase16_gmail_send_audit_actions`:

- **`EmailSendAttempt` (`gmail_email_send_attempts`):** Tracks every user-initiated Gmail send attempt with `user`, nullable `application_draft`, nullable `google_connection`, nullable `synced_gmail_message` (reconciliation link to Phase 15 `GmailMessage` via `provider_message_id`), `idempotency_key` (`UniqueConstraint(fields=["user", "idempotency_key"], name="uq_gmail_send_user_idem_key")`), `status` (`ck_gmail_send_valid_status`), `sender_email`, `to_recipients`, `cc_recipients`, segregated sender-only `bcc_recipients`, `bcc_count`, `recipient_count`, `subject_snapshot`, `body_preview_snippet`, `rfc_message_id`, `provider_message_id`, `provider_thread_id`, `attachment_metadata`, `mime_size_bytes`, `error_code`, `safe_error_message`, `reconciliation_attempts`, `last_reconciled_at`, and lifecycle timestamps.
- **`GmailOutgoingAttachment` (`gmail_outgoing_attachments`):** Stores private UUID-keyed attachment metadata (`user`, nullable `draft`, nullable `send_attempt`, `original_filename`, `storage_path`, `content_type`, `file_size`, `sha256_checksum`, `status`, `is_temporary`, `expires_at`, `uploaded_at`).
- **`GoogleOAuthState` updates:** Expanded `action_mode` to `max_length=32` (`authorize_gmail_send`) and added nullable `return_draft_id` UUID for safe post-OAuth Compose restoration.
- **`EmailDraft` / `EmailDraftVersion` updates:** Added `DraftStatus.SENT` (server-controlled only; rejected in client `PATCH`/`POST`) and `VersionChangeSource.SENT_SNAPSHOT`.
