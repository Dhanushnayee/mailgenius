import { Filter, RotateCcw } from 'lucide-react';
import {
  TEMPLATE_CATEGORY_GROUPS,
  TEMPLATE_SORT_OPTIONS,
} from '../../constants/phase13Management';
import { Button } from '../ui';

export default function TemplateFilters({
  filters,
  onUpdate,
  onReset,
  counts = { active: 0, favorites: 0, archived: 0 },
  hideArchiveTabs = false,
}) {
  const hasActiveFilters = Boolean(
    filters.q ||
      filters.category ||
      filters.category_group ||
      filters.tag ||
      filters.is_favorite === 'true' ||
      filters.is_archived === 'true'
  );

  return (
    <div className="space-y-3">
      {!hideArchiveTabs && (
        <div className="flex flex-wrap items-center gap-2 border-b border-[var(--color-border-subtle)] pb-3">
          {[
            {
              key: 'active',
              label: `Active (${counts.active || 0})`,
              active: filters.is_archived !== 'true' && filters.is_favorite !== 'true',
              onClick: () => onUpdate({ is_archived: 'false', is_favorite: '' }),
            },
            {
              key: 'favorites',
              label: `Favorites (${counts.favorites || 0})`,
              active: filters.is_favorite === 'true' && filters.is_archived !== 'true',
              onClick: () => onUpdate({ is_archived: 'false', is_favorite: 'true' }),
            },
            {
              key: 'archived',
              label: `Archived (${counts.archived || 0})`,
              active: filters.is_archived === 'true',
              onClick: () => onUpdate({ is_archived: 'true', is_favorite: '' }),
            },
          ].map((tab) => (
            <button
              key={tab.key}
              type="button"
              onClick={tab.onClick}
              className={`rounded-lg px-3 py-1.5 text-sm font-medium transition-colors ${
                tab.active
                  ? 'bg-[var(--color-brand-primary)] text-white'
                  : 'bg-[var(--color-surface-subtle)] text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)]'
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>
      )}

      <div className="flex flex-wrap items-center gap-2.5">
        <div className="flex items-center gap-1.5 text-xs font-medium text-[var(--color-text-muted)]">
          <Filter className="h-3.5 w-3.5" />
          <span>Filters:</span>
        </div>

        <select
          aria-label="Filter by category group"
          value={filters.category_group || ''}
          onChange={(e) => onUpdate({ category_group: e.target.value, category: '' })}
          className="h-9 rounded-lg border border-[var(--color-border-default)] bg-[var(--color-surface-elevated)] px-2.5 text-sm text-[var(--color-text-primary)] focus:border-[var(--color-brand-primary)] focus:outline-none"
        >
          <option value="">All Category Groups</option>
          {TEMPLATE_CATEGORY_GROUPS.map((group) => (
            <option key={group.id} value={group.id}>
              {group.label}
            </option>
          ))}
        </select>

        <select
          aria-label="Filter by template category"
          value={filters.category || ''}
          onChange={(e) => onUpdate({ category: e.target.value })}
          className="h-9 rounded-lg border border-[var(--color-border-default)] bg-[var(--color-surface-elevated)] px-2.5 text-sm text-[var(--color-text-primary)] focus:border-[var(--color-brand-primary)] focus:outline-none"
        >
          <option value="">All Categories</option>
          {TEMPLATE_CATEGORY_GROUPS.filter(
            (g) => !filters.category_group || g.id === filters.category_group
          ).map((group) => (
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
          aria-label="Sort templates"
          value={filters.sort || 'recently_modified'}
          onChange={(e) => onUpdate({ sort: e.target.value })}
          className="h-9 rounded-lg border border-[var(--color-border-default)] bg-[var(--color-surface-elevated)] px-2.5 text-sm text-[var(--color-text-primary)] focus:border-[var(--color-brand-primary)] focus:outline-none"
        >
          {TEMPLATE_SORT_OPTIONS.map((opt) => (
            <option key={opt.value} value={opt.value}>
              Sort: {opt.label}
            </option>
          ))}
        </select>

        {hasActiveFilters && (
          <Button variant="ghost" size="sm" onClick={onReset} className="gap-1.5">
            <RotateCcw className="h-3.5 w-3.5" />
            Reset
          </Button>
        )}
      </div>
    </div>
  );
}
