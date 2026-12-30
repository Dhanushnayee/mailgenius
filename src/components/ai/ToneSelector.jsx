import { TONE_PRESETS } from '@/constants/writingTools';
import { cn } from '@/utils/cn';

/**
 * 18-preset tone selector with concise descriptions so each tone's register is clear.
 */
export default function ToneSelector({
  tone = 'professional',
  onChangeTone,
  disabled = false,
}) {
  return (
    <fieldset className="space-y-2" disabled={disabled}>
      <legend className="text-xs font-semibold text-[var(--color-text-primary)]">
        Target tone ({TONE_PRESETS.length} presets)
      </legend>
      <div className="grid grid-cols-2 gap-1.5 sm:grid-cols-3 lg:grid-cols-6">
        {TONE_PRESETS.map((item) => {
          const active = item.id === tone;
          return (
            <button
              key={item.id}
              type="button"
              aria-pressed={active}
              onClick={() => onChangeTone?.(item.id)}
              className={cn(
                'flex flex-col items-start rounded-[var(--radius-md)] border px-2.5 py-2 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-primary)]',
                active
                  ? 'border-[var(--color-primary)] bg-[var(--color-primary-soft)] text-[var(--color-primary-soft-text)]'
                  : 'border-[var(--color-border)] bg-[var(--color-surface)] text-[var(--color-text-primary)] hover:bg-[var(--color-surface-hover)]',
              )}
            >
              <span className="text-xs font-semibold leading-tight">{item.label}</span>
              <span className="mt-0.5 text-[10px] leading-tight opacity-75">{item.hint}</span>
            </button>
          );
        })}
      </div>
    </fieldset>
  );
}
