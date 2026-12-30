import { ChevronLeft, ChevronRight, FileEdit, FileText } from 'lucide-react';
import { Button, EmptyState, ErrorState, Skeleton } from '@/components/ui';
import DraftCard from '@/components/email/DraftCard';

/**
 * Paginated local draft list with loading skeletons, error retry, and honest empty states.
 */
export default function DraftList({
  drafts = [],
  selectedDraftId = null,
  loading = false,
  error = '',
  pagination = { count: 0, page: 1, totalPages: 1 },
  hasActiveFilters = false,
  onSelectDraft,
  onToggleStar,
  onPageChange,
  onRetry,
  onResetFilters,
  onComposeNew,
}) {
  if (loading && drafts.length === 0) {
    return (
      <div
        aria-label="Loading email drafts"
        className="divide-y divide-[var(--color-border)] rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)]"
      >
        {[1, 2, 3, 4].map((item) => (
          <div key={item} className="space-y-2 p-4">
            <div className="flex items-center justify-between gap-4">
              <Skeleton className="h-4 w-2/3" />
              <Skeleton className="h-3 w-12" />
            </div>
            <Skeleton className="h-3 w-1/2" />
            <Skeleton className="h-3 w-5/6" />
          </div>
        ))}
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-4">
        <ErrorState
          title="Unable to load drafts"
          description={error}
          onRetry={onRetry}
        />
      </div>
    );
  }

  if (drafts.length === 0) {
    return (
      <div className="rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-6">
        <EmptyState
          icon={FileText}
          title={hasActiveFilters ? 'No drafts match your filters' : 'No saved email drafts yet'}
          description={
            hasActiveFilters
              ? 'Try clearing your search query or adjusting the status and file filters.'
              : 'Create your first email draft using the rich-text composer. Drafts save automatically to your account.'
          }
          action={
            hasActiveFilters ? (
              <Button type="button" variant="outline" size="sm" onClick={onResetFilters}>
                Clear filters
              </Button>
            ) : (
              <Button
                type="button"
                size="sm"
                onClick={onComposeNew}
                leftIcon={<FileEdit className="h-3.5 w-3.5" strokeWidth={1.75} />}
              >
                Compose Email
              </Button>
            )
          }
        />
      </div>
    );
  }

  return (
    <div className="flex flex-col overflow-hidden rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)]">
      <div className="flex items-center justify-between border-b border-[var(--color-border)] bg-[var(--color-surface-subtle)] px-4 py-2 text-xs text-[var(--color-text-muted)]">
        <span className="tabular-nums">
          {pagination.count} {pagination.count === 1 ? 'draft' : 'drafts'}
        </span>
        {loading && <span className="text-[11px]">Refreshing...</span>}
      </div>

      <div className="divide-y divide-[var(--color-border)]">
        {drafts.map((draft) => (
          <DraftCard
            key={draft.id}
            draft={draft}
            selected={draft.id === selectedDraftId}
            onSelect={onSelectDraft}
            onToggleStar={onToggleStar}
          />
        ))}
      </div>

      {pagination.totalPages > 1 && (
        <div className="flex items-center justify-between border-t border-[var(--color-border)] bg-[var(--color-surface-subtle)] px-3.5 py-2 text-xs">
          <span className="text-[var(--color-text-muted)] tabular-nums">
            Page {pagination.page} of {pagination.totalPages}
          </span>
          <div className="flex items-center gap-1">
            <Button
              type="button"
              size="xs"
              variant="outline"
              disabled={pagination.page <= 1 || loading}
              onClick={() => onPageChange?.(pagination.page - 1)}
              aria-label="Previous page"
            >
              <ChevronLeft className="h-3.5 w-3.5" />
            </Button>
            <Button
              type="button"
              size="xs"
              variant="outline"
              disabled={pagination.page >= pagination.totalPages || loading}
              onClick={() => onPageChange?.(pagination.page + 1)}
              aria-label="Next page"
            >
              <ChevronRight className="h-3.5 w-3.5" />
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
