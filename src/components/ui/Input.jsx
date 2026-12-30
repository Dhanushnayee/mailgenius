import { forwardRef, useId, useState } from 'react';
import { AlertCircle, Eye, EyeOff, Search, X } from 'lucide-react';
import { cn } from '@/utils/cn';

const SIZE_CLASSES = {
  sm: 'h-8 text-[13px]',
  md: 'h-10 text-sm',
  lg: 'h-11 text-sm',
};

/**
 * Accessible input primitive supporting text, email, password (show/hide toggle),
 * and search (icon + optional clear action).
 */
const Input = forwardRef(function Input(
  {
    id: providedId,
    type = 'text',
    label = '',
    helperText = '',
    error = '',
    required = false,
    optional = false,
    size = 'md',
    leftIcon = null,
    rightElement = null,
    onClear = null,
    value,
    disabled = false,
    className,
    inputClassName,
    ...rest
  },
  ref,
) {
  const generatedId = useId();
  const inputId = providedId || generatedId;
  const helperId = `${inputId}-helper`;
  const errorId = `${inputId}-error`;
  const [showPassword, setShowPassword] = useState(false);

  const isPassword = type === 'password';
  const isSearch = type === 'search';
  const resolvedType = isPassword && showPassword ? 'text' : type;

  const hasLeftIcon = Boolean(leftIcon) || isSearch;
  const showClear = isSearch && typeof onClear === 'function' && Boolean(value) && !disabled;
  const hasRightControl = isPassword || showClear || Boolean(rightElement);

  const describedBy =
    [error ? errorId : null, helperText && !error ? helperId : null].filter(Boolean).join(' ') ||
    undefined;

  return (
    <div className={cn('flex flex-col gap-1.5', className)}>
      {label && (
        <label
          htmlFor={inputId}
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
        {hasLeftIcon && (
          <span
            aria-hidden="true"
            className="pointer-events-none absolute left-3 inline-flex items-center text-[var(--color-text-muted)]"
          >
            {leftIcon || <Search className="h-4 w-4" strokeWidth={1.75} />}
          </span>
        )}

        <input
          ref={ref}
          id={inputId}
          type={resolvedType}
          value={value}
          required={required}
          disabled={disabled}
          aria-invalid={Boolean(error) || undefined}
          aria-describedby={describedBy}
          className={cn(
            'w-full rounded-[var(--radius-md)] border bg-[var(--color-surface)] text-[var(--color-text-primary)]',
            'placeholder:text-[var(--color-text-muted)]',
            'transition-[border-color,box-shadow,background-color] duration-[var(--duration-fast)]',
            'focus-visible:outline-2 focus-visible:outline-offset-0 focus-visible:outline-[var(--color-focus-ring)]',
            error
              ? 'border-[var(--color-error)] focus-visible:outline-[var(--color-error)]'
              : 'border-[var(--color-border-strong)] hover:border-[var(--color-text-muted)]',
            disabled && 'cursor-not-allowed bg-[var(--color-surface-subtle)] opacity-60',
            hasLeftIcon ? 'pl-9' : 'px-3',
            hasRightControl ? 'pr-10' : 'pr-3',
            SIZE_CLASSES[size] || SIZE_CLASSES.md,
            inputClassName,
          )}
          {...rest}
        />

        {isPassword && (
          <button
            type="button"
            disabled={disabled}
            onClick={() => setShowPassword((prev) => !prev)}
            aria-label={showPassword ? 'Hide password' : 'Show password'}
            className="absolute right-1.5 inline-flex h-7 w-7 items-center justify-center rounded-[var(--radius-sm)] text-[var(--color-text-muted)] transition-colors hover:bg-[var(--color-surface-hover)] hover:text-[var(--color-text-primary)]"
          >
            {showPassword ? (
              <EyeOff className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
            ) : (
              <Eye className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
            )}
          </button>
        )}

        {!isPassword && showClear && (
          <button
            type="button"
            onClick={onClear}
            aria-label="Clear search"
            className="absolute right-1.5 inline-flex h-7 w-7 items-center justify-center rounded-[var(--radius-sm)] text-[var(--color-text-muted)] transition-colors hover:bg-[var(--color-surface-hover)] hover:text-[var(--color-text-primary)]"
          >
            <X className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden="true" />
          </button>
        )}

        {!isPassword && !showClear && rightElement && (
          <span className="absolute right-2.5 inline-flex items-center">{rightElement}</span>
        )}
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

export default Input;
