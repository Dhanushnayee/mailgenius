import { useId, useRef, useState } from 'react';
import { cn } from '@/utils/cn';
import { extractDigits } from '@/utils/authValidation';

/**
 * Accessible 6-digit OTP verification input combining a single native text input
 * (full paste support, mobile one-time-code autofill, screen reader & keyboard support)
 * with 6 crisp individual digit cells.
 */
export default function OtpCodeInput({
  id,
  name = 'otp',
  label = '6-digit verification code',
  value = '',
  length = 6,
  onChange,
  error = '',
  helperText = '',
  disabled = false,
  required = true,
  autoFocus = false,
  className,
}) {
  const generatedId = useId();
  const inputId = id || generatedId;
  const helperId = `${inputId}-helper`;
  const errorId = `${inputId}-error`;
  const inputRef = useRef(null);

  const [focused, setFocused] = useState(false);
  const [caretIndex, setCaretIndex] = useState(0);

  const normalizedValue = extractDigits(value, length);
  const describedBy = [error ? errorId : null, helperText ? helperId : null]
    .filter(Boolean)
    .join(' ');

  const syncCaret = (target) => {
    if (!target) {
      return;
    }
    const pos = target.selectionStart ?? normalizedValue.length;
    setCaretIndex(Math.min(Math.max(pos, 0), length - 1));
  };

  const handleInputChange = (event) => {
    const digits = extractDigits(event.target.value, length);
    onChange?.(digits);
    setCaretIndex(Math.min(digits.length, length - 1));
  };

  const handlePaste = (event) => {
    const clipboardData = event.clipboardData || window.clipboardData;
    if (!clipboardData) {
      return;
    }
    const rawText = clipboardData.getData('text') || '';
    const digits = extractDigits(rawText, length);
    if (!digits) {
      return;
    }
    event.preventDefault();
    onChange?.(digits);
    setCaretIndex(Math.min(digits.length, length - 1));
  };

  const handleSlotClick = () => {
    if (disabled) {
      return;
    }
    inputRef.current?.focus();
    const nextPos = Math.min(normalizedValue.length, length);
    if (inputRef.current && typeof inputRef.current.setSelectionRange === 'function') {
      inputRef.current.setSelectionRange(nextPos, nextPos);
    }
    setCaretIndex(Math.min(normalizedValue.length, length - 1));
  };

  const activeSlotIndex = focused
    ? Math.min(
        normalizedValue.length < length ? normalizedValue.length : caretIndex,
        length - 1,
      )
    : -1;

  return (
    <div className={cn('space-y-1.5', className)}>
      {label && (
        <label
          htmlFor={inputId}
          className="block text-[13px] font-medium text-[var(--color-text-primary)]"
        >
          {label}
          {required && (
            <span className="ml-0.5 text-[var(--color-error)]" aria-hidden="true">
              *
            </span>
          )}
        </label>
      )}

      <div className="relative" onClick={handleSlotClick}>
        <div
          aria-hidden="true"
          className="grid grid-cols-6 gap-2 sm:gap-2.5"
        >
          {Array.from({ length }, (_, index) => {
            const digit = normalizedValue[index] || '';
            const isActive = focused && index === activeSlotIndex;
            const isFilled = Boolean(digit);

            return (
              <div
                key={index}
                className={cn(
                  'flex h-12 items-center justify-center rounded-[var(--radius-md)] border font-code text-lg font-semibold tabular-nums transition-all duration-150 select-none',
                  disabled && 'cursor-not-allowed opacity-60',
                  error
                    ? 'border-[var(--color-error)] bg-[var(--color-error-soft)]/30 text-[var(--color-text-primary)]'
                    : isActive
                      ? 'border-[var(--color-primary)] bg-[var(--color-surface)] text-[var(--color-text-primary)] ring-2 ring-[var(--color-primary-ring)]'
                      : isFilled
                        ? 'border-[var(--color-border-strong)] bg-[var(--color-surface)] text-[var(--color-text-primary)]'
                        : 'border-[var(--color-border)] bg-[var(--color-surface-subtle)] text-[var(--color-text-muted)]',
                )}
              >
                {digit ? (
                  <span>{digit}</span>
                ) : isActive ? (
                  <span className="h-5 w-0.5 animate-pulse rounded-full bg-[var(--color-primary)]" />
                ) : (
                  <span className="text-sm opacity-35">&bull;</span>
                )}
              </div>
            );
          })}
        </div>

        <input
          ref={inputRef}
          id={inputId}
          name={name}
          type="text"
          inputMode="numeric"
          pattern="[0-9]*"
          autoComplete="one-time-code"
          autoFocus={autoFocus}
          maxLength={length}
          required={required}
          disabled={disabled}
          value={normalizedValue}
          onChange={handleInputChange}
          onPaste={handlePaste}
          onFocus={(event) => {
            setFocused(true);
            syncCaret(event.target);
          }}
          onBlur={() => setFocused(false)}
          onSelect={(event) => syncCaret(event.target)}
          onKeyUp={(event) => syncCaret(event.target)}
          aria-invalid={Boolean(error)}
          aria-describedby={describedBy || undefined}
          className="absolute inset-0 h-full w-full cursor-text opacity-0 disabled:cursor-not-allowed"
        />
      </div>

      {error ? (
        <p id={errorId} role="alert" className="text-xs text-[var(--color-error-text)]">
          {error}
        </p>
      ) : helperText ? (
        <p id={helperId} className="text-xs text-[var(--color-text-muted)]">
          {helperText}
        </p>
      ) : null}
    </div>
  );
}
