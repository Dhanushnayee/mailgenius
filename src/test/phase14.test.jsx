import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ThemeProvider } from '@/context/ThemeContext';
import { ToastProvider } from '@/context/ToastContext';
import ConnectedAccountsPage from '@/pages/app/settings/ConnectedAccountsPage';
import { googleIntegrationService } from '@/services/googleIntegrationService';

vi.mock('@/services/googleIntegrationService', () => ({
  googleIntegrationService: {
    getStatus: vi.fn(),
    getAccount: vi.fn(),
    initiateConnect: vi.fn(),
    verifyConnection: vi.fn(),
    disconnectAccount: vi.fn(),
  },
}));

const DISCONNECTED_STATUS = {
  provider: 'google',
  connected: false,
  connection_status: 'disconnected',
  oauth_enabled: true,
  oauth_configured: true,
  requires_reauthorization: false,
  google_email: null,
  google_display_name: null,
  google_profile_picture_url: null,
  connected_at: null,
  last_verified_at: null,
  granted_scopes: [],
  scope_details: [],
  requested_phase_scopes: [
    {
      scope: 'openid',
      label: 'Google Account Identity',
      description: 'Verifies your unique Google account identifier.',
      category: 'identity',
    },
    {
      scope: 'email',
      label: 'Verified Email Address',
      description: 'Displays your verified Google email address.',
      category: 'identity',
    },
    {
      scope: 'profile',
      label: 'Basic Profile Information',
      description: 'Displays your Google display name and profile picture.',
      category: 'identity',
    },
  ],
  gmail_mailbox_access_granted: false,
  last_error_code: null,
};

const CONNECTED_STATUS = {
  ...DISCONNECTED_STATUS,
  connected: true,
  connection_status: 'connected',
  connection_id: 'conn-1401',
  google_email: 'priya.workspace@gmail.com',
  google_display_name: 'Priya Sharma',
  google_profile_picture_url: 'https://lh3.googleusercontent.com/a/priya-avatar',
  connected_at: '2026-12-05T09:00:00Z',
  last_verified_at: '2026-12-05T09:15:00Z',
  granted_scopes: ['openid', 'email', 'profile'],
  scope_details: DISCONNECTED_STATUS.requested_phase_scopes,
};

function renderConnectedAccounts({ initialEntry = '/app/settings/connected-accounts', onRedirect } = {}) {
  return render(
    <ThemeProvider>
      <ToastProvider>
        <MemoryRouter initialEntries={[initialEntry]}>
          <Routes>
            <Route
              path="/app/settings/connected-accounts"
              element={<ConnectedAccountsPage onRedirect={onRedirect} />}
            />
          </Routes>
        </MemoryRouter>
      </ToastProvider>
    </ThemeProvider>,
  );
}

beforeEach(() => {
  vi.clearAllMocks();
});

describe('Phase 14 — Connected Accounts & Google OAuth 2.0 Integration UI', () => {
  it('renders loading skeleton first and then disconnected state with least-privilege scope disclosure', async () => {
    let resolveStatus;
    googleIntegrationService.getStatus.mockImplementation(
      () =>
        new Promise((resolve) => {
          resolveStatus = resolve;
        }),
    );

    renderConnectedAccounts();

    expect(screen.getByRole('heading', { name: 'Connected Accounts' })).toBeInTheDocument();
    expect(
      screen.getByText('Connect your accounts securely to use MailGenius AI integrations.'),
    ).toBeInTheDocument();
    expect(screen.getByLabelText('Loading Google account connection')).toBeInTheDocument();

    resolveStatus(DISCONNECTED_STATUS);

    await waitFor(() => {
      expect(screen.getByText('Connect your Google account')).toBeInTheDocument();
    });
    expect(screen.getByRole('button', { name: /connect google account/i })).toBeEnabled();
    expect(screen.getByText(/Google Account Identity/i)).toBeInTheDocument();
    expect(
      screen.getByText(
        (_, element) =>
          element?.tagName === 'P' &&
          /does not request access to read, modify, or send Gmail/i.test(element.textContent || ''),
      ),
    ).toBeInTheDocument();
  });

  it('initiates OAuth redirect only after backend returns a valid Google authorization URL', async () => {
    const user = userEvent.setup();
    const redirectSpy = vi.fn();
    googleIntegrationService.getStatus.mockResolvedValue(DISCONNECTED_STATUS);
    googleIntegrationService.initiateConnect.mockResolvedValue({
      authorization_url:
        'https://accounts.google.com/o/oauth2/v2/auth?client_id=abc&scope=openid+email+profile&state=xyz',
      provider: 'google',
      mode: 'connect',
    });

    renderConnectedAccounts({ onRedirect: redirectSpy });

    const connectBtn = await screen.findByRole('button', { name: /connect google account/i });
    await user.click(connectBtn);

    await waitFor(() => {
      expect(googleIntegrationService.initiateConnect).toHaveBeenCalledWith({
        mode: 'connect',
        returnTarget: 'settings',
      });
      expect(redirectSpy).toHaveBeenCalledWith(
        'https://accounts.google.com/o/oauth2/v2/auth?client_id=abc&scope=openid+email+profile&state=xyz',
      );
    });
  });

  it('shows actionable error state without losing page state when Google OAuth is not configured or API fails', async () => {
    const user = userEvent.setup();
    googleIntegrationService.getStatus.mockResolvedValue({
      ...DISCONNECTED_STATUS,
      oauth_enabled: false,
      oauth_configured: false,
    });

    const { unmount } = renderConnectedAccounts();
    await waitFor(() => {
      expect(screen.getByText(/Google OAuth is not configured on this server yet/i)).toBeInTheDocument();
    });
    expect(screen.getByRole('button', { name: /connect google account/i })).toBeDisabled();
    unmount();

    // Load failure displays ErrorState with retry
    googleIntegrationService.getStatus.mockRejectedValueOnce({
      status: 503,
      message: 'Integration service unavailable.',
    });
    renderConnectedAccounts();
    await waitFor(() => {
      expect(screen.getByText(/Integration service unavailable/i)).toBeInTheDocument();
    });

    googleIntegrationService.getStatus.mockResolvedValueOnce(DISCONNECTED_STATUS);
    await user.click(screen.getByRole('button', { name: /try again/i }));
    await waitFor(() => {
      expect(screen.getByText('Connect your Google account')).toBeInTheDocument();
    });
  });

  it('handles successful OAuth callback query params, refreshes real status, and displays connected account without exposing tokens', async () => {
    googleIntegrationService.getStatus.mockResolvedValue(CONNECTED_STATUS);

    const { container } = renderConnectedAccounts({
      initialEntry: '/app/settings/connected-accounts?oauth_status=connected',
    });

    await waitFor(() => {
      expect(screen.getByText('Priya Sharma')).toBeInTheDocument();
      expect(screen.getByText('priya.workspace@gmail.com')).toBeInTheDocument();
    });

    expect(screen.getByText('Connected')).toBeInTheDocument();
    expect(screen.getByText('Granted Permissions')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /verify connection/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /disconnect/i })).toBeInTheDocument();

    // Zero private tokens or secrets in DOM or localStorage
    expect(container.innerHTML).not.toMatch(/refresh_token|access_token|client_secret|GOCSPX/i);
    expect(localStorage.length).toBe(0);
  });

  it('handles cancelled authorization callback gracefully without showing fake success', async () => {
    googleIntegrationService.getStatus.mockResolvedValue(DISCONNECTED_STATUS);

    renderConnectedAccounts({
      initialEntry: '/app/settings/connected-accounts?oauth_status=cancelled&oauth_error=access_denied',
    });

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent(
        /Authorization was cancelled\. No Google account was connected\./i,
      );
    });
    expect(screen.getByText('Connect your Google account')).toBeInTheDocument();
  });

  it('verifies connection and supports confirmed disconnect returning to disconnected state', async () => {
    const user = userEvent.setup();
    googleIntegrationService.getStatus.mockResolvedValue(CONNECTED_STATUS);
    googleIntegrationService.verifyConnection.mockResolvedValue({
      ...CONNECTED_STATUS,
      last_verified_at: '2026-12-05T10:30:00Z',
    });
    googleIntegrationService.disconnectAccount.mockResolvedValue({
      ...DISCONNECTED_STATUS,
      disconnected: true,
      provider_revoked: true,
    });

    renderConnectedAccounts();

    await waitFor(() => {
      expect(screen.getByText('priya.workspace@gmail.com')).toBeInTheDocument();
    });

    // Verify connection
    await user.click(screen.getByRole('button', { name: /verify connection/i }));
    await waitFor(() => {
      expect(googleIntegrationService.verifyConnection).toHaveBeenCalledTimes(1);
    });

    // Open disconnect confirmation dialog
    await user.click(screen.getByRole('button', { name: /^disconnect$/i }));
    await waitFor(() => {
      expect(screen.getByText('Disconnect Google Account')).toBeInTheDocument();
      expect(
        screen.getByText(/drafts, templates, and AI history will remain completely intact/i),
      ).toBeInTheDocument();
    });

    // Confirm disconnect
    await user.click(screen.getByRole('button', { name: /disconnect account/i }));
    await waitFor(() => {
      expect(googleIntegrationService.disconnectAccount).toHaveBeenCalledTimes(1);
      expect(screen.getByText('Connect your Google account')).toBeInTheDocument();
    });
  });

  it('displays reauthorization-required banner and opens Reauthorization dialog when revoked/expired', async () => {
    const user = userEvent.setup();
    const redirectSpy = vi.fn();
    googleIntegrationService.getStatus.mockResolvedValue({
      ...CONNECTED_STATUS,
      connected: false,
      connection_status: 'revoked',
      requires_reauthorization: true,
      last_error_code: 'invalid_grant',
    });
    googleIntegrationService.initiateConnect.mockResolvedValue({
      authorization_url:
        'https://accounts.google.com/o/oauth2/v2/auth?client_id=abc&scope=openid+email+profile&state=reauth1',
      provider: 'google',
      mode: 'reauthorize',
    });

    renderConnectedAccounts({ onRedirect: redirectSpy });

    await waitFor(() => {
      expect(screen.getByText(/Reauthorization required/i)).toBeInTheDocument();
      expect(screen.getByText('Revoked')).toBeInTheDocument();
    });

    const reconnectButtons = screen.getAllByRole('button', { name: /^reconnect$/i });
    await user.click(reconnectButtons[0]);

    await waitFor(() => {
      expect(screen.getByText('Google Access Was Revoked')).toBeInTheDocument();
    });

    await user.click(screen.getByRole('button', { name: /reconnect google account/i }));
    await waitFor(() => {
      expect(googleIntegrationService.initiateConnect).toHaveBeenCalledWith({
        mode: 'reauthorize',
        returnTarget: 'settings',
      });
      expect(redirectSpy).toHaveBeenCalled();
    });
  });
});
