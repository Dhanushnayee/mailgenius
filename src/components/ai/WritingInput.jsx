import { Trash2 } from 'lucide-react';
import { Badge, Button, Textarea } from '@/components/ui';
import { WRITING_MAX_TEXT_CHARS } from '@/constants/writingTools';
import { countWordsAndChars } from '@/utils/sanitizeEmailContent';

/**
 * Accessible email content input area with live word/character counts,
 * selection scope indicator (when invoked from TipTap), and safe clear control.
 */
export default function WritingInput({
  value = '',
  onChange,
  disabled = false,
  error = '',
  selectionScope = 'standalone',
  onUseFullEmail = null,
  hasFullEmailAvailable = false,
  placeholder = 'Paste or type the email content you want to improve...',
}) {
  const { wordCount, characterCount } = countWordsAndChars(value);
  const nearLimit = characterCount > WRITING_MAX_TEXT_CHARS * 0.9;
  const overLimit = characterCount > WRITING_MAX_TEXT_CHARS;

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <label
            htmlFor="ai-writing-source-input"
            className="text-xs font-semibold text-[var(--color-text-primary)]"
          >
            Original email content
          </label>
          {selectionScope === 'selection' && (
            <Badge variant="info" size="sm">
              Selected text only
            </Badge>
          )}
          {selectionScope === 'full_body' && (
            <Badge variant="neutral" size="sm">
              Full email body
            </Badge>
          )}
        </div>

        <div className="flex items-center gap-2">
          {selectionScope === 'selection' && hasFullEmailAvailable && typeof onUseFullEmail === 'function' && (
            <Button
              type="button"
              size="sm"
              variant="ghost"
              disabled={disabled}
              onClick={onUseFullEmail}
              className="h-6 px-2 text-[11px]"
            >
              Switch to full body
            </Button>
          )}
          {value && (
            <Button
              type="button"
              size="sm"
              variant="ghost"
              disabled={disabled}
              onClick={() => onChange?.('')}
              leftIcon={<Trash2 className="h-3 w-3" strokeWidth={1.75} />}
              className="h-6 px-2 text-[11px] text-[var(--color-text-muted)]"
            >
              Clear
            </Button>
          )}
        </div>
      </div>

      <Textarea
        id="ai-writing-source-input"
        value={value}
        onChange={(e) => onChange?.(e.target.value)}
        placeholder={placeholder}
        rows={6}
        disabled={disabled}
        error={error}
        aria-describedby="ai-writing-input-metrics"
      />

      <div
        id="ai-writing-input-metrics"
        className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-[var(--color-text-muted)] tabular-nums"
      >
        <span>
          {wordCount} {wordCount === 1 ? 'word' : 'words'} · {characterCount} /{' '}
          {WRITING_MAX_TEXT_CHARS.toLocaleString()} characters
        </span>
        {overLimit ? (
          <span className="font-medium text-[var(--color-error-text)]">
            Exceeds maximum character limit
          </span>
        ) : nearLimit ? (
          <span className="font-medium text-[var(--color-warning-text)]">
            Approaching character limit
          </span>
        ) : (
          <span>Original names, dates, amounts, and intent will be preserved.</span>
        )}
      </div>
    </div>
  );
}
