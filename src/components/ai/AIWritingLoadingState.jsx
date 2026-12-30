import { Loader2, X } from 'lucide-react';
import { Button, Skeleton } from '@/components/ui';

/**
 * Accessible loading state while waiting for server-side Gemini writing transformation.
 */
export default function AIWritingLoadingState({
  toolLabel = 'Email improvement',
  onCancel = null,
}) {
  return (
    <div
      role="status"
      aria-live="polite"
      data-testid="ai-writing-loading"
      className="space-y-4 rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5 text-sm font-medium text-[var(--color-text-primary)]">
          <Loader2
            className="h-4 w-4 animate-spin text-[var(--color-primary)]"
            aria-hidden="true"
          />
          <span>Running {toolLabel} with Gemini...</span>
        </div>

        {typeof onCancel === 'function' && (
          <Button
            type="button"
            size="sm"
            variant="ghost"
            onClick={onCancel}
            leftIcon={<X className="h-3.5 w-3.5" strokeWidth={1.75} />}
          >
            Cancel
          </Button>
        )}
      </div>

      <p className="text-xs text-[var(--color-text-muted)]">
        Preserving your facts, dates, names, and intent. Your original email stays untouched until
        you review and confirm any change.
      </p>

      <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
        <div className="space-y-2 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] p-3.5">
          <Skeleton className="h-3.5 w-28" />
          <Skeleton className="h-3.5 w-full" />
          <Skeleton className="h-3.5 w-11/12" />
          <Skeleton className="h-3.5 w-4/5" />
        </div>
        <div className="space-y-2 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] p-3.5">
          <Skeleton className="h-3.5 w-32" />
          <Skeleton className="h-3.5 w-full" />
          <Skeleton className="h-3.5 w-10/12" />
          <Skeleton className="h-3.5 w-3/4" />
        </div>
      </div>
    </div>
  );
}
