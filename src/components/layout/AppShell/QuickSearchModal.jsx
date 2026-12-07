import { useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowRight, Search, X } from 'lucide-react';
import { ALL_APP_ROUTES, PUBLIC_NAV_LINKS } from '@/app/navigation';
import Modal from '@/components/ui/Modal';
import EmptyState from '@/components/ui/EmptyState';
import { cn } from '@/utils/cn';

const PUBLIC_ITEMS = [
  {
    id: 'pub-home',
    label: 'Landing Overview',
    to: '/',
    groupLabel: 'Public Pages',
    description: 'Return to public overview.',
  },
  ...PUBLIC_NAV_LINKS.map((item) => ({
    id: `pub-${item.to}`,
    label: item.label,
    to: item.to,
    groupLabel: 'Public Pages',
    description: `Public ${item.label.toLowerCase()} page.`,
  })),
  {
    id: 'pub-roadmap',
    label: 'Development Roadmap',
    to: '/roadmap',
    groupLabel: 'Public Pages',
    description: '20-phase MailGenius AI delivery milestones.',
  },
];

/**
 * Global workspace search & quick navigation modal (Cmd/Ctrl+K).
 * Searches real registered workspace routes without fabricating email or document results.
 */
export default function QuickSearchModal({ open, onClose }) {
  const navigate = useNavigate();
  const inputRef = useRef(null);
  const [query, setQuery] = useState('');
  const [activeIndex, setActiveIndex] = useState(0);

  const normalizedQuery = query.trim().toLowerCase();

  const results = useMemo(() => {
    const allItems = [...ALL_APP_ROUTES, ...PUBLIC_ITEMS];
    if (!normalizedQuery) {
      return ALL_APP_ROUTES.slice(0, 10);
    }
    return allItems.filter(
      (item) =>
        item.label.toLowerCase().includes(normalizedQuery) ||
        item.groupLabel.toLowerCase().includes(normalizedQuery) ||
        (item.description && item.description.toLowerCase().includes(normalizedQuery)) ||
        item.to.toLowerCase().includes(normalizedQuery),
    );
  }, [normalizedQuery]);

  useEffect(() => {
    if (!open) {
      setQuery('');
      setActiveIndex(0);
    }
  }, [open]);

  useEffect(() => {
    setActiveIndex(0);
  }, [normalizedQuery]);

  const selectItem = (item) => {
    if (!item) {
      return;
    }
    onClose?.();
    navigate(item.to);
  };

  const handleClear = () => {
    setQuery('');
    setActiveIndex(0);
    inputRef.current?.focus();
  };

  const handleInputKeyDown = (event) => {
    if (results.length === 0) {
      return;
    }
    if (event.key === 'ArrowDown') {
      event.preventDefault();
      setActiveIndex((prev) => (prev + 1) % results.length);
    } else if (event.key === 'ArrowUp') {
      event.preventDefault();
      setActiveIndex((prev) => (prev - 1 + results.length) % results.length);
    } else if (event.key === 'Enter') {
      event.preventDefault();
      selectItem(results[activeIndex]);
    }
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
      size="md"
      hideCloseButton
      initialFocusRef={inputRef}
      contentClassName="p-0"
      className="overflow-hidden"
    >
      <div className="flex items-center gap-2.5 border-b border-[var(--color-border)] px-4 py-3">
        <Search
          className="h-4 w-4 shrink-0 text-[var(--color-text-muted)]"
          strokeWidth={1.75}
          aria-hidden="true"
        />
        <input
          ref={inputRef}
          type="text"
          role="combobox"
          aria-expanded="true"
          aria-controls="workspace-search-listbox"
          aria-autocomplete="list"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          onKeyDown={handleInputKeyDown}
          placeholder="Search pages, AI tools, settings..."
          aria-label="Search workspace pages"
          className="h-7 min-w-0 flex-1 bg-transparent text-sm text-[var(--color-text-primary)] placeholder:text-[var(--color-text-muted)] focus:outline-none"
        />
        {query && (
          <button
            type="button"
            onClick={handleClear}
            aria-label="Clear search"
            className="inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-[var(--radius-sm)] text-[var(--color-text-muted)] transition-colors hover:bg-[var(--color-surface-hover)] hover:text-[var(--color-text-primary)]"
          >
            <X className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden="true" />
          </button>
        )}
        <kbd className="font-code hidden rounded-[4px] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] px-1.5 py-0.5 text-[11px] text-[var(--color-text-muted)] sm:inline-block">
          Esc
        </kbd>
      </div>

      <div className="mg-scroll-region max-h-[360px] overflow-y-auto p-2">
        {results.length === 0 ? (
          <EmptyState
            compact
            icon={Search}
            title="No matching workspace pages"
            description="No registered pages matched your search. Cross-module email, template, and document content search will connect in later phases."
          />
        ) : (
          <ul
            id="workspace-search-listbox"
            role="listbox"
            aria-label="Workspace search results"
            className="space-y-0.5"
          >
            {results.map((item, idx) => {
              const Icon = item.icon;
              const isSelected = idx === activeIndex;
              return (
                <li key={item.to} role="option" aria-selected={isSelected}>
                  <button
                    type="button"
                    onMouseEnter={() => setActiveIndex(idx)}
                    onClick={() => selectItem(item)}
                    className={cn(
                      'flex w-full items-center gap-3 rounded-[var(--radius-md)] px-3 py-2 text-left transition-colors duration-[var(--duration-fast)]',
                      isSelected
                        ? 'bg-[var(--color-primary-soft)] text-[var(--color-primary-soft-text)]'
                        : 'text-[var(--color-text-primary)] hover:bg-[var(--color-surface-hover)]',
                    )}
                  >
                    <span
                      aria-hidden="true"
                      className={cn(
                        'inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-[var(--radius-sm)] border',
                        isSelected
                          ? 'border-[var(--color-primary-soft-border)] bg-[var(--color-surface)] text-[var(--color-primary-soft-text)]'
                          : 'border-[var(--color-border)] bg-[var(--color-surface-subtle)] text-[var(--color-text-muted)]',
                      )}
                    >
                      {Icon ? (
                        <Icon className="h-3.5 w-3.5" strokeWidth={1.75} />
                      ) : (
                        <ArrowRight className="h-3.5 w-3.5" strokeWidth={1.75} />
                      )}
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-[13px] font-medium text-[var(--color-text-primary)]">
                        {item.label}
                      </span>
                      <span className="block truncate text-xs text-[var(--color-text-muted)]">
                        {item.groupLabel} · {item.to}
                      </span>
                    </span>
                    <ArrowRight
                      aria-hidden="true"
                      className={cn(
                        'h-3.5 w-3.5 shrink-0 transition-opacity',
                        isSelected ? 'opacity-100' : 'opacity-0',
                      )}
                    />
                  </button>
                </li>
              );
            })}
          </ul>
        )}
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[var(--color-border)] bg-[var(--color-surface)] px-4 py-2.5 text-[11px] text-[var(--color-text-muted)]">
        <span>Workspace route navigation · Email &amp; document indexing arrives in later phases</span>
        <span className="font-code hidden sm:inline">↑↓ Navigate · ↵ Open</span>
      </div>
    </Modal>
  );
}
