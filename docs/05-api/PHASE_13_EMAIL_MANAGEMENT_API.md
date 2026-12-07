# Phase 13 — Email Management API Reference

All endpoints require `CookieJWTAuthentication` (HttpOnly JWT cookies + CSRF on mutations) and `IsVerifiedActiveUser`, and enforce strict `request.user` ownership isolation (returning `404` for records owned by other users).

## 1. Email Templates (`/api/v1/templates/`)

| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `GET` | `/api/v1/templates/categories/` | List configured category groups (29 categories across 6 groups) with per-user counts |
| `GET` | `/api/v1/templates/` | List, search (`q`), filter (`category`, `category_group`, `tag`, `is_favorite`, `is_archived`), sort (`recently_modified`, `newest`, `oldest`, `alphabetical`, `most_used`), paginate |
| `POST` | `/api/v1/templates/` | Create template (sanitizes HTML, normalizes tags, auto-detects + merges `{{variables}}`) |
| `GET` | `/api/v1/templates/<uuid>/` | Retrieve a user-owned template |
| `PATCH` | `/api/v1/templates/<uuid>/` | Partially update a template and resync variable metadata |
| `DELETE` | `/api/v1/templates/<uuid>/` | Permanently delete a template (`EmailDraft.source_template` safely `SET_NULL`) |
| `POST` | `/api/v1/templates/<uuid>/duplicate/` | Duplicate a template and its variable definitions |
| `POST` | `/api/v1/templates/<uuid>/preview/` | Render HTML-escaped, sanitized preview (`variables`, `strict_required`, `record_usage`) |
| `POST` | `/api/v1/templates/<uuid>/favorite/` | Toggle or set `is_favorite` |
| `POST` | `/api/v1/templates/<uuid>/archive/` | Toggle or set `is_archived` |

## 2. Email History (`/api/v1/email/history/`)

| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `GET` | `/api/v1/email/history/` | Paginated history (`view=all|recent_modified|recent_created|ai_generated|favorites|archived|trash`, `q`, `status`, `source_type`, `ai_generated`, `is_favorite`, `category`, `template_id`, date bounds, `sort`) + batched Phase 10–12 AI metadata |
| `GET` | `/api/v1/email/history/<uuid>/` | Retrieve full history item with sanitized body, attachments, and AI metadata |
| `POST` | `/api/v1/email/history/<uuid>/archive/` | Archive or unarchive a draft |
| `POST` | `/api/v1/email/history/<uuid>/restore/` | Restore a trashed or archived draft to active `draft` status |
| `POST` | `/api/v1/email/history/<uuid>/duplicate/` | Duplicate draft into a new editable draft with initial v1 snapshot |
| `POST` | `/api/v1/email/history/<uuid>/favorite/` | Toggle or set `is_starred` / `is_favorite` |
| `DELETE` | `/api/v1/email/history/<uuid>/` | Soft-delete draft into Trash (or permanently delete with `?permanent=true` or when already in Trash) |

## 3. Draft Version Management (`/api/v1/email/drafts/<uuid>/versions/`)

| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `GET` | `/api/v1/email/drafts/<uuid>/versions/` | List version snapshots newest-first for a user-owned draft |
| `POST` | `/api/v1/email/drafts/<uuid>/versions/` | Create an explicit checkpoint snapshot (`change_description`, `change_source`) |
| `GET` | `/api/v1/email/drafts/<uuid>/versions/<version_uuid>/` | Retrieve a single snapshot |
| `DELETE` | `/api/v1/email/drafts/<uuid>/versions/<version_uuid>/` | Delete a historical snapshot (blocks deletion of latest version) |
| `POST` | `/api/v1/email/drafts/<uuid>/versions/<version_uuid>/restore/` | Restore version non-destructively (creates a new current version; preserves draft UUID, recipients, attachments, and prior history) |
| `GET` | `/api/v1/email/drafts/<uuid>/versions/compare/` | Compute real line/word diff (`from_version_id`, `to_version_id` or `current`) |

## 4. Advanced Server-Side Search (`/api/v1/email/search/`)

| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `GET` | `/api/v1/email/search/` | Unified server-side search across user's drafts and templates (`q`, `scope=all|drafts|templates`, `category`, `status`, `is_favorite`, `is_archived`, `ai_generated`, `source_type`, `recipient`, `template_id`, `created_from/to`, `modified_from/to`, `sort`, `page`, `page_size`) |
| `GET` | `/api/v1/email/search/suggestions/` | Privacy-safe user-scoped suggestions from the user's own tags, template names, draft subjects, and static categories |
