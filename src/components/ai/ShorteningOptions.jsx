import { SHORTEN_MODES, TONE_PRESETS } from '@/constants/writingTools';
import { Select } from '@/components/ui';
import { cn } from '@/utils/cn';

/**
 * Shortening target selector (Slightly Shorter, 25% Shorter, 50% Shorter,
 * Very Concise, Executive Summary Style) plus optional tone preservation.
 */
export default function ShorteningOptions({
  mode = 'shorter_25',
  onChangeMode,
  preserveTone = '',
  onChangePreserveTone,
  disabled = false,
}) {
  return (
    <div className="space-y-3">
      <fieldset className="space-y-2" disabled={disabled}>
        <legend className="text-xs font-semibold text-[var(--color-text-primary)]">
          Shortening level
        </legend>
        <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
          {SHORTEN_MODES.map((item) => {
            const active = item.id === mode;
            return (
              <button
                key={item.id}
                type="button"
                aria-pressed={active}
                onClick={() => onChangeMode?.(item.id)}
                className={cn(
                  'flex flex-col items-start rounded-[var(--radius-md)] border p-2.5 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-primary)]',
                  active
                    ? 'border-[var(--color-primary)] bg-[var(--color-primary-soft)] text-[var(--color-primary-soft-text)]'
                    : 'border-[var(--color-border)] bg-[var(--color-surface)] text-[var(--color-text-primary)] hover:bg-[var(--color-surface-hover)]',
                )}
              >
                <span className="text-xs font-semibold">{item.label}</span>
                <span className="mt-0.5 text-[11px] leading-snug opacity-80">
                  {item.description}
                </span>
              </button>
            );
          })}
        </div>
      </fieldset>

      <div className="max-w-xs">
        <Select
          id="ai-shorten-preserve-tone"
          label="Tone to maintain (optional)"
          value={preserveTone}
          onChange={(e) => onChangePreserveTone?.(e.target.value)}
          disabled={disabled}
          options={[
            { value: '', label: 'Keep original email tone' },
            ...TONE_PRESETS.map((item) => ({ value: item.id, label: item.label })),
          ]}
        />
      </div>
    </div>
  );
}
