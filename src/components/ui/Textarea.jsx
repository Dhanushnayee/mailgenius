import { forwardRef, useId } from 'react';
import { AlertCircle } from 'lucide-react';
import { cn } from '@/utils/cn';

/**
 * Multi-line accessible textarea with helper text, error handling, and optional character counter.
 */
const Textarea = forwardRef(function Textarea(
  {
    id: providedId,
    label = '',
    helperText = '',
    error = '',
    required = false,
    optional = false,
    rows = 4,
    maxLength,
    showCount = false,
    value,
    disabled = false,
    className,
    textareaClassName,
    ...rest
  },
  ref,
) {
  const generatedId = useId();
  const textareaId = providedId || generatedId;
  const helperId = `${textareaId}-helper`;
  const errorId = `${textareaId}-error`;
  const currentLength = typeof value === 'string' ? value.length : 0;

  const describedBy =
    [error ? errorId : null, helperText && !error ? helperId : null].filter(Boolean).join(' ') ||
    undefined;

  return (
    <div className={cn('flex flex-col gap-1.5', className)}>
      {label && (
        <div className="flex items-center justify-between gap-2">
          <label
            htmlFor={textareaId}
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
          {showCount && typeof maxLength === 'number' && (
            <span className="font-code text-xs text-[var(--color-text-muted)] tabular-nums">
              {currentLength}/{maxLength}
            </span>
          )}
        </div>
      )}

      <textarea
        ref={ref}
        id={textareaId}
        rows={rows}
        maxLength={maxLength}
        value={value}
        required={required}
        disabled={disabled}
        aria-invalid={Boolean(error) || undefined}
        aria-describedby={describedBy}
        className={cn(
          'w-full resize-y rounded-[var(--radius-md)] border bg-[var(--color-surface)] px-3 py-2.5 text-sm leading-relaxed text-[var(--color-text-primary)]',
          'placeholder:text-[var(--color-text-muted)]',
          'transition-[border-color,box-shadow] duration-[var(--duration-fast)]',
          'focus-visible:outline-2 focus-visible:outline-offset-0 focus-visible:outline-[var(--color-focus-ring)]',
          error
            ? 'border-[var(--color-error)] focus-visible:outline-[var(--color-error)]'
            : 'border-[var(--color-border-strong)] hover:border-[var(--color-text-muted)]',
          disabled && 'cursor-not-allowed bg-[var(--color-surface-subtle)] opacity-60',
          textareaClassName,
        )}
        {...rest}
      />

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

export default Textarea;
