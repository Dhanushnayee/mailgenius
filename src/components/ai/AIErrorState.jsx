import { AlertCircle, RotateCcw } from 'lucide-react';
import { Button } from '@/components/ui';

/**
 * Safe error alert for Phase 12 AI calls that always preserves user input.
 */
export default function AIErrorState({ error, onRetry = null }) {
  if (!error) return null;

  return (
    <div
      role="alert"
      data-testid="phase12-error-state"
      className="flex flex-wrap items-start justify-between gap-3 rounded-[var(--radius-lg)] border border-[var(--color-error-border)] bg-[var(--color-error-soft)] p-4 text-[var(--color-error-text)]"
    >
      <div className="flex items-start gap-2.5">
        <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
        <div className="space-y-1">
          <p className="text-sm font-semibold">AI request could not be completed</p>
          <p className="text-xs leading-relaxed opacity-95">{error.message}</p>
        </div>
      </div>
      {error.retryable !== false && typeof onRetry === 'function' && (
        <Button
          type="button"
          size="sm"
          variant="outline"
          onClick={onRetry}
          leftIcon={<RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />}
        >
          Try again
        </Button>
      )}
    </div>
  );
}
