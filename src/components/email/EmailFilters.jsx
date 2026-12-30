import { Paperclip, RotateCcw, Star } from 'lucide-react';
import { cn } from '@/utils/cn';

const STATUS_OPTIONS = [
  { key: 'all', label: 'All' },
  { key: 'draft', label: 'Drafts' },
  { key: 'ready', label: 'Ready' },
  { key: 'archived', label: 'Archived' },
];

const SORT_OPTIONS = [
  { value: 'updated_desc', label: 'Recently modified' },
  { value: 'updated_asc', label: 'Oldest modified' },
  { value: 'created_desc', label: 'Newest created' },
  { value: 'subject_asc', label: 'Subject A–Z' },
];

/**
 * Category, attribute, and sorting controls for the Email Workspace draft list.
 */
export default function EmailFilters({
  status = 'all',
  onStatusChange,
  starredOnly = false,
  onToggleStarred,
  withAttachmentsOnly = false,
  onToggleWithAttachments,
  ordering = 'updated_desc',
  onOrderingChange,
  hasActiveFilters = false,
  onReset,
}) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-2.5">
      <div className="flex flex-wrap items-center gap-2">
        {/* Status category tabs */}
        <div
          role="tablist"
          aria-label="Draft status filter"
          className="inline-flex items-center rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-0.5"
        >
          {STATUS_OPTIONS.map((option) => {
            const active = status === option.key;
            return (
              <button
                key={option.key}
                type="button"
                role="tab"
                aria-selected={active}
                onClick={() => onStatusChange?.(option.key)}
                className={cn(
                  'rounded-[var(--radius-sm)] px-2.5 py-1 text-xs font-medium transition-colors',
                  active
                    ? 'bg-[var(--color-surface)] text-[var(--color-text-primary)] shadow-[var(--shadow-xs)]'
                    : 'text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)]',
                )}
              >
                {option.label}
              </button>
            );
          })}
        </div>

        {/* Attribute toggle buttons */}
        <button
          type="button"
          aria-pressed={starredOnly}
          onClick={onToggleStarred}
          className={cn(
            'inline-flex h-7 items-center gap-1.5 rounded-[var(--radius-md)] border px-2.5 text-xs font-medium transition-colors',
            starredOnly
              ? 'border-[var(--color-primary)] bg-[var(--color-primary-soft)] text-[var(--color-primary-soft-text)]'
              : 'border-[var(--color-border)] bg-[var(--color-surface)] text-[var(--color-text-secondary)] hover:bg-[var(--color-surface-hover)] hover:text-[var(--color-text-primary)]',
          )}
        >
          <Star className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden="true" />
          <span>Starred</span>
        </button>

        <button
          type="button"
          aria-pressed={withAttachmentsOnly}
          onClick={onToggleWithAttachments}
          className={cn(
            'inline-flex h-7 items-center gap-1.5 rounded-[var(--radius-md)] border px-2.5 text-xs font-medium transition-colors',
            withAttachmentsOnly
              ? 'border-[var(--color-primary)] bg-[var(--color-primary-soft)] text-[var(--color-primary-soft-text)]'
              : 'border-[var(--color-border)] bg-[var(--color-surface)] text-[var(--color-text-secondary)] hover:bg-[var(--color-surface-hover)] hover:text-[var(--color-text-primary)]',
          )}
        >
          <Paperclip className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden="true" />
          <span>Has files</span>
        </button>

        {hasActiveFilters && (
          <button
            type="button"
            onClick={onReset}
            className="inline-flex h-7 items-center gap-1 px-2 text-xs font-medium text-[var(--color-text-muted)] hover:text-[var(--color-text-primary)]"
          >
            <RotateCcw className="h-3 w-3" strokeWidth={1.75} aria-hidden="true" />
            <span>Reset</span>
          </button>
        )}
      </div>

      {/* Sort selector */}
      <div className="flex items-center gap-1.5">
        <label htmlFor="draft-sort-select" className="text-xs text-[var(--color-text-muted)]">
          Sort
        </label>
        <select
          id="draft-sort-select"
          aria-label="Sort drafts"
          value={ordering}
          onChange={(e) => onOrderingChange?.(e.target.value)}
          className="h-7 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-2 text-xs text-[var(--color-text-primary)] focus:border-[var(--color-primary)] focus:outline-none"
        >
          {SORT_OPTIONS.map((opt) => (
            <option key={opt.value} value={opt.value}>
              {opt.label}
            </option>
          ))}
        </select>
      </div>
    </div>
  );
}
