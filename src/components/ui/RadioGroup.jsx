import { useId } from 'react';
import { cn } from '@/utils/cn';

/**
 * Accessible RadioGroup supporting standard vertical lists or selectable cards.
 */
export default function RadioGroup({
  name: providedName,
  label = '',
  options = [],
  value,
  onChange,
  variant = 'list',
  columns = 1,
  disabled = false,
  className,
}) {
  const generatedName = useId();
  const groupName = providedName || generatedName;
  const labelId = `${groupName}-label`;

  const gridClasses =
    columns === 3
      ? 'grid gap-2.5 sm:grid-cols-3'
      : columns === 2
        ? 'grid gap-2.5 sm:grid-cols-2'
        : 'flex flex-col gap-2';

  return (
    <div role="radiogroup" aria-labelledby={label ? labelId : undefined} className={cn('space-y-2', className)}>
      {label && (
        <p id={labelId} className="text-[13px] font-medium text-[var(--color-text-primary)]">
          {label}
        </p>
      )}
      <div className={gridClasses}>
        {options.map((opt) => {
          const isSelected = value === opt.value;
          const isDisabled = disabled || Boolean(opt.disabled);
          const inputId = `${groupName}-${opt.value}`;

          return (
            <label
              key={opt.value}
              htmlFor={inputId}
              className={cn(
                'flex items-start gap-2.5 select-none transition-colors duration-[var(--duration-fast)]',
                variant === 'card'
                  ? cn(
                      'rounded-[var(--radius-md)] border p-3',
                      isSelected
                        ? 'border-[var(--color-primary)] bg-[var(--color-primary-soft)]'
                        : 'border-[var(--color-border)] bg-[var(--color-surface)] hover:border-[var(--color-border-strong)]',
                    )
                  : 'py-0.5',
                isDisabled ? 'cursor-not-allowed opacity-55' : 'cursor-pointer',
              )}
            >
              <span className="relative mt-0.5 inline-flex h-4 w-4 shrink-0 items-center justify-center">
                <input
                  id={inputId}
                  type="radio"
                  name={groupName}
                  value={opt.value}
                  checked={isSelected}
                  disabled={isDisabled}
                  onChange={() => onChange?.(opt.value)}
                  className="peer sr-only"
                />
                <span
                  aria-hidden="true"
                  className={cn(
                    'flex h-4 w-4 items-center justify-center rounded-full border transition-colors',
                    'peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-[var(--color-focus-ring)]',
                    isSelected
                      ? 'border-[var(--color-primary)] bg-[var(--color-primary)]'
                      : 'border-[var(--color-border-strong)] bg-[var(--color-surface)]',
                  )}
                >
                  {isSelected && <span className="h-1.5 w-1.5 rounded-full bg-white" />}
                </span>
              </span>

              <span className="min-w-0 flex-1">
                <span className="block text-sm font-medium text-[var(--color-text-primary)]">
                  {opt.label}
                </span>
                {opt.description && (
                  <span className="mt-0.5 block text-xs text-[var(--color-text-muted)]">
                    {opt.description}
                  </span>
                )}
              </span>
            </label>
          );
        })}
      </div>
    </div>
  );
}
