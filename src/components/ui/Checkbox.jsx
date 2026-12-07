import { forwardRef, useId } from 'react';
import { Check } from 'lucide-react';
import { cn } from '@/utils/cn';

/**
 * Accessible custom-styled native Checkbox with optional description text.
 */
const Checkbox = forwardRef(function Checkbox(
  { id: providedId, label = '', description = '', checked = false, disabled = false, className, onChange, ...rest },
  ref,
) {
  const generatedId = useId();
  const checkboxId = providedId || generatedId;
  const descriptionId = description ? `${checkboxId}-desc` : undefined;

  return (
    <label
      htmlFor={checkboxId}
      className={cn(
        'inline-flex items-start gap-2.5 select-none',
        disabled ? 'cursor-not-allowed opacity-55' : 'cursor-pointer',
        className,
      )}
    >
      <span className="relative mt-0.5 inline-flex h-4 w-4 shrink-0 items-center justify-center">
        <input
          ref={ref}
          id={checkboxId}
          type="checkbox"
          checked={checked}
          disabled={disabled}
          aria-describedby={descriptionId}
          onChange={onChange}
          className="peer sr-only"
          {...rest}
        />
        <span
          aria-hidden="true"
          className={cn(
            'flex h-4 w-4 items-center justify-center rounded-[4px] border transition-colors duration-[var(--duration-fast)]',
            'peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-[var(--color-focus-ring)]',
            checked
              ? 'border-[var(--color-primary)] bg-[var(--color-primary)] text-[var(--color-primary-foreground)]'
              : 'border-[var(--color-border-strong)] bg-[var(--color-surface)] peer-hover:border-[var(--color-text-muted)]',
          )}
        >
          {checked && <Check className="h-3 w-3" strokeWidth={2.5} />}
        </span>
      </span>

      {(label || description) && (
        <span className="flex flex-col gap-0.5 text-sm leading-snug">
          {label && <span className="font-medium text-[var(--color-text-primary)]">{label}</span>}
          {description && (
            <span id={descriptionId} className="text-xs text-[var(--color-text-muted)]">
              {description}
            </span>
          )}
        </span>
      )}
    </label>
  );
});

export default Checkbox;
