import { AlertCircle, KeyRound, RotateCcw, X } from 'lucide-react';
import { Button } from '@/components/ui';

/**
 * Dismissible inline alert banner inside ComposeEmail for send validation or submission errors.
 * Explicitly reassures the user that their draft has been preserved.
 */
export default function SendErrorState({
  error = null,
  onDismiss = null,
  onRetry = null,
  onAuthorize = null,
}) {
  if (!error) return null;

  const isAuthError =
    error.code === 'gmail_connection_required' ||
    error.code === 'gmail_send_scope_required' ||
    error.code === 'gmail_reauthorization_required';

  return (
    <div
      role="alert"
      data-testid="gmail-send-error-banner"
      className="flex flex-wrap items-start justify-between gap-3 border-b border-[var(--color-error-border)] bg-[var(--color-error-soft)] px-4 py-2.5 text-xs text-[var(--color-error-text)]"
    >
      <div className="flex min-w-0 flex-1 items-start gap-2">
        <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" strokeWidth={2} aria-hidden="true" />
        <div className="min-w-0 space-y-0.5">
          <p className="font-medium">{error.message}</p>
          <p className="text-[11px] opacity-90">Your draft is preserved.</p>
        </div>
      </div>

      <div className="flex shrink-0 items-center gap-1.5">
        {isAuthError && typeof onAuthorize === 'function' && (
          <Button
            type="button"
            size="xs"
            variant="outline"
            onClick={onAuthorize}
            leftIcon={<KeyRound className="h-3 w-3" strokeWidth={1.75} />}
          >
            Authorize Gmail
          </Button>
        )}

        {!isAuthError && error.retryable && typeof onRetry === 'function' && (
          <Button
            type="button"
            size="xs"
            variant="outline"
            onClick={onRetry}
            leftIcon={<RotateCcw className="h-3 w-3" strokeWidth={1.75} />}
          >
            Retry
          </Button>
        )}

        {typeof onDismiss === 'function' && (
          <button
            type="button"
            onClick={onDismiss}
            aria-label="Dismiss send error"
            className="inline-flex h-6 w-6 items-center justify-center rounded-[var(--radius-sm)] hover:bg-black/5"
          >
            <X className="h-3.5 w-3.5" strokeWidth={2} aria-hidden="true" />
          </button>
        )}
      </div>
    </div>
  );
}
