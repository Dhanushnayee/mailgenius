import apiClient, { clearCsrfToken, ensureCsrfToken, setCsrfToken } from '@/services/apiClient';

/**
 * Thin API service wrapper around /api/v1/auth/* endpoints.
 * All tokens live strictly in HttpOnly backend cookies (never localStorage/sessionStorage).
 */
export const authService = {
  async fetchCsrf() {
    const response = await apiClient.get('/auth/csrf/', { _skipAuthRefresh: true });
    const token = response?.data?.data?.csrf_token ?? null;
    if (token) {
      setCsrfToken(token);
    }
    return token;
  },

  async getDemoConfig() {
    const response = await apiClient.get('/auth/demo-config/', { _skipAuthRefresh: true });
    return response.data;
  },

  async register({ fullName, email, password, confirmPassword, termsAccepted }) {
    const response = await apiClient.post('/auth/register/', {
      full_name: fullName,
      email,
      password,
      confirm_password: confirmPassword,
      terms_accepted: Boolean(termsAccepted),
    });
    return response.data;
  },

  async verifyEmail({ email, otp }) {
    const response = await apiClient.post('/auth/verify-email/', {
      email,
      otp,
    });
    return response.data;
  },

  async resendOtp({ email }) {
    const response = await apiClient.post('/auth/resend-otp/', { email });
    return response.data;
  },

  async login({ email, password, rememberMe = false }) {
    const response = await apiClient.post('/auth/login/', {
      email,
      password,
      remember_me: Boolean(rememberMe),
    });
    return response.data;
  },

  async demoLogin(options = {}) {
    const accountType = options?.accountType === 'admin' ? 'admin' : undefined;
    const body = accountType ? { account_type: accountType } : {};
    const response = await apiClient.post('/auth/demo-login/', body);
    return response.data;
  },

  async getCurrentUser(options = {}) {
    const response = await apiClient.get('/auth/me/', options);
    return response.data;
  },

  async refresh() {
    await ensureCsrfToken();
    const response = await apiClient.post('/auth/refresh/', null, {
      _skipAuthRefresh: true,
    });
    return response.data;
  },

  async logout() {
    try {
      await ensureCsrfToken();
    } catch {
      // Proceed to logout even if CSRF seed fails (e.g., already expired/unauthenticated)
    }
    try {
      const response = await apiClient.post('/auth/logout/', null, {
        _skipAuthRefresh: true,
      });
      return response.data;
    } finally {
      clearCsrfToken();
    }
  },

  async requestPasswordReset({ email }) {
    const response = await apiClient.post('/auth/password-reset/request/', { email });
    return response.data;
  },

  async confirmPasswordReset({ email, token, newPassword, confirmPassword }) {
    const response = await apiClient.post('/auth/password-reset/confirm/', {
      email,
      token,
      new_password: newPassword,
      confirm_password: confirmPassword,
    });
    return response.data;
  },
};

export default authService;
