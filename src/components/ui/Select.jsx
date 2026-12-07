import { forwardRef, useId } from 'react';
import { AlertCircle, ChevronDown } from 'lucide-react';
import { cn } from '@/utils/cn';

const SIZE_CLASSES = {
  sm: 'h-8 text-[13px]',
  md: 'h-10 text-sm',
  lg: 'h-11 text-sm',
};

/**
 * Accessible styled native Select control with full keyboard and mobile support.
 */
const Select = forwardRef(function Select(
  {
    id: providedId,
    label = '',
    helperText = '',
    error = '',
    required = false,
    optional = false,
    size = 'md',
    options = [],
    placeholder = '',
    disabled = false,
    className,
    selectClassName,
    children,
    ...rest
  },
  ref,
) {
  const generatedId = useId();
  const selectId = providedId || generatedId;
  const helperId = `${selectId}-helper`;
  const errorId = `${selectId}-error`;

  const describedBy =
    [error ? errorId : null, helperText && !error ? helperId : null].filter(Boolean).join(' ') ||
    undefined;

  return (
    <div className={cn('flex flex-col gap-1.5', className)}>
      {label && (
        <label
          htmlFor={selectId}
          className="inline-flex items-center gap-1 text-[13px] font-medium text-[var(--color-text-primary)]"
        >
          <span>{label}</span>
          {required && (
            <span className="text-[var(--color-error-text)]" aria-hidden="true">
              *
            </span>
          )}
          {optional && !required && (
            <span className="font-normal text-[var(--color-text-muted)]">(optional)</span>
          )}
        </label>
      )}

      <div className="relative flex items-center">
        <select
          ref={ref}
          id={selectId}
          required={required}
          disabled={disabled}
          aria-invalid={Boolean(error) || undefined}
          aria-describedby={describedBy}
          className={cn(
            'w-full appearance-none rounded-[var(--radius-md)] border bg-[var(--color-surface)] pr-9 pl-3 text-[var(--color-text-primary)]',
            'transition-[border-color,box-shadow] duration-[var(--duration-fast)]',
            'focus-visible:outline-2 focus-visible:outline-offset-0 focus-visible:outline-[var(--color-focus-ring)]',
            error
              ? 'border-[var(--color-error)] focus-visible:outline-[var(--color-error)]'
              : 'border-[var(--color-border-strong)] hover:border-[var(--color-text-muted)]',
            disabled && 'cursor-not-allowed bg-[var(--color-surface-subtle)] opacity-60',
            SIZE_CLASSES[size] || SIZE_CLASSES.md,
            selectClassName,
          )}
          {...rest}
        >
          {placeholder && (
            <option value="" disabled>
              {placeholder}
            </option>
          )}
          {options.map((opt) => (
            <option key={opt.value} value={opt.value} disabled={opt.disabled}>
              {opt.label}
            </option>
          ))}
          {children}
        </select>

        <ChevronDown
          aria-hidden="true"
          strokeWidth={1.75}
          className="pointer-events-none absolute right-2.5 h-4 w-4 text-[var(--color-text-muted)]"
        />
      </div>

      {error ? (
        <p
          id={errorId}
          role="alert"
          className="inline-flex items-center gap-1.5 text-xs text-[var(--color-error-text)]"
        >
          <AlertCircle className="h-3.5 w-3.5 shrink-0" strokeWidth={1.75} aria-hidden="true" />
          <span>{error}</span>
        </p>
      ) : (
        helperText && (
          <p id={helperId} className="text-xs text-[var(--color-text-muted)]">
            {helperText}
          </p>
        )
      )}
    </div>
  );
});

export default Select;
