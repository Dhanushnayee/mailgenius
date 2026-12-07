import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { AuthProvider } from '@/context/AuthContext';
import { UserProfileProvider } from '@/context/UserProfileContext';
import { ToastProvider } from '@/context/ToastContext';
import { ThemeProvider } from '@/context/ThemeContext';
import { SidebarProvider } from '@/context/SidebarContext';
import ProtectedRoute from '@/components/auth/ProtectedRoute';
import { AppShell } from '@/components/layout/AppShell';
import DashboardPage from '@/pages/app/DashboardPage';
import EmailWorkspacePage from '@/pages/app/email/EmailWorkspacePage';
import AiToolsPage from '@/pages/app/ai/AiToolsPage';
import TemplatesPage from '@/pages/app/templates/TemplatesPage';
import IntegrationsPage from '@/pages/app/integrations/IntegrationsPage';
import AnalyticsPage from '@/pages/app/analytics/AnalyticsPage';
import PreferencesHubPage from '@/pages/app/PreferencesHubPage';
import HelpSupportPage from '@/pages/app/help/HelpSupportPage';
import LoginPage from '@/pages/auth/LoginPage';
import { authService } from '@/services/authService';
import { profileService } from '@/services/profileService';
import { dashboardService } from '@/services/dashboardService';
import { notificationService } from '@/services/notificationService';

vi.mock('@/services/authService', () => ({
  authService: {
    fetchCsrf: vi.fn(),
    register: vi.fn(),
    verifyEmail: vi.fn(),
    resendOtp: vi.fn(),
    login: vi.fn(),
    demoLogin: vi.fn(),
    getCurrentUser: vi.fn(),
    refresh: vi.fn(),
    logout: vi.fn(),
    requestPasswordReset: vi.fn(),
    confirmPasswordReset: vi.fn(),
    getDemoConfig: vi.fn(),
  },
}));

vi.mock('@/services/profileService', () => ({
  resolveAvatarUrl: (path) =>
    path ? `http://localhost:8000${path.startsWith('/') ? path : `/${path}`}` : '',
  profileService: {
    getProfile: vi.fn(),
    updateProfile: vi.fn(),
    uploadAvatar: vi.fn(),
    removeAvatar: vi.fn(),
    getOnboarding: vi.fn(),
    saveOnboardingProgress: vi.fn(),
    completeOnboarding: vi.fn(),
    getPreferences: vi.fn(),
    updatePreferences: vi.fn(),
    changePassword: vi.fn(),
    requestEmailChange: vi.fn(),
    confirmEmailChange: vi.fn(),
    getAccountExport: vi.fn(),
    downloadAccountExport: vi.fn(),
    requestAccountDeletion: vi.fn(),
    confirmAccountDeletion: vi.fn(),
  },
}));

vi.mock('@/services/dashboardService', () => ({
  dashboardService: {
    getOverview: vi.fn(),
    getActivity: vi.fn(),
    getProductivity: vi.fn(),
    getGettingStarted: vi.fn(),
  },
}));

vi.mock('@/services/notificationService', () => ({
  notificationService: {
    getNotifications: vi.fn(),
    getUnreadCount: vi.fn(),
  },
}));

const BASE_USER = {
  id: 'user-701',
  full_name: 'Aarav Patel',
  first_name: 'Aarav',
  last_name: 'Patel',
  email: 'aarav@example.com',
  is_email_verified: true,
  is_active: true,
  account_status: 'active',
  role: 'individual',
  role_label: 'Individual',
  is_staff: false,
  onboarding_completed: true,
  has_avatar: false,
  avatar_url: '',
};

const BASE_PROFILE = {
  id: 'prof-701',
  user_id: 'user-701',
  full_name: 'Aarav Patel',
  email: 'aarav@example.com',
  timezone: 'Asia/Kolkata',
  preferred_language: 'en',
  job_title: 'Product Manager',
  company: 'MailGenius Labs',
  profile_completion_percentage: 86,
  onboarding_completed: true,
};

const BASE_PREFERENCES = {
  default_email_tone: 'professional',
  default_email_length: 'medium',
  writing_style: 'clear',
  preferred_writing_language: 'en',
  interface_language: 'en',
  theme: 'light',
  timezone: 'Asia/Kolkata',
  email_notifications: true,
  security_alerts: true,
  product_updates: false,
  weekly_summary: true,
  ai_usage_alerts: true,
};

const OVERVIEW_DATA = {
  generated_at: '2026-12-05T08:00:00Z',
  user_summary: {
    id: 'user-701',
    full_name: 'Aarav Patel',
    first_name: 'Aarav',
    email: 'aarav@example.com',
    role: 'individual',
    role_label: 'Individual',
    onboarding_completed: true,
    profile_completion_percentage: 86,
    timezone: 'Asia/Kolkata',
    default_email_tone: 'professional',
  },
  metrics: [
    {
      key: 'total_emails_created',
      label: 'Total Emails Created',
      value: null,
      available: false,
      status_label: 'Available in Phase 08',
      planned_phase: 'Phase 08',
      route: '/app/email/compose',
    },
    {
      key: 'emails_sent',
      label: 'Emails Sent',
      value: null,
      available: false,
      status_label: 'Available in Phase 16',
      planned_phase: 'Phase 16',
      route: '/app/email/sent',
    },
    {
      key: 'draft_emails',
      label: 'Draft Emails',
      value: null,
      available: false,
      status_label: 'Available in Phase 08',
      planned_phase: 'Phase 08',
      route: '/app/email/drafts',
    },
    {
      key: 'ai_generations',
      label: 'AI Generations',
      value: null,
      available: false,
      status_label: 'Available in Phase 09',
      planned_phase: 'Phase 09',
      route: '/app/ai/generate',
    },
    {
      key: 'scheduled_emails',
      label: 'Scheduled Emails',
      value: null,
      available: false,
      status_label: 'Available in Phase 18',
      planned_phase: 'Phase 18',
      route: '/app/email/scheduled',
    },
    {
      key: 'connected_gmail_accounts',
      label: 'Connected Gmail Accounts',
      value: 0,
      available: false,
      status_label: 'OAuth in Phase 14',
      planned_phase: 'Phase 14',
      route: '/app/integrations/gmail',
    },
  ],
  account_metrics: {
    profile_completion_percentage: 86,
    account_activity_events: 2,
    enabled_notification_channels: 4,
    total_notification_channels: 5,
    configured_use_cases: 2,
  },
};

const ACTIVITY_DATA = {
  category: 'all',
  items: [
    {
      id: 'evt-1',
      action: 'profile_updated',
      category: 'profile',
      title: 'Profile updated',
      description: 'Updated professional details in PostgreSQL.',
      created_at: '2026-12-05T07:45:00Z',
    },
  ],
  total_count: 1,
  available_categories: ['all', 'profile', 'preferences', 'security', 'account', 'email', 'ai'],
  source_available: true,
  notice: null,
};

const PRODUCTIVITY_DATA = {
  generated_at: '2026-12-05T08:00:00Z',
  email_creation_trends: {
    available: false,
    planned_phase: 'Phase 08 & Phase 19',
    series: [],
    message: 'Email creation trends populate once email drafting is active in Phase 08.',
  },
  ai_usage_overview: {
    available: false,
    planned_phase: 'Phase 09 & Phase 19',
    monthly_used: null,
    monthly_limit: null,
    default_tone: 'professional',
    default_length: 'medium',
    preferred_language: 'en',
    writing_style: 'clear',
    message: 'AI generation usage tracking connects with Gemini integration in Phase 09.',
  },
  workspace_readiness: {
    profile_completion_percentage: 86,
    missing_profile_fields: ['bio'],
    onboarding_completed: true,
    enabled_notification_channels: 4,
    total_notification_channels: 5,
    account_events_last_7_days: 3,
    daily_account_activity: [
      { date: '2026-11-29', events: 0 },
      { date: '2026-11-30', events: 1 },
      { date: '2026-12-01', events: 0 },
      { date: '2026-12-02', events: 0 },
      { date: '2026-12-03', events: 1 },
      { date: '2026-12-04', events: 0 },
      { date: '2026-12-05', events: 1 },
    ],
  },
};

const GETTING_STARTED_DATA = {
  completed_count: 2,
  total_count: 5,
  completion_percentage: 40,
  steps: [
    {
      id: 'configure_preferences',
      step_number: 1,
      title: 'Configure preferences',
      description: 'Set your default AI tone, email length, signature, theme, and notifications.',
      completed: true,
      available: true,
      status: 'completed',
      planned_phase: 'Phase 06',
      route: '/app/preferences',
      cta_label: 'Review preferences',
    },
    {
      id: 'complete_profile',
      step_number: 2,
      title: 'Complete your profile',
      description: 'Add role, company, and timezone details.',
      completed: true,
      available: true,
      status: 'completed',
      planned_phase: 'Phase 06',
      route: '/app/profile',
      cta_label: 'View profile',
    },
    {
      id: 'connect_gmail',
      step_number: 3,
      title: 'Connect Gmail account',
      description: 'Authorize Gmail via Google OAuth 2.0 in Phase 14.',
      completed: false,
      available: false,
      status: 'upcoming',
      planned_phase: 'Phase 14',
      route: '/app/integrations/gmail',
      cta_label: 'View integration',
    },
  ],
};

function renderWithProviders(ui, { initialEntries = ['/app/dashboard'], user = BASE_USER } = {}) {
  if (user) {
    authService.getCurrentUser.mockResolvedValue({ success: true, data: { user } });
  } else {
    authService.getCurrentUser.mockRejectedValue({ status: 401, message: 'Unauthorized' });
  }

  return render(
    <ThemeProvider>
      <ToastProvider>
        <AuthProvider>
          <UserProfileProvider>
            <SidebarProvider>
              <MemoryRouter initialEntries={initialEntries}>{ui}</MemoryRouter>
            </SidebarProvider>
          </UserProfileProvider>
        </AuthProvider>
      </ToastProvider>
    </ThemeProvider>,
  );
}

beforeEach(() => {
  vi.clearAllMocks();
  localStorage.clear();
  authService.fetchCsrf.mockResolvedValue({ success: true });
  authService.logout.mockResolvedValue({ success: true });
  authService.getDemoConfig.mockResolvedValue({ success: true, data: { enabled: false } });
  profileService.getProfile.mockResolvedValue({
    success: true,
    data: { profile: BASE_PROFILE, user: BASE_USER },
  });
  profileService.getPreferences.mockResolvedValue({
    success: true,
    data: { preferences: BASE_PREFERENCES },
  });
  dashboardService.getOverview.mockResolvedValue({ success: true, data: OVERVIEW_DATA });
  dashboardService.getActivity.mockResolvedValue({ success: true, data: ACTIVITY_DATA });
  dashboardService.getProductivity.mockResolvedValue({ success: true, data: PRODUCTIVITY_DATA });
  dashboardService.getGettingStarted.mockResolvedValue({
    success: true,
    data: GETTING_STARTED_DATA,
  });
  notificationService.getNotifications.mockResolvedValue({
    success: true,
    data: { items: [], unread_count: 0, delivery_active: false },
  });
  notificationService.getUnreadCount.mockResolvedValue({
    success: true,
    data: { unread_count: 0 },
  });
});

describe('Phase 7 — AppShell, Sidebar, Navbar, Search & Notifications', () => {
  it('renders all 7 sidebar groups, independent scroll regions, and persists sidebar collapse state', async () => {
    const user = userEvent.setup();

    const { container } = renderWithProviders(
      <Routes>
        <Route path="/app" element={<AppShell />}>
          <Route path="dashboard" element={<DashboardPage />} />
        </Route>
      </Routes>,
    );

    const sidebarRegion = container.querySelector('[data-scroll-region="sidebar"]');
    expect(sidebarRegion).toBeInTheDocument();
    expect(container.querySelector('[data-scroll-region="main"]')).toBeInTheDocument();

    const sidebar = within(sidebarRegion);
    await waitFor(() => {
      expect(sidebar.getByText('Overview')).toBeInTheDocument();
    });

    expect(sidebar.getByText('Email Workspace')).toBeInTheDocument();
    expect(sidebar.getByText('AI Tools')).toBeInTheDocument();
    expect(sidebar.getByText('Productivity')).toBeInTheDocument();
    expect(sidebar.getByText('Integrations')).toBeInTheDocument();
    expect(sidebar.getByText('Insights')).toBeInTheDocument();
    expect(sidebar.getByText('Account')).toBeInTheDocument();

    // Collapse sidebar and verify persistence in localStorage
    const collapseBtns = screen.getAllByRole('button', { name: /collapse sidebar/i });
    await user.click(collapseBtns[0]);
    expect(localStorage.getItem('mg_sidebar_collapsed')).toBe('true');
  });

  it('opens global search, filters workspace routes, clears input, and opens NotificationPanel with honest empty state', async () => {
    const user = userEvent.setup();

    renderWithProviders(
      <Routes>
        <Route path="/app" element={<AppShell />}>
          <Route path="dashboard" element={<DashboardPage />} />
          <Route path="ai/translate" element={<AiToolsPage tool="translate" />} />
        </Route>
      </Routes>,
    );

    const notifButton = await screen.findByRole('button', { name: /^notifications$/i });

    // Open notifications panel -> real API returns honest empty state
    await user.click(notifButton);
    await waitFor(() => {
      expect(notificationService.getNotifications).toHaveBeenCalled();
      expect(screen.getByText(/you're all caught up/i)).toBeInTheDocument();
    });

    // Open Quick Search modal
    await user.click(screen.getAllByRole('button', { name: /open global workspace search/i })[0]);
    const searchInput = await screen.findByPlaceholderText(/search pages/i);
    await user.type(searchInput, 'Translator');
    expect(screen.getAllByText('Email Translator').length).toBeGreaterThan(0);

    // Clear search button
    await user.click(screen.getByRole('button', { name: /clear search/i }));
    expect(searchInput).toHaveValue('');

    // Non-matching query displays honest empty state
    await user.type(searchInput, 'xyznonexistent');
    expect(screen.getByText(/no matching workspace pages/i)).toBeInTheDocument();
  });
});

describe('Phase 7 — API-Backed Dashboard & Activity Filtering', () => {
  it('loads real overview cards, personalized greeting, activity filter, and getting started checklist', async () => {
    const user = userEvent.setup();

    renderWithProviders(
      <Routes>
        <Route path="/app/dashboard" element={<DashboardPage />} />
      </Routes>,
    );

    await waitFor(() => {
      expect(screen.getByText(/Aarav/i)).toBeInTheDocument();
    });

    // Verify all 6 overview metric cards render honestly
    expect(screen.getByText('Total Emails Created')).toBeInTheDocument();
    expect(screen.getByText('Emails Sent')).toBeInTheDocument();
    expect(screen.getByText('Draft Emails')).toBeInTheDocument();
    expect(screen.getByText('AI Generations')).toBeInTheDocument();
    expect(screen.getByText('Scheduled Emails')).toBeInTheDocument();
    expect(screen.getByText('Connected Gmail Accounts')).toBeInTheDocument();

    // Real activity item from backend
    expect(screen.getByText('Profile updated')).toBeInTheDocument();

    // Switch activity category filter tab -> calls backend with category=account
    await user.click(screen.getByRole('tab', { name: /^account$/i }));
    await waitFor(() => {
      expect(dashboardService.getActivity).toHaveBeenCalledWith(
        expect.objectContaining({ category: 'account' }),
      );
    });
  });

  it('displays an honest error state with retry when dashboard API fails', async () => {
    dashboardService.getOverview.mockRejectedValueOnce({
      message: 'Dashboard service unavailable.',
    });

    renderWithProviders(
      <Routes>
        <Route path="/app/dashboard" element={<DashboardPage />} />
      </Routes>,
    );

    await waitFor(() => {
      expect(screen.getByText(/dashboard service unavailable/i)).toBeInTheDocument();
    });
    expect(screen.getByRole('button', { name: /try again/i })).toBeInTheDocument();
  });
});

describe('Phase 7 — RBAC Route Protection & Main Application Pages', () => {
  it('blocks non-admin users from admin-only routes with standardized 403 AccessDeniedPage', async () => {
    renderWithProviders(
      <Routes>
        <Route
          path="/app/admin"
          element={
            <ProtectedRoute allowedRoles={['admin']}>
              <div>Admin Console</div>
            </ProtectedRoute>
          }
        />
      </Routes>,
      { initialEntries: ['/app/admin'], user: BASE_USER },
    );

    await waitFor(() => {
      expect(screen.getByText(/you do not have permission to view this page/i)).toBeInTheDocument();
    });
    expect(screen.queryByText('Admin Console')).not.toBeInTheDocument();
  });

  it('renders Email Workspace, AI Tools with real writing defaults, Templates, Integrations, Analytics, Preferences & Help', async () => {
    const { unmount } = renderWithProviders(
      <Routes>
        <Route path="/app/email/compose" element={<EmailWorkspacePage section="compose" />} />
      </Routes>,
      { initialEntries: ['/app/email/compose'] },
    );
    expect(screen.getByRole('heading', { name: 'Compose Email' })).toBeInTheDocument();
    unmount();

    const aiRender = renderWithProviders(
      <Routes>
        <Route path="/app/ai/generate" element={<AiToolsPage tool="generate" />} />
      </Routes>,
      { initialEntries: ['/app/ai/generate'] },
    );
    await waitFor(() => {
      expect(screen.getByRole('heading', { name: 'AI Email Generator' })).toBeInTheDocument();
    });
    aiRender.unmount();

    const analyticsRender = renderWithProviders(
      <Routes>
        <Route path="/app/analytics" element={<AnalyticsPage section="analytics" />} />
      </Routes>,
      { initialEntries: ['/app/analytics'] },
    );
    await waitFor(() => {
      expect(screen.getByText(/verified account activity/i)).toBeInTheDocument();
      expect(screen.getByText('86%')).toBeInTheDocument();
    });
    analyticsRender.unmount();

    const miscRender = renderWithProviders(
      <Routes>
        <Route
          path="/app/all"
          element={
            <div>
              <TemplatesPage section="all" />
              <IntegrationsPage section="gmail" />
              <PreferencesHubPage />
              <HelpSupportPage />
            </div>
          }
        />
      </Routes>,
      { initialEntries: ['/app/all'] },
    );
    await waitFor(() => {
      expect(screen.getByRole('heading', { name: 'Email Templates' })).toBeInTheDocument();
      expect(screen.getByRole('heading', { name: 'Gmail Accounts' })).toBeInTheDocument();
      expect(screen.getByRole('heading', { name: 'Preferences' })).toBeInTheDocument();
      expect(screen.getByRole('heading', { name: 'Help & Support' })).toBeInTheDocument();
    });
    miscRender.unmount();
  });
});

describe('Phase 7 — Demo Account Login on LoginPage', () => {
  it('hides Demo Login button when demo mode is disabled by backend configuration', async () => {
    authService.getDemoConfig.mockResolvedValue({
      success: true,
      data: { enabled: false },
    });

    renderWithProviders(
      <Routes>
        <Route path="/login" element={<LoginPage />} />
      </Routes>,
      { initialEntries: ['/login'], user: null },
    );

    await waitFor(() => {
      expect(authService.getDemoConfig).toHaveBeenCalled();
    });

    expect(screen.queryByRole('button', { name: /login with demo account/i })).not.toBeInTheDocument();
  });

  it('displays Demo Login button below OR divider and authenticates server-side without exposing credentials', async () => {
    const user = userEvent.setup();
    const demoEmail = 'demo@mailgenius.local';

    authService.getDemoConfig.mockResolvedValue({
      success: true,
      data: {
        enabled: true,
        account_ready: true,
      },
    });

    authService.demoLogin.mockResolvedValue({
      success: true,
      data: {
        user: {
          ...BASE_USER,
          email: demoEmail,
          full_name: 'Demo User',
          onboarding_completed: true,
        },
      },
    });

    renderWithProviders(
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/app/dashboard" element={<div>Demo Dashboard Destination</div>} />
      </Routes>,
      { initialEntries: ['/login'], user: null },
    );

    const demoBtn = await screen.findByRole('button', { name: /login with demo account/i });
    expect(demoBtn).toBeInTheDocument();
    expect(screen.getByText('OR')).toBeInTheDocument();

    // Click Login with Demo Account -> calls real server-side authService.demoLogin and redirects
    await user.click(demoBtn);

    await waitFor(() => {
      expect(authService.demoLogin).toHaveBeenCalledTimes(1);
    });

    await waitFor(() => {
      expect(screen.getByText('Demo Dashboard Destination')).toBeInTheDocument();
    });
  });

  it('keeps Demo Login button visible and opens a preview demo session when backend is unreachable', async () => {
    const user = userEvent.setup();

    authService.getDemoConfig.mockRejectedValue({
      status: 0,
      message: 'Unable to reach the server.',
    });
    authService.demoLogin.mockRejectedValue({
      status: 0,
      message: 'Unable to reach the server.',
    });

    renderWithProviders(
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/app/dashboard" element={<div>Preview Demo Dashboard</div>} />
      </Routes>,
      { initialEntries: ['/login'], user: null },
    );

    const demoBtn = await screen.findByRole('button', { name: /login with demo account/i });
    expect(demoBtn).toBeInTheDocument();

    await user.click(demoBtn);

    await waitFor(() => {
      expect(screen.getByText('Preview Demo Dashboard')).toBeInTheDocument();
    });
  });
});
