import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { AuthProvider } from '@/context/AuthContext';
import { ToastProvider } from '@/context/ToastContext';
import { ThemeProvider } from '@/context/ThemeContext';
import { SidebarProvider } from '@/context/SidebarContext';
import ProtectedRoute from '@/components/auth/ProtectedRoute';
import GuestOnlyRoute from '@/components/auth/GuestOnlyRoute';
import RegisterPage from '@/pages/auth/RegisterPage';
import LoginPage from '@/pages/auth/LoginPage';
import VerifyEmailPage from '@/pages/auth/VerifyEmailPage';
import ForgotPasswordPage from '@/pages/auth/ForgotPasswordPage';
import ResetPasswordPage from '@/pages/auth/ResetPasswordPage';
import Navbar from '@/components/layout/AppShell/Navbar';
import { authService } from '@/services/authService';
import { normalizeApiError } from '@/services/apiClient';
import { extractDigits, getSafeRedirectPath, maskEmailAddress } from '@/utils/authValidation';

vi.mock('@/services/authService', () => ({
  authService: {
    fetchCsrf: vi.fn(),
    register: vi.fn(),
    verifyEmail: vi.fn(),
    resendOtp: vi.fn(),
    login: vi.fn(),
    getCurrentUser: vi.fn(),
    refresh: vi.fn(),
    logout: vi.fn(),
    requestPasswordReset: vi.fn(),
    confirmPasswordReset: vi.fn(),
  },
}));

function renderWithProviders(ui, { initialEntries = ['/'], skipInitialCheck = true } = {}) {
  return render(
    <ThemeProvider>
      <SidebarProvider>
        <ToastProvider>
          <AuthProvider skipInitialCheck={skipInitialCheck}>
            <MemoryRouter initialEntries={initialEntries}>{ui}</MemoryRouter>
          </AuthProvider>
        </ToastProvider>
      </SidebarProvider>
    </ThemeProvider>,
  );
}

describe('Phase 5 Authentication Frontend Tests', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    window.localStorage.clear();
  });

  it('validates registration fields before sending API requests', async () => {
    const user = userEvent.setup();
    renderWithProviders(
      <Routes>
        <Route path="/register" element={<RegisterPage />} />
      </Routes>,
      { initialEntries: ['/register'] },
    );

    await user.click(screen.getByRole('button', { name: /create account/i }));

    expect(await screen.findByText(/full name is required/i)).toBeInTheDocument();
    expect(screen.getByText(/email address is required/i)).toBeInTheDocument();
    expect(screen.getByText(/password is required/i)).toBeInTheDocument();
    expect(screen.getByText(/must accept the terms/i)).toBeInTheDocument();
    expect(authService.register).not.toHaveBeenCalled();
  });

  it('submits valid registration and navigates to verify-email screen', async () => {
    const user = userEvent.setup();
    authService.register.mockResolvedValueOnce({
      success: true,
      data: {
        user: { email: 'alex@example.com', is_email_verified: false },
        resend_cooldown_seconds: 60,
      },
    });

    renderWithProviders(
      <Routes>
        <Route path="/register" element={<RegisterPage />} />
        <Route path="/verify-email" element={<VerifyEmailPage />} />
      </Routes>,
      { initialEntries: ['/register'] },
    );

    await user.type(screen.getByLabelText(/full name/i), 'Alex Morgan');
    await user.type(screen.getByLabelText(/email address/i), 'Alex@Example.com');
    await user.type(
      screen.getByLabelText(/^password/i, { selector: 'input' }),
      'Strong!Pass2026',
    );
    await user.type(screen.getByLabelText(/confirm password/i), 'Strong!Pass2026');
    await user.click(screen.getByRole('checkbox'));
    await user.click(screen.getByRole('button', { name: /create account/i }));

    expect(await screen.findByRole('heading', { name: /verify your email/i })).toBeInTheDocument();
    expect(authService.register).toHaveBeenCalledWith({
      fullName: 'Alex Morgan',
      email: 'alex@example.com',
      password: 'Strong!Pass2026',
      confirmPassword: 'Strong!Pass2026',
      termsAccepted: true,
    });
  });

  it('validates login form and surfaces unverified account redirect action', async () => {
    const user = userEvent.setup();
    authService.login.mockRejectedValueOnce({
      status: 403,
      code: 'EMAIL_NOT_VERIFIED',
      message: 'Please verify your email address before signing in.',
      errors: { code: 'EMAIL_NOT_VERIFIED', email: 'pending@example.com' },
    });

    renderWithProviders(
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/verify-email" element={<VerifyEmailPage />} />
      </Routes>,
      { initialEntries: ['/login'] },
    );

    // Empty submit triggers client validation
    await user.click(screen.getByRole('button', { name: /^sign in$/i }));
    expect(await screen.findByText(/email address is required/i)).toBeInTheDocument();
    expect(authService.login).not.toHaveBeenCalled();

    // Valid inputs triggering backend EMAIL_NOT_VERIFIED
    await user.type(screen.getByLabelText(/email address/i), 'pending@example.com');
    await user.type(screen.getByLabelText(/^password/i), 'Strong!Pass2026');
    await user.click(screen.getByRole('button', { name: /^sign in$/i }));

    const verifyButton = await screen.findByRole('button', { name: /verify email address/i });
    await user.click(verifyButton);
    expect(await screen.findByRole('heading', { name: /verify your email/i })).toBeInTheDocument();
  });

  it('handles OTP verification validation, remaining attempts, and resend cooldown', async () => {
    const user = userEvent.setup();
    authService.verifyEmail.mockRejectedValueOnce({
      status: 400,
      code: 'OTP_INVALID',
      message: 'Invalid verification code.',
      errors: { remaining_attempts: 4 },
    });
    authService.resendOtp.mockResolvedValueOnce({
      success: true,
      message: 'If an unverified account exists, a new code has been sent.',
      data: { resend_cooldown_seconds: 45 },
    });

    renderWithProviders(
      <Routes>
        <Route path="/verify-email" element={<VerifyEmailPage />} />
      </Routes>,
      { initialEntries: ['/verify-email?email=alex@example.com'] },
    );

    await user.type(screen.getByLabelText(/6-digit verification code/i), '12a3456');
    // Strips non-digits and enforces 6-digit maxLength
    expect(screen.getByLabelText(/6-digit verification code/i)).toHaveValue('123456');

    await user.click(screen.getByRole('button', { name: /verify email/i }));
    expect(await screen.findByText(/4 attempts remaining/i)).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /resend code/i }));
    expect(await screen.findByText(/resend available in 45s/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /wait 45s/i })).toBeDisabled();
  });

  it('submits forgot password form and displays generic anti-enumeration success state', async () => {
    const user = userEvent.setup();
    authService.requestPasswordReset.mockResolvedValueOnce({
      success: true,
      message: 'If an active account exists for this email address, instructions were sent.',
      data: { cooldown_seconds: 60 },
    });

    renderWithProviders(
      <Routes>
        <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      </Routes>,
      { initialEntries: ['/forgot-password'] },
    );

    await user.type(screen.getByLabelText(/email address/i), 'user@example.com');
    await user.click(screen.getByRole('button', { name: /send reset instructions/i }));

    expect(await screen.findByText(/check your email/i)).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /enter reset token/i })).toHaveAttribute(
      'href',
      '/reset-password?email=user%40example.com',
    );
  });

  it('submits password reset confirmation using URL query params', async () => {
    const user = userEvent.setup();
    authService.confirmPasswordReset.mockResolvedValueOnce({
      success: true,
      message: 'Password updated.',
      data: { password_reset: true },
    });

    renderWithProviders(
      <Routes>
        <Route path="/reset-password" element={<ResetPasswordPage />} />
      </Routes>,
      { initialEntries: ['/reset-password?email=user@example.com&token=abcdef1234567890abcdef'] },
    );

    await user.type(screen.getByLabelText(/^new password/i), 'NewStrong!Pass2027');
    await user.type(screen.getByLabelText(/confirm new password/i), 'NewStrong!Pass2027');
    await user.click(screen.getByRole('button', { name: /update password/i }));

    expect(await screen.findByText(/password reset complete/i)).toBeInTheDocument();
    expect(authService.confirmPasswordReset).toHaveBeenCalledWith({
      email: 'user@example.com',
      token: 'abcdef1234567890abcdef',
      newPassword: 'NewStrong!Pass2027',
      confirmPassword: 'NewStrong!Pass2027',
    });
  });

  it('redirects guests away from protected routes to login', async () => {
    authService.getCurrentUser.mockRejectedValueOnce({ status: 401, message: 'Unauthorized' });

    renderWithProviders(
      <Routes>
        <Route path="/login" element={<div>Login Screen</div>} />
        <Route
          path="/app/dashboard"
          element={
            <ProtectedRoute>
              <div>Private Dashboard</div>
            </ProtectedRoute>
          }
        />
      </Routes>,
      { initialEntries: ['/app/dashboard'], skipInitialCheck: false },
    );

    expect(await screen.findByText('Login Screen')).toBeInTheDocument();
    expect(screen.queryByText('Private Dashboard')).not.toBeInTheDocument();
  });

  it('restores authenticated user from /auth/me/, blocks guest-only routes, and logs out via API', async () => {
    const user = userEvent.setup();
    authService.getCurrentUser.mockResolvedValueOnce({
      success: true,
      data: {
        user: {
          id: 'u-1',
          full_name: 'Jordan Lee',
          email: 'jordan@example.com',
          is_email_verified: true,
          is_active: true,
          account_status: 'active',
        },
      },
    });
    authService.logout.mockResolvedValueOnce({ success: true, data: { logged_out: true } });

    renderWithProviders(
      <Routes>
        <Route
          path="/login"
          element={
            <GuestOnlyRoute>
              <div>Guest Login Screen</div>
            </GuestOnlyRoute>
          }
        />
        <Route
          path="/app/dashboard"
          element={
            <ProtectedRoute>
              <div>
                <Navbar />
                <p>Workspace Body</p>
              </div>
            </ProtectedRoute>
          }
        />
      </Routes>,
      { initialEntries: ['/login'], skipInitialCheck: false },
    );

    // Verified authenticated user visiting /login is redirected to /app/dashboard
    expect(await screen.findByText('Workspace Body')).toBeInTheDocument();
    expect(screen.getByText('Jordan Lee')).toBeInTheDocument();

    // Open account dropdown and perform real logout
    await user.click(screen.getByRole('button', { name: /open workspace account menu/i }));
    await user.click(screen.getByRole('menuitem', { name: /sign out/i }));

    await waitFor(() => {
      expect(authService.logout).toHaveBeenCalledTimes(1);
    });
    expect(await screen.findByText('Guest Login Screen')).toBeInTheDocument();
  });

  it('blocks open redirects and normalizes API errors safely', () => {
    expect(getSafeRedirectPath('/app/settings?tab=appearance')).toBe('/app/settings?tab=appearance');
    expect(getSafeRedirectPath('https://evil.example')).toBe('/app/dashboard');
    expect(getSafeRedirectPath('//evil.example/phish')).toBe('/app/dashboard');
    expect(getSafeRedirectPath('/login')).toBe('/app/dashboard');

    const normalized = normalizeApiError({
      isAxiosError: true,
      response: {
        status: 503,
        data: {
          message: 'Email delivery unavailable',
          errors: { code: 'EMAIL_DELIVERY_FAILED' },
        },
      },
    });
    expect(normalized).toEqual({
      status: 503,
      code: 'EMAIL_DELIVERY_FAILED',
      message: 'Email delivery unavailable',
      errors: { code: 'EMAIL_DELIVERY_FAILED' },
      retryAfterSeconds: null,
    });
  });

  it('masks destination email addresses and extracts OTP digits cleanly', () => {
    expect(maskEmailAddress('example@gmail.com')).toBe('ex***le@gmail.com');
    expect(maskEmailAddress('Alex@Example.COM')).toBe('al***@example.com');
    expect(maskEmailAddress('ab@gmail.com')).toBe('a***@gmail.com');
    expect(maskEmailAddress('invalid')).toBe('');

    expect(extractDigits('123 456')).toBe('123456');
    expect(extractDigits('Your code: 98-76-54 (extra 99)')).toBe('987654');
  });

  it('displays masked email, supports pasting formatted 6-digit OTP, and classifies expiry/attempt/delivery errors', async () => {
    const user = userEvent.setup();
    authService.verifyEmail
      .mockRejectedValueOnce({
        status: 400,
        code: 'OTP_EXPIRED',
        message: 'This verification code has expired. Request a new code to continue.',
        errors: { code: 'OTP_EXPIRED' },
      })
      .mockRejectedValueOnce({
        status: 429,
        code: 'OTP_ATTEMPTS_EXCEEDED',
        message: 'Too many incorrect verification attempts. Please request a new verification code.',
        errors: { code: 'OTP_ATTEMPTS_EXCEEDED' },
      });
    authService.resendOtp.mockRejectedValueOnce({
      status: 503,
      code: 'EMAIL_SENDER_DOMAIN_INVALID',
      message: 'The configured sender domain is not verified with Resend.',
      errors: { code: 'EMAIL_SENDER_DOMAIN_INVALID' },
    });

    renderWithProviders(
      <Routes>
        <Route path="/verify-email" element={<VerifyEmailPage />} />
      </Routes>,
      { initialEntries: ['/verify-email?email=example@gmail.com'] },
    );

    // Masked destination email is rendered instead of exposing raw input unnecessarily
    expect(screen.getByText('ex***le@gmail.com')).toBeInTheDocument();

    const otpInput = screen.getByLabelText(/6-digit verification code/i);
    await user.click(otpInput);
    await user.paste('482 913');
    expect(otpInput).toHaveValue('482913');

    // Expired OTP error title + clears OTP
    await user.click(screen.getByRole('button', { name: /verify email/i }));
    expect(await screen.findByText(/verification code expired/i)).toBeInTheDocument();
    expect(otpInput).toHaveValue('');

    // Too many attempts error title
    await user.type(otpInput, '111111');
    await user.click(screen.getByRole('button', { name: /verify email/i }));
    expect(await screen.findByText(/too many failed attempts/i)).toBeInTheDocument();

    // Resend delivery failure banner
    await user.click(screen.getByRole('button', { name: /resend code/i }));
    expect(await screen.findByText(/verification email could not be delivered/i)).toBeInTheDocument();
    expect(screen.getByText(/sender domain is not verified/i)).toBeInTheDocument();
  });

  it('stays on registration page and shows delivery error when OTP email fails to send', async () => {
    const user = userEvent.setup();
    authService.register.mockRejectedValueOnce({
      status: 503,
      code: 'EMAIL_PROVIDER_NOT_CONFIGURED',
      message: 'RESEND_API_KEY is not configured on the server.',
      errors: { code: 'EMAIL_PROVIDER_NOT_CONFIGURED' },
    });

    renderWithProviders(
      <Routes>
        <Route path="/register" element={<RegisterPage />} />
        <Route path="/verify-email" element={<VerifyEmailPage />} />
      </Routes>,
      { initialEntries: ['/register'] },
    );

    await user.type(screen.getByLabelText(/full name/i), 'Sam Patel');
    await user.type(screen.getByLabelText(/email address/i), 'sam.patel@gmail.com');
    await user.type(
      screen.getByLabelText(/^password/i, { selector: 'input' }),
      'Strong!Pass2026',
    );
    await user.type(screen.getByLabelText(/confirm password/i), 'Strong!Pass2026');
    await user.click(screen.getByRole('checkbox'));
    await user.click(screen.getByRole('button', { name: /create account/i }));

    expect(await screen.findByText(/verification email could not be delivered/i)).toBeInTheDocument();
    expect(screen.getByText(/RESEND_API_KEY is not configured/i)).toBeInTheDocument();
    expect(screen.queryByRole('heading', { name: /verify your email/i })).not.toBeInTheDocument();
  });

  it('supports repeat registration flow showing masked destination email and fresh OTP status without exposing OTP', async () => {
    const user = userEvent.setup();
    authService.register
      .mockResolvedValueOnce({
        success: true,
        message: 'Account created. Your verification email has been accepted for delivery.',
        data: {
          user: { email: 'dummy280805@gmail.com', is_email_verified: false },
          otp_expiry_minutes: 5,
          resend_cooldown_seconds: 5,
        },
      })
      .mockResolvedValueOnce({
        success: true,
        message: 'A fresh 6-digit verification code has been accepted for delivery—enter the latest code from your inbox to continue.',
        data: {
          user: { email: 'dummy280805@gmail.com', is_email_verified: true },
          otp_expiry_minutes: 5,
          resend_cooldown_seconds: 5,
        },
      });
    authService.verifyEmail.mockResolvedValueOnce({
      success: true,
      data: {
        user: {
          id: 'u-test-1',
          email: 'dummy280805@gmail.com',
          full_name: 'Test User',
          is_email_verified: true,
          is_active: true,
          onboarding_completed: true,
        },
      },
    });

    renderWithProviders(
      <Routes>
        <Route path="/register" element={<RegisterPage />} />
        <Route path="/verify-email" element={<VerifyEmailPage />} />
        <Route path="/app/dashboard" element={<div>Workspace Ready</div>} />
      </Routes>,
      { initialEntries: ['/register'] },
    );

    // First registration submission
    await user.type(screen.getByLabelText(/full name/i), 'Test User');
    await user.type(screen.getByLabelText(/email address/i), 'dummy280805@gmail.com');
    await user.type(
      screen.getByLabelText(/^password/i, { selector: 'input' }),
      'Strong!Pass2026',
    );
    await user.type(screen.getByLabelText(/confirm password/i), 'Strong!Pass2026');
    await user.click(screen.getByRole('checkbox'));
    await user.click(screen.getByRole('button', { name: /create account/i }));

    expect(await screen.findByText('du***05@gmail.com')).toBeInTheDocument();
    expect(screen.getByText(/verification email has been accepted for delivery/i)).toBeInTheDocument();

    // Navigate back to registration for a repeat attempt with the same Gmail
    await user.click(screen.getByRole('link', { name: /register again/i }));
    await user.type(screen.getByLabelText(/full name/i), 'Test User');
    await user.type(screen.getByLabelText(/email address/i), 'dummy280805@gmail.com');
    await user.type(
      screen.getByLabelText(/^password/i, { selector: 'input' }),
      'Strong!Pass2026',
    );
    await user.type(screen.getByLabelText(/confirm password/i), 'Strong!Pass2026');
    await user.click(screen.getByRole('checkbox'));
    await user.click(screen.getByRole('button', { name: /create account/i }));

    expect(
      await screen.findByText(/fresh 6-digit verification code has been accepted/i),
    ).toBeInTheDocument();
    expect(screen.getByText('du***05@gmail.com')).toBeInTheDocument();

    // Verify latest 6-digit OTP
    await user.type(screen.getByLabelText(/6-digit verification code/i), '654321');
    await user.click(screen.getByRole('button', { name: /verify email/i }));
    expect(await screen.findByText('Workspace Ready')).toBeInTheDocument();
  });
});
