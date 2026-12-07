import { AlertCircle, X } from 'lucide-react';
import { Button } from '@/components/ui';

/**
 * Actionable, safe error banner for Google OAuth configuration, cancellation,
 * verification, or connection failures. Never displays raw backend tracebacks.
 */
export default function GoogleConnectionError({
  error,
  onDismiss,
  onRetry,
  retryLabel = 'Try Again',
}) {
  if (!error) return null;

  const message = typeof error === 'string' ? error : error.message;
  const code = typeof error === 'object' ? error.code : null;
  const isCancelled = code === 'access_denied';

  return (
    <div
      role="alert"
      className={`flex items-start gap-3 rounded-[var(--radius-md)] border p-3.5 text-sm ${
        isCancelled
          ? 'border-[var(--color-border-strong)] bg-[var(--color-surface-subtle)] text-[var(--color-text-primary)]'
          : 'border-[var(--color-error-border,var(--color-error))] bg-[var(--color-error-soft,rgba(239,68,68,0.08))] text-[var(--color-error-text)]'
      }`}
    >
      <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" strokeWidth={1.75} aria-hidden="true" />
      <div className="min-w-0 flex-1 space-y-2">
        <p className="leading-relaxed">{message}</p>
        {onRetry && code !== 'google_oauth_not_configured' && code !== 'google_encryption_not_configured' && (
          <div>
            <Button type="button" variant="outline" size="sm" onClick={onRetry}>
              {retryLabel}
            </Button>
          </div>
        )}
      </div>
      {onDismiss && (
        <button
          type="button"
          onClick={onDismiss}
          aria-label="Dismiss error message"
          className="rounded p-1 opacity-70 transition-opacity hover:opacity-100"
        >
          <X className="h-4 w-4" aria-hidden="true" />
        </button>
      )}
    </div>
  );
}
