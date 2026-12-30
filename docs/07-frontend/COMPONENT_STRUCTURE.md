# MailGenius AI — Component Structure (Phase 07)

**Status:** `[UPDATED — PHASE 07]`

---

## 1. AppShell Components (`src/components/layout/AppShell/`)

| Component | Responsibility |
|---|---|
| `AppShell.jsx` | Full-viewport flex container pairing persistent left `Sidebar` with right column (`Navbar` + `MainContent`). |
| `Sidebar.jsx` | Brand header, desktop collapse toggle, primary Compose Email CTA, 7 collapsible navigation groups (persisted in `mg_sidebar_groups_v1`, auto-expanding active group), desktop rail & mobile slide-over drawer. |
| `SidebarItem.jsx` | Active/prefix route matching, nested child route rendering, collapsed icon tooltips, numeric badges rendered strictly when `count > 0`. |
| `Navbar.jsx` | Mobile drawer toggle, desktop collapse toggle, live `Breadcrumbs`, `⌘K` global search trigger, Help shortcut, Theme toggle (synced to `UserPreferences`), `NotificationPanel`, and `UserMenu`. |
| `NotificationPanel.jsx` | Popover backed by `notificationService.getNotifications()`, category tabs (`All`, `Account`, `Emails`, `AI`, `System`), loading/error/empty states, link to `/app/settings/notifications`. |
| `UserMenu.jsx` | Displays real avatar/initials, full name, email, role label, theme switcher, account shortcuts, and real `logout()` invocation. |
| `QuickSearchModal.jsx` | Accessible combobox modal searching `ALL_APP_ROUTES` with keyboard navigation and clear-query control. |
| `MainContent.jsx` | Independent scroll container (`data-scroll-region="main"`) that resets scroll position on pathname change. |

---

## 2. Dashboard Components (`src/components/dashboard/`)

- `WelcomeSection.jsx`
- `OverviewCards.jsx`
- `QuickActions.jsx`
- `RecentActivity.jsx`
- `ProductivityOverview.jsx`
- `GettingStartedCard.jsx`

---

## 3. Reusable Module Layout (`src/components/layout/ModuleWorkspaceShell.jsx`)

Standardizes `PageContainer`, `PageHeader`, breadcrumbs, loading `Skeleton`, `ErrorState`, honest `EmptyState`, contextual actions, and prepared scope summary across all Phase 07 module pages (`EmailWorkspacePage`, `AiToolsPage`, `TemplatesPage`, `IntegrationsPage`, `DocumentsPage`, `VoiceToEmailPage`, `AutomationPage`, `AnalyticsPage`).
