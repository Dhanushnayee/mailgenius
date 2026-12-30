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

// Public AllowAny auth endpoints that do not require an existing CSRF cookie before submission.
const PUBLIC_CSRF_EXEMPT_PATHS = [
  '/auth/csrf/',
  '/auth/demo-login/',
  '/auth/login/',
  '/auth/register/',
  '/auth/verify-email/',
  '/auth/resend-otp/',
  '/auth/password-reset/request/',
  '/auth/password-reset/confirm/',
];

let inMemoryCsrfToken = null;
let csrfPromise = null;
let refreshPromise = null;
let onSessionExpiredCallback = null;
let authSessionEpoch = 0;
let failedRefreshEpoch = null;
let lastRefreshError = null;
let notifiedExpiredEpoch = null;

const AUTH_STATE_ESTABLISHING_PATHS = [
  '/auth/demo-login/',
  '/auth/login/',
  '/auth/verify-email/',
  '/auth/refresh/',
  '/auth/me/',
];

function markAuthenticatedEpoch(url = '') {
  if (AUTH_STATE_ESTABLISHING_PATHS.some((path) => url.includes(path))) {
    authSessionEpoch += 1;
    failedRefreshEpoch = null;
    lastRefreshError = null;
    notifiedExpiredEpoch = null;
  }
}

function setHeaderValue(config, name, value) {
  if (!config.headers) {
    config.headers = {};
  }
  if (typeof config.headers.set === 'function') {
    config.headers.set(name, value);
  } else {
    config.headers[name] = value;
  }
}

/**
 * Read a non-HttpOnly browser cookie value by name (used for same-origin Django csrftoken).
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
  if (token) {
    failedRefreshEpoch = null;
    lastRefreshError = null;
    notifiedExpiredEpoch = null;
  }
}

export function clearCsrfToken() {
  inMemoryCsrfToken = null;
}

export function getCsrfToken() {
  return readCookie('csrftoken') || inMemoryCsrfToken || null;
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

function isPublicCsrfExempt(url = '') {
  return PUBLIC_CSRF_EXEMPT_PATHS.some((path) => url.includes(path));
}

const apiClient = axios.create({
  baseURL: getApiBaseUrl(),
  timeout: 30000,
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
 * Works cleanly in both same-origin and cross-origin HTTPS deployments (e.g., GitHub Pages -> Render).
 */
export async function ensureCsrfToken() {
  const existing = readCookie('csrftoken') || inMemoryCsrfToken;
  if (existing) {
    return existing;
  }
  if (!csrfPromise) {
    csrfPromise = (async () => {
      try {
        const response = await apiClient.get('/auth/csrf/', { _skipAuthRefresh: true });
        const token = response?.data?.data?.csrf_token || readCookie('csrftoken') || null;
        if (token) {
          inMemoryCsrfToken = token;
        }
        return token;
      } finally {
        csrfPromise = null;
      }
    })();
  }
  return csrfPromise;
}

// Attach X-CSRFToken header on unsafe methods, automatically fetching a token in cross-origin SPAs.
apiClient.interceptors.request.use(async (config) => {
  const method = String(config.method || 'get').toLowerCase();
  if (UNSAFE_METHODS.has(method)) {
    let token = readCookie('csrftoken') || inMemoryCsrfToken;
    if (!token && !isPublicCsrfExempt(config.url || '')) {
      try {
        token = await ensureCsrfToken();
      } catch {
        // Proceed without blocking; backend will return a clear auth/network error if unreachable.
      }
    }
    if (token) {
      setHeaderValue(config, 'X-CSRFToken', token);
    }
  }
  return config;
});

/**
 * Shared single-flight refresh request preventing duplicate concurrent rotation attempts.
 */
export async function triggerTokenRefresh() {
  if (failedRefreshEpoch === authSessionEpoch && lastRefreshError) {
    throw lastRefreshError;
  }
  if (!refreshPromise) {
    const attemptEpoch = authSessionEpoch;
    refreshPromise = (async () => {
      try {
        await ensureCsrfToken();
        const response = await apiClient.post('/auth/refresh/', null, {
          _skipAuthRefresh: true,
        });
        const freshCsrf = response?.data?.data?.csrf_token;
        if (freshCsrf) {
          inMemoryCsrfToken = freshCsrf;
        }
        failedRefreshEpoch = null;
        lastRefreshError = null;
        notifiedExpiredEpoch = null;
        return response?.data?.data?.user ?? null;
      } catch (err) {
        failedRefreshEpoch = attemptEpoch;
        lastRefreshError = err;
        inMemoryCsrfToken = null;
        throw err;
      } finally {
        refreshPromise = null;
      }
    })();
  }
  return refreshPromise;
}

apiClient.interceptors.response.use(
  (response) => {
    const rotatedCsrf = response?.data?.data?.csrf_token;
    if (typeof rotatedCsrf === 'string' && rotatedCsrf.length > 0) {
      inMemoryCsrfToken = rotatedCsrf;
    }
    markAuthenticatedEpoch(response?.config?.url || '');
    return response;
  },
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
        if (onSessionExpiredCallback && notifiedExpiredEpoch !== authSessionEpoch) {
          notifiedExpiredEpoch = authSessionEpoch;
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
  csrfPromise = null;
  inMemoryCsrfToken = null;
  onSessionExpiredCallback = null;
  authSessionEpoch = 0;
  failedRefreshEpoch = null;
  lastRefreshError = null;
  notifiedExpiredEpoch = null;
}

export default apiClient;
