import { useRouteError } from 'react-router-dom';
import ErrorState from '@/components/ui/ErrorState';
import { isDynamicImportError } from '@/utils/lazyWithRetry';

/**
 * Styled React Router route-level error boundary fallback.
 * Replaces React Router's raw default error page and offers one-click recovery
 * for stale module chunks or unexpected rendering errors.
 */
export default function RouteErrorFallback() {
  const error = useRouteError();
  const isChunkFailure = isDynamicImportError(error);

  const handleReload = () => {
    try {
      const pathname = window.location?.pathname || '/';
      window.sessionStorage?.removeItem(`mg_chunk_reload:${pathname}`);
    } catch {
      // Ignore storage access errors.
    }
    window.location.reload();
  };

  return (
    <div className="mg-page-padding mx-auto flex min-h-[60vh] w-full max-w-md items-center justify-center">
      <ErrorState
        title={isChunkFailure ? 'Application update available' : 'Unable to load this page'}
        description={
          isChunkFailure
            ? 'A page module could not be fetched. Reload the page to load the latest version.'
            : 'An unexpected error occurred while rendering this route. Reload the page to continue.'
        }
        onRetry={handleReload}
        retryLabel="Reload page"
      />
    </div>
  );
}
