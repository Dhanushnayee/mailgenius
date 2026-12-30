import { useId } from 'react';
import { cn } from '@/utils/cn';

/**
 * Accessible toggle Switch using role="switch" and compositor-only thumb transform.
 */
export default function Switch({
  id: providedId,
  checked = false,
  onChange,
  label = '',
  description = '',
  disabled = false,
  className,
}) {
  const generatedId = useId();
  const switchId = providedId || generatedId;
  const labelId = label ? `${switchId}-label` : undefined;
  const descId = description ? `${switchId}-desc` : undefined;

  return (
    <div className={cn('flex items-start justify-between gap-4', className)}>
      {(label || description) && (
        <div className="min-w-0 flex-1">
          {label && (
            <label
              id={labelId}
              htmlFor={switchId}
              className={cn(
                'block text-sm font-medium text-[var(--color-text-primary)]',
                disabled ? 'cursor-not-allowed opacity-60' : 'cursor-pointer',
              )}
            >
              {label}
            </label>
          )}
          {description && (
            <p id={descId} className="mt-0.5 text-xs text-[var(--color-text-muted)]">
              {description}
            </p>
          )}
        </div>
      )}

      <button
        id={switchId}
        type="button"
        role="switch"
        aria-checked={checked}
        aria-labelledby={labelId}
        aria-describedby={descId}
        disabled={disabled}
        onClick={() => onChange?.(!checked)}
        className={cn(
          'relative inline-flex h-6 w-10 shrink-0 items-center rounded-full border border-transparent transition-colors duration-[var(--duration-fast)]',
          'focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--color-focus-ring)]',
          checked ? 'bg-[var(--color-primary)]' : 'bg-[var(--color-border-strong)]',
          disabled && 'cursor-not-allowed opacity-50',
        )}
      >
        <span
          aria-hidden="true"
          className={cn(
            'pointer-events-none inline-block h-4.5 w-4.5 rounded-full bg-white shadow-[var(--shadow-xs)] transition-transform duration-[var(--duration-fast)] ease-[var(--ease-standard)]',
            checked ? 'translate-x-[18px]' : 'translate-x-[2px]',
          )}
        />
      </button>
    </div>
  );
}
