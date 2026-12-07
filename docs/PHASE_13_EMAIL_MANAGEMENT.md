# Phase 13 — Email Templates, History, Versions & Advanced Search

## Overview
Phase 13 delivers MailGenius AI's complete local email organization and management layer on top of Phases 1–12 without introducing Phase 14–20 features (Gmail OAuth, inbox sync, sending, scheduling, or billing).

## Implemented Modules

### 1. Reusable Email Template Library
- **Routes:** `/app/templates`, `/app/templates/create`, `/app/templates/:id/edit`, `/app/templates/saved`, `/app/templates/categories`.
- **PostgreSQL Models:** `EmailTemplate` (`emails_template`) and `EmailTemplateVariable` (`emails_template_variable`).
- **Configurable Taxonomy:** 29 categories organized across 6 groups (`professional`, `academic`, `career`, `personal`, `customer`, `custom`) defined in `backend/apps/emails/services/phase13_helpers.py`.
- **Dynamic Variables (`{{variable_name}}`):** Automatic placeholder detection across subject and rich-text body, custom variable metadata (`display_label`, `required`, `default_value`), required-variable validation, single-pass non-recursive substitution (zero `eval`/`exec`), HTML-escaping of supplied variable values, and full HTML sanitization via `sanitize_email_html()`.
- **Full Actions:** Create, Edit, Delete (with confirmation), Duplicate, Live Preview, Use in Compose, Favorite/Unfavorite, Archive/Unarchive, Search, Filter, and Sort.

### 2. Complete Email History Management
- **Routes:** `/app/email/history`, `/app/history` (redirects cleanly), `/app/history/:id`.
- **Unified Model Reuse:** Reuses `EmailDraft` (`emails_draft`) with additive Phase 13 metadata (`source_type`, `ai_operation`, `source_template`, `deleted_at`) and batched non-N+1 summaries from Phase 10–12 AI tables (`AIEmailGenerationRecord`, `AIWritingImprovementRecord`, `AIEmailIntelligenceRecord`).
- **Views & Controls:** All Drafts, Recently Modified, Recently Created, AI-Assisted, Favorites, Archived, and Trash (soft-delete with Restore and Permanent Delete), List & Compact densities, server-side search, source filters, sorting, and pagination.

### 3. Email Draft Version Management & Visual Comparison
- **Routes:** `/app/email/drafts/:id/versions` and in-Compose `Versions` modal.
- **PostgreSQL Model:** `EmailDraftVersion` (`emails_draft_version`) with atomic sequential `version_number` per draft (`select_for_update`), immutable snapshots (`subject_snapshot`, `body_html_snapshot`, `body_text_snapshot`), metrics, and `change_source`.
- **Non-Spam Snapshot Policy:** Automatic background snapshots trigger only on significant edits or cooldown intervals (`should_auto_snapshot`), never on every TipTap autosave keystroke. Explicit checkpoints are created on manual save, before applying a template, before restoring a version, and on non-empty draft creation.
- **Non-Destructive Restore & Visual Diff:** Restoring an earlier version preserves full version history by saving a new current version, preserves draft UUID/recipients/attachments, and requires user confirmation. Visual comparison computes real line/word diffs (`compute_version_diff`), subject changes, and word/character deltas rendered responsively (side-by-side desktop, stacked mobile) using safe React text nodes.

### 4. Advanced Server-Side Email Search & Filtering
- **Route:** `/app/search`.
- **Unified Indexed Search:** Server-side PostgreSQL search across user-owned `EmailDraft` and `EmailTemplate` records (`scope=all|drafts|templates`) with multi-word partial case-insensitive matching, quoted phrase support, relevance scoring, date/category/status/favorite/AI/recipient/source filters, sorting (`relevance`, `recently_modified`, `newest`, `oldest`, `alphabetical`), pagination, and privacy-safe user-scoped suggestions + clearable local recent searches.

### 5. Compose Email Integration
- Added **Use Template**, **Save as Template**, and **Versions** controls directly to `ComposeEmail.jsx`.
- Supports inserting a template at cursor, replacing draft content (with confirmation + automatic `before_template_apply` checkpoint), saving the active draft as a template, creating checkpoints, comparing versions, and restoring versions while keeping draft UUID, recipients, attachments, TipTap autosave, and Phase 10–12 AI tools intact.
