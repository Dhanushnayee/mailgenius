import { lazy } from 'react';

const RELOAD_STORAGE_PREFIX = 'mg_chunk_reload:';

/**
 * Identify transient network or stale-deployment dynamic import failures.
 */
export function isDynamicImportError(error) {
  const message = String(error?.message || error || '').toLowerCase();
  return (
    message.includes('failed to fetch dynamically imported module') ||
    message.includes('importing a module script failed') ||
    message.includes('error loading dynamically imported module') ||
    message.includes('chunkloaderror') ||
    message.includes('loading chunk')
  );
}

/**
 * Wrap React.lazy() with automatic retry and single-shot stale-bundle reload recovery.
 * Prevents permanent route crashes caused by transient module fetch failures or
 * stale chunk URLs after a dev-server restart or fresh deployment.
 */
export function lazyWithRetry(importer) {
  return lazy(async () => {
    const pathname =
      typeof window !== 'undefined' && window.location?.pathname
        ? window.location.pathname
        : '/';
    const reloadKey = `${RELOAD_STORAGE_PREFIX}${pathname}`;

    try {
      const mod = await importer();
      try {
        window.sessionStorage?.removeItem(reloadKey);
      } catch {
        // Ignore storage restrictions in private browsing modes.
      }
      return mod;
    } catch (firstError) {
      if (!isDynamicImportError(firstError)) {
        throw firstError;
      }

      // Brief backoff retry handles transient network or dev-server restarts without reloading.
      await new Promise((resolve) => setTimeout(resolve, 250));
      try {
        const retriedMod = await importer();
        try {
          window.sessionStorage?.removeItem(reloadKey);
        } catch {
          // Ignore storage restrictions.
        }
        return retriedMod;
      } catch (secondError) {
        if (typeof window !== 'undefined' && isDynamicImportError(secondError)) {
          let alreadyReloaded = false;
          try {
            alreadyReloaded = window.sessionStorage?.getItem(reloadKey) === '1';
            if (!alreadyReloaded) {
              window.sessionStorage?.setItem(reloadKey, '1');
            }
          } catch {
            alreadyReloaded = true;
          }

          if (!alreadyReloaded) {
            window.location.reload();
            return new Promise(() => {});
          }
        }
        throw secondError;
      }
    }
  });
}
