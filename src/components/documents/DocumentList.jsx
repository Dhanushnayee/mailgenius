import { FolderOpen, Trash2 } from 'lucide-react';
import {
  formatBytes,
  formatRelativeDate,
  getStatusBadgeVariant,
  getStatusLabel,
} from '@/constants/phase17';
import { Badge, Button, EmptyState, Skeleton } from '@/components/ui';
import { cn } from '@/utils/cn';

export default function DocumentList({
  documents = [],
  selectedId = '',
  loading = false,
  page = 1,
  hasNext = false,
  totalCount = 0,
  onSelect,
  onRequestDelete,
  onPageChange,
}) {
  if (loading) {
    return (
      <div className="space-y-2">
        <Skeleton className="h-20 w-full" />
        <Skeleton className="h-20 w-full" />
      </div>
    );
  }

  if (!documents.length) {
    return (
      <EmptyState
        icon={FolderOpen}
        title="No matching documents"
        description="Upload a PDF, DOCX, TXT, CSV, or XLSX document to summarize, query, extract data, or compare."
      />
    );
  }

  return (
    <div className="space-y-3">
      <div className="divide-y divide-[var(--color-border)] rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)]">
        {documents.map((doc) => {
          const active = doc.id === selectedId;
          return (
            <div
              key={doc.id}
              className={cn(
                'flex items-start justify-between gap-3 p-3.5 transition-colors',
                active ? 'bg-[var(--color-primary-soft)]/50' : 'hover:bg-[var(--color-surface-subtle)]',
              )}
            >
              <button
                type="button"
                onClick={() => onSelect(doc.id)}
                className="min-w-0 flex-1 text-left"
              >
                <div className="flex flex-wrap items-center gap-2">
                  <span className="truncate text-sm font-semibold text-[var(--color-text)]">
                    {doc.title}
                  </span>
                  <span className="text-[11px] font-medium uppercase text-[var(--color-text-muted)]">
                    {doc.document_type}
                  </span>
                  <Badge variant={getStatusBadgeVariant(doc.processing_status)}>
                    {getStatusLabel(doc.processing_status)}
                  </Badge>
                </div>
                <p className="mt-1 truncate text-xs text-[var(--color-text-muted)]">
                  {doc.original_filename} · {formatBytes(doc.file_size)} · {doc.page_count} pg ·{' '}
                  {formatRelativeDate(doc.uploaded_at)}
                </p>
                {doc.snippet && (
                  <p className="mt-1.5 line-clamp-2 text-xs text-[var(--color-text-secondary)]">
                    {doc.snippet}
                  </p>
                )}
              </button>
              <Button
                type="button"
                variant="ghost"
                size="sm"
                aria-label={`Delete ${doc.title}`}
                onClick={() => onRequestDelete(doc)}
              >
                <Trash2 className="h-3.5 w-3.5 text-[var(--color-text-muted)]" strokeWidth={1.75} />
              </Button>
            </div>
          );
        })}
      </div>

      {(page > 1 || hasNext) && (
        <div className="flex items-center justify-between text-xs text-[var(--color-text-muted)]">
          <span>
            Page {page} · {totalCount} total
          </span>
          <div className="flex gap-2">
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={page <= 1}
              onClick={() => onPageChange(page - 1)}
            >
              Previous
            </Button>
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={!hasNext}
              onClick={() => onPageChange(page + 1)}
            >
              Next
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
