import { Search, SlidersHorizontal } from 'lucide-react';
import { Button, Input } from '@/components/ui';

/**
 * Debounced search bar for synchronized Gmail messages with honest local operator hint.
 */
export default function GmailSearchBar({
  value = '',
  onChange,
  onClear,
  filtersOpen = false,
  onToggleFilters = null,
  activeFilterCount = 0,
  placeholder = 'Search synced Gmail (e.g. from:alice subject:invoice is:unread)…',
}) {
  return (
    <div className="space-y-1.5">
      <div className="flex items-center gap-2">
        <div className="relative min-w-0 flex-1">
          <Input
            type="search"
            value={value}
            onChange={(e) => onChange?.(e.target.value)}
            onClear={onClear}
            placeholder={placeholder}
            aria-label="Search synchronized Gmail messages"
            leftIcon={<Search className="h-4 w-4" />}
          />
        </div>

        {onToggleFilters && (
          <Button
            type="button"
            variant={filtersOpen || activeFilterCount > 0 ? 'primary' : 'outline'}
            size="sm"
            onClick={onToggleFilters}
            leftIcon={<SlidersHorizontal className="h-3.5 w-3.5" />}
            aria-expanded={filtersOpen}
          >
            Filters{activeFilterCount > 0 ? ` (${activeFilterCount})` : ''}
          </Button>
        )}
      </div>

      <p className="text-[11px] text-[var(--color-text-muted)]">
        Searches synchronized messages locally. Supports{' '}
        <span className="font-code">from:</span>, <span className="font-code">to:</span>,{' '}
        <span className="font-code">subject:</span>, <span className="font-code">label:</span>,{' '}
        <span className="font-code">is:unread</span>, <span className="font-code">is:starred</span>,{' '}
        <span className="font-code">has:attachment</span>.
      </p>
    </div>
  );
}
