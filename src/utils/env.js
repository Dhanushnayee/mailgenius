const PROD_DEFAULT_API_BASE_URL = '/api/v1';

export function isProductionBuild(env) {
  const target = env ?? import.meta.env;
  return (Boolean(target?.PROD) || target?.MODE === 'production') && target?.MODE !== 'test';
}

export function getApiBaseUrl(env) {
  const target = env ?? import.meta.env;
  const configured = target?.VITE_API_BASE_URL;
  if (typeof configured === 'string' && configured.trim().length > 0) {
    return configured.trim().replace(/\/+$/, '');
  }
  if (isProductionBuild(target) || import.meta.env.MODE === 'production') {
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
    if (isProductionBuild(target) || import.meta.env.MODE === 'production') {
      return typeof window !== 'undefined' && window.location?.origin
        ? window.location.origin
        : '';
    }
    return 'http://localhost:8000';
  }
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
 * Read optional build-time demo UI visibility flag.
 * Disabled by default in production unless VITE_DEMO_LOGIN_ENABLED='true' is explicitly set.
 * Demo credentials are NEVER read from or exposed to frontend code — authentication occurs
 * exclusively on the backend via POST /api/v1/auth/demo-login/.
 */
export function getDemoEnvConfig(env) {
  const target = env ?? import.meta.env;
  const isProd = isProductionBuild(target);
  const rawFlag = String(target?.VITE_DEMO_LOGIN_ENABLED ?? '')
    .trim()
    .toLowerCase();
  const explicitlyEnabled = rawFlag === 'true' || rawFlag === '1';
  const explicitlyDisabled = rawFlag === 'false' || rawFlag === '0';

  return {
    allowDemoUi: isProd ? explicitlyEnabled : !explicitlyDisabled,
    allowOfflinePreview: !isProd && !explicitlyDisabled,
    isProduction: isProd,
  };
}
