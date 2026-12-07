import { useId, useRef } from 'react';
import { cn } from '@/utils/cn';

/**
 * Accessible WAI-ARIA Tabs component supporting underline and segmented styles
 * with Left/Right/Home/End keyboard navigation.
 */
export default function Tabs({
  items = [],
  value,
  onChange,
  variant = 'underline',
  ariaLabel = 'Sections',
  className,
  panelClassName,
}) {
  const baseId = useId();
  const tabRefs = useRef([]);

  const activeItem = items.find((item) => item.value === value) || items[0] || null;

  const handleKeyDown = (event, index) => {
    if (items.length === 0) {
      return;
    }

    let nextIndex = null;
    if (event.key === 'ArrowRight') {
      nextIndex = (index + 1) % items.length;
    } else if (event.key === 'ArrowLeft') {
      nextIndex = (index - 1 + items.length) % items.length;
    } else if (event.key === 'Home') {
      nextIndex = 0;
    } else if (event.key === 'End') {
      nextIndex = items.length - 1;
    }

    if (nextIndex !== null) {
      event.preventDefault();
      const target = items[nextIndex];
      if (!target.disabled) {
        onChange?.(target.value);
        tabRefs.current[nextIndex]?.focus();
      }
    }
  };

  if (items.length === 0) {
    return null;
  }

  return (
    <div className={cn('min-w-0', className)}>
      <div
        role="tablist"
        aria-label={ariaLabel}
        className={cn(
          'flex items-center overflow-x-auto',
          variant === 'segmented'
            ? 'inline-flex max-w-full gap-1 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-1'
            : 'gap-1 border-b border-[var(--color-border)]',
        )}
      >
        {items.map((item, index) => {
          const isActive = activeItem?.value === item.value;
          const tabId = `${baseId}-tab-${item.value}`;
          const panelId = `${baseId}-panel-${item.value}`;

          return (
            <button
              key={item.value}
              ref={(el) => {
                tabRefs.current[index] = el;
              }}
              id={tabId}
              type="button"
              role="tab"
              aria-selected={isActive}
              aria-controls={panelId}
              tabIndex={isActive ? 0 : -1}
              disabled={item.disabled}
              onClick={() => onChange?.(item.value)}
              onKeyDown={(event) => handleKeyDown(event, index)}
              className={cn(
                'inline-flex shrink-0 items-center gap-1.5 text-[13px] font-medium whitespace-nowrap transition-colors duration-[var(--duration-fast)]',
                'focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-[var(--color-focus-ring)]',
                item.disabled && 'cursor-not-allowed opacity-45',
                variant === 'segmented'
                  ? cn(
                      'rounded-[var(--radius-sm)] px-3 py-1.5',
                      isActive
                        ? 'bg-[var(--color-surface)] text-[var(--color-text-primary)] shadow-[var(--shadow-xs)]'
                        : 'text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)]',
                    )
                  : cn(
                      'relative -mb-px border-b-2 px-3 py-2.5',
                      isActive
                        ? 'border-[var(--color-primary)] text-[var(--color-text-primary)]'
                        : 'border-transparent text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)]',
                    ),
              )}
            >
              {item.icon && (
                <span aria-hidden="true" className="inline-flex shrink-0 items-center">
                  {item.icon}
                </span>
              )}
              <span>{item.label}</span>
            </button>
          );
        })}
      </div>

      {activeItem && activeItem.content !== undefined && (
        <div
          id={`${baseId}-panel-${activeItem.value}`}
          role="tabpanel"
          aria-labelledby={`${baseId}-tab-${activeItem.value}`}
          className={cn('pt-4', panelClassName)}
        >
          {activeItem.content}
        </div>
      )}
    </div>
  );
}
