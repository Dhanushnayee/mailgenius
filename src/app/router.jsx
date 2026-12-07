import { Suspense } from 'react';
import { Navigate, createBrowserRouter } from 'react-router-dom';
import PublicLayout from '@/components/layout/PublicLayout';
import AuthLayout from '@/components/layout/AuthLayout';
import { AppShell } from '@/components/layout/AppShell';
import PageLoader from '@/components/layout/PageLoader';
import RouteErrorFallback from '@/components/layout/RouteErrorFallback';
import ProtectedRoute from '@/components/auth/ProtectedRoute';
import GuestOnlyRoute from '@/components/auth/GuestOnlyRoute';
import HomePage from '@/pages/HomePage';
import NotFoundPage from '@/pages/NotFoundPage';
import AccessDeniedPage from '@/pages/AccessDeniedPage';
import { lazyWithRetry } from '@/utils/lazyWithRetry';

// Lazy-loaded route modules keep the initial bundle lean as future phases grow
const RoadmapPage = lazyWithRetry(() => import('@/pages/RoadmapPage'));
const PublicPlaceholderPage = lazyWithRetry(() => import('@/pages/public/PublicPlaceholderPage'));
const RegisterPage = lazyWithRetry(() => import('@/pages/auth/RegisterPage'));
const LoginPage = lazyWithRetry(() => import('@/pages/auth/LoginPage'));
const VerifyEmailPage = lazyWithRetry(() => import('@/pages/auth/VerifyEmailPage'));
const ForgotPasswordPage = lazyWithRetry(() => import('@/pages/auth/ForgotPasswordPage'));
const ResetPasswordPage = lazyWithRetry(() => import('@/pages/auth/ResetPasswordPage'));
const DashboardPage = lazyWithRetry(() => import('@/pages/app/DashboardPage'));
const OnboardingWizardPage = lazyWithRetry(() => import('@/pages/app/OnboardingWizardPage'));
const ProfileOverviewPage = lazyWithRetry(() => import('@/pages/app/ProfileOverviewPage'));
const ProfileEditPage = lazyWithRetry(() => import('@/pages/app/ProfileEditPage'));
const PreferencesHubPage = lazyWithRetry(() => import('@/pages/app/PreferencesHubPage'));
const SettingsLayout = lazyWithRetry(() => import('@/pages/app/settings/SettingsLayout'));
const AccountSettingsPage = lazyWithRetry(() => import('@/pages/app/settings/AccountSettingsPage'));
const WritingPreferencesPage = lazyWithRetry(() => import('@/pages/app/settings/WritingPreferencesPage'));
const ApplicationPreferencesPage = lazyWithRetry(
  () => import('@/pages/app/settings/ApplicationPreferencesPage'),
);
const NotificationPreferencesPage = lazyWithRetry(
  () => import('@/pages/app/settings/NotificationPreferencesPage'),
);
const SecuritySettingsPage = lazyWithRetry(() => import('@/pages/app/settings/SecuritySettingsPage'));
const ConnectedAccountsPage = lazyWithRetry(() => import('@/pages/app/settings/ConnectedAccountsPage'));
const PrivacyDataPage = lazyWithRetry(() => import('@/pages/app/settings/PrivacyDataPage'));
const EmailWorkspacePage = lazyWithRetry(() => import('@/pages/app/email/EmailWorkspacePage'));
const ComposeEmailPage = lazyWithRetry(() => import('@/pages/app/email/ComposeEmailPage'));
const SentEmailsPage = lazyWithRetry(() => import('@/pages/app/email/SentEmailsPage'));
const DraftsPage = lazyWithRetry(() => import('@/pages/app/email/DraftsPage'));
const AIEngineStatusPage = lazyWithRetry(() => import('@/pages/app/ai/AIEngineStatusPage'));
const AIEmailGeneratorPage = lazyWithRetry(() => import('@/pages/app/ai/AIEmailGeneratorPage'));
const AIWritingToolPage = lazyWithRetry(() => import('@/pages/app/ai/AIWritingToolPage'));
const SmartReplyPage = lazyWithRetry(() => import('@/pages/app/ai/SmartReplyPage'));
const EmailSummarizerPage = lazyWithRetry(() => import('@/pages/app/ai/EmailSummarizerPage'));
const EmailTranslatorPage = lazyWithRetry(() => import('@/pages/app/ai/EmailTranslatorPage'));
const SubjectGeneratorPage = lazyWithRetry(() => import('@/pages/app/ai/SubjectGeneratorPage'));
const TemplatesPage = lazyWithRetry(() => import('@/pages/app/templates/TemplatesPage'));
const TemplateEditorPage = lazyWithRetry(() => import('@/pages/app/templates/TemplateEditorPage'));
const EmailHistoryPage = lazyWithRetry(() => import('@/pages/app/email/EmailHistoryPage'));
const DraftVersionsPage = lazyWithRetry(() => import('@/pages/app/email/DraftVersionsPage'));
const AdvancedSearchPage = lazyWithRetry(() => import('@/pages/app/search/AdvancedSearchPage'));
const IntegrationsPage = lazyWithRetry(() => import('@/pages/app/integrations/IntegrationsPage'));
const DocumentsPage = lazyWithRetry(() => import('@/pages/app/documents/DocumentsPage'));
const DocumentAIPage = lazyWithRetry(() => import('@/pages/app/documents/DocumentAIPage'));
const ResumeAIPage = lazyWithRetry(() => import('@/pages/app/resume/ResumeAIPage'));
const VoiceToEmailPage = lazyWithRetry(() => import('@/pages/app/voice/VoiceToEmailPage'));
const VoiceEmailPage = lazyWithRetry(() => import('@/pages/app/voice/VoiceEmailPage'));
const AutomationPage = lazyWithRetry(() => import('@/pages/app/automation/AutomationPage'));
const AnalyticsPage = lazyWithRetry(() => import('@/pages/app/analytics/AnalyticsPage'));
const BillingPage = lazyWithRetry(() => import('@/pages/app/billing/BillingPage'));
const PlansPage = lazyWithRetry(() => import('@/pages/app/billing/PlansPage'));
const NotificationsPage = lazyWithRetry(() => import('@/pages/app/notifications/NotificationsPage'));
const AdminLayout = lazyWithRetry(() => import('@/pages/admin/AdminLayout'));
const AdminDashboardPage = lazyWithRetry(() => import('@/pages/admin/AdminDashboardPage'));
const HelpSupportPage = lazyWithRetry(() => import('@/pages/app/help/HelpSupportPage'));
const GmailInboxPage = lazyWithRetry(() => import('@/pages/app/inbox/GmailInboxPage'));
const GmailMessagePage = lazyWithRetry(() => import('@/pages/app/inbox/GmailMessagePage'));
const GmailThreadPage = lazyWithRetry(() => import('@/pages/app/inbox/GmailThreadPage'));
const GmailDraftsPage = lazyWithRetry(() => import('@/pages/app/inbox/GmailDraftsPage'));
const GmailSyncPage = lazyWithRetry(() => import('@/pages/app/inbox/GmailSyncPage'));

function withSuspense(element) {
  return <Suspense fallback={<PageLoader />}>{element}</Suspense>;
}

/**
 * Legacy Phase 04/06 route slugs redirected cleanly to canonical Phase 07 module paths.
 */
const LEGACY_APP_REDIRECTS = [
  { from: 'generator', to: '/app/ai/generate' },
  { from: 'editor', to: '/app/email/compose' },
  { from: 'smart-reply', to: '/app/ai/smart-reply' },
  { from: 'translator', to: '/app/ai/translate' },
  { from: 'summarizer', to: '/app/ai/summarize' },
  { from: 'subject-generator', to: '/app/ai/subject-generator' },
  { from: 'my-templates', to: '/app/templates/saved' },
  { from: 'history', to: '/app/email/history' },
  { from: 'drafts', to: '/app/email/drafts' },
  { from: 'sent', to: '/app/email/sent' },
  { from: 'scheduled', to: '/app/email/scheduled' },
];

/**
 * Centralized application router covering public, auth, and protected workspace shells.
 * ProtectedRoute enforces frontend session, email-verification, onboarding, and RBAC gating;
 * backend APIs independently validate HttpOnly JWT cookies, verification status, and roles.
 */
export const router = createBrowserRouter([
  // Public routes
  {
    path: '/',
    element: <PublicLayout />,
    errorElement: <RouteErrorFallback />,
    children: [
      { index: true, element: <HomePage /> },
      { path: 'features', element: withSuspense(<PublicPlaceholderPage pageKey="features" />) },
      { path: 'pricing', element: withSuspense(<PublicPlaceholderPage pageKey="pricing" />) },
      { path: 'about', element: withSuspense(<PublicPlaceholderPage pageKey="about" />) },
      { path: 'contact', element: withSuspense(<PublicPlaceholderPage pageKey="contact" />) },
      { path: 'roadmap', element: withSuspense(<RoadmapPage />) },
    ],
  },

  // Guest-only authentication routes (redirect verified signed-in users to workspace)
  {
    element: (
      <GuestOnlyRoute>
        <AuthLayout />
      </GuestOnlyRoute>
    ),
    errorElement: <RouteErrorFallback />,
    children: [
      { path: '/register', element: withSuspense(<RegisterPage />) },
      { path: '/login', element: withSuspense(<LoginPage />) },
      { path: '/forgot-password', element: withSuspense(<ForgotPasswordPage />) },
      { path: '/reset-password', element: withSuspense(<ResetPasswordPage />) },
    ],
  },

  // Email OTP verification route (accessible to guests & unverified users; redirects verified users)
  {
    element: <AuthLayout />,
    errorElement: <RouteErrorFallback />,
    children: [{ path: '/verify-email', element: withSuspense(<VerifyEmailPage />) }],
  },

  // Protected workspace application routes (persistent AppShell with independent scroll regions)
  {
    path: '/app',
    element: (
      <ProtectedRoute>
        <AppShell />
      </ProtectedRoute>
    ),
    errorElement: <RouteErrorFallback />,
    children: [
      { index: true, element: <Navigate to="/app/dashboard" replace /> },
      { path: 'dashboard', element: withSuspense(<DashboardPage />) },
      { path: 'onboarding', element: withSuspense(<OnboardingWizardPage />) },

      // Email Workspace & Phase 15 Read-Only Gmail Inbox
      { path: 'email', element: <Navigate to="/app/email/drafts" replace /> },
      { path: 'email/compose', element: withSuspense(<ComposeEmailPage />) },
      { path: 'email/inbox', element: <Navigate to="/app/inbox" replace /> },
      { path: 'inbox', element: withSuspense(<GmailInboxPage />) },
      { path: 'inbox/drafts', element: withSuspense(<GmailDraftsPage />) },
      { path: 'inbox/sync', element: withSuspense(<GmailSyncPage />) },
      { path: 'inbox/labels/:labelId', element: withSuspense(<GmailInboxPage />) },
      { path: 'inbox/threads/:threadId', element: withSuspense(<GmailThreadPage />) },
      { path: 'inbox/:messageId', element: withSuspense(<GmailMessagePage />) },
      { path: 'email/sent', element: withSuspense(<SentEmailsPage />) },
      { path: 'email/sent/:attemptId', element: withSuspense(<SentEmailsPage />) },
      { path: 'email/drafts', element: withSuspense(<DraftsPage />) },
      { path: 'email/drafts/:id/versions', element: withSuspense(<DraftVersionsPage />) },
      {
        path: 'email/scheduled',
        element: withSuspense(<EmailWorkspacePage section="scheduled" />),
      },
      { path: 'email/history', element: withSuspense(<EmailHistoryPage />) },
      { path: 'history/:id', element: withSuspense(<EmailHistoryPage />) },
      { path: 'search', element: withSuspense(<AdvancedSearchPage />) },

      // AI Tools
      { path: 'ai', element: <Navigate to="/app/ai/status" replace /> },
      { path: 'ai/status', element: withSuspense(<AIEngineStatusPage />) },
      { path: 'ai/generate', element: withSuspense(<AIEmailGeneratorPage />) },
      { path: 'ai/rewrite', element: withSuspense(<AIWritingToolPage tool="rewrite" />) },
      { path: 'ai/grammar', element: withSuspense(<AIWritingToolPage tool="grammar" />) },
      { path: 'ai/tone', element: withSuspense(<AIWritingToolPage tool="tone" />) },
      { path: 'ai/shorten', element: withSuspense(<AIWritingToolPage tool="shorten" />) },
      { path: 'ai/expand', element: withSuspense(<AIWritingToolPage tool="expand" />) },
      { path: 'ai/improve', element: withSuspense(<AIWritingToolPage tool="improve" />) },
      { path: 'ai/smart-reply', element: withSuspense(<SmartReplyPage />) },
      { path: 'ai/summarize', element: withSuspense(<EmailSummarizerPage />) },
      { path: 'ai/translate', element: withSuspense(<EmailTranslatorPage />) },
      { path: 'ai/subject-generator', element: withSuspense(<SubjectGeneratorPage />) },
      { path: 'ai/subject', element: <Navigate to="/app/ai/subject-generator" replace /> },

      // Productivity
      { path: 'templates', element: withSuspense(<TemplatesPage section="all" />) },
      { path: 'templates/create', element: withSuspense(<TemplateEditorPage />) },
      { path: 'templates/:id/edit', element: withSuspense(<TemplateEditorPage />) },
      { path: 'templates/saved', element: withSuspense(<TemplatesPage section="saved" />) },
      {
        path: 'templates/categories',
        element: withSuspense(<TemplatesPage section="categories" />),
      },
      { path: 'documents', element: withSuspense(<DocumentsPage />) },
      { path: 'document-ai', element: withSuspense(<DocumentAIPage />) },
      { path: 'document-ai/:documentId', element: withSuspense(<DocumentAIPage />) },
      {
        path: 'document-ai/:documentId/chat',
        element: withSuspense(<DocumentAIPage initialTab="chat" />),
      },
      { path: 'resume-ai', element: withSuspense(<ResumeAIPage />) },
      { path: 'resume-ai/upload', element: withSuspense(<ResumeAIPage defaultShowUpload />) },
      { path: 'resume-ai/:resumeId', element: withSuspense(<ResumeAIPage />) },
      {
        path: 'resume-ai/:resumeId/analysis',
        element: withSuspense(<ResumeAIPage initialTab="analysis" />),
      },
      { path: 'voice', element: withSuspense(<VoiceToEmailPage />) },
      { path: 'voice-email', element: withSuspense(<VoiceEmailPage />) },
      { path: 'follow-ups', element: withSuspense(<AutomationPage section="follow-ups" />) },
      { path: 'automation', element: withSuspense(<AutomationPage section="automation" />) },
      { path: 'automations', element: withSuspense(<AutomationPage section="automation" />) },

      // Integrations
      { path: 'integrations', element: <Navigate to="/app/integrations/gmail" replace /> },
      {
        path: 'integrations/gmail',
        element: withSuspense(<IntegrationsPage section="gmail" />),
      },
      { path: 'integrations/apps', element: withSuspense(<IntegrationsPage section="apps" />) },

      // Insights
      { path: 'analytics', element: withSuspense(<AnalyticsPage section="analytics" />) },
      { path: 'analytics/usage', element: withSuspense(<AnalyticsPage section="usage" />) },

      // Account & Phase 06 Profile/Settings
      { path: 'profile', element: withSuspense(<ProfileOverviewPage />) },
      { path: 'profile/edit', element: withSuspense(<ProfileEditPage />) },
      { path: 'preferences', element: withSuspense(<PreferencesHubPage />) },
      {
        path: 'settings',
        element: withSuspense(<SettingsLayout />),
        children: [
          { index: true, element: <Navigate to="/app/settings/account" replace /> },
          { path: 'account', element: withSuspense(<AccountSettingsPage />) },
          { path: 'writing', element: withSuspense(<WritingPreferencesPage />) },
          { path: 'application', element: withSuspense(<ApplicationPreferencesPage />) },
          { path: 'notifications', element: withSuspense(<NotificationPreferencesPage />) },
          { path: 'connected-accounts', element: withSuspense(<ConnectedAccountsPage />) },
          { path: 'security', element: withSuspense(<SecuritySettingsPage />) },
          { path: 'privacy', element: withSuspense(<PrivacyDataPage />) },
        ],
      },
      { path: 'help', element: withSuspense(<HelpSupportPage />) },
      { path: 'access-denied', element: <AccessDeniedPage /> },
      { path: 'billing', element: withSuspense(<BillingPage />) },
      { path: 'plans', element: withSuspense(<PlansPage />) },
      { path: 'subscription', element: withSuspense(<BillingPage />) },
      { path: 'notifications', element: withSuspense(<NotificationsPage />) },

      // Backward-compatible legacy Phase 04/06 redirects
      ...LEGACY_APP_REDIRECTS.map((redirect) => ({
        path: redirect.from,
        element: <Navigate to={redirect.to} replace />,
      })),

      { path: '*', element: <NotFoundPage /> },
    ],
  },

  // Dedicated Phase 19 Platform Admin Console (strictly gated by RBAC on frontend & backend)
  {
    path: '/admin',
    element: (
      <ProtectedRoute allowedRoles={['admin']}>
        {withSuspense(<AdminLayout />)}
      </ProtectedRoute>
    ),
    errorElement: <RouteErrorFallback />,
    children: [
      { index: true, element: withSuspense(<AdminDashboardPage initialTab="overview" />) },
      { path: 'users', element: withSuspense(<AdminDashboardPage initialTab="users" />) },
      { path: 'subscriptions', element: withSuspense(<AdminDashboardPage initialTab="subscriptions" />) },
      { path: 'usage', element: withSuspense(<AdminDashboardPage initialTab="usage" />) },
      { path: 'audit', element: withSuspense(<AdminDashboardPage initialTab="audit" />) },
      { path: 'health', element: withSuspense(<AdminDashboardPage initialTab="health" />) },
      { path: '*', element: <Navigate to="/admin" replace /> },
    ],
  },

  // Global 404 fallback
  {
    path: '*',
    element: (
      <PublicLayout>
        <NotFoundPage />
      </PublicLayout>
    ),
  },
]);
