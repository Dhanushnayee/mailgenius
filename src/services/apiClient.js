import axios from 'axios';
import { getApiBaseUrl } from '@/utils/env';

const UNSAFE_METHODS = new Set(['post', 'put', 'patch', 'delete']);

// Auth endpoints that must never trigger an automatic refresh retry loop.
const SKIP_REFRESH_PATHS = [
  '/auth/csrf/',
  '/auth/demo-config/',
  '/auth/demo-login/',
  '/auth/login/',
  '/auth/register/',
  '/auth/verify-email/',
  '/auth/resend-otp/',
  '/auth/refresh/',
  '/auth/logout/',
  '/auth/password-reset/request/',
  '/auth/password-reset/confirm/',
];

let inMemoryCsrfToken = null;
let refreshPromise = null;
let onSessionExpiredCallback = null;

/**
 * Read a non-HttpOnly browser cookie value by name (used for Django csrftoken).
 */
export function readCookie(name) {
  if (typeof document === 'undefined' || !document.cookie) {
    return null;
  }
  const target = `${encodeURIComponent(name)}=`;
  const parts = document.cookie.split(';');
  for (const part of parts) {
    const trimmed = part.trim();
    if (trimmed.startsWith(target)) {
      return decodeURIComponent(trimmed.slice(target.length));
    }
  }
  return null;
}

export function setCsrfToken(token) {
  inMemoryCsrfToken = token || null;
}

export function clearCsrfToken() {
  inMemoryCsrfToken = null;
}

/**
 * Register a listener called when refresh fails and an active session must be cleared.
 */
export function setUnauthorizedHandler(handler) {
  onSessionExpiredCallback = typeof handler === 'function' ? handler : null;
}

export function normalizeApiError(error) {
  if (error && typeof error === 'object' && 'status' in error && !('isAxiosError' in error)) {
    return error;
  }
  const response = error?.response;
  const data = response?.data;
  const retryAfterHeader = response?.headers?.['retry-after'];
  const retryAfter =
    data?.errors?.retry_after_seconds ??
    (retryAfterHeader ? Number.parseInt(retryAfterHeader, 10) : null);

  return {
    status: response?.status ?? 0,
    code: data?.errors?.code ?? null,
    message:
      data?.message ||
      (error?.code === 'ECONNABORTED'
        ? 'The request timed out. Please try again.'
        : 'Unable to reach the server. Please verify the backend is running.'),
    errors: data?.errors ?? null,
    retryAfterSeconds: Number.isFinite(retryAfter) ? retryAfter : null,
  };
}

function shouldSkipRefresh(url = '') {
  return SKIP_REFRESH_PATHS.some((path) => url.includes(path));
}

const apiClient = axios.create({
  baseURL: getApiBaseUrl(),
  timeout: 15000,
  withCredentials: true,
  xsrfCookieName: 'csrftoken',
  xsrfHeaderName: 'X-CSRFToken',
  headers: {
    'Content-Type': 'application/json',
    Accept: 'application/json',
  },
});

/**
 * Fetch and seed Django's CSRF cookie + in-memory token before unsafe cookie-backed requests.
 */
export async function ensureCsrfToken() {
  const existing = readCookie('csrftoken') || inMemoryCsrfToken;
  if (existing) {
    return existing;
  }
  const response = await apiClient.get('/auth/csrf/', { _skipAuthRefresh: true });
  const token = response?.data?.data?.csrf_token || readCookie('csrftoken') || null;
  if (token) {
    inMemoryCsrfToken = token;
  }
  return token;
}

// Attach X-CSRFToken header on unsafe methods (handles cross-port localhost origins cleanly).
apiClient.interceptors.request.use((config) => {
  const method = String(config.method || 'get').toLowerCase();
  if (UNSAFE_METHODS.has(method)) {
    const token = readCookie('csrftoken') || inMemoryCsrfToken;
    if (token) {
      config.headers = config.headers || {};
      config.headers['X-CSRFToken'] = token;
    }
  }
  return config;
});

/**
 * Shared single-flight refresh request preventing duplicate concurrent rotation attempts.
 */
export async function triggerTokenRefresh() {
  if (!refreshPromise) {
    refreshPromise = (async () => {
      try {
        await ensureCsrfToken();
        const response = await apiClient.post('/auth/refresh/', null, {
          _skipAuthRefresh: true,
        });
        return response?.data?.data?.user ?? null;
      } finally {
        refreshPromise = null;
      }
    })();
  }
  return refreshPromise;
}

apiClient.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error?.config;
    const status = error?.response?.status;

    if (
      status === 401 &&
      originalRequest &&
      !originalRequest._retry &&
      !originalRequest._skipAuthRefresh &&
      !shouldSkipRefresh(originalRequest.url || '')
    ) {
      originalRequest._retry = true;
      try {
        await triggerTokenRefresh();
        return apiClient(originalRequest);
      } catch (refreshError) {
        if (onSessionExpiredCallback) {
          onSessionExpiredCallback();
        }
        return Promise.reject(normalizeApiError(refreshError));
      }
    }

    return Promise.reject(normalizeApiError(error));
  },
);

export function resetRefreshStateForTests() {
  refreshPromise = null;
  inMemoryCsrfToken = null;
  onSessionExpiredCallback = null;
}

export default apiClient;
