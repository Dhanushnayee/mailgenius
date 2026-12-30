import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { AuthContext } from '@/context/contexts';
import { ToastProvider } from '@/context/ToastContext';
import AdminDashboardPage from '@/pages/admin/AdminDashboardPage';
import DashboardPage from '@/pages/app/DashboardPage';
import AttachmentList from '@/components/email/AttachmentList';
import { adminService } from '@/services/adminService';
import { dashboardService } from '@/services/dashboardService';
import { router } from '@/app/router';
import { resolveBackendUrl } from '@/utils/env';

function collectRegisteredPaths(routes, prefix = '', acc = new Set()) {
  for (const route of routes || []) {
    const currentPath = route.index
      ? prefix || '/'
      : route.path?.startsWith('/')
        ? route.path
        : [prefix.replace(/\/$/, ''), route.path].filter(Boolean).join('/');
    if (currentPath) {
      acc.add(currentPath);
    }
    if (route.children) {
      collectRegisteredPaths(route.children, currentPath === '/' ? '' : currentPath, acc);
    }
  }
  return acc;
}

describe('Project Audit Fixes — Admin Tab Sync, Legacy Routes & Dashboard Copy', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('syncs AdminDashboardPage active tab when initialTab prop changes across /admin subroutes', async () => {
    vi.spyOn(adminService, 'getDashboard').mockResolvedValue({
      success: true,
      data: {
        users: { total: 5, active_last_30d: 4, verified: 5, suspended: 0, new_signups_period: 1 },
        platform_activity: {
          ai_requests: 12,
          emails_accepted_by_gmail: 3,
          active_gmail_connections: 1,
        },
        health_summary: 'healthy',
      },
    });
    vi.spyOn(adminService, 'getUsers').mockResolvedValue({
      success: true,
      data: { items: [], pagination: { page: 1, total_pages: 1, total: 0 } },
    });
    vi.spyOn(adminService, 'getAuditLogs').mockResolvedValue({
      success: true,
      data: { items: [], pagination: { page: 1, total_pages: 1, total: 0 } },
    });
    vi.spyOn(adminService, 'getSystemHealth').mockResolvedValue({
      success: true,
      data: { overall_status: 'healthy', components: [] },
    });

    const { rerender } = render(
      <ToastProvider>
        <MemoryRouter initialEntries={['/admin']}>
          <AdminDashboardPage initialTab="overview" />
        </MemoryRouter>
      </ToastProvider>,
    );

    await waitFor(() => {
      expect(adminService.getDashboard).toHaveBeenCalled();
    });
    expect(screen.getByRole('tab', { name: /overview/i })).toHaveAttribute('aria-selected', 'true');

    rerender(
      <ToastProvider>
        <MemoryRouter initialEntries={['/admin/users']}>
          <AdminDashboardPage initialTab="users" />
        </MemoryRouter>
      </ToastProvider>,
    );

    await waitFor(() => {
      expect(adminService.getUsers).toHaveBeenCalled();
    });
    expect(screen.getByRole('tab', { name: /users/i })).toHaveAttribute('aria-selected', 'true');

    rerender(
      <ToastProvider>
        <MemoryRouter initialEntries={['/admin/health']}>
          <AdminDashboardPage initialTab="health" />
        </MemoryRouter>
      </ToastProvider>,
    );

    await waitFor(() => {
      expect(adminService.getSystemHealth).toHaveBeenCalled();
    });
    expect(screen.getByRole('tab', { name: /system health/i })).toHaveAttribute(
      'aria-selected',
      'true',
    );
  });

  it('registers /app/compose legacy redirect alongside /app/email/compose', () => {
    const paths = collectRegisteredPaths(router.routes);
    expect(paths.has('/app/compose')).toBe(true);
    expect(paths.has('/app/email/compose')).toBe(true);
    expect(paths.has('/admin')).toBe(true);
  });

  it('renders accurate Connect Gmail & Inbox banner without stale Phase 14-16 placeholder copy', async () => {
    vi.spyOn(dashboardService, 'getOverview').mockResolvedValue({
      success: true,
      data: { user_summary: { first_name: 'Maya' }, metrics: [] },
    });
    vi.spyOn(dashboardService, 'getActivity').mockResolvedValue({
      success: true,
      data: { category: 'all', items: [], total_count: 0, available_categories: ['all'] },
    });
    vi.spyOn(dashboardService, 'getProductivity').mockResolvedValue({
      success: true,
      data: { workspace_readiness: { profile_completion_percentage: 80 } },
    });
    vi.spyOn(dashboardService, 'getGettingStarted').mockResolvedValue({
      success: true,
      data: { completed_count: 1, total_count: 3, completion_percentage: 33, steps: [] },
    });

    const authValue = {
      isLoading: false,
      isAuthenticated: true,
      isEmailVerified: true,
      user: {
        id: 'u-1',
        first_name: 'Maya',
        email: 'maya@example.com',
        is_demo_preview: false,
      },
    };

    render(
      <ToastProvider>
        <AuthContext.Provider value={authValue}>
          <MemoryRouter initialEntries={['/app/dashboard']}>
            <Routes>
              <Route path="/app/dashboard" element={<DashboardPage />} />
            </Routes>
          </MemoryRouter>
        </AuthContext.Provider>
      </ToastProvider>,
    );

    expect(await screen.findByText('Connect Gmail & Inbox')).toBeInTheDocument();
    expect(screen.queryByText(/ready for phase 14/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/will connect in phases 14/i)).not.toBeInTheDocument();
  });

  it('resolves relative backend attachment download URLs against configured cross-origin backend', () => {
    const prodCrossOriginEnv = {
      PROD: true,
      MODE: 'production',
      VITE_API_BASE_URL: 'https://mailgenius-backend-yt8a.onrender.com/api/v1',
    };
    expect(
      resolveBackendUrl('/api/v1/emails/attachments/att-42/download/', prodCrossOriginEnv),
    ).toBe('https://mailgenius-backend-yt8a.onrender.com/api/v1/emails/attachments/att-42/download/');
    expect(
      resolveBackendUrl('https://cdn.example.com/file.pdf', prodCrossOriginEnv),
    ).toBe('https://cdn.example.com/file.pdf');

    render(
      <AttachmentList
        attachments={[
          {
            id: 'att-42',
            original_filename: 'report.pdf',
            file_size: 2048,
            download_url: '/api/v1/emails/attachments/att-42/download/',
          },
        ]}
      />,
    );

    const link = screen.getByRole('link', { name: /download report\.pdf/i });
    expect(link).toHaveAttribute(
      'href',
      'http://localhost:8000/api/v1/emails/attachments/att-42/download/',
    );
  });
});
