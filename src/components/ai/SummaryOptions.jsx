import { SUMMARY_FORMATS, SUMMARY_LENGTHS } from '@/constants/phase12Tools';
import { cn } from '@/utils/cn';

/**
 * Format (6 options) and length (4 options) selectors for AI Email Summarization.
 */
export default function SummaryOptions({
  summaryFormat,
  onFormatChange,
  summaryLength,
  onLengthChange,
  disabled = false,
}) {
  return (
    <div className="space-y-4">
      <div className="space-y-2">
        <span className="text-sm font-medium text-[var(--color-text-primary)]">
          Summary format
        </span>
        <div
          role="radiogroup"
          aria-label="Summary format"
          className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3"
        >
          {SUMMARY_FORMATS.map((item) => {
            const selected = item.id === summaryFormat;
            return (
              <button
                key={item.id}
                type="button"
                role="radio"
                aria-checked={selected}
                disabled={disabled}
                onClick={() => onFormatChange(item.id)}
                className={cn(
                  'rounded-[var(--radius-md)] border px-3 py-2 text-left transition-colors focus:outline-none focus:ring-2 focus:ring-[var(--color-primary-soft)]',
                  selected
                    ? 'border-[var(--color-primary)] bg-[var(--color-primary-soft)] text-[var(--color-primary-soft-text)]'
                    : 'border-[var(--color-border)] bg-[var(--color-surface)] text-[var(--color-text-primary)] hover:bg-[var(--color-surface-hover)]',
                )}
              >
                <div className="text-xs font-semibold">{item.label}</div>
                <div className="mt-0.5 text-[11px] opacity-80">{item.description}</div>
              </button>
            );
          })}
        </div>
      </div>

      <div className="space-y-2">
        <span className="text-sm font-medium text-[var(--color-text-primary)]">
          Summary length
        </span>
        <div
          role="radiogroup"
          aria-label="Summary length"
          className="grid grid-cols-2 gap-2 sm:grid-cols-4"
        >
          {SUMMARY_LENGTHS.map((item) => {
            const selected = item.id === summaryLength;
            return (
              <button
                key={item.id}
                type="button"
                role="radio"
                aria-checked={selected}
                disabled={disabled}
                onClick={() => onLengthChange(item.id)}
                className={cn(
                  'rounded-[var(--radius-md)] border px-3 py-2 text-left transition-colors focus:outline-none focus:ring-2 focus:ring-[var(--color-primary-soft)]',
                  selected
                    ? 'border-[var(--color-primary)] bg-[var(--color-primary-soft)] text-[var(--color-primary-soft-text)]'
                    : 'border-[var(--color-border)] bg-[var(--color-surface)] text-[var(--color-text-primary)] hover:bg-[var(--color-surface-hover)]',
                )}
              >
                <div className="text-xs font-semibold">{item.label}</div>
                <div className="mt-0.5 text-[11px] opacity-80">{item.hint}</div>
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
}
