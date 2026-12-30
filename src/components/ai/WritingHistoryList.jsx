import { Clock, RefreshCw } from 'lucide-react';
import { Badge, Button, EmptyState, ErrorState, Select, Skeleton } from '@/components/ui';
import { OPERATION_LABELS } from '@/constants/writingTools';

const OPERATION_FILTER_OPTIONS = [
  { value: '', label: 'All operations' },
  ...Object.entries(OPERATION_LABELS).map(([value, label]) => ({ value, label })),
];

/**
 * User-scoped, privacy-minimized Phase 11 writing improvement history list.
 * Displays operation metadata, word-count delta, model, and timestamp only.
 */
export default function WritingHistoryList({
  items = [],
  count = 0,
  page = 1,
  pageSize = 8,
  operationFilter = '',
  onChangeOperationFilter,
  onPageChange,
  loading = false,
  error = null,
  onRefresh,
}) {
  const totalPages = Math.max(1, Math.ceil(count / pageSize));

  return (
    <div className="space-y-3" data-testid="writing-history-list">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="w-full max-w-xs">
          <Select
            id="writing-history-operation-filter"
            label="Filter by operation"
            value={operationFilter}
            onChange={(e) => onChangeOperationFilter?.(e.target.value)}
            options={OPERATION_FILTER_OPTIONS}
          />
        </div>

        <Button
          type="button"
          size="sm"
          variant="outline"
          onClick={onRefresh}
          disabled={loading}
          leftIcon={<RefreshCw className="h-3.5 w-3.5" strokeWidth={1.75} />}
        >
          Refresh
        </Button>
      </div>

      {loading ? (
        <div className="space-y-2">
          <Skeleton className="h-14 w-full" />
          <Skeleton className="h-14 w-full" />
          <Skeleton className="h-14 w-full" />
        </div>
      ) : error ? (
        <ErrorState
          title="Could not load writing history"
          description={error}
          onRetry={onRefresh}
        />
      ) : items.length === 0 ? (
        <EmptyState
          icon={Clock}
          title="No writing improvements recorded yet"
          description="Metadata from your rewrite, grammar, tone, shorten, expand, and writing improvement runs appears here. Full email bodies are never stored in this log."
        />
      ) : (
        <>
          <ul className="divide-y divide-[var(--color-border)] rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)]">
            {items.map((item) => {
              const opLabel = OPERATION_LABELS[item.operation] || item.operation;
              const delta = (item.improved_word_count || 0) - (item.original_word_count || 0);
              return (
                <li
                  key={item.id}
                  className="flex flex-wrap items-center justify-between gap-2 px-3.5 py-2.5 text-xs"
                >
                  <div className="min-w-0 space-y-0.5">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <Badge variant="info" size="sm">
                        {opLabel}
                      </Badge>
                      {item.selected_tone && (
                        <Badge variant="neutral" size="sm" className="capitalize">
                          {item.selected_tone.replace(/_/g, ' ')}
                          {item.tone_intensity ? ` · ${item.tone_intensity}` : ''}
                        </Badge>
                      )}
                      {item.selected_mode && !item.selected_tone && (
                        <Badge variant="neutral" size="sm" className="capitalize">
                          {item.selected_mode.replace(/_/g, ' ')}
                        </Badge>
                      )}
                      {item.changes_count > 0 && (
                        <span className="text-[11px] text-[var(--color-text-muted)]">
                          {item.changes_count}{' '}
                          {item.changes_count === 1 ? 'change' : 'changes'}
                        </span>
                      )}
                    </div>
                    <p className="text-[11px] text-[var(--color-text-muted)] tabular-nums">
                      {item.original_word_count}w → {item.improved_word_count}w (
                      {delta >= 0 ? `+${delta}` : delta}w)
                      {item.model ? ` · ${item.model}` : ''}
                      {typeof item.total_token_count === 'number'
                        ? ` · ${item.total_token_count} tokens`
                        : ''}
                    </p>
                  </div>

                  <span className="text-[11px] text-[var(--color-text-muted)] tabular-nums">
                    {item.created_at ? new Date(item.created_at).toLocaleString() : ''}
                  </span>
                </li>
              );
            })}
          </ul>

          {totalPages > 1 && (
            <div className="flex items-center justify-between text-xs text-[var(--color-text-muted)]">
              <span>
                Page {page} of {totalPages} ({count} total)
              </span>
              <div className="flex items-center gap-1.5">
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  disabled={page <= 1}
                  onClick={() => onPageChange?.(page - 1)}
                >
                  Previous
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  disabled={page >= totalPages}
                  onClick={() => onPageChange?.(page + 1)}
                >
                  Next
                </Button>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
