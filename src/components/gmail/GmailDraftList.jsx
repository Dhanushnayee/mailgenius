import { ChevronLeft, ChevronRight, FileText } from 'lucide-react';
import { Button, Skeleton } from '@/components/ui';
import GmailDraftItem from './GmailDraftItem';
import GmailEmptyState from './GmailEmptyState';
import GmailErrorState from './GmailErrorState';

/**
 * Paginated list of read-only synchronized Gmail drafts.
 */
export default function GmailDraftList({
  items = [],
  pagination = {},
  loading = false,
  error = null,
  selectedDraftId = null,
  onSelectDraft,
  onPageChange,
  onRetry,
}) {
  if (loading && items.length === 0) {
    return (
      <div className="space-y-3 p-4" aria-busy="true">
        {[1, 2, 3, 4].map((idx) => (
          <div key={idx} className="space-y-2 border-b border-[var(--color-border)] pb-3">
            <Skeleton className="h-4 w-1/3" />
            <Skeleton className="h-4 w-2/3" />
            <Skeleton className="h-3 w-full" />
          </div>
        ))}
      </div>
    );
  }

  if (error) {
    return (
      <div className="p-4">
        <GmailErrorState
          title="Unable to load Gmail drafts"
          error={error}
          onRetry={onRetry}
        />
      </div>
    );
  }

  if (!items || items.length === 0) {
    return (
      <GmailEmptyState
        icon={FileText}
        title="No synchronized Gmail drafts"
        description="Drafts saved in your connected Gmail account will appear here in read-only mode once synchronized."
      />
    );
  }

  const page = Number(pagination.page || 1);
  const totalPages = Number(pagination.total_pages || 1);
  const totalItems = Number(pagination.total_items || items.length);

  return (
    <div className="flex h-full min-h-0 flex-col">
      <div className="min-h-0 flex-1 overflow-y-auto">
        {items.map((draft) => (
          <GmailDraftItem
            key={draft.id || draft.gmail_draft_id}
            draft={draft}
            selected={
              selectedDraftId === draft.id || selectedDraftId === draft.gmail_draft_id
            }
            onSelect={onSelectDraft}
          />
        ))}
      </div>

      <div className="flex items-center justify-between gap-2 border-t border-[var(--color-border)] bg-[var(--color-surface)] px-4 py-2.5 text-xs text-[var(--color-text-muted)]">
        <span className="tabular-nums">
          Page {page} of {totalPages} ({totalItems} drafts)
        </span>
        <div className="flex items-center gap-1.5">
          <Button
            type="button"
            size="sm"
            variant="outline"
            disabled={!pagination.has_previous || loading}
            onClick={() => onPageChange?.(page - 1)}
            leftIcon={<ChevronLeft className="h-3.5 w-3.5" />}
          >
            Previous
          </Button>
          <Button
            type="button"
            size="sm"
            variant="outline"
            disabled={!pagination.has_next || loading}
            onClick={() => onPageChange?.(page + 1)}
            rightIcon={<ChevronRight className="h-3.5 w-3.5" />}
          >
            Next
          </Button>
        </div>
      </div>
    </div>
  );
}
