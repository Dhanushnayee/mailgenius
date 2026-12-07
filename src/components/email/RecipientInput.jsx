import { useId, useRef, useState } from 'react';
import { X } from 'lucide-react';
import { cn } from '@/utils/cn';
import { mergeUniqueRecipients } from '@/utils/emailValidation';

/**
 * Multi-recipient email chip input for To, CC, and BCC fields.
 * Supports individual typing, comma/semicolon/paste lists, duplicate prevention,
 * email format validation, keyboard navigation, and accessible removal.
 */
export default function RecipientInput({
  label,
  value = [],
  onChange,
  placeholder = 'Add email address and press Enter',
  error = '',
  disabled = false,
  id: explicitId,
  rightAddon = null,
}) {
  const generatedId = useId();
  const inputId = explicitId || generatedId;
  const inputRef = useRef(null);

  const [inputValue, setInputValue] = useState('');
  const [localError, setLocalError] = useState('');

  const commitRawText = (rawText) => {
    const trimmed = String(rawText || '').trim();
    if (!trimmed) {
      return;
    }

    const { nextList, added, duplicates, invalid, limitExceeded } = mergeUniqueRecipients(
      value,
      trimmed,
    );

    if (added.length > 0) {
      onChange?.(nextList);
    }

    if (invalid.length > 0) {
      setLocalError(
        invalid.length === 1
          ? `"${invalid[0]}" is not a valid email address.`
          : `${invalid.length} invalid email addresses were skipped (${invalid[0]}).`,
      );
      setInputValue(invalid.join(', '));
      return;
    }

    if (limitExceeded) {
      setLocalError('Maximum recipient limit (50) reached for this field.');
      setInputValue('');
      return;
    }

    if (duplicates.length > 0 && added.length === 0) {
      setLocalError(`"${duplicates[0]}" is already added.`);
      setInputValue('');
      return;
    }

    setLocalError('');
    setInputValue('');
  };

  const handleKeyDown = (event) => {
    if (disabled) return;

    if (event.key === 'Enter' || event.key === ',' || event.key === ';') {
      event.preventDefault();
      commitRawText(inputValue);
      return;
    }

    if (event.key === 'Tab' && inputValue.trim()) {
      commitRawText(inputValue);
      return;
    }

    if (event.key === 'Backspace' && !inputValue && value.length > 0) {
      event.preventDefault();
      onChange?.(value.slice(0, -1));
      setLocalError('');
    }
  };

  const handlePaste = (event) => {
    if (disabled) return;
    const pasted = event.clipboardData?.getData('text');
    if (pasted && /[,;\n\r]/.test(pasted)) {
      event.preventDefault();
      commitRawText(pasted);
    }
  };

  const handleRemove = (emailToRemove) => {
    if (disabled) return;
    onChange?.(value.filter((item) => item !== emailToRemove));
    setLocalError('');
    inputRef.current?.focus();
  };

  const displayError = error || localError;

  return (
    <div className="space-y-1">
      <div
        onClick={() => !disabled && inputRef.current?.focus()}
        className={cn(
          'flex min-h-[42px] items-start gap-2 border-b border-[var(--color-border)] px-3 py-2 transition-colors',
          'focus-within:border-[var(--color-primary)]',
          displayError && 'border-[var(--color-error)]',
          disabled && 'opacity-60',
        )}
      >
        <label
          htmlFor={inputId}
          className="w-12 shrink-0 pt-1 text-xs font-medium text-[var(--color-text-muted)] select-none"
        >
          {label}
        </label>

        <div className="flex min-w-0 flex-1 flex-wrap items-center gap-1.5">
          {value.map((email) => (
            <span
              key={email}
              className="inline-flex max-w-full items-center gap-1 rounded-[var(--radius-sm)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] px-2 py-0.5 text-xs font-medium text-[var(--color-text-primary)]"
            >
              <span className="truncate">{email}</span>
              {!disabled && (
                <button
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation();
                    handleRemove(email);
                  }}
                  aria-label={`Remove ${email}`}
                  className="inline-flex h-4 w-4 shrink-0 items-center justify-center rounded-sm text-[var(--color-text-muted)] transition-colors hover:bg-[var(--color-surface-hover)] hover:text-[var(--color-text-primary)]"
                >
                  <X className="h-3 w-3" strokeWidth={2} aria-hidden="true" />
                </button>
              )}
            </span>
          ))}

          <input
            ref={inputRef}
            id={inputId}
            type="text"
            inputMode="email"
            autoComplete="off"
            value={inputValue}
            disabled={disabled}
            placeholder={value.length === 0 ? placeholder : 'Add another...'}
            aria-invalid={Boolean(displayError)}
            onChange={(e) => {
              const nextVal = e.target.value;
              if (nextVal.includes(',') || nextVal.includes(';')) {
                commitRawText(nextVal);
              } else {
                setInputValue(nextVal);
                if (localError) setLocalError('');
              }
            }}
            onKeyDown={handleKeyDown}
            onPaste={handlePaste}
            onBlur={() => {
              if (inputValue.trim()) {
                commitRawText(inputValue);
              }
            }}
            className="min-w-[160px] flex-1 bg-transparent py-0.5 text-sm text-[var(--color-text-primary)] placeholder:text-[var(--color-text-muted)] focus:outline-none"
          />
        </div>

        {rightAddon && <div className="shrink-0 pt-0.5">{rightAddon}</div>}
      </div>

      {displayError && (
        <p role="alert" className="px-3 text-xs text-[var(--color-error-text)]">
          {displayError}
        </p>
      )}
    </div>
  );
}
