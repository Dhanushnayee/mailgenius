import { Loader2, X } from 'lucide-react';
import { Button, Skeleton } from '@/components/ui';

/**
 * Accessible loading progress indicator with cancel support for Phase 12 Gemini calls.
 */
export default function AIProcessingState({
  title = 'Processing with Gemini...',
  description = 'Analyzing your email content securely on the server.',
  onCancel = null,
}) {
  return (
    <div
      role="status"
      aria-live="polite"
      data-testid="phase12-loading-state"
      className="space-y-4 rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-full bg-[var(--color-primary-soft)] text-[var(--color-primary-soft-text)]">
            <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
          </div>
          <div>
            <p className="text-sm font-semibold text-[var(--color-text-primary)]">{title}</p>
            <p className="text-xs text-[var(--color-text-muted)]">{description}</p>
          </div>
        </div>
        {typeof onCancel === 'function' && (
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={onCancel}
            leftIcon={<X className="h-3.5 w-3.5" aria-hidden="true" />}
          >
            Cancel
          </Button>
        )}
      </div>

      <div className="space-y-2.5">
        <Skeleton className="h-4 w-3/4" />
        <Skeleton className="h-4 w-full" />
        <Skeleton className="h-4 w-5/6" />
      </div>
    </div>
  );
}
