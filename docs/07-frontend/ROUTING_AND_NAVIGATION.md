# MailGenius AI — Routing & Navigation Architecture

**Status:** `[UPDATED — PHASE 07]`  
**Primary Files:** `src/app/router.jsx`, `src/app/navigation.js`, `src/components/auth/ProtectedRoute.jsx`

---

## 1. Route Guards

| Guard | Path Scope | Behavior |
|---|---|---|
| `GuestOnlyRoute` | `/register`, `/login`, `/forgot-password`, `/reset-password` | Redirects verified authenticated users to `/app/dashboard` (or `/app/onboarding`). |
| `ProtectedRoute` | `/app/*` | Unauthenticated → `/login` (preserving safe `state.from`); unverified email → `/verify-email`; `onboarding_completed === false` → `/app/onboarding`; optional `allowedRoles` mismatch (non-staff) → renders `AccessDeniedPage` (403) without redirect loops. |

---

## 2. Canonical Authenticated Route Inventory

| Sidebar Group | Route Path | Page Component | Roadmap Phase |
|---|---|---|---|
| **Overview** | `/app/dashboard` | `DashboardPage` | Phase 07 |
| **Email Workspace** | `/app/email/compose` | `EmailWorkspacePage (compose)` | Phase 08 |
| | `/app/email/inbox` | `EmailWorkspacePage (inbox)` | Phase 15 |
| | `/app/email/sent` | `EmailWorkspacePage (sent)` | Phase 16 |
| | `/app/email/drafts` | `EmailWorkspacePage (drafts)` | Phase 08 & 15 |
| | `/app/email/scheduled` | `EmailWorkspacePage (scheduled)` | Phase 18 |
| | `/app/email/history` | `EmailWorkspacePage (history)` | Phase 13 |
| **AI Tools** | `/app/ai/generate` | `AiToolsPage (generate)` | Phase 09 & 10 |
| | `/app/ai/rewrite` | `AiToolsPage (rewrite)` | Phase 11 |
| | `/app/ai/grammar` | `AiToolsPage (grammar)` | Phase 11 |
| | `/app/ai/tone` | `AiToolsPage (tone)` | Phase 11 |
| | `/app/ai/smart-reply` | `AiToolsPage (smart-reply)` | Phase 12 |
| | `/app/ai/summarize` | `AiToolsPage (summarize)` | Phase 12 |
| | `/app/ai/translate` | `AiToolsPage (translate)` | Phase 12 |
| | `/app/ai/subject` | `AiToolsPage (subject)` | Phase 10 |
| **Productivity** | `/app/templates` | `TemplatesPage (all)` | Phase 13 |
| | `/app/templates/categories` | `TemplatesPage (categories)` | Phase 13 |
| | `/app/templates/saved` | `TemplatesPage (saved)` | Phase 13 |
| | `/app/documents` | `DocumentsPage` | Phase 17 |
| | `/app/voice` | `VoiceToEmailPage` | Phase 17 |
| | `/app/follow-ups` | `AutomationPage (follow-ups)` | Phase 18 |
| | `/app/automation` | `AutomationPage (automation)` | Phase 18 |
| **Integrations** | `/app/integrations/gmail` | `IntegrationsPage (gmail)` | Phase 14 |
| | `/app/integrations/apps` | `IntegrationsPage (apps)` | Phase 14 |
| **Insights** | `/app/analytics` | `AnalyticsPage (analytics)` | Phase 19 |
| | `/app/analytics/usage` | `AnalyticsPage (usage)` | Phase 19 |
| **Account** | `/app/profile`, `/app/profile/edit` | `ProfileOverviewPage`, `ProfileEditPage` | Phase 06 |
| | `/app/preferences` | `PreferencesHubPage` | Phase 06 & 07 |
| | `/app/settings/{account,writing,application,notifications,security,privacy}` | `SettingsLayout` + Phase 06 children | Phase 06 |
| | `/app/help` | `HelpSupportPage` | Phase 07 |
| | `/app/access-denied` | `AccessDeniedPage` | Phase 07 |

---

## 3. Backward-Compatible Legacy Redirects

Legacy Phase 04/06 paths redirect cleanly (`replace: true`) so existing bookmarks never break:
`/app/generator` → `/app/ai/generate`, `/app/editor` → `/app/email/compose`, `/app/smart-reply` → `/app/ai/smart-reply`, `/app/translator` → `/app/ai/translate`, `/app/summarizer` → `/app/ai/summarize`, `/app/subject-generator` → `/app/ai/subject`, `/app/my-templates` → `/app/templates/saved`, `/app/history` → `/app/email/history`, `/app/inbox` → `/app/email/inbox`, `/app/drafts` → `/app/email/drafts`, `/app/sent` → `/app/email/sent`, `/app/scheduled` → `/app/email/scheduled`.

---

## 4. Breadcrumbs & Quick Search

- `getBreadcrumbsForPath(pathname)` in `src/app/navigation.js` resolves hierarchical breadcrumbs automatically for both `Navbar` and page headers.
- `QuickSearchModal` (`⌘K` / `Ctrl+K`) indexes `ALL_APP_ROUTES` with keyboard navigation (`↑`, `↓`, `Enter`, `Esc`), clear-search button, and honest empty-search feedback.
