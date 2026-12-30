import { RotateCcw, SlidersHorizontal } from 'lucide-react';
import {
  DRAFT_SOURCE_LABELS,
  SEARCH_SCOPE_OPTIONS,
  SEARCH_SORT_OPTIONS,
  TEMPLATE_CATEGORY_GROUPS,
} from '../../constants/phase13Management';
import { Button, Input } from '../ui';

export default function EmailSearchFilters({
  filters,
  onUpdate,
  onReset,
}) {
  const hasFilters = Boolean(
    filters.q ||
      filters.scope !== 'all' ||
      filters.category ||
      filters.status ||
      filters.is_favorite ||
      filters.is_archived ||
      filters.ai_generated ||
      filters.source_type ||
      filters.recipient ||
      filters.created_from ||
      filters.created_to ||
      filters.modified_from ||
      filters.modified_to
  );

  return (
    <div className="space-y-3 rounded-xl border border-[var(--color-border-subtle)] bg-[var(--color-surface-subtle)]/40 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-[var(--color-text-muted)]">
          <SlidersHorizontal className="h-3.5 w-3.5" />
          <span>Advanced Filters</span>
        </div>
        {hasFilters && (
          <Button size="sm" variant="ghost" onClick={onReset} className="gap-1">
            <RotateCcw className="h-3.5 w-3.5" />
            Reset All
          </Button>
        )}
      </div>

      <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-4">
        <select
          aria-label="Search scope"
          value={filters.scope || 'all'}
          onChange={(e) => onUpdate({ scope: e.target.value })}
          className="h-9 rounded-lg border border-[var(--color-border-default)] bg-[var(--color-surface-elevated)] px-2.5 text-sm text-[var(--color-text-primary)]"
        >
          {SEARCH_SCOPE_OPTIONS.map((opt) => (
            <option key={opt.value} value={opt.value}>
              Scope: {opt.label}
            </option>
          ))}
        </select>

        <select
          aria-label="Filter by category"
          value={filters.category || ''}
          onChange={(e) => onUpdate({ category: e.target.value })}
          className="h-9 rounded-lg border border-[var(--color-border-default)] bg-[var(--color-surface-elevated)] px-2.5 text-sm text-[var(--color-text-primary)]"
        >
          <option value="">All Categories</option>
          {TEMPLATE_CATEGORY_GROUPS.map((group) => (
            <optgroup key={group.id} label={group.label}>
              {group.categories.map((cat) => (
                <option key={cat.id} value={cat.id}>
                  {cat.label}
                </option>
              ))}
            </optgroup>
          ))}
        </select>

        <select
          aria-label="Filter by status"
          value={filters.status || ''}
          onChange={(e) => onUpdate({ status: e.target.value })}
          className="h-9 rounded-lg border border-[var(--color-border-default)] bg-[var(--color-surface-elevated)] px-2.5 text-sm text-[var(--color-text-primary)]"
        >
          <option value="">Any Status</option>
          <option value="draft">Draft</option>
          <option value="ready">Ready to Review</option>
          <option value="archived">Archived</option>
        </select>

        <select
          aria-label="Sort search results"
          value={filters.sort || 'relevance'}
          onChange={(e) => onUpdate({ sort: e.target.value })}
          className="h-9 rounded-lg border border-[var(--color-border-default)] bg-[var(--color-surface-elevated)] px-2.5 text-sm text-[var(--color-text-primary)]"
        >
          {SEARCH_SORT_OPTIONS.map((opt) => (
            <option key={opt.value} value={opt.value}>
              Sort: {opt.label}
            </option>
          ))}
        </select>

        <select
          aria-label="Filter by AI generated"
          value={filters.ai_generated || ''}
          onChange={(e) => onUpdate({ ai_generated: e.target.value })}
          className="h-9 rounded-lg border border-[var(--color-border-default)] bg-[var(--color-surface-elevated)] px-2.5 text-sm text-[var(--color-text-primary)]"
        >
          <option value="">AI & Manual</option>
          <option value="true">AI-Assisted Only</option>
          <option value="false">Manual Only</option>
        </select>

        <select
          aria-label="Filter by favorite status"
          value={filters.is_favorite || ''}
          onChange={(e) => onUpdate({ is_favorite: e.target.value })}
          className="h-9 rounded-lg border border-[var(--color-border-default)] bg-[var(--color-surface-elevated)] px-2.5 text-sm text-[var(--color-text-primary)]"
        >
          <option value="">Favorite: Any</option>
          <option value="true">Favorites Only</option>
          <option value="false">Non-Favorites</option>
        </select>

        <select
          aria-label="Filter by draft source"
          value={filters.source_type || ''}
          onChange={(e) => onUpdate({ source_type: e.target.value })}
          className="h-9 rounded-lg border border-[var(--color-border-default)] bg-[var(--color-surface-elevated)] px-2.5 text-sm text-[var(--color-text-primary)]"
        >
          <option value="">All Sources</option>
          {Object.entries(DRAFT_SOURCE_LABELS).map(([k, label]) => (
            <option key={k} value={k}>
              {label}
            </option>
          ))}
        </select>

        <Input
          value={filters.recipient || ''}
          onChange={(e) => onUpdate({ recipient: e.target.value })}
          placeholder="Recipient email filter..."
          aria-label="Filter by recipient email"
          className="h-9 text-sm"
        />

        <div className="space-y-1">
          <label className="text-[11px] font-medium text-[var(--color-text-muted)]">
            Created From
          </label>
          <Input
            type="date"
            value={filters.created_from || ''}
            onChange={(e) => onUpdate({ created_from: e.target.value })}
            aria-label="Created from date"
            className="h-9 text-xs"
          />
        </div>

        <div className="space-y-1">
          <label className="text-[11px] font-medium text-[var(--color-text-muted)]">
            Created To
          </label>
          <Input
            type="date"
            value={filters.created_to || ''}
            onChange={(e) => onUpdate({ created_to: e.target.value })}
            aria-label="Created to date"
            className="h-9 text-xs"
          />
        </div>

        <div className="space-y-1">
          <label className="text-[11px] font-medium text-[var(--color-text-muted)]">
            Modified From
          </label>
          <Input
            type="date"
            value={filters.modified_from || ''}
            onChange={(e) => onUpdate({ modified_from: e.target.value })}
            aria-label="Modified from date"
            className="h-9 text-xs"
          />
        </div>

        <div className="space-y-1">
          <label className="text-[11px] font-medium text-[var(--color-text-muted)]">
            Modified To
          </label>
          <Input
            type="date"
            value={filters.modified_to || ''}
            onChange={(e) => onUpdate({ modified_to: e.target.value })}
            aria-label="Modified to date"
            className="h-9 text-xs"
          />
        </div>
      </div>
    </div>
  );
}
