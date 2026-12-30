import { LayoutList, List, RotateCcw } from 'lucide-react';
import {
  DRAFT_SOURCE_LABELS,
  HISTORY_SORT_OPTIONS,
  HISTORY_VIEW_TABS,
} from '../../constants/phase13Management';
import { Button, Input } from '../ui';

export default function EmailHistoryFilters({
  filters,
  counts = {},
  density = 'list',
  onDensityChange,
  onUpdate,
  onReset,
}) {
  const hasFilters = Boolean(
    filters.q ||
      filters.status ||
      filters.source_type ||
      filters.created_from ||
      filters.created_to
  );

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-1.5 border-b border-[var(--color-border-subtle)] pb-3">
        {HISTORY_VIEW_TABS.map((tab) => {
          const isActive = filters.view === tab.id;
          const badgeCount = counts[tab.id];
          return (
            <button
              key={tab.id}
              type="button"
              onClick={() => onUpdate({ view: tab.id })}
              className={`rounded-lg px-3 py-1.5 text-sm font-medium transition-colors ${
                isActive
                  ? 'bg-[var(--color-brand-primary)] text-white'
                  : 'bg-[var(--color-surface-subtle)] text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)]'
              }`}
            >
              {tab.label}
              {typeof badgeCount === 'number' ? ` (${badgeCount})` : ''}
            </button>
          );
        })}
      </div>

      <div className="flex flex-wrap items-center gap-2.5">
        <div className="min-w-[220px] flex-1">
          <Input
            type="search"
            value={filters.q || ''}
            onChange={(e) => onUpdate({ q: e.target.value })}
            onClear={() => onUpdate({ q: '' })}
            placeholder="Search history by subject, recipient, or body text..."
            aria-label="Search email history"
          />
        </div>

        <select
          aria-label="Filter history by source"
          value={filters.source_type || ''}
          onChange={(e) => onUpdate({ source_type: e.target.value })}
          className="h-9 rounded-lg border border-[var(--color-border-default)] bg-[var(--color-surface-elevated)] px-2.5 text-sm text-[var(--color-text-primary)]"
        >
          <option value="">All Sources</option>
          {Object.entries(DRAFT_SOURCE_LABELS).map(([key, label]) => (
            <option key={key} value={key}>
              {label}
            </option>
          ))}
        </select>

        <select
          aria-label="Sort email history"
          value={filters.sort || 'recently_modified'}
          onChange={(e) => onUpdate({ sort: e.target.value })}
          className="h-9 rounded-lg border border-[var(--color-border-default)] bg-[var(--color-surface-elevated)] px-2.5 text-sm text-[var(--color-text-primary)]"
        >
          {HISTORY_SORT_OPTIONS.map((opt) => (
            <option key={opt.value} value={opt.value}>
              Sort: {opt.label}
            </option>
          ))}
        </select>

        <div className="flex items-center rounded-lg border border-[var(--color-border-default)] p-0.5">
          <button
            type="button"
            onClick={() => onDensityChange?.('list')}
            aria-label="Detailed list view"
            className={`rounded-md p-1.5 ${
              density === 'list'
                ? 'bg-[var(--color-brand-primary)] text-white'
                : 'text-[var(--color-text-muted)] hover:text-[var(--color-text-primary)]'
            }`}
          >
            <LayoutList className="h-4 w-4" />
          </button>
          <button
            type="button"
            onClick={() => onDensityChange?.('compact')}
            aria-label="Compact view"
            className={`rounded-md p-1.5 ${
              density === 'compact'
                ? 'bg-[var(--color-brand-primary)] text-white'
                : 'text-[var(--color-text-muted)] hover:text-[var(--color-text-primary)]'
            }`}
          >
            <List className="h-4 w-4" />
          </button>
        </div>

        {hasFilters && (
          <Button variant="ghost" size="sm" onClick={onReset} className="gap-1.5">
            <RotateCcw className="h-3.5 w-3.5" />
            Reset
          </Button>
        )}
      </div>
    </div>
  );
}
