import { AlertCircle } from 'lucide-react';
import { cn } from '@/utils/cn';
import Button from '@/components/ui/Button';

/**
 * Accessible ErrorState supporting inline banner and centered panel fallback layouts.
 * Never displays raw stack traces or sensitive internals.
 */
export default function ErrorState({
  variant = 'panel',
  title = 'Something went wrong',
  description = 'Please try again in a moment.',
  requestId = '',
  onRetry = null,
  retryLabel = 'Try again',
  action = null,
  className,
}) {
  if (variant === 'inline') {
    return (
      <div
        role="alert"
        className={cn(
          'flex flex-wrap items-start justify-between gap-3 rounded-[var(--radius-lg)] border border-[var(--color-error-border)] bg-[var(--color-error-soft)] px-4 py-3',
          className,
        )}
      >
        <div className="flex min-w-0 flex-1 items-start gap-2.5">
          <AlertCircle
            className="mt-0.5 h-4 w-4 shrink-0 text-[var(--color-error-text)]"
            strokeWidth={1.75}
            aria-hidden="true"
          />
          <div className="min-w-0 space-y-0.5">
            <p className="text-[13px] font-semibold text-[var(--color-error-text)]">{title}</p>
            {description && (
              <p className="text-xs leading-relaxed text-[var(--color-text-secondary)]">
                {description}
              </p>
            )}
            {requestId && (
              <p className="font-code text-[11px] text-[var(--color-text-muted)]">
                Reference: {requestId}
              </p>
            )}
          </div>
        </div>
        {(onRetry || action) && (
          <div className="flex shrink-0 items-center gap-2">
            {onRetry && (
              <Button variant="outline" size="sm" onClick={onRetry}>
                {retryLabel}
              </Button>
            )}
            {action}
          </div>
        )}
      </div>
    );
  }

  return (
    <div
      role="alert"
      className={cn(
        'flex flex-col items-center justify-center rounded-[var(--radius-lg)] border border-[var(--color-error-border)] bg-[var(--color-surface)] px-6 py-10 text-center',
        className,
      )}
    >
      <span
        aria-hidden="true"
        className="mb-3 inline-flex h-11 w-11 items-center justify-center rounded-[var(--radius-lg)] bg-[var(--color-error-soft)] text-[var(--color-error-text)]"
      >
        <AlertCircle className="h-5 w-5" strokeWidth={1.75} />
      </span>
      <h3 className="text-[15px] font-semibold text-[var(--color-text-primary)]">{title}</h3>
      <p className="mt-1.5 max-w-md text-[13px] leading-relaxed text-[var(--color-text-secondary)]">
        {description}
      </p>
      {requestId && (
        <p className="font-code mt-2 text-xs text-[var(--color-text-muted)]">
          Reference: {requestId}
        </p>
      )}
      {(onRetry || action) && (
        <div className="mt-4 flex flex-wrap items-center justify-center gap-2.5">
          {onRetry && (
            <Button variant="outline" size="sm" onClick={onRetry}>
              {retryLabel}
            </Button>
          )}
          {action}
        </div>
      )}
    </div>
  );
}
