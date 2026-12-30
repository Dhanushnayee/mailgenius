const PROD_DEFAULT_API_BASE_URL = '/api/v1';

export function isProductionBuild(env) {
  const target = env ?? import.meta.env;
  return (Boolean(target?.PROD) || target?.MODE === 'production') && target?.MODE !== 'test';
}

export function getApiBaseUrl(env) {
  const target = env ?? import.meta.env;
  const configured = target?.VITE_API_BASE_URL;
  if (typeof configured === 'string' && configured.trim().length > 0) {
    const trimmed = configured.trim().replace(/\/+$/, '');
    try {
      const parsed = new URL(trimmed);
      if (parsed.pathname === '' || parsed.pathname === '/') {
        return `${parsed.origin}/api/v1`;
      }
    } catch {
      // Relative base URLs such as /api/v1 are preserved as-is.
    }
    return trimmed;
  }
  if (import.meta.env.MODE === 'production' || isProductionBuild(target)) {
    return PROD_DEFAULT_API_BASE_URL;
  }
  return 'http://localhost:8000/api/v1';
}

export function getBackendOrigin(env) {
  const target = env ?? import.meta.env;
  const apiUrl = getApiBaseUrl(target);
  try {
    const parsed = new URL(apiUrl);
    return parsed.origin;
  } catch {
    if (import.meta.env.MODE === 'production' || isProductionBuild(target)) {
      return typeof window !== 'undefined' && window.location?.origin
        ? window.location.origin
        : '';
    }
    return 'http://localhost:8000';
  }
}

export function resolveBackendUrl(pathOrUrl, env) {
  if (!pathOrUrl || typeof pathOrUrl !== 'string') {
    return '';
  }
  const trimmed = pathOrUrl.trim();
  if (!trimmed) {
    return '';
  }
  if (
    trimmed.startsWith('blob:') ||
    trimmed.startsWith('https://') ||
    trimmed.startsWith('http://')
  ) {
    return trimmed;
  }
  const origin = getBackendOrigin(env);
  const normalizedPath = trimmed.startsWith('/') ? trimmed : `/${trimmed}`;
  return origin ? `${origin}${normalizedPath}` : normalizedPath;
}

export function getAppName(env) {
  const target = env ?? import.meta.env;
  const configured = target?.VITE_APP_NAME;
  if (typeof configured === 'string' && configured.trim().length > 0) {
    return configured.trim();
  }
  return 'MailGenius AI';
}

/**
 * Demo Login UI availability configuration.
 * Enabled by default in production, preview, and development without requiring a frontend env var.
 * Offline preview fallback remains strictly disabled in production so production builds ALWAYS
 * authenticate against the real Django backend via POST /api/v1/auth/demo-login/.
 * Demo credentials are NEVER read from or exposed to frontend code.
 */
export function getDemoEnvConfig(env) {
  const target = env ?? import.meta.env;
  const isProd = isProductionBuild(target);
  const rawFlag = String(target?.VITE_DEMO_LOGIN_ENABLED ?? '')
    .trim()
    .toLowerCase();
  const explicitlyDisabled = rawFlag === 'false' || rawFlag === '0';

  return {
    allowDemoUi: !explicitlyDisabled,
    allowOfflinePreview: !isProd && !explicitlyDisabled,
    isProduction: isProd,
  };
}
