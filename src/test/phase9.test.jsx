import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { AuthProvider } from '@/context/AuthContext';
import { ThemeProvider } from '@/context/ThemeContext';
import { ToastProvider } from '@/context/ToastContext';
import AIEngineStatusPage from '@/pages/app/ai/AIEngineStatusPage';
import { authService } from '@/services/authService';
import { aiService } from '@/services/aiService';

vi.mock('@/services/authService', () => ({
  authService: {
    fetchCsrf: vi.fn(),
    getCurrentUser: vi.fn(),
    logout: vi.fn(),
    getDemoConfig: vi.fn(),
  },
}));

vi.mock('@/services/aiService', () => {
  const mockService = {
    getStatus: vi.fn(),
    testConnection: vi.fn(),
    getUsage: vi.fn(),
    getUsageSummary: vi.fn(),
    getRequests: vi.fn(),
    getAdminConfig: vi.fn(),
  };
  return {
    aiService: mockService,
    default: mockService,
  };
});

const REGULAR_USER = {
  id: 'user-901',
  full_name: 'Neha Rao',
  first_name: 'Neha',
  last_name: 'Rao',
  email: 'neha@example.com',
  is_email_verified: true,
  is_active: true,
  role: 'individual',
  is_staff: false,
  onboarding_completed: true,
};

const ADMIN_USER = {
  ...REGULAR_USER,
  id: 'admin-901',
  full_name: 'Platform Admin',
  email: 'admin@example.com',
  role: 'admin',
  is_staff: true,
};

const READY_STATUS = {
  provider: 'gemini',
  enabled: true,
  configured: true,
  status: 'ready',
  model: 'gemini-4-hydrogen',
  sdk_available: true,
  configuration_issue: null,
  timeout_seconds: 30,
  max_retries: 2,
  max_output_tokens: 1024,
  max_input_chars: 20000,
  limits: {
    daily_request_limit: 100,
    monthly_token_limit: 250000,
  },
  last_connection_test: null,
};

const EMPTY_USAGE_SUMMARY = {
  today: {
    date: '2026-12-05',
    requests: 0,
    successful_requests: 0,
    failed_requests: 0,
    input_tokens: null,
    output_tokens: null,
    total_tokens: null,
  },
  current_month: {
    month: '2026-12',
    requests: 0,
    successful_requests: 0,
    failed_requests: 0,
    input_tokens: null,
    output_tokens: null,
    total_tokens: null,
  },
  all_time: {
    requests: 0,
    successful_requests: 0,
    failed_requests: 0,
    input_tokens: null,
    output_tokens: null,
    total_tokens: null,
  },
  limits: {
    daily_request_limit: 100,
    daily_requests_used: 0,
    daily_requests_remaining: 100,
    monthly_token_limit: 250000,
    monthly_tokens_used: null,
    monthly_tokens_remaining: 250000,
  },
  by_feature: [],
  status_breakdown: {},
  last_connection_test: null,
};

function renderStatusPage({ user = REGULAR_USER } = {}) {
  authService.getCurrentUser.mockResolvedValue({ success: true, data: { user } });

  return render(
    <ThemeProvider>
      <ToastProvider>
        <AuthProvider>
          <MemoryRouter initialEntries={['/app/ai/status']}>
            <Routes>
              <Route path="/app/ai/status" element={<AIEngineStatusPage />} />
            </Routes>
          </MemoryRouter>
        </AuthProvider>
      </ToastProvider>
    </ThemeProvider>,
  );
}

beforeEach(() => {
  vi.clearAllMocks();
  authService.fetchCsrf.mockResolvedValue({ success: true });
  authService.getDemoConfig.mockResolvedValue({ success: true, data: { enabled: false } });
  aiService.getStatus.mockResolvedValue({ success: true, data: READY_STATUS });
  aiService.getUsageSummary.mockResolvedValue({ success: true, data: EMPTY_USAGE_SUMMARY });
  aiService.getRequests.mockResolvedValue({
    success: true,
    data: {
      items: [],
      pagination: {
        page: 1,
        page_size: 10,
        total_items: 0,
        total_pages: 1,
        has_next: false,
        has_previous: false,
      },
    },
  });
  aiService.getAdminConfig.mockResolvedValue({
    success: true,
    data: {
      provider: 'gemini',
      enabled: true,
      configured: true,
      status: 'ready',
      api_key_configured: true,
      model: 'gemini-4-hydrogen',
      sdk_available: true,
      retry_backoff_seconds: 1.0,
      max_retries: 2,
      registered_prompts: [{ name: 'connectivity_ping', version: '1.0.0' }],
    },
  });
});

describe('Phase 9 — AI Engine Status, Connection Testing & Usage UI', () => {
  it('renders server-side Gemini status, honest empty usage state, and never renders an API key input', async () => {
    renderStatusPage();

    expect(await screen.findByText('Configured & Ready')).toBeInTheDocument();
    expect(screen.getByText('gemini-4-hydrogen')).toBeInTheDocument();
    expect(screen.getByText(/no ai requests recorded yet/i)).toBeInTheDocument();
    expect(screen.getAllByText('Unavailable').length).toBeGreaterThan(0);

    // Must never render any API key text input or admin panel for regular users
    expect(screen.queryByPlaceholderText(/api key/i)).not.toBeInTheDocument();
    expect(screen.queryByText('Admin AI Engine Configuration')).not.toBeInTheDocument();
    expect(aiService.getAdminConfig).not.toHaveBeenCalled();
  });

  it('displays configuration warning honestly when GEMINI_API_KEY is not configured', async () => {
    aiService.getStatus.mockResolvedValueOnce({
      success: true,
      data: {
        ...READY_STATUS,
        configured: false,
        status: 'not_configured',
        configuration_issue: 'Gemini API key is not configured on the server.',
      },
    });

    renderStatusPage();

    expect(await screen.findByText('Not Configured')).toBeInTheDocument();
    expect(
      screen.getByText(/gemini api key is not configured on the server/i),
    ).toBeInTheDocument();
  });

  it('runs a real backend connection test and displays verified latency, model, and updated usage', async () => {
    const user = userEvent.setup();

    aiService.testConnection.mockResolvedValueOnce({
      success: true,
      data: {
        connected: true,
        provider: 'gemini',
        model: 'gemini-4-hydrogen',
        duration_ms: 412,
        attempt_count: 1,
        finish_reason: 'STOP',
        usage: {
          input_tokens: 18,
          output_tokens: 7,
          total_tokens: 25,
        },
        request_id: 'req-901',
        response_status: 'ok',
      },
    });

    aiService.getRequests.mockResolvedValueOnce({
      success: true,
      data: { items: [], pagination: { page: 1, total_pages: 1, total_items: 0 } },
    });
    aiService.getRequests.mockResolvedValueOnce({
      success: true,
      data: {
        items: [
          {
            id: 'req-901',
            provider: 'gemini',
            model: 'gemini-4-hydrogen',
            feature: 'connectivity_test',
            request_status: 'succeeded',
            total_token_count: 25,
            request_duration_ms: 412,
            created_at: '2026-12-05T10:00:00Z',
            completed_at: '2026-12-05T10:00:00Z',
          },
        ],
        pagination: { page: 1, total_pages: 1, total_items: 1 },
      },
    });

    renderStatusPage();

    const testBtn = await screen.findByRole('button', { name: /test gemini connection/i });
    await user.click(testBtn);

    expect(await screen.findByText(/gemini api connection verified/i)).toBeInTheDocument();
    expect(screen.getAllByText(/412ms/i).length).toBeGreaterThan(0);
    expect(screen.getByText(/Input: 18/i)).toBeInTheDocument();
    expect(screen.getByText(/Total: 25/i)).toBeInTheDocument();
    expect(await screen.findByText('Connectivity Test')).toBeInTheDocument();
    expect(aiService.testConnection).toHaveBeenCalledTimes(1);
  });

  it('displays safe structured error guidance when connection test or status load fails', async () => {
    const user = userEvent.setup();

    aiService.testConnection.mockRejectedValueOnce({
      status: 503,
      code: 'ai_not_configured',
      message: 'Gemini API key is not configured on the server.',
    });

    renderStatusPage();

    const testBtn = await screen.findByRole('button', { name: /test gemini connection/i });
    await user.click(testBtn);

    expect(await screen.findByText(/gemini connectivity test failed/i)).toBeInTheDocument();
    expect(screen.getByText(/Code: ai_not_configured/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /retry connection test/i })).toBeInTheDocument();
  });

  it('displays error state with retry when initial status endpoint fails', async () => {
    const user = userEvent.setup();
    aiService.getStatus
      .mockRejectedValueOnce({
        status: 503,
        code: 'service_unavailable',
        message: 'Backend AI service temporarily unavailable.',
      })
      .mockResolvedValueOnce({ success: true, data: READY_STATUS });

    renderStatusPage();

    expect(await screen.findByText(/unable to load ai engine status/i)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /^retry$/i }));

    await waitFor(() => {
      expect(screen.getByText('Configured & Ready')).toBeInTheDocument();
    });
  });

  it('displays non-secret Admin AI Engine Configuration panel for admin users only', async () => {
    renderStatusPage({ user: ADMIN_USER });

    expect(await screen.findByText('Admin AI Engine Configuration')).toBeInTheDocument();
    expect(await screen.findByText('Configured on server')).toBeInTheDocument();
    expect(screen.getByText(/1 infrastructure template/i)).toBeInTheDocument();
    expect(aiService.getAdminConfig).toHaveBeenCalledTimes(1);
  });
});
