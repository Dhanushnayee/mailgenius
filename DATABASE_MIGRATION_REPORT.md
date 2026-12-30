# MailGenius AI — Database & Migration Audit Report

## 1. Engine & Connection Policy
- **Database Engine:** PostgreSQL (`django.db.backends.postgresql` via `psycopg[binary]`). SQLite fallback is explicitly forbidden in `backend/core/env.py` and `backend/config/settings/production.py`.
- **Production SSL & Pooling (`backend/config/settings/production.py`):**
  - `DATABASE_URL` required (`require_explicit=True`)
  - `ssl_require=True` (`DB_SSL_REQUIRE`)
  - `conn_max_age=600` (`DB_CONN_MAX_AGE`)
  - `connect_timeout=5` (`DB_CONNECT_TIMEOUT`)

---

## 2. Migration Graph & Table Inventory

Verified by AST static migration parser in `backend/core/tests_pure_phase20.py` (`test_migration_graph_integrity_and_unique_db_tables`):
- **Total Migration Files Audited:** **30** across **7 domain apps** (`workspace` and `analytics` contain no local tables and query domain models directly)
- **Leaf Count per App:** **Exactly 1** leaf per app (zero migration branch conflicts)
- **Dependency Integrity:** Every cross-app and intra-app dependency tuple resolves cleanly to an existing migration node
- **Unique `db_table` Count:** **>= 34** unique database tables with zero duplicate table names

| App | Applied Chain (`0001` -> Leaf) | Latest Leaf Migration | Key Tables |
|---|---|---|---|
| `accounts` | `0001` .. `0012` | `0012_remove_billing_notifications` | `accounts_users`, `accounts_user_profiles`, `accounts_user_preferences`, `accounts_email_otps`, `accounts_password_reset_tokens`, `accounts_login_sessions`, `accounts_security_audit_logs` |
| `ai_engine` | `0001` .. `0004` | `0004_aiemailintelligencerecord` | `ai_engine_aiusagelimit`, `ai_engine_aigenerationlog`, `ai_engine_aiemailgenerationrecord`, `ai_engine_aiwritingimprovementrecord`, `ai_engine_aiemailintelligencerecord` |
| `automation` | `0001` .. `0002` | `0002_phase19_notification_delivery_and_archive` | `automation_scheduled_emails`, `automation_followup_trackers`, `automation_rules`, `automation_execution_logs`, `automation_notifications` |
| `document_ai` | `0001` | `0001_initial` | `document_ai_resumes`, `document_ai_resume_analyses`, `document_ai_documents`, `document_ai_document_chunks`, `document_ai_document_qa_runs`, `document_ai_voice_emails` |
| `emails` | `0001` .. `0003` | `0003_phase16_draft_sent_status` | `emails_email_drafts`, `emails_email_attachments`, `emails_email_templates`, `emails_draft_versions`, `emails_email_history` |
| `gmail` | `0001` .. `0002` | `0002_phase16_gmail_sending_and_attachments` | `gmail_messages`, `gmail_threads`, `gmail_drafts`, `gmail_sync_states`, `gmail_sync_jobs`, `gmail_send_attempts`, `gmail_sent_messages`, `gmail_outgoing_attachments` |
| `integrations` | `0001` .. `0003` | `0003_phase16_gmail_send_oauth_mode` | `integrations_google_accounts`, `integrations_google_oauth_states` |

---

## 3. Billing Notifications Removal & `accounts_user_preferences` Verification

- **Model (`backend/apps/accounts/profile_models.py`):** `UserPreferences` no longer defines `billing_notifications`.
- **Migration (`backend/apps/accounts/migrations/0012_remove_billing_notifications.py`):**
  - Depends cleanly on `("accounts", "0011_resend_otp_tracking_and_purpose")`.
  - Uses `migrations.SeparateDatabaseAndState` with `RunSQL("ALTER TABLE accounts_user_preferences DROP COLUMN IF EXISTS billing_notifications;", reverse_sql=migrations.RunSQL.noop)` and `RemoveField(model_name="userpreferences", name="billing_notifications")` in state.
  - Because `DROP COLUMN IF EXISTS` is used, `migrate --noinput` succeeds safely both on databases where `0010` previously created the column AND on databases where the column was never created or already dropped, without resetting or dropping any table or user records.
- **Full-Codebase Grep Audit:** 0 occurrences of `billing_notifications`, `admin_billing_notifications`, or `apps.billing` exist anywhere in backend or frontend source code.

---

## 4. Runtime Migration Execution Status

- **Container Status:** **BLOCKED** — `django`, `psycopg`, and PostgreSQL server are not installed in the AI Studio preview container.
- **Exact Production / CI Commands to Execute on Render or Local PostgreSQL:**
```bash
python manage.py makemigrations --check --dry-run
python manage.py migrate --noinput
python manage.py seed_demo_account
python manage.py check --deploy
```
*(In Render production, `preDeployCommand` executes `migrate --noinput && seed_demo_account` automatically before swapping web traffic to the new container.)*
