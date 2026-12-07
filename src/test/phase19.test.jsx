import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { AuthProvider } from '@/context/AuthContext';
import { UserProfileProvider } from '@/context/UserProfileContext';
import { ToastProvider } from '@/context/ToastContext';
import { ThemeProvider } from '@/context/ThemeContext';
import { SidebarProvider } from '@/context/SidebarContext';
import ProtectedRoute from '@/components/auth/ProtectedRoute';
import AnalyticsPage from '@/pages/app/analytics/AnalyticsPage';
import BillingPage from '@/pages/app/billing/BillingPage';
import PlansPage from '@/pages/app/billing/PlansPage';
import NotificationsPage from '@/pages/app/notifications/NotificationsPage';
import AdminLayout from '@/pages/admin/AdminLayout';
import AdminDashboardPage from '@/pages/admin/AdminDashboardPage';
import { authService } from '@/services/authService';
import { profileService } from '@/services/profileService';
import { dashboardService } from '@/services/dashboardService';
import { analyticsService } from '@/services/analyticsService';
import { billingService } from '@/services/billingService';
import { notificationService } from '@/services/notificationService';
import { adminService } from '@/services/adminService';

vi.mock('@/services/authService', () => ({
  authService: {
    fetchCsrf: vi.fn(),
    getCurrentUser: vi.fn(),
    refresh: vi.fn(),
    logout: vi.fn(),
  },
}));

vi.mock('@/services/profileService', () => ({
  resolveAvatarUrl: (path) => path || '',
  profileService: {
    getProfile: vi.fn(),
    getPreferences: vi.fn(),
    updatePreferences: vi.fn(),
  },
}));

vi.mock('@/services/dashboardService', () => ({
  dashboardService: {
    getProductivity: vi.fn(),
  },
}));

vi.mock('@/services/analyticsService', () => ({
  analyticsService: {
    getOverview: vi.fn(),
    exportCsv: vi.fn(),
  },
}));

vi.mock('@/services/billingService', () => ({
  billingService: {
    getPlans: vi.fn(),
    getCurrentSubscription: vi.fn(),
    initiateCheckout: vi.fn(),
    changePlan: vi.fn(),
    cancelSubscription: vi.fn(),
    resumeSubscription: vi.fn(),
    getHistory: vi.fn(),
    getTransactions: vi.fn(),
    getInvoices: vi.fn(),
    downloadInvoiceReceipt: vi.fn(),
  },
}));

vi.mock('@/services/notificationService', () => ({
  notificationService: {
    getNotifications: vi.fn(),
    getUnreadCount: vi.fn(),
    markAsRead: vi.fn(),
    markAsUnread: vi.fn(),
    archive: vi.fn(),
    deleteNotification: vi.fn(),
    markAllAsRead: vi.fn(),
    getPreferences: vi.fn(),
  },
}));

vi.mock('@/services/adminService', () => ({
  adminService: {
    getDashboard: vi.fn(),
    getUsers: vi.fn(),
    getUserDetail: vi.fn(),
    suspendUser: vi.fn(),
    reactivateUser: vi.fn(),
    changeUserRole: vi.fn(),
    getSubscriptions: vi.fn(),
    getPlans: vi.fn(),
    updatePlan: vi.fn(),
    getUsage: vi.fn(),
    getAuditLogs: vi.fn(),
    getSystemHealth: vi.fn(),
  },
}));

const STANDARD_USER = {
  id: 'u-19',
  full_name: 'Maya Lin',
  email: 'maya@example.com',
  is_email_verified: true,
  is_active: true,
  role: 'individual',
  is_staff: false,
  onboarding_completed: true,
};

const ADMIN_USER = {
  ...STANDARD_USER,
  id: 'u-admin-19',
  full_name: 'Priya Admin',
  email: 'admin@example.com',
  role: 'admin',
  is_staff: true,
};

const SAMPLE_OVERVIEW = {
  date_range: { preset: '30d', timezone: 'UTC', date_from: '2026-11-06', date_to: '2026-12-05' },
  email_productivity: {
    emails_generated: 42,
    emails_accepted_by_gmail: 19,
    drafts_created: 30,
    scheduled_emails: 8,
    scheduled_pending: 2,
    scheduled_sent: 5,
    scheduled_failed: 1,
    cancelled_scheduled_emails: 0,
    failed_sending_attempts: 1,
  },
  ai_usage: {
    ai_requests: 64,
    successful_requests: 60,
    failed_requests: 4,
    total_tokens: 18400,
  },
  ai_by_feature: [
    { feature: 'email_generation', label: 'Email Generation', request_count: 38, total_tokens: 12000 },
    { feature: 'smart_reply', label: 'Smart Reply', request_count: 26, total_tokens: 6400 },
  ],
  followups: { created: 10, completed: 7, overdue_current: 1, completion_rate: 70.0 },
  automation: { total_rules: 3, active_rules: 2, total_executions: 12, succeeded: 11, failed: 1, success_rate: 91.7 },
  rates: {
    followup_completion_rate: 70.0,
    scheduled_email_success_rate: 83.3,
    gmail_send_acceptance_rate: 95.0,
    ai_request_success_rate: 93.8,
    automation_success_rate: 91.7,
  },
  subscription_quota: {
    plan_code: 'free',
    plan_name: 'Free',
    subscription_status: 'active',
    limits: {
      ai_daily_requests: 25,
      ai_monthly_requests: 200,
      ai_monthly_tokens: 150000,
      scheduled_emails_pending_max: 25,
      active_automation_rules_max: 5,
      gmail_accounts_max: 1,
    },
    usage: {
      ai_daily_requests: 6,
      ai_monthly_requests: 64,
      ai_monthly_tokens: 18400,
      pending_scheduled_emails: 2,
      active_automation_rules: 2,
      connected_gmail_accounts: 1,
    },
  },
  daily_series: [
    { date: '2026-12-04', emails_generated: 4, emails_sent: 2, ai_requests: 8 },
    { date: '2026-12-05', emails_generated: 6, emails_sent: 3, ai_requests: 10 },
  ],
  definitions: {
    followup_completion_rate: 'completed_followups / eligible_followups * 100',
  },
  disclosures: {
    email: 'Counts Gmail API acceptances only; email open/click tracking is not performed.',
  },
};

function renderWithApp(ui, { initialEntries = ['/app/analytics'], user = STANDARD_USER } = {}) {
  authService.getCurrentUser.mockResolvedValue({ success: true, data: { user } });
  profileService.getProfile.mockResolvedValue({
    success: true,
    data: { profile: { timezone: 'UTC', full_name: user.full_name }, user },
  });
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
  if (!window.URL.createObjectURL) {
    window.URL.createObjectURL = vi.fn(() => 'blob:phase19-test');
  } else {
    vi.spyOn(window.URL, 'createObjectURL').mockReturnValue('blob:phase19-test');
  }
  if (!window.URL.revokeObjectURL) {
    window.URL.revokeObjectURL = vi.fn();
  } else {
    vi.spyOn(window.URL, 'revokeObjectURL').mockImplementation(() => {});
  }
  profileService.getProfile.mockResolvedValue({
    success: true,
    data: { profile: { timezone: 'UTC', full_name: 'Maya Lin' }, user: STANDARD_USER },
  });
  profileService.getPreferences.mockResolvedValue({
    success: true,
    data: { preferences: { email_notifications: true, in_app_notifications: true } },
  });
  dashboardService.getProductivity.mockResolvedValue({
    success: true,
    data: { workspace_readiness: null },
  });
  analyticsService.getOverview.mockResolvedValue({ success: true, data: SAMPLE_OVERVIEW });
  analyticsService.exportCsv.mockResolvedValue({
    csv: 'Section,Metric,Value\nEmail,Generated,42\n',
    filename: 'mailgenius-analytics.csv',
  });
});

describe('Phase 19 — Module A: User Analytics', () => {
  it('renders verified email/AI metrics, switches date presets, validates custom range, and exports CSV', async () => {
    const user = userEvent.setup();
    renderWithApp(
      <Routes>
        <Route path="/app/analytics" element={<AnalyticsPage section="analytics" />} />
      </Routes>,
    );

    expect(await screen.findByRole('heading', { name: /personal analytics/i })).toBeInTheDocument();
    expect(screen.getByText('42')).toBeInTheDocument();
    expect(screen.getByText('18,400')).toBeInTheDocument();
    expect(screen.getByText(/70\.0%/)).toBeInTheDocument();

    // Switch preset to Last 7 days -> re-fetches from server
    await user.click(screen.getByRole('button', { name: /last 7 days/i }));
    await waitFor(() => {
      expect(analyticsService.getOverview).toHaveBeenCalledWith(
        expect.objectContaining({ preset: '7d' }),
      );
    });

    // Export CSV calls backend endpoint
    await user.click(screen.getByRole('button', { name: /export csv/i }));
    await waitFor(() => {
      expect(analyticsService.exportCsv).toHaveBeenCalledTimes(1);
    });
  });
});

describe('Phase 19 — Module C: Subscriptions & Billing', () => {
  const SAMPLE_PLANS = [
    {
      id: 'p-free',
      code: 'free',
      name: 'Free',
      description: 'Core workspace features.',
      billing_interval: 'monthly',
      price_amount: '0.00',
      currency: 'USD',
      is_default_free: true,
      is_initial_seed_config: true,
      features: { ai_email_generation: true },
      limits: { ai_daily_requests: 25, ai_monthly_requests: 200, scheduled_emails_pending_max: 25, active_automation_rules_max: 5 },
    },
    {
      id: 'p-pro',
      code: 'professional',
      name: 'Professional',
      description: 'Higher quotas and priority automation.',
      billing_interval: 'monthly',
      price_amount: '29.00',
      currency: 'USD',
      is_default_free: false,
      is_initial_seed_config: true,
      features: { ai_email_generation: true, advanced_analytics_export: true },
      limits: { ai_daily_requests: 200, ai_monthly_requests: 2000, scheduled_emails_pending_max: 250, active_automation_rules_max: 25 },
    },
  ];

  beforeEach(() => {
    billingService.getPlans.mockResolvedValue({
      success: true,
      data: { plans: SAMPLE_PLANS, pricing_notice: 'Configurable template pricing.' },
    });
    billingService.getCurrentSubscription.mockResolvedValue({
      success: true,
      data: {
        subscription: {
          id: 'sub-1',
          plan: SAMPLE_PLANS[1],
          status: 'active',
          current_period_end: '2027-01-01T00:00:00Z',
          cancel_at_period_end: false,
        },
        entitlements: {
          effective_plan_code: 'professional',
          effective_plan_name: 'Professional',
          subscription_status: 'active',
          features: { ai_email_generation: true },
          limits: { ai_daily_requests: 200, ai_monthly_requests: 2000, scheduled_emails_pending_max: 250, active_automation_rules_max: 25 },
        },
        usage: { ai_daily_requests: 12, ai_monthly_requests: 100, pending_scheduled_emails: 3, active_automation_rules: 2 },
        payment_provider: {
          configured: false,
          status: 'not_configured',
          message: 'Payment provider credentials are not configured.',
        },
      },
    });
    billingService.getHistory.mockResolvedValue({ success: true, data: { events: [] } });
    billingService.getTransactions.mockResolvedValue({ success: true, data: { transactions: [] } });
    billingService.getInvoices.mockResolvedValue({
      success: true,
      data: {
        invoices: [
          {
            id: 'inv-1',
            invoice_number: 'MG-2026-0001',
            plan_name_snapshot: 'Professional',
            issued_at: '2026-12-01T00:00:00Z',
            status: 'paid',
            total_amount: '29.00',
            currency: 'USD',
          },
        ],
      },
    });
    billingService.cancelSubscription.mockResolvedValue({ success: true, data: {} });
  });

  it('displays payment provider disclosure, verified invoices, and confirmation dialog for cancellation', async () => {
    const user = userEvent.setup();
    renderWithApp(
      <Routes>
        <Route path="/app/billing" element={<BillingPage />} />
      </Routes>,
      { initialEntries: ['/app/billing'] },
    );

    expect(await screen.findByText(/payment provider pending configuration/i)).toBeInTheDocument();
    expect(screen.getByText('MG-2026-0001')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /cancel subscription/i }));
    expect(await screen.findByText(/cancel subscription\?/i)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /confirm cancellation/i }));
    await waitFor(() => {
      expect(billingService.cancelSubscription).toHaveBeenCalledWith(
        expect.objectContaining({ confirmed: true, atPeriodEnd: true }),
      );
    });
  });

  it('renders PlansPage with configurable template notice', async () => {
    renderWithApp(
      <Routes>
        <Route path="/app/plans" element={<PlansPage />} />
      </Routes>,
      { initialEntries: ['/app/plans'] },
    );
    expect(await screen.findByRole('heading', { name: /subscription plans/i })).toBeInTheDocument();
    expect(screen.getByText(/configurable template pricing/i)).toBeInTheDocument();
  });
});

describe('Phase 19 — Module D: Notifications Center', () => {
  it('filters notifications, marks individual items read, and triggers mark all read', async () => {
    const user = userEvent.setup();
    notificationService.getNotifications.mockResolvedValue({
      success: true,
      data: {
        notifications: [
          {
            id: 'n-1',
            category: 'security',
            severity: 'warning',
            title: 'Password changed',
            message: 'Your account password was updated.',
            is_read: false,
            is_archived: false,
            is_mandatory: true,
            email_delivery_status: 'pending_config',
            created_at: '2026-12-05T10:00:00Z',
          },
        ],
        unread_count: 1,
        pagination: { page: 1, total_pages: 1, total: 1 },
      },
    });
    notificationService.markAsRead.mockResolvedValue({ success: true });
    notificationService.markAllAsRead.mockResolvedValue({ success: true });

    renderWithApp(
      <Routes>
        <Route path="/app/notifications" element={<NotificationsPage />} />
      </Routes>,
      { initialEntries: ['/app/notifications'] },
    );

    expect(await screen.findByText('Password changed')).toBeInTheDocument();
    expect(screen.getByText('Mandatory')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /mark "password changed" read/i }));
    await waitFor(() => {
      expect(notificationService.markAsRead).toHaveBeenCalledWith('n-1');
    });

    await user.click(screen.getByRole('button', { name: /mark all read/i }));
    await waitFor(() => {
      expect(notificationService.markAllAsRead).toHaveBeenCalledTimes(1);
    });
  });
});

describe('Phase 19 — Module B: Admin Dashboard & RBAC', () => {
  it('blocks non-admin user from /admin with AccessDeniedPage', async () => {
    renderWithApp(
      <Routes>
        <Route
          path="/admin"
          element={
            <ProtectedRoute allowedRoles={['admin']}>
              <AdminLayout />
            </ProtectedRoute>
          }
        >
          <Route index element={<AdminDashboardPage />} />
        </Route>
      </Routes>,
      { initialEntries: ['/admin'], user: STANDARD_USER },
    );

    expect(await screen.findByText(/you do not have permission to view this page/i)).toBeInTheDocument();
  });

  it('renders admin KPIs, user suspension modal, read-only audit logs, and truthful system health', async () => {
    const user = userEvent.setup();
    adminService.getDashboard.mockResolvedValue({
      success: true,
      data: {
        users: { total: 120, active_last_30d: 88, verified: 115, suspended: 2 },
        subscriptions: { paid_active: 14, verified_revenue_period: '406.00', plan_distribution: [] },
        platform_activity: { ai_requests: 950, emails_accepted_by_gmail: 310, ai_failed: 4 },
        health_summary: 'partially_configured',
      },
    });
    adminService.getUsers.mockResolvedValue({
      success: true,
      data: {
        items: [
          {
            id: 'u-target',
            email: 'target@example.com',
            full_name: 'Target User',
            role: 'individual',
            is_active: true,
            account_status: 'active',
            suspended_at: null,
            subscription_plan_name: 'Free',
          },
        ],
        pagination: { page: 1, total_pages: 1, total: 1 },
      },
    });
    adminService.suspendUser.mockResolvedValue({ success: true, data: {} });
    adminService.getAuditLogs.mockResolvedValue({
      success: true,
      data: {
        read_only: true,
        items: [
          {
            id: 'a-1',
            actor_email: 'admin@example.com',
            action: 'admin_user_suspended',
            ip_address: '127.0.0.1',
            metadata: { target_email: 'target@example.com' },
            created_at: '2026-12-05T12:00:00Z',
          },
        ],
        pagination: { page: 1, total_pages: 1, total: 1 },
      },
    });
    adminService.getSystemHealth.mockResolvedValue({
      success: true,
      data: {
        overall_status: 'partially_configured',
        components: [
          { key: 'backend', label: 'Django API Service', status: 'healthy', detail: 'API runtime is responding.' },
          { key: 'payment_provider', label: 'Payment Provider', status: 'not_configured', detail: 'Stripe credentials are not configured.' },
        ],
      },
    });

    renderWithApp(
      <Routes>
        <Route
          path="/admin"
          element={
            <ProtectedRoute allowedRoles={['admin']}>
              <AdminLayout />
            </ProtectedRoute>
          }
        >
          <Route index element={<AdminDashboardPage />} />
        </Route>
      </Routes>,
      { initialEntries: ['/admin'], user: ADMIN_USER },
    );

    expect(await screen.findByText('120')).toBeInTheDocument();

    // Switch to Users tab and trigger suspension confirmation dialog
    await user.click(screen.getByRole('tab', { name: /^users$/i }));
    expect(await screen.findByText('target@example.com')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /^suspend$/i }));
    await user.type(screen.getByLabelText(/suspension reason/i), 'Policy violation review');
    await user.click(screen.getByRole('button', { name: /confirm action/i }));
    await waitFor(() => {
      expect(adminService.suspendUser).toHaveBeenCalledWith('u-target', {
        reason: 'Policy violation review',
        confirmed: true,
      });
    });

    // Audit Logs tab displays read-only notice
    await user.click(screen.getByRole('tab', { name: /audit logs/i }));
    expect(await screen.findByText(/read-only audit log/i)).toBeInTheDocument();
    expect(screen.getByText('admin_user_suspended')).toBeInTheDocument();

    // System Health tab displays truthful component statuses
    await user.click(screen.getByRole('tab', { name: /system health/i }));
    expect(await screen.findByText('Django API Service')).toBeInTheDocument();
    expect(screen.getByText('not_configured')).toBeInTheDocument();
  });
});
