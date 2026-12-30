import { Clock, Sparkles, Trash2 } from 'lucide-react';

export default function EmailSearchSuggestions({
  suggestions = [],
  recentSearches = [],
  onSelect,
  onClearRecent,
}) {
  if (!suggestions.length && !recentSearches.length) return null;

  return (
    <div className="flex flex-wrap items-center gap-3 text-xs">
      {recentSearches.length > 0 && (
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="inline-flex items-center gap-1 font-medium text-[var(--color-text-muted)]">
            <Clock className="h-3 w-3" />
            Recent:
          </span>
          {recentSearches.map((term) => (
            <button
              key={term}
              type="button"
              onClick={() => onSelect?.(term)}
              className="rounded-md border border-[var(--color-border-subtle)] bg-[var(--color-surface-subtle)] px-2 py-0.5 text-[var(--color-text-secondary)] hover:border-[var(--color-brand-primary)] hover:text-[var(--color-brand-primary)]"
            >
              {term}
            </button>
          ))}
          <button
            type="button"
            onClick={onClearRecent}
            aria-label="Clear recent searches"
            className="inline-flex items-center gap-1 text-[11px] text-[var(--color-text-muted)] hover:text-red-500"
          >
            <Trash2 className="h-3 w-3" />
            Clear
          </button>
        </div>
      )}

      {suggestions.length > 0 && (
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="inline-flex items-center gap-1 font-medium text-[var(--color-text-muted)]">
            <Sparkles className="h-3 w-3" />
            Suggestions:
          </span>
          {suggestions.slice(0, 6).map((item) => (
            <button
              key={`${item.type}-${item.text}`}
              type="button"
              onClick={() => onSelect?.(item.text)}
              className="rounded-md border border-[var(--color-border-default)] bg-[var(--color-surface-elevated)] px-2 py-0.5 text-[var(--color-text-secondary)] hover:border-[var(--color-brand-primary)] hover:text-[var(--color-brand-primary)]"
            >
              {item.text}
              <span className="ml-1 text-[10px] text-[var(--color-text-muted)]">({item.type})</span>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
