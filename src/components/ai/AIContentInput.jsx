import { Trash2 } from 'lucide-react';
import { Button } from '@/components/ui';
import { PHASE12_MAX_EMAIL_CHARS } from '@/constants/phase12Tools';
import { cn } from '@/utils/cn';

/**
 * Shared accessible textarea for Phase 12 email content inputs with live word/character counts.
 */
export default function AIContentInput({
  id = 'phase12-email-input',
  label = 'Email content',
  description = '',
  value = '',
  onChange,
  placeholder = 'Paste or write the email content here...',
  rows = 7,
  maxLength = PHASE12_MAX_EMAIL_CHARS,
  disabled = false,
  error = '',
  onClear = null,
}) {
  const trimmed = value.trim();
  const wordCount = trimmed ? trimmed.split(/\s+/).length : 0;
  const charCount = value.length;
  const nearLimit = charCount > maxLength * 0.9;

  return (
    <div className="space-y-1.5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <label
          htmlFor={id}
          className="text-sm font-medium text-[var(--color-text-primary)]"
        >
          {label}
        </label>
        <div className="flex items-center gap-2">
          <span
            className={cn(
              'text-xs tabular-nums',
              nearLimit
                ? 'font-medium text-[var(--color-warning-text)]'
                : 'text-[var(--color-text-muted)]',
            )}
          >
            {wordCount} {wordCount === 1 ? 'word' : 'words'} · {charCount.toLocaleString()}/
            {maxLength.toLocaleString()} chars
          </span>
          {value && typeof onClear === 'function' && (
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={onClear}
              disabled={disabled}
              leftIcon={<Trash2 className="h-3.5 w-3.5" aria-hidden="true" />}
            >
              Clear
            </Button>
          )}
        </div>
      </div>

      {description && (
        <p className="text-xs text-[var(--color-text-muted)]">{description}</p>
      )}

      <textarea
        id={id}
        rows={rows}
        maxLength={maxLength}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        placeholder={placeholder}
        disabled={disabled}
        aria-invalid={Boolean(error)}
        className={cn(
          'w-full resize-y rounded-[var(--radius-md)] border bg-[var(--color-surface)] px-3.5 py-2.5 text-sm leading-relaxed text-[var(--color-text-primary)] placeholder:text-[var(--color-text-muted)] focus:outline-none focus:ring-2',
          error
            ? 'border-[var(--color-error-border)] focus:border-[var(--color-error-border)] focus:ring-[var(--color-error-soft)]'
            : 'border-[var(--color-border)] focus:border-[var(--color-primary)] focus:ring-[var(--color-primary-soft)]',
        )}
      />

      {error && (
        <p role="alert" className="text-xs text-[var(--color-error-text)]">
          {error}
        </p>
      )}
    </div>
  );
}
