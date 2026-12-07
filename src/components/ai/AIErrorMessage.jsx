import { AlertTriangle, RefreshCw } from 'lucide-react';
import { Button } from '@/components/ui';
import { cn } from '@/utils/cn';

/**
 * Safe user-facing AI error alert that displays structured backend guidance
 * without ever exposing internal stack traces or server credentials.
 */
export default function AIErrorMessage({
  error,
  title = 'AI Engine Error',
  onRetry = null,
  retryLabel = 'Retry',
  className,
}) {
  if (!error) return null;

  const message =
    typeof error === 'string'
      ? error
      : error?.message || 'Unable to complete the AI engine request.';
  const errorCode = typeof error === 'object' ? error?.code || error?.errors?.code : null;
  const retryAfter =
    typeof error === 'object'
      ? error?.retryAfterSeconds ?? error?.errors?.retry_after_seconds ?? null
      : null;

  return (
    <div
      role="alert"
      className={cn(
        'flex flex-col gap-3 rounded-[var(--radius-md)] border border-[var(--color-error-border)] bg-[var(--color-error-soft)] p-4 text-sm text-[var(--color-error-text)] sm:flex-row sm:items-start sm:justify-between',
        className,
      )}
    >
      <div className="flex items-start gap-3">
        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" strokeWidth={1.75} aria-hidden="true" />
        <div className="space-y-1">
          <p className="font-semibold">{title}</p>
          <p className="leading-relaxed">{message}</p>
          {(errorCode || retryAfter) && (
            <p className="font-code text-xs opacity-85">
              {errorCode ? `Code: ${errorCode}` : ''}
              {errorCode && retryAfter ? ' · ' : ''}
              {retryAfter ? `Retry after ${retryAfter}s` : ''}
            </p>
          )}
        </div>
      </div>

      {typeof onRetry === 'function' && (
        <Button
          type="button"
          variant="outline"
          size="sm"
          onClick={onRetry}
          leftIcon={<RefreshCw className="h-3.5 w-3.5" strokeWidth={1.75} />}
          className="shrink-0 self-start"
        >
          {retryLabel}
        </Button>
      )}
    </div>
  );
}
