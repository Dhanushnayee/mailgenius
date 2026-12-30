# MailGenius AI — Frontend Architecture (Phase 07)

**Status:** `[UPDATED — PHASE 07]`  
**Stack:** React 19, JavaScript (`.js`/`.jsx` only), Vite 8, Tailwind CSS v4, React Router 7, Axios, Lucide React

---

## 1. Architectural Principles

1. **Single Authenticated Application Shell:** All `/app/*` routes render inside one shared `AppShell` (`src/components/layout/AppShell/AppShell.jsx`). Individual pages never mount their own sidebar or navbar instances.
2. **Independent Scroll Regions:**
   - Outer shell locks to `h-dvh w-full overflow-hidden`.
   - Left `Sidebar` navigation list owns `data-scroll-region="sidebar"` (`min-h-0 flex-1 overflow-y-auto overscroll-contain`).
   - Right `MainContent` workspace owns `data-scroll-region="main"` (`min-w-0 flex-1 overflow-y-auto overscroll-contain`), automatically resetting `scrollTop` on route transitions.
3. **Centralized State & Data Boundaries:**
   - `AuthContext` (`src/context/AuthContext.jsx`): Session lifecycle via HttpOnly JWT cookies + single-flight refresh.
   - `UserProfileContext` (`src/context/UserProfileContext.jsx`): Persisted profile & preference state synced with PostgreSQL and `ThemeContext`.
   - `SidebarContext` (`src/context/SidebarContext.jsx`): Desktop collapsed state (`mg_sidebar_collapsed`) and mobile drawer visibility.
   - `ThemeContext` & `ToastContext`: Semantic Light/Dark/System themes and accessible toast notifications.
4. **Thin Service Modules (`src/services/`):**
   - `apiClient.js`: Shared Axios client (`withCredentials: true`, CSRF header injection, single-flight token refresh).
   - `authService.js`, `profileService.js`, `dashboardService.js`, `navigationService.js`, `notificationService.js`.
5. **Route-Level Code Splitting:** All authenticated workspace pages in `src/app/router.jsx` are lazy-loaded via `React.lazy()` + `<Suspense fallback={<PageLoader />}>`.

---

## 2. Folder Layout (`src/`)

```text
src/
  app/
    navigation.js          # Single source of truth for 7 nav groups, 27+ routes & breadcrumbs
    queryClient.js         # Shared TanStack Query client
    router.jsx             # Centralized React Router 7 configuration + legacy redirects
  components/
    auth/                  # ProtectedRoute (auth + verification + onboarding + RBAC), GuestOnlyRoute
    dashboard/             # WelcomeSection, OverviewCards, QuickActions, RecentActivity, ProductivityOverview, GettingStartedCard
    layout/
      AppShell/            # AppShell, Sidebar, SidebarItem, Navbar, NotificationPanel, UserMenu, QuickSearchModal, MainContent
      ModuleWorkspaceShell.jsx
      PageContainer.jsx
      PageHeader.jsx
      PageLoader.jsx
      PublicLayout.jsx
      AuthLayout.jsx
    profile/               # AvatarUploader (Phase 06)
    ui/                    # 24 reusable design-system primitives (Phase 04)
  context/                 # Auth, UserProfile, Sidebar, Theme, Toast contexts
  hooks/                   # Custom hooks (useAuth, useUserProfile, useSidebar, useTheme, useToast, useDocumentTitle)
  pages/
    app/
      DashboardPage.jsx
      PreferencesHubPage.jsx
      email/EmailWorkspacePage.jsx
      ai/AiToolsPage.jsx
      templates/TemplatesPage.jsx
      integrations/IntegrationsPage.jsx
      documents/DocumentsPage.jsx
      voice/VoiceToEmailPage.jsx
      automation/AutomationPage.jsx
      analytics/AnalyticsPage.jsx
      help/HelpSupportPage.jsx
      settings/*           # Phase 06 nested settings routes
    auth/*                 # Phase 05 auth pages + Phase 07 env-gated Demo Login on LoginPage
    AccessDeniedPage.jsx
    NotFoundPage.jsx
  services/                # Axios API modules
  styles/                  # Design tokens, light/dark themes, utility classes
  test/                    # auth.test.jsx, profile.test.jsx, phase7.test.jsx
  utils/                   # env.js, cn.js, authValidation.js
```
