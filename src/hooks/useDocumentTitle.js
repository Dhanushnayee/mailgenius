import { useEffect } from 'react';
import { getAppName } from '@/utils/env';

/**
 * Keeps browser document.title synchronized with the active page for accessibility.
 */
export function useDocumentTitle(pageTitle) {
  useEffect(() => {
    const appName = getAppName();
    document.title = pageTitle ? `${pageTitle} — ${appName}` : appName;
  }, [pageTitle]);
}
