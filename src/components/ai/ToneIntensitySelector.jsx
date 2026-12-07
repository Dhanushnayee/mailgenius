import { TONE_INTENSITIES } from '@/constants/writingTools';
import { cn } from '@/utils/cn';

/**
 * Three-level tone intensity selector (Subtle, Balanced, Strong).
 */
export default function ToneIntensitySelector({
  intensity = 'balanced',
  onChangeIntensity,
  disabled = false,
}) {
  return (
    <fieldset className="space-y-2" disabled={disabled}>
      <legend className="text-xs font-semibold text-[var(--color-text-primary)]">
        Tone intensity
      </legend>
      <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
        {TONE_INTENSITIES.map((item) => {
          const active = item.id === intensity;
          return (
            <button
              key={item.id}
              type="button"
              aria-pressed={active}
              onClick={() => onChangeIntensity?.(item.id)}
              className={cn(
                'flex flex-col items-start rounded-[var(--radius-md)] border px-3 py-2 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-primary)]',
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
  );
}
