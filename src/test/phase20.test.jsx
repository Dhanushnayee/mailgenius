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
import apiClient, {
  clearCsrfToken,
  getCsrfToken,
  resetRefreshStateForTests,
  setCsrfToken,
} from '@/services/apiClient';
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
  it('enforces production-safe API base URL defaults and normalizes bare backend origins to /api/v1', () => {
    const prodEnv = { PROD: true, MODE: 'production', VITE_API_BASE_URL: '' };
    const prodExplicitEnv = {
      PROD: true,
      MODE: 'production',
      VITE_API_BASE_URL: 'https://api.mailgenius.example/api/v1/',
    };
    const prodOriginOnlyEnv = {
      PROD: true,
      MODE: 'production',
      VITE_API_BASE_URL: 'https://mailgenius-backend.onrender.com/',
    };
    const devEnv = { PROD: false, MODE: 'development', VITE_API_BASE_URL: '' };

    expect(isProductionBuild(prodEnv)).toBe(true);
    expect(isProductionBuild(devEnv)).toBe(false);
    expect(getApiBaseUrl(prodEnv)).toBe('/api/v1');
    expect(getApiBaseUrl(prodExplicitEnv)).toBe('https://api.mailgenius.example/api/v1');
    expect(getApiBaseUrl(prodOriginOnlyEnv)).toBe('https://mailgenius-backend.onrender.com/api/v1');
    expect(getBackendOrigin(prodExplicitEnv)).toBe('https://api.mailgenius.example');
    expect(getApiBaseUrl(devEnv)).toBe('http://localhost:8000/api/v1');
  });

  it('enables demo UI by default in production while keeping offline preview fallback strictly blocked in production', () => {
    const prodDefault = getDemoEnvConfig({ PROD: true, MODE: 'production' });
    expect(prodDefault.isProduction).toBe(true);
    expect(prodDefault.allowDemoUi).toBe(true);
    expect(prodDefault.allowOfflinePreview).toBe(false);

    // Explicit opt-out still works if ever requested
    const prodOptOut = getDemoEnvConfig({
      PROD: true,
      MODE: 'production',
      VITE_DEMO_LOGIN_ENABLED: 'false',
    });
    expect(prodOptOut.allowDemoUi).toBe(false);
    expect(prodOptOut.allowOfflinePreview).toBe(false);

    // Development allows both real demo UI and local offline preview fallback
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
    expect(registeredPaths.has('/admin/audit')).toBe(true);
    expect(registeredPaths.has('/admin/health')).toBe(true);

    // Verify paid billing & pricing routes have been removed
    expect(registeredPaths.has('/pricing')).toBe(false);
    expect(registeredPaths.has('/app/billing')).toBe(false);
    expect(registeredPaths.has('/app/plans')).toBe(false);
    expect(registeredPaths.has('/app/subscription')).toBe(false);
    expect(registeredPaths.has('/admin/subscriptions')).toBe(false);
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

  it('renders Demo Account button immediately enabled even while demo-config is pending and prevents duplicate concurrent requests', async () => {
    const user = userEvent.setup();
    // Simulate a slow Render cold-start on /auth/demo-config/
    vi.spyOn(authService, 'getDemoConfig').mockImplementation(() => new Promise(() => {}));

    let resolveDemoLogin;
    const demoLoginSpy = vi.spyOn(authService, 'demoLogin').mockImplementation(
      () =>
        new Promise((resolve) => {
          resolveDemoLogin = resolve;
        }),
    );

    render(
      <QueryClientProvider client={queryClient}>
        <ToastProvider>
          <AuthProvider skipInitialCheck>
            <MemoryRouter initialEntries={['/login']}>
              <Routes>
                <Route path="/login" element={<LoginPage />} />
                <Route path="/app/dashboard" element={<div>Authenticated Demo Dashboard</div>} />
              </Routes>
            </MemoryRouter>
          </AuthProvider>
        </ToastProvider>
      </QueryClientProvider>,
    );

    // Button is immediately visible and enabled without waiting for /auth/demo-config/
    const demoBtn = screen.getByTestId('demo-user-login-button');
    expect(demoBtn).toBeInTheDocument();
    expect(demoBtn).toBeEnabled();

    // Double-clicking fires only ONE demo login request and displays loading copy
    await user.click(demoBtn);
    await user.click(demoBtn);
    expect(demoLoginSpy).toHaveBeenCalledTimes(1);
    expect(screen.getByText(/signing in to demo account/i)).toBeInTheDocument();
    expect(demoBtn).toBeDisabled();

    resolveDemoLogin({
      success: true,
      data: {
        user: {
          id: 'u-demo',
          email: 'demo@mailgenius.ai',
          full_name: 'Maya Lin',
          role: 'professional',
          is_staff: false,
          is_active: true,
          is_email_verified: true,
          onboarding_completed: true,
        },
        csrf_token: 'fresh-cross-origin-csrf-token',
      },
    });

    await waitFor(() => {
      expect(screen.getByText('Authenticated Demo Dashboard')).toBeInTheDocument();
    });
  });

  it('captures csrf_token from cross-origin auth responses and injects X-CSRFToken on subsequent unsafe requests', async () => {
    resetRefreshStateForTests();
    clearCsrfToken();

    const originalAdapter = apiClient.defaults.adapter;
    const capturedHeaders = [];
    apiClient.defaults.adapter = async (config) => {
      capturedHeaders.push({
        method: config.method,
        url: config.url,
        csrf: config.headers?.['X-CSRFToken'] || config.headers?.get?.('X-CSRFToken') || null,
      });
      if (config.url === '/auth/demo-login/') {
        return {
          status: 200,
          statusText: 'OK',
          headers: {},
          config,
          data: {
            success: true,
            data: {
              user: { id: 'u-demo', email: 'demo@mailgenius.ai' },
              csrf_token: 'cross-origin-token-abc123',
            },
          },
        };
      }
      return {
        status: 200,
        statusText: 'OK',
        headers: {},
        config,
        data: { success: true, data: {} },
      };
    };

    try {
      await apiClient.post('/auth/demo-login/', {});
      expect(getCsrfToken()).toBe('cross-origin-token-abc123');

      await apiClient.post('/emails/drafts/', { subject: 'Hello' });
      expect(capturedHeaders[1].csrf).toBe('cross-origin-token-abc123');

      setCsrfToken(null);
      expect(getCsrfToken()).toBeNull();
    } finally {
      apiClient.defaults.adapter = originalAdapter;
      resetRefreshStateForTests();
    }
  });

  it('enforces withCredentials, deduplicates concurrent 401 refresh storms, rotates CSRF, and logs no secrets', async () => {
    const { setUnauthorizedHandler } = await import('@/services/apiClient');
    const { profileService } = await import('@/services/profileService');

    resetRefreshStateForTests();
    clearCsrfToken();
    window.localStorage.clear();
    window.sessionStorage.clear();

    expect(apiClient.defaults.withCredentials).toBe(true);

    const consoleSpy = vi.spyOn(console, 'log').mockImplementation(() => {});
    const consoleErrorSpy = vi.spyOn(console, 'error').mockImplementation(() => {});
    const unauthorizedSpy = vi.fn();
    setUnauthorizedHandler(unauthorizedSpy);

    const originalAdapter = apiClient.defaults.adapter;
    const calls = [];
    let allowRefresh = true;

    apiClient.defaults.adapter = async (config) => {
      calls.push({
        method: config.method,
        url: config.url,
        withCredentials: config.withCredentials,
        csrf: config.headers?.['X-CSRFToken'] || config.headers?.get?.('X-CSRFToken') || null,
      });

      if (config.url === '/auth/csrf/') {
        return {
          status: 200,
          statusText: 'OK',
          headers: {},
          config,
          data: { success: true, data: { csrf_token: 'csrf-initial-1' } },
        };
      }
      if (config.url === '/auth/refresh/') {
        if (!allowRefresh) {
          throw {
            isAxiosError: true,
            config,
            response: {
              status: 401,
              data: { success: false, message: 'Refresh expired', errors: { code: 'INVALID_REFRESH_TOKEN' } },
            },
          };
        }
        return {
          status: 200,
          statusText: 'OK',
          headers: {},
          config,
          data: {
            success: true,
            data: { user: { id: 'u-demo' }, csrf_token: 'csrf-rotated-2' },
          },
        };
      }
      if (config.url === '/profile/' && !config._retry) {
        throw {
          isAxiosError: true,
          config,
          response: { status: 401, data: { success: false, message: 'Expired access' } },
        };
      }
      if (config.url === '/preferences/' && !allowRefresh) {
        throw {
          isAxiosError: true,
          config,
          response: { status: 401, data: { success: false, message: 'Expired access' } },
        };
      }
      return {
        status: 200,
        statusText: 'OK',
        headers: {},
        config,
        data: { success: true, data: { profile: { id: 'p-1' }, preferences: { theme: 'light' } } },
      };
    };

    try {
      // 1. Expired access token triggers a single refresh, rotates CSRF, and retries profile request cleanly
      const profileRes = await profileService.getProfile();
      expect(profileRes.data.profile.id).toBe('p-1');
      expect(getCsrfToken()).toBe('csrf-rotated-2');
      expect(calls.every((c) => c.withCredentials === true)).toBe(true);
      expect(calls.filter((c) => c.url === '/auth/refresh/')).toHaveLength(1);

      // 2. Subsequent unsafe request carries the rotated CSRF token
      await authService.logout();
      const logoutCall = calls.find((c) => c.url === '/auth/logout/');
      expect(logoutCall.csrf).toBe('csrf-rotated-2');
      expect(logoutCall.withCredentials).toBe(true);

      // 3. When refresh fails with 401 across concurrent/sequential requests, never loop and invoke unauthorized once
      allowRefresh = false;
      await expect(profileService.getProfile()).rejects.toMatchObject({ status: 401 });
      await expect(profileService.getPreferences()).rejects.toMatchObject({ status: 401 });
      expect(calls.filter((c) => c.url === '/auth/refresh/')).toHaveLength(2);
      expect(unauthorizedSpy).toHaveBeenCalledTimes(1);

      expect(JSON.stringify(window.localStorage)).not.toContain('mg_access_token');
      expect(JSON.stringify(window.localStorage)).not.toContain('mg_refresh_token');
      expect(consoleSpy).not.toHaveBeenCalled();
      expect(consoleErrorSpy).not.toHaveBeenCalled();
    } finally {
      apiClient.defaults.adapter = originalAdapter;
      resetRefreshStateForTests();
      consoleSpy.mockRestore();
      consoleErrorSpy.mockRestore();
    }
  });

  it('prevents stale mount /auth/me/ failure from overwriting an in-flight demoLogin session', async () => {
    let rejectInitialMe;
    vi.spyOn(authService, 'getCurrentUser').mockImplementation(
      () =>
        new Promise((_, reject) => {
          rejectInitialMe = reject;
        }),
    );
    vi.spyOn(authService, 'getDemoConfig').mockResolvedValue({
      success: true,
      data: { enabled: true, account_ready: true, admin_enabled: false },
    });
    vi.spyOn(authService, 'demoLogin').mockResolvedValue({
      success: true,
      data: {
        user: {
          id: 'u-demo',
          email: 'demo@mailgenius.ai',
          full_name: 'Maya Lin',
          role: 'professional',
          is_staff: false,
          is_active: true,
          is_email_verified: true,
          onboarding_completed: true,
        },
      },
    });

    let capturedAuth = null;
    function Harness() {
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
          <Harness />
        </AuthProvider>
      </QueryClientProvider>,
    );

    expect(screen.getByText('loading')).toBeInTheDocument();
    await capturedAuth.demoLogin();
    expect(await screen.findByText('authenticated')).toBeInTheDocument();

    // Now the stale initial /auth/me/ rejects; authenticated demo session must remain intact
    rejectInitialMe({ status: 401, message: 'Unauthorized' });
    await waitFor(() => {
      expect(screen.getByText('authenticated')).toBeInTheDocument();
    });
    expect(capturedAuth.user?.email).toBe('demo@mailgenius.ai');
  });
});

describe('Single-Domain Render Auth Flow: Demo & Normal Login, Reload, Refresh, Logout & Cookie Diagnostics', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    resetRefreshStateForTests();
    clearCsrfToken();
    queryClient.clear();
  });

  it('routes production single-domain API and health checks to the same origin (/api/v1 and /health/)', async () => {
    const prodEnv = { PROD: true, MODE: 'production', VITE_API_BASE_URL: '/api/v1' };
    expect(getApiBaseUrl(prodEnv)).toBe('/api/v1');
    expect(getBackendOrigin(prodEnv)).toBe(window.location.origin);
  });

  it('completes demo login -> dashboard -> reload session persistence -> logout -> /login', async () => {
    const user = userEvent.setup();
    const demoUser = {
      id: 'u-demo',
      email: 'demo@mailgenius.ai',
      full_name: 'Maya Lin',
      role: 'professional',
      is_staff: false,
      is_active: true,
      is_email_verified: true,
      onboarding_completed: true,
    };

    vi.spyOn(authService, 'getDemoConfig').mockResolvedValue({
      success: true,
      data: { enabled: true, account_ready: true, admin_enabled: false },
    });
    vi.spyOn(authService, 'demoLogin').mockResolvedValue({
      success: true,
      data: { user: demoUser, csrf_token: 'csrf-demo-1' },
    });
    vi.spyOn(authService, 'getCurrentUser').mockResolvedValue({
      success: true,
      data: { user: demoUser, csrf_token: 'csrf-demo-2' },
    });
    const logoutSpy = vi.spyOn(authService, 'logout').mockResolvedValue({ success: true });

    let capturedAuth = null;
    function AuthObserver() {
      return (
        <AuthContext.Consumer>
          {(ctx) => {
            capturedAuth = ctx;
            return null;
          }}
        </AuthContext.Consumer>
      );
    }

    function DashboardHarness() {
      return (
        <AuthContext.Consumer>
          {(ctx) => (
            <div>
              <span>Demo Dashboard ({ctx.user?.email})</span>
              <button type="button" onClick={() => ctx.logout()}>
                Sign out
              </button>
            </div>
          )}
        </AuthContext.Consumer>
      );
    }

    const firstMount = render(
      <QueryClientProvider client={queryClient}>
        <ToastProvider>
          <AuthProvider skipInitialCheck>
            <MemoryRouter initialEntries={['/login']}>
              <Routes>
                <Route path="/login" element={<LoginPage />} />
                <Route
                  path="/app/dashboard"
                  element={
                    <ProtectedRoute>
                      <DashboardHarness />
                    </ProtectedRoute>
                  }
                />
              </Routes>
            </MemoryRouter>
          </AuthProvider>
        </ToastProvider>
      </QueryClientProvider>,
    );

    await user.click(screen.getByTestId('demo-user-login-button'));
    expect(await screen.findByText('Demo Dashboard (demo@mailgenius.ai)')).toBeInTheDocument();
    firstMount.unmount();

    // Simulate browser page reload on /app/dashboard -> AuthProvider calls /auth/me/
    render(
      <QueryClientProvider client={queryClient}>
        <ToastProvider>
          <AuthProvider>
            <AuthObserver />
            <MemoryRouter initialEntries={['/app/dashboard']}>
              <Routes>
                <Route path="/login" element={<div>Login Route</div>} />
                <Route
                  path="/app/dashboard"
                  element={
                    <ProtectedRoute>
                      <DashboardHarness />
                    </ProtectedRoute>
                  }
                />
              </Routes>
            </MemoryRouter>
          </AuthProvider>
        </ToastProvider>
      </QueryClientProvider>,
    );

    expect(await screen.findByText('Demo Dashboard (demo@mailgenius.ai)')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /sign out/i }));
    await waitFor(() => {
      expect(logoutSpy).toHaveBeenCalledTimes(1);
      expect(screen.getByText('Login Route')).toBeInTheDocument();
      expect(capturedAuth?.isAuthenticated).toBe(false);
    });
  });

  it('completes normal email/password login -> dashboard -> reload persistence -> logout and shows truthful cookie notice when cookies are dropped', async () => {
    const user = userEvent.setup();
    const verifiedUser = {
      id: 'u-normal-1',
      email: 'alex@company.com',
      full_name: 'Alex Builder',
      role: 'individual',
      is_staff: false,
      is_active: true,
      is_email_verified: true,
      onboarding_completed: true,
    };

    vi.spyOn(authService, 'getDemoConfig').mockResolvedValue({
      success: true,
      data: { enabled: true, account_ready: true, admin_enabled: false },
    });
    const loginSpy = vi.spyOn(authService, 'login').mockResolvedValue({
      success: true,
      data: { user: verifiedUser, remember_me: true, csrf_token: 'csrf-user-1' },
    });
    vi.spyOn(authService, 'getCurrentUser').mockResolvedValue({
      success: true,
      data: { user: verifiedUser, csrf_token: 'csrf-user-2' },
    });
    vi.spyOn(authService, 'logout').mockResolvedValue({ success: true });

    const mount1 = render(
      <QueryClientProvider client={queryClient}>
        <ToastProvider>
          <AuthProvider skipInitialCheck>
            <MemoryRouter initialEntries={['/login']}>
              <Routes>
                <Route path="/login" element={<LoginPage />} />
                <Route
                  path="/app/dashboard"
                  element={
                    <ProtectedRoute>
                      <div>User Dashboard ({verifiedUser.email})</div>
                    </ProtectedRoute>
                  }
                />
              </Routes>
            </MemoryRouter>
          </AuthProvider>
        </ToastProvider>
      </QueryClientProvider>,
    );

    await user.type(screen.getByLabelText(/^Email address/i), 'alex@company.com');
    await user.type(screen.getByLabelText(/^Password/i), 'StrongPass!2026');
    await user.click(screen.getByRole('button', { name: /^sign in$/i }));

    await waitFor(() => {
      expect(loginSpy).toHaveBeenCalledWith({
        email: 'alex@company.com',
        password: 'StrongPass!2026',
        rememberMe: false,
      });
      expect(screen.getByText('User Dashboard (alex@company.com)')).toBeInTheDocument();
    });
    mount1.unmount();

    // Verify cross-site cookie diagnostic banner still surfaces honestly when session drops right after login
    const originalAdapter = apiClient.defaults.adapter;
    apiClient.defaults.adapter = async (config) => {
      if (config.url === '/auth/demo-config/') {
        return {
          status: 200,
          statusText: 'OK',
          headers: {},
          config,
          data: { success: true, data: { enabled: true, account_ready: true } },
        };
      }
      if (config.url === '/auth/demo-login/') {
        return {
          status: 200,
          statusText: 'OK',
          headers: {},
          config,
          data: { success: true, data: { user: verifiedUser, csrf_token: 'csrf-drop-1' } },
        };
      }
      if (config.url === '/auth/csrf/') {
        return {
          status: 200,
          statusText: 'OK',
          headers: {},
          config,
          data: { success: true, data: { csrf_token: 'csrf-drop-2' } },
        };
      }
      throw {
        isAxiosError: true,
        config,
        response: { status: 401, data: { success: false, message: 'Unauthorized' } },
      };
    };

    try {
      vi.restoreAllMocks();
      const { profileService } = await import('@/services/profileService');

      function ProbeDashboard() {
        return (
          <div>
            <span>Probe Dashboard</span>
            <button type="button" onClick={() => profileService.getProfile().catch(() => {})}>
              Trigger Auth Check
            </button>
          </div>
        );
      }

      render(
        <QueryClientProvider client={queryClient}>
          <ToastProvider>
            <AuthProvider skipInitialCheck>
              <MemoryRouter initialEntries={['/login']}>
                <Routes>
                  <Route path="/login" element={<LoginPage />} />
                  <Route
                    path="/app/dashboard"
                    element={
                      <ProtectedRoute>
                        <ProbeDashboard />
                      </ProtectedRoute>
                    }
                  />
                </Routes>
              </MemoryRouter>
            </AuthProvider>
          </ToastProvider>
        </QueryClientProvider>,
      );

      await user.click(screen.getByTestId('demo-user-login-button'));
      await user.click(await screen.findByRole('button', { name: /trigger auth check/i }));

      expect(
        await screen.findByText(/your browser did not persist cross-site session cookies/i),
      ).toBeInTheDocument();
    } finally {
      apiClient.defaults.adapter = originalAdapter;
      resetRefreshStateForTests();
    }
  });

  it('hides Demo Account button when /auth/demo-config/ returns enabled=false and prevents redirect loops on non-JSON 200 demo-login responses', async () => {
    const user = userEvent.setup();
    vi.spyOn(authService, 'getDemoConfig').mockResolvedValueOnce({
      success: true,
      data: { enabled: false, account_ready: false },
    });

    const firstRender = render(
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

    await waitFor(() => {
      expect(screen.queryByTestId('demo-user-login-button')).not.toBeInTheDocument();
    });
    firstRender.unmount();

    vi.spyOn(authService, 'getDemoConfig').mockResolvedValueOnce({
      success: true,
      data: { enabled: true, account_ready: true },
    });
    vi.spyOn(authService, 'demoLogin').mockResolvedValueOnce('<!doctype html><html></html>');

    render(
      <QueryClientProvider client={queryClient}>
        <ToastProvider>
          <AuthProvider skipInitialCheck>
            <MemoryRouter initialEntries={['/login']}>
              <Routes>
                <Route path="/login" element={<LoginPage />} />
                <Route path="/app/dashboard" element={<div>Should Not Navigate</div>} />
              </Routes>
            </MemoryRouter>
          </AuthProvider>
        </ToastProvider>
      </QueryClientProvider>,
    );

    await user.click(await screen.findByTestId('demo-user-login-button'));

    expect(
      await screen.findByText(/demo authentication did not return a valid session user/i),
    ).toBeInTheDocument();
    expect(screen.queryByText('Should Not Navigate')).not.toBeInTheDocument();
  });
});

