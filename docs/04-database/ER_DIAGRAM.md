# MailGenius AI — Entity-Relationship Diagrams (Mermaid)

**Status:** `[PARTIALLY IMPLEMENTED]` *(Section 0 shows actual implemented Phase 03 PostgreSQL tables verified via `migrate`; Sections 1–4 show the full `[PLANNED]` Phase 04–19 target blueprint)*  
**Canonical Field Details:** See [`DATABASE_DESIGN.md`](./DATABASE_DESIGN.md) and [`../PHASE_3_DATABASE_BACKEND.md`](../PHASE_3_DATABASE_BACKEND.md).

---

## 0. Actual Implemented Schema (Phase 03 — `[IMPLEMENTED]`)

> These 10 PostgreSQL tables exist today via `accounts.0001_initial` and Django's built-in migrations (`19` applied migrations total; `mailgenius_db`, `UTF8`).

```mermaid
erDiagram
    ACCOUNTS_USER {
        uuid id PK "UUIDv4"
        varchar email UK "unique + LOWER(email) unique + non-empty check"
        varchar password "Django PBKDF2 hash (max 128)"
        varchar first_name "max 150"
        varchar last_name "max 150"
        boolean is_active "default true"
        boolean is_staff "default false"
        boolean is_superuser "default false"
        timestamptz date_joined
        timestamptz last_login "nullable"
        timestamptz created_at "indexed, DESC composite"
        timestamptz updated_at
    }
    AUTH_GROUP {
        int id PK
        varchar name UK
    }
    AUTH_PERMISSION {
        int id PK
        varchar name
        int content_type_id FK
        varchar codename
    }
    DJANGO_CONTENT_TYPE {
        int id PK
        varchar app_label
        varchar model
    }
    DJANGO_ADMIN_LOG {
        int id PK
        timestamptz action_time
        text object_id
        varchar object_repr
        smallint action_flag
        text change_message
        int content_type_id FK
        uuid user_id FK
    }
    DJANGO_SESSION {
        varchar session_key PK
        text session_data
        timestamptz expire_date
    }
    DJANGO_MIGRATIONS {
        bigint id PK
        varchar app
        varchar name
        timestamptz applied
    }

    ACCOUNTS_USER }o--o{ AUTH_GROUP : accounts_user_groups
    ACCOUNTS_USER }o--o{ AUTH_PERMISSION : accounts_user_user_permissions
    AUTH_GROUP }o--o{ AUTH_PERMISSION : auth_group_permissions
    DJANGO_CONTENT_TYPE ||--o{ AUTH_PERMISSION : defines
    DJANGO_CONTENT_TYPE |o--o{ DJANGO_ADMIN_LOG : references
    ACCOUNTS_USER ||--o{ DJANGO_ADMIN_LOG : performs
```

---

## 1. Master High-Level Target ER Diagram (`[PLANNED]` — All 28 Logical Entities + Join Tables)

```mermaid
erDiagram
    USERS ||--|| PROFILES : has
    USERS ||--o{ OTP_RECORDS : receives
    USERS ||--o{ AUTHENTICATION_SESSIONS : holds
    USERS ||--o{ USER_ROLES : assigned
    ROLES ||--o{ USER_ROLES : grants
    ROLES ||--o{ ROLE_PERMISSIONS : includes
    PERMISSIONS ||--o{ ROLE_PERMISSIONS : mapped_to

    USERS ||--o{ ORGANIZATIONS : owns
    ORGANIZATIONS ||--o{ ORGANIZATION_MEMBERSHIPS : contains
    USERS ||--o{ ORGANIZATION_MEMBERSHIPS : joins
    ROLES ||--o{ ORGANIZATION_MEMBERSHIPS : scopes

    USERS ||--o{ CONNECTED_ACCOUNTS : links
    CONNECTED_ACCOUNTS ||--|| OAUTH_CREDENTIALS : encrypts

    USERS ||--o{ GENERATED_EMAILS : owns
    CONNECTED_ACCOUNTS |o--o{ GENERATED_EMAILS : sends_via
    DOCUMENTS |o--o{ GENERATED_EMAILS : informs
    GENERATED_EMAILS ||--o{ EMAIL_VERSIONS : snapshots
    GENERATED_EMAILS |o--o{ EMAIL_HISTORY : tracks
    GENERATED_EMAILS |o--o{ ATTACHMENTS : includes
    USERS ||--o{ EMAIL_HISTORY : logs
    USERS ||--o{ ATTACHMENTS : uploads

    USERS ||--o{ CUSTOM_TEMPLATES : authors
    ORGANIZATIONS |o--o{ CUSTOM_TEMPLATES : shares
    USERS ||--o{ FAVORITES : bookmarks
    TEMPLATES |o--o{ FAVORITES : bookmarked_in
    CUSTOM_TEMPLATES |o--o{ FAVORITES : bookmarked_in

    USERS ||--o{ DOCUMENTS : uploads
    DOCUMENTS ||--|o DOCUMENT_EXTRACTIONS : produces

    USERS ||--o{ SCHEDULED_EMAILS : schedules
    GENERATED_EMAILS ||--o{ SCHEDULED_EMAILS : queued_for
    CONNECTED_ACCOUNTS ||--o{ SCHEDULED_EMAILS : dispatches_via
    USERS ||--o{ AUTOMATION_WORKFLOWS : defines
    SCHEDULED_EMAILS |o--o{ AUTOMATION_EXECUTIONS : attempts
    AUTOMATION_WORKFLOWS |o--o{ AUTOMATION_EXECUTIONS : runs
    USERS ||--o{ AUTOMATION_EXECUTIONS : owns
    USERS ||--o{ EMAIL_OPERATION_LOGS : records
    CONNECTED_ACCOUNTS |o--o{ EMAIL_OPERATION_LOGS : executes
    GENERATED_EMAILS |o--o{ EMAIL_OPERATION_LOGS : targeted_by

    USERS |o--o{ AI_USAGE_LOGS : consumes
    ORGANIZATIONS |o--o{ AI_USAGE_LOGS : aggregates
    USERS ||--o{ NOTIFICATIONS : receives
    SUBSCRIPTION_PLANS ||--o{ SUBSCRIPTIONS : configures
    USERS |o--o{ SUBSCRIPTIONS : subscribes
    ORGANIZATIONS |o--o{ SUBSCRIPTIONS : subscribes
    SUBSCRIPTIONS ||--o{ BILLING_RECORDS : invoices
    USERS |o--o{ AUDIT_LOGS : triggers
    ORGANIZATIONS |o--o{ AUDIT_LOGS : scopes
```

---

## 2. Detailed Domain View A — Identity, Organizations & RBAC

```mermaid
erDiagram
    USERS {
        uuid id PK
        string email UK
        string password_hash
        boolean is_email_verified
        string status
        smallint failed_login_attempts
        timestamptz locked_until
        timestamptz created_at
    }
    PROFILES {
        uuid id PK
        uuid user_id FK,UK
        string full_name
        string professional_category
        string timezone
        string preferred_language
        string default_tone
        string default_length
        text default_signature_html
        string theme_preference
        timestamptz onboarding_completed_at
    }
    ORGANIZATIONS {
        uuid id PK
        string name
        string slug UK
        uuid owner_user_id FK
        string status
    }
    ORGANIZATION_MEMBERSHIPS {
        uuid id PK
        uuid organization_id FK
        uuid user_id FK
        uuid role_id FK
        string status
        timestamptz joined_at
    }
    ROLES {
        uuid id PK
        string code UK
        string name
        string scope
        boolean is_system
    }
    PERMISSIONS {
        uuid id PK
        string key UK
        string module
        boolean is_privileged
    }
    OTP_RECORDS {
        uuid id PK
        uuid user_id FK
        string purpose
        string code_hash
        smallint attempt_count
        timestamptz expires_at
        timestamptz consumed_at
    }
    AUTHENTICATION_SESSIONS {
        uuid id PK
        uuid user_id FK
        string refresh_jti UK
        uuid token_family_id
        inet ip_address
        timestamptz expires_at
        timestamptz revoked_at
    }

    USERS ||--|| PROFILES : owns
    USERS ||--o{ OTP_RECORDS : verifies
    USERS ||--o{ AUTHENTICATION_SESSIONS : sessions
    USERS ||--o{ ORGANIZATIONS : owns
    ORGANIZATIONS ||--o{ ORGANIZATION_MEMBERSHIPS : members
    USERS ||--o{ ORGANIZATION_MEMBERSHIPS : participates
    ROLES ||--o{ ORGANIZATION_MEMBERSHIPS : role
    ROLES }o--o{ PERMISSIONS : role_permissions
    USERS }o--o{ ROLES : user_roles
```

---

## 3. Detailed Domain View B — Emails, Templates & Documents

```mermaid
erDiagram
    GENERATED_EMAILS {
        uuid id PK
        uuid user_id FK
        uuid connected_account_id FK
        uuid source_document_id FK
        string source_module
        string status
        jsonb to_recipients
        string subject
        text body_text
        text body_html
        string tone
        string language
        int current_version_number
        string external_gmail_draft_id
        string external_gmail_message_id
        timestamptz sent_at
    }
    EMAIL_VERSIONS {
        uuid id PK
        uuid email_id FK
        int version_number
        string change_source
        string subject
        text body_text
        text body_html
        timestamptz created_at
    }
    EMAIL_HISTORY {
        uuid id PK
        uuid user_id FK
        uuid email_id FK
        string event_type
        string summary
        timestamptz created_at
    }
    ATTACHMENTS {
        uuid id PK
        uuid user_id FK
        uuid email_id FK
        string sanitized_filename
        string mime_type
        bigint size_bytes
        string storage_key UK
    }
    TEMPLATES {
        uuid id PK
        string slug UK
        string title
        string category
        string tone
        string language
        jsonb placeholders
        boolean is_published
    }
    CUSTOM_TEMPLATES {
        uuid id PK
        uuid user_id FK
        uuid organization_id FK
        string title
        string category
        string visibility
        jsonb placeholders
    }
    FAVORITES {
        uuid id PK
        uuid user_id FK
        uuid template_id FK
        uuid custom_template_id FK
    }
    DOCUMENTS {
        uuid id PK
        uuid user_id FK
        string document_type
        string sanitized_filename
        string detected_mime_type
        bigint size_bytes
        string storage_key UK
        string extraction_status
    }
    DOCUMENT_EXTRACTIONS {
        uuid id PK
        uuid document_id FK,UK
        text extracted_text
        int word_count
        jsonb structured_data
    }

    GENERATED_EMAILS ||--o{ EMAIL_VERSIONS : versions
    GENERATED_EMAILS |o--o{ EMAIL_HISTORY : events
    GENERATED_EMAILS |o--o{ ATTACHMENTS : files
    DOCUMENTS ||--|o DOCUMENT_EXTRACTIONS : parsed_to
    DOCUMENTS |o--o{ GENERATED_EMAILS : grounded_in
    TEMPLATES |o--o{ FAVORITES : starred
    CUSTOM_TEMPLATES |o--o{ FAVORITES : starred
```

---

## 4. Detailed Domain View C — Gmail Vault, Automation, Usage & Billing

```mermaid
erDiagram
    CONNECTED_ACCOUNTS {
        uuid id PK
        uuid user_id FK
        string provider
        string email_address
        text_array granted_scopes
        boolean is_primary
        string status
        timestamptz last_synced_at
    }
    OAUTH_CREDENTIALS {
        uuid id PK
        uuid connected_account_id FK,UK
        text access_token_encrypted
        text refresh_token_encrypted
        timestamptz expires_at
        string encryption_key_version
    }
    SCHEDULED_EMAILS {
        uuid id PK
        uuid user_id FK
        uuid email_id FK
        uuid connected_account_id FK
        timestamptz send_at_utc
        string original_timezone
        string status
        string idempotency_key UK
        smallint attempt_count
    }
    AUTOMATION_WORKFLOWS {
        uuid id PK
        uuid user_id FK
        string name
        string workflow_type
        boolean is_active
        jsonb trigger_config
        jsonb action_config
    }
    AUTOMATION_EXECUTIONS {
        uuid id PK
        uuid user_id FK
        uuid scheduled_email_id FK
        uuid workflow_id FK
        smallint attempt_number
        string status
        string external_gmail_message_id
        string error_code
    }
    EMAIL_OPERATION_LOGS {
        uuid id PK
        uuid user_id FK
        uuid connected_account_id FK
        uuid email_id FK
        string operation_type
        string idempotency_key
        string status
        string external_gmail_id
    }
    SUBSCRIPTIONS {
        uuid id PK
        uuid user_id FK
        uuid organization_id FK
        string plan_code FK
        string status
        jsonb quota_limits
        timestamptz current_period_end
    }
    BILLING_RECORDS {
        uuid id PK
        uuid subscription_id FK
        string invoice_number UK
        bigint amount_minor
        string currency
        string status
    }
    AI_USAGE_LOGS {
        uuid id PK
        uuid user_id FK
        string module_code
        string model_key
        int input_tokens
        int output_tokens
        int latency_ms
        string status
        date billing_period_month
    }
    AUDIT_LOGS {
        uuid id PK
        uuid actor_user_id FK
        string action_code
        string target_entity_type
        string target_entity_id
        string outcome
        inet ip_address
        timestamptz created_at
    }

    CONNECTED_ACCOUNTS ||--|| OAUTH_CREDENTIALS : secures
    CONNECTED_ACCOUNTS ||--o{ SCHEDULED_EMAILS : sends
    CONNECTED_ACCOUNTS |o--o{ EMAIL_OPERATION_LOGS : logs
    SCHEDULED_EMAILS |o--o{ AUTOMATION_EXECUTIONS : runs
    AUTOMATION_WORKFLOWS |o--o{ AUTOMATION_EXECUTIONS : triggers
    SUBSCRIPTIONS ||--o{ BILLING_RECORDS : bills
```
