import { describe, expect, it, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { QueryClientProvider } from '@tanstack/react-query';
import {
  getApiBaseUrl,
  getBackendOrigin,
  getDemoEnvConfig,
  isProductionBuild,
} from '@/utils/env';
import ProtectedRoute from '@/components/auth/ProtectedRoute';
import { AuthContext } from '@/context/contexts';
import { AuthProvider } from '@/context/AuthContext';
import { ToastProvider } from '@/context/ToastContext';
import LoginPage from '@/pages/auth/LoginPage';
import EmailPreview from '@/components/email/EmailPreview';
import GmailMessageViewer from '@/components/gmail/GmailMessageViewer';
import { ALL_APP_ROUTES, SIDEBAR_NAV_GROUPS } from '@/app/navigation';
import { router } from '@/app/router';
import { queryClient } from '@/app/queryClient';
import { authService } from '@/services/authService';
import fs from 'node:fs';
import path from 'node:path';
import MainContent from '@/components/layout/AppShell/MainContent';
import PageContainer from '@/components/layout/PageContainer';
import AdminLayout from '@/pages/admin/AdminLayout';
import AIWritingToolPage from '@/pages/app/ai/AIWritingToolPage';

const tokensCss = fs.readFileSync(path.resolve(process.cwd(), 'src/styles/tokens.css'), 'utf8');
const utilitiesCss = fs.readFileSync(
  path.resolve(process.cwd(), 'src/styles/utilities.css'),
  'utf8',
);

function renderWithAuth(ui, authValue, initialEntries = ['/app']) {
  return render(
    <QueryClientProvider client={queryClient}>
      <ToastProvider>
        <AuthContext.Provider value={authValue}>
          <MemoryRouter initialEntries={initialEntries}>{ui}</MemoryRouter>
        </AuthContext.Provider>
      </ToastProvider>
    </QueryClientProvider>,
  );
}

describe('Phase 20 — Production Environment & Demo Security Guards', () => {
  it('enforces production-safe API base URL defaults without localhost fallback', () => {
    const prodEnv = { PROD: true, MODE: 'production', VITE_API_BASE_URL: '' };
    const prodExplicitEnv = {
      PROD: true,
      MODE: 'production',
      VITE_API_BASE_URL: 'https://api.mailgenius.example/api/v1/',
    };
    const devEnv = { PROD: false, MODE: 'development', VITE_API_BASE_URL: '' };

    expect(isProductionBuild(prodEnv)).toBe(true);
    expect(isProductionBuild(devEnv)).toBe(false);
    expect(getApiBaseUrl(prodEnv)).toBe('/api/v1');
    expect(getApiBaseUrl(prodExplicitEnv)).toBe('https://api.mailgenius.example/api/v1');
    expect(getBackendOrigin(prodExplicitEnv)).toBe('https://api.mailgenius.example');
    expect(getApiBaseUrl(devEnv)).toBe('http://localhost:8000/api/v1');
  });

  it('disables demo UI and offline preview fallback by default in production', () => {
    const prodDefault = getDemoEnvConfig({ PROD: true, MODE: 'production' });
    expect(prodDefault.isProduction).toBe(true);
    expect(prodDefault.allowDemoUi).toBe(false);
    expect(prodDefault.allowOfflinePreview).toBe(false);

    // Even when server-side demo login is explicitly opted-in, offline preview bypass stays blocked
    const prodOptIn = getDemoEnvConfig({
      PROD: true,
      MODE: 'production',
      VITE_DEMO_LOGIN_ENABLED: 'true',
    });
    expect(prodOptIn.allowDemoUi).toBe(true);
    expect(prodOptIn.allowOfflinePreview).toBe(false);

    // Development allows demo UI unless explicitly disabled
    const devDefault = getDemoEnvConfig({ PROD: false, MODE: 'development' });
    expect(devDefault.allowDemoUi).toBe(true);
    expect(devDefault.allowOfflinePreview).toBe(true);

    const devDisabled = getDemoEnvConfig({
      PROD: false,
      MODE: 'development',
      VITE_DEMO_LOGIN_ENABLED: 'false',
    });
    expect(devDisabled.allowDemoUi).toBe(false);
    expect(devDisabled.allowOfflinePreview).toBe(false);
  });
});

describe('Phase 20 — Suspended Account, RBAC & Session Security', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    queryClient.clear();
  });

  it('redirects suspended accounts out of protected routes to /login with a clear notice', async () => {
    vi.spyOn(authService, 'getDemoConfig').mockResolvedValue({
      success: true,
      data: { enabled: false, account_ready: false },
    });

    const suspendedAuth = {
      isLoading: false,
      isAuthenticated: true,
      isEmailVerified: true,
      isSuspended: true,
      user: {
        id: 'u-suspended',
        email: 'suspended@example.com',
        is_active: false,
        account_status: 'suspended',
        suspended_at: '2026-06-01T10:00:00Z',
        is_email_verified: true,
        onboarding_completed: true,
        role: 'individual',
      },
      login: vi.fn(),
      demoLogin: vi.fn(),
    };

    renderWithAuth(
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route
          path="/app"
          element={
            <ProtectedRoute>
              <div>Private Workspace Dashboard</div>
            </ProtectedRoute>
          }
        />
      </Routes>,
      suspendedAuth,
      ['/app'],
    );

    expect(screen.queryByText('Private Workspace Dashboard')).not.toBeInTheDocument();
    await waitFor(() => {
      expect(
        screen.getByText(/account is currently suspended or inactive/i),
      ).toBeInTheDocument();
    });
  });

  it('enforces RBAC on admin routes (blocks standard users, allows admins)', () => {
    const standardUserAuth = {
      isLoading: false,
      isAuthenticated: true,
      isEmailVerified: true,
      user: {
        id: 'u-std',
        email: 'user@example.com',
        is_active: true,
        account_status: 'active',
        is_email_verified: true,
        onboarding_completed: true,
        role: 'individual',
        is_staff: false,
      },
    };

    const { unmount } = renderWithAuth(
      <Routes>
        <Route
          path="/app/admin"
          element={
            <ProtectedRoute allowedRoles={['admin']}>
              <div>Admin Console Content</div>
            </ProtectedRoute>
          }
        />
      </Routes>,
      standardUserAuth,
      ['/app/admin'],
    );

    expect(screen.queryByText('Admin Console Content')).not.toBeInTheDocument();
    expect(
      screen.getByRole('heading', { name: /do not have permission to view this page/i }),
    ).toBeInTheDocument();
    unmount();

    const adminAuth = {
      ...standardUserAuth,
      user: { ...standardUserAuth.user, role: 'admin', is_staff: true },
    };

    renderWithAuth(
      <Routes>
        <Route
          path="/app/admin"
          element={
            <ProtectedRoute allowedRoles={['admin']}>
              <div>Admin Console Content</div>
            </ProtectedRoute>
          }
        />
      </Routes>,
      adminAuth,
      ['/app/admin'],
    );

    expect(screen.getByText('Admin Console Content')).toBeInTheDocument();
  });

  it('clears React Query cache when AuthProvider logs out', async () => {
    vi.spyOn(authService, 'getCurrentUser').mockResolvedValue({
      success: true,
      data: {
        user: {
          id: 'u-1',
          email: 'alice@example.com',
          is_active: true,
          is_email_verified: true,
          role: 'individual',
        },
      },
    });
    vi.spyOn(authService, 'logout').mockResolvedValue({ success: true });

    queryClient.setQueryData(['sensitive-drafts'], [{ id: 'd1', subject: 'Secret' }]);
    expect(queryClient.getQueryData(['sensitive-drafts'])).toHaveLength(1);

    let capturedAuth = null;
    function Consumer() {
      return (
        <AuthContext.Consumer>
          {(ctx) => {
            capturedAuth = ctx;
            return <div>{ctx.status}</div>;
          }}
        </AuthContext.Consumer>
      );
    }

    render(
      <QueryClientProvider client={queryClient}>
        <AuthProvider>
          <Consumer />
        </AuthProvider>
      </QueryClientProvider>,
    );

    await waitFor(() => expect(capturedAuth?.isAuthenticated).toBe(true));
    await capturedAuth.logout();
    expect(queryClient.getQueryData(['sensitive-drafts'])).toBeUndefined();
  });
});

describe('Phase 20 — XSS Sanitization & Navigation Integrity', () => {
  it('sanitizes dangerous script, event-handler, and javascript: href payloads in EmailPreview and GmailMessageViewer', () => {
    const maliciousHtml =
      '<p>Hello</p><script>window.__xss=1</script><img src=x onerror="window.__xss=2"><a href="javascript:alert(1)">Bad Link</a>';

    const { container: previewContainer } = render(
      <EmailPreview
        draft={{
          id: 'd-xss',
          subject: 'XSS Audit Test',
          body_html: maliciousHtml,
          to_recipients: ['recipient@example.com'],
        }}
      />,
    );

    expect(previewContainer.querySelector('script')).toBeNull();
    expect(previewContainer.innerHTML).not.toContain('onerror');
    expect(previewContainer.innerHTML).not.toContain('javascript:');

    const { container: gmailContainer } = render(
      <MemoryRouter>
        <GmailMessageViewer
          message={{
            id: 'm-xss',
            subject: 'Gmail XSS Audit Test',
            sender_email: 'sender@example.com',
            body_html: maliciousHtml,
            body_text: 'Hello',
          }}
        />
      </MemoryRouter>,
    );

    expect(gmailContainer.querySelector('script')).toBeNull();
    expect(gmailContainer.querySelector('img')).toBeNull();
    expect(gmailContainer.innerHTML).not.toContain('onerror');
    expect(gmailContainer.innerHTML).not.toContain('javascript:');
  });

  it('has unique sidebar navigation paths and every nav path maps to a registered route', () => {
    expect(SIDEBAR_NAV_GROUPS.length).toBeGreaterThan(0);
    const navPaths = ALL_APP_ROUTES.map((item) => item.to);
    expect(new Set(navPaths).size).toBe(navPaths.length);

    // Collect full registered route paths recursively from router.routes
    const registeredPaths = new Set();
    const walk = (routes, prefix = '') => {
      for (const route of routes || []) {
        const currentPath = route.index
          ? prefix || '/'
          : route.path?.startsWith('/')
            ? route.path
            : [prefix.replace(/\/$/, ''), route.path].filter(Boolean).join('/');
        if (currentPath) {
          registeredPaths.add(currentPath);
        }
        if (route.children) {
          walk(route.children, currentPath === '/' ? '' : currentPath);
        }
      }
    };
    walk(router.routes);

    for (const navPath of navPaths) {
      expect(registeredPaths.has(navPath)).toBe(true);
    }

    // Verify dedicated Platform Admin route tree is registered
    expect(registeredPaths.has('/admin')).toBe(true);
    expect(registeredPaths.has('/admin/users')).toBe(true);
    expect(registeredPaths.has('/admin/subscriptions')).toBe(true);
    expect(registeredPaths.has('/admin/audit')).toBe(true);
    expect(registeredPaths.has('/admin/health')).toBe(true);
  });
});

describe('Global Main Content Spacing Architecture', () => {
  it('defines responsive mobile, tablet, and desktop spacing tokens and double-padding guard in CSS', () => {
    expect(tokensCss).toContain('--page-padding-x: 1rem;');
    expect(tokensCss).toContain('--page-padding-y: 1rem;');
    expect(tokensCss).toContain('@media (min-width: 640px)');
    expect(tokensCss).toContain('--page-padding-x: 1.25rem;');
    expect(tokensCss).toContain('--page-padding-y: 1.25rem;');
    expect(tokensCss).toContain('@media (min-width: 1024px)');
    expect(tokensCss).toContain('--page-padding-x: 2rem;');
    expect(tokensCss).toContain('--page-padding-y: 1.5rem;');

    expect(utilitiesCss).toContain('.mg-page-padding');
    expect(utilitiesCss).toContain('.mg-page-container');
    expect(utilitiesCss).toContain("[data-main-content-shell='true'] .mg-page-container");
  });

  it('applies unified main content spacing and overflow containment in AppShell MainContent for Grammar Checker and PageContainer pages', () => {
    const { container } = render(
      <QueryClientProvider client={queryClient}>
        <ToastProvider>
          <MemoryRouter initialEntries={['/app/ai/grammar']}>
            <MainContent>
              <AIWritingToolPage tool="grammar" />
            </MainContent>
          </MemoryRouter>
        </ToastProvider>
      </QueryClientProvider>,
    );

    const mainEl = container.querySelector('main[data-scroll-region="main"]');
    expect(mainEl).not.toBeNull();
    expect(mainEl.className).toContain('overflow-x-hidden');
    expect(mainEl.className).toContain('overflow-y-auto');

    const shellEl = mainEl.querySelector('[data-main-content-shell="true"]');
    expect(shellEl).not.toBeNull();
    expect(shellEl.className).toContain('mg-page-padding');
    expect(shellEl.className).toContain('max-w-[var(--container-wide)]');
    expect(shellEl.className).toContain('min-w-0');
    expect(screen.getByRole('heading', { name: /grammar checker/i })).toBeInTheDocument();
  });

  it('prevents nested double padding for PageContainer inside MainContent while keeping standalone PageContainer spaced', () => {
    const { container: nested } = render(
      <MemoryRouter initialEntries={['/app/dashboard']}>
        <MainContent>
          <PageContainer size="wide">
            <div>Dashboard Body</div>
          </PageContainer>
        </MainContent>
      </MemoryRouter>,
    );

    const shell = nested.querySelector('[data-main-content-shell="true"]');
    const pageContainer = shell?.querySelector('.mg-page-container');
    expect(shell).not.toBeNull();
    expect(pageContainer).not.toBeNull();
    expect(pageContainer.className).toContain('min-w-0');

    const { container: standalone } = render(
      <PageContainer size="default">
        <div>Public Page Body</div>
      </PageContainer>,
    );
    expect(standalone.querySelector('.mg-page-container')).not.toBeNull();
  });

  it('applies identical global responsive spacing to AdminLayout main container', () => {
    const adminAuth = {
      isLoading: false,
      isAuthenticated: true,
      isEmailVerified: true,
      user: { email: 'admin@example.com', role: 'admin', is_staff: true, is_active: true },
    };

    const { container } = renderWithAuth(
      <Routes>
        <Route path="/admin" element={<AdminLayout />}>
          <Route index element={<div>Admin Overview Content</div>} />
        </Route>
      </Routes>,
      adminAuth,
      ['/admin'],
    );

    const adminMain = container.querySelector('main#main-content');
    expect(adminMain).not.toBeNull();
    expect(adminMain.className).toContain('mg-page-padding');
    expect(adminMain.className).toContain('max-w-[var(--container-wide)]');
    expect(screen.getByText('Admin Overview Content')).toBeInTheDocument();
  });
});

describe('Demo Admin Account Login on LoginPage', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    queryClient.clear();
  });

  it('displays Login with Demo Admin Account when backend enables demo admin and navigates to /admin', async () => {
    const user = userEvent.setup();
    vi.spyOn(authService, 'getDemoConfig').mockResolvedValue({
      success: true,
      data: {
        enabled: true,
        account_ready: true,
        admin_enabled: true,
        admin_account_ready: true,
      },
    });
    const demoLoginSpy = vi.spyOn(authService, 'demoLogin').mockResolvedValue({
      success: true,
      data: {
        user: {
          id: 'u-demo-admin',
          email: 'admin-demo@example.com',
          full_name: 'Alex Rivera',
          role: 'admin',
          is_staff: true,
          is_active: true,
          is_email_verified: true,
          onboarding_completed: true,
        },
        demo_account_type: 'admin',
      },
    });

    render(
      <QueryClientProvider client={queryClient}>
        <ToastProvider>
          <AuthProvider skipInitialCheck>
            <MemoryRouter initialEntries={['/login']}>
              <Routes>
                <Route path="/login" element={<LoginPage />} />
                <Route
                  path="/admin"
                  element={
                    <ProtectedRoute allowedRoles={['admin']}>
                      <div>Platform Admin Console Destination</div>
                    </ProtectedRoute>
                  }
                />
              </Routes>
            </MemoryRouter>
          </AuthProvider>
        </ToastProvider>
      </QueryClientProvider>,
    );

    const adminBtn = await screen.findByRole('button', {
      name: /login with demo admin account/i,
    });
    expect(adminBtn).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /login with demo account/i })).toBeInTheDocument();

    await user.click(adminBtn);

    await waitFor(() => {
      expect(demoLoginSpy).toHaveBeenCalledWith({ accountType: 'admin' });
    });

    await waitFor(() => {
      expect(screen.getByText('Platform Admin Console Destination')).toBeInTheDocument();
    });
  });

  it('hides Login with Demo Admin Account when backend reports admin_enabled=false', async () => {
    vi.spyOn(authService, 'getDemoConfig').mockResolvedValue({
      success: true,
      data: {
        enabled: true,
        account_ready: true,
        admin_enabled: false,
        admin_account_ready: false,
      },
    });

    render(
      <QueryClientProvider client={queryClient}>
        <ToastProvider>
          <AuthProvider skipInitialCheck>
            <MemoryRouter initialEntries={['/login']}>
              <Routes>
                <Route path="/login" element={<LoginPage />} />
              </Routes>
            </MemoryRouter>
          </AuthProvider>
        </ToastProvider>
      </QueryClientProvider>,
    );

    expect(await screen.findByRole('button', { name: /login with demo account/i })).toBeInTheDocument();
    expect(
      screen.queryByRole('button', { name: /login with demo admin account/i }),
    ).not.toBeInTheDocument();
  });

  it('supports offline preview Demo Admin login into protected /admin route when backend is unreachable', async () => {
    const user = userEvent.setup();
    vi.spyOn(authService, 'getDemoConfig').mockRejectedValue({
      status: 0,
      message: 'Unable to reach the server.',
    });
    vi.spyOn(authService, 'demoLogin').mockRejectedValue({
      status: 0,
      message: 'Unable to reach the server.',
    });

    render(
      <QueryClientProvider client={queryClient}>
        <ToastProvider>
          <AuthProvider skipInitialCheck>
            <MemoryRouter initialEntries={['/login']}>
              <Routes>
                <Route path="/login" element={<LoginPage />} />
                <Route
                  path="/admin"
                  element={
                    <ProtectedRoute allowedRoles={['admin']}>
                      <div>Preview Admin Console Destination</div>
                    </ProtectedRoute>
                  }
                />
              </Routes>
            </MemoryRouter>
          </AuthProvider>
        </ToastProvider>
      </QueryClientProvider>,
    );

    const adminBtn = await screen.findByRole('button', {
      name: /login with demo admin account/i,
    });
    await user.click(adminBtn);

    await waitFor(() => {
      expect(screen.getByText('Preview Admin Console Destination')).toBeInTheDocument();
    });
  });

  it('displays server error feedback when demo admin account is not seeded', async () => {
    const user = userEvent.setup();
    vi.spyOn(authService, 'getDemoConfig').mockResolvedValue({
      success: true,
      data: {
        enabled: true,
        account_ready: true,
        admin_enabled: true,
        admin_account_ready: false,
      },
    });
    vi.spyOn(authService, 'demoLogin').mockRejectedValue({
      status: 503,
      message: 'Demo admin account is not ready. Run seed_demo_account --admin.',
    });

    render(
      <QueryClientProvider client={queryClient}>
        <ToastProvider>
          <AuthProvider skipInitialCheck>
            <MemoryRouter initialEntries={['/login']}>
              <Routes>
                <Route path="/login" element={<LoginPage />} />
              </Routes>
            </MemoryRouter>
          </AuthProvider>
        </ToastProvider>
      </QueryClientProvider>,
    );

    const adminBtn = await screen.findByRole('button', {
      name: /login with demo admin account/i,
    });
    await user.click(adminBtn);

    await waitFor(() => {
      expect(screen.getByText(/demo admin account is not ready/i)).toBeInTheDocument();
    });
  });
});

