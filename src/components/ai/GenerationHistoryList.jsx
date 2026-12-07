import { ChevronLeft, ChevronRight, Clock, History, RefreshCw } from 'lucide-react';
import { Badge, Button, EmptyState, ErrorState, Select, Skeleton } from '@/components/ui';
import {
  EMAIL_CATEGORY_GROUPS,
  getCategoryById,
  PERSONALIZATION_FIELD_META,
} from '@/constants/emailGenerationCategories';

function formatTimestamp(iso) {
  if (!iso) return '—';
  try {
    return new Date(iso).toLocaleString(undefined, {
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  } catch {
    return iso;
  }
}

/**
 * Paginated, user-scoped Phase 10 AI email generation metadata history list.
 */
export default function GenerationHistoryList({
  items = [],
  count = 0,
  page = 1,
  totalPages = 1,
  categoryGroup = '',
  onChangeCategoryGroup,
  onChangePage,
  onRefresh,
  isLoading = false,
  error = '',
}) {
  const groupOptions = [
    { value: '', label: 'All category groups' },
    ...EMAIL_CATEGORY_GROUPS.map((group) => ({ value: group.id, label: group.label })),
  ];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-sm font-semibold text-neutral-900">Your Generation History</h3>
          <p className="text-xs text-neutral-500">
            Privacy-minimized metadata for your recent AI email generations ({count} total). Full email bodies are not stored in history logs.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <div className="w-48">
            <Select
              aria-label="Filter generation history by category group"
              value={categoryGroup}
              onChange={(event) => onChangeCategoryGroup(event.target.value)}
              options={groupOptions}
            />
          </div>
          <Button
            type="button"
            variant="secondary"
            size="sm"
            leftIcon={<RefreshCw className="h-3.5 w-3.5" />}
            onClick={onRefresh}
            disabled={isLoading}
          >
            Refresh
          </Button>
        </div>
      </div>

      {error && (
        <ErrorState
          title="Could not load generation history"
          description={error}
          onRetry={onRefresh}
        />
      )}

      {!error && isLoading && (
        <div className="space-y-2.5">
          {[1, 2, 3].map((row) => (
            <div key={row} className="rounded-lg border border-neutral-200 bg-white p-3.5">
              <Skeleton className="h-4 w-1/3" />
              <Skeleton className="mt-2 h-3 w-2/3" />
            </div>
          ))}
        </div>
      )}

      {!error && !isLoading && items.length === 0 && (
        <EmptyState
          icon={History}
          title="No AI email generations yet"
          description="Generate your first personalized email to see your usage metadata and prompt versions here."
        />
      )}

      {!error && !isLoading && items.length > 0 && (
        <div className="space-y-2.5">
          {items.map((record) => {
            const catMeta = getCategoryById(record.category);
            return (
              <div
                key={record.id}
                className="rounded-lg border border-neutral-200 bg-white p-3.5 transition-colors hover:border-neutral-300"
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="text-xs font-semibold text-neutral-900">
                        {catMeta.label}
                      </span>
                      <Badge variant="neutral">{record.communication_style}</Badge>
                      {record.variation_count > 1 && (
                        <Badge variant="info">{record.variation_count} variations</Badge>
                      )}
                      {record.is_regeneration && <Badge variant="warning">Regenerated</Badge>}
                    </div>
                    {record.purpose_summary && (
                      <p className="mt-1 text-xs text-neutral-700">{record.purpose_summary}</p>
                    )}
                  </div>

                  <span className="flex items-center gap-1 text-[11px] text-neutral-400">
                    <Clock className="h-3 w-3" />
                    {formatTimestamp(record.created_at)}
                  </span>
                </div>

                <div className="mt-2 flex flex-wrap items-center justify-between gap-2 border-t border-neutral-100 pt-2 text-[11px] text-neutral-500">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span>{record.model || 'Gemini'}</span>
                    {record.prompt_version && <span>• v{record.prompt_version}</span>}
                    {record.total_token_count != null && (
                      <span>• {record.total_token_count} tokens</span>
                    )}
                    {record.request_duration_ms != null && (
                      <span>• {record.request_duration_ms} ms</span>
                    )}
                  </div>

                  {Array.isArray(record.personalization_fields_used) &&
                    record.personalization_fields_used.length > 0 && (
                      <div className="flex flex-wrap items-center gap-1">
                        {record.personalization_fields_used.map((key) => (
                          <span
                            key={key}
                            className="rounded bg-neutral-100 px-1.5 py-0.5 text-[10px] text-neutral-600"
                          >
                            {PERSONALIZATION_FIELD_META[key] || key}
                          </span>
                        ))}
                      </div>
                    )}
                </div>
              </div>
            );
          })}

          {totalPages > 1 && (
            <div className="flex items-center justify-between pt-2">
              <span className="text-xs text-neutral-500">
                Page {page} of {totalPages}
              </span>
              <div className="flex items-center gap-1.5">
                <Button
                  type="button"
                  variant="secondary"
                  size="sm"
                  leftIcon={<ChevronLeft className="h-3.5 w-3.5" />}
                  disabled={page <= 1}
                  onClick={() => onChangePage(page - 1)}
                >
                  Previous
                </Button>
                <Button
                  type="button"
                  variant="secondary"
                  size="sm"
                  rightIcon={<ChevronRight className="h-3.5 w-3.5" />}
                  disabled={page >= totalPages}
                  onClick={() => onChangePage(page + 1)}
                >
                  Next
                </Button>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
