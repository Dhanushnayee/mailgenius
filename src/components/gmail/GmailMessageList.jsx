import { ChevronLeft, ChevronRight, Inbox } from 'lucide-react';
import { Button, Skeleton } from '@/components/ui';
import GmailEmptyState from './GmailEmptyState';
import GmailErrorState from './GmailErrorState';
import GmailMessageItem from './GmailMessageItem';

/**
 * Paginated list of synchronized Gmail messages with skeleton loading, error retry, and empty state.
 */
export default function GmailMessageList({
  items = [],
  pagination = {},
  loading = false,
  error = null,
  selectedMessageId = null,
  hasActiveFilters = false,
  onSelectMessage,
  onPageChange,
  onRetry,
  onResetFilters,
}) {
  if (loading && items.length === 0) {
    return (
      <div className="divide-y divide-[var(--color-border)] p-3 space-y-3" aria-busy="true">
        {[1, 2, 3, 4, 5].map((idx) => (
          <div key={idx} className="space-y-2 pt-3 first:pt-0">
            <div className="flex justify-between gap-2">
              <Skeleton className="h-4 w-1/3" />
              <Skeleton className="h-3.5 w-14" />
            </div>
            <Skeleton className="h-4 w-3/4" />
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
          title="Unable to load messages"
          error={error}
          onRetry={onRetry}
        />
      </div>
    );
  }

  if (!items || items.length === 0) {
    return (
      <GmailEmptyState
        icon={Inbox}
        title={hasActiveFilters ? 'No matching Gmail messages' : 'No synchronized messages in this view'}
        description={
          hasActiveFilters
            ? 'Try adjusting or clearing your search query or filters.'
            : 'Messages synchronized within your selected Gmail scope will appear here.'
        }
        action={
          hasActiveFilters && onResetFilters ? (
            <Button size="sm" variant="outline" onClick={onResetFilters}>
              Clear Filters
            </Button>
          ) : null
        }
      />
    );
  }

  const page = Number(pagination.page || 1);
  const totalPages = Number(pagination.total_pages || 1);
  const totalItems = Number(pagination.total_items || items.length);

  return (
    <div className="flex h-full min-h-0 flex-col">
      <div className="min-h-0 flex-1 overflow-y-auto">
        {items.map((msg) => (
          <GmailMessageItem
            key={msg.id || msg.gmail_message_id}
            message={msg}
            selected={
              selectedMessageId === msg.id || selectedMessageId === msg.gmail_message_id
            }
            onSelect={onSelectMessage}
          />
        ))}
      </div>

      <div className="flex items-center justify-between gap-2 border-t border-[var(--color-border)] bg-[var(--color-surface)] px-3.5 py-2 text-xs text-[var(--color-text-muted)]">
        <span className="tabular-nums">
          Page {page} of {totalPages} ({totalItems} total)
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
