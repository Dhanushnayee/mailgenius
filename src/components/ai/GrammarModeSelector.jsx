import { GRAMMAR_MODES } from '@/constants/writingTools';
import { cn } from '@/utils/cn';

/**
 * Grammar correction mode selector supporting Grammar Only, Grammar + Punctuation,
 * Grammar + Clarity, and Complete Proofreading.
 */
export default function GrammarModeSelector({
  mode = 'complete_proofreading',
  onChangeMode,
  disabled = false,
}) {
  return (
    <fieldset className="space-y-2" disabled={disabled}>
      <legend className="text-xs font-semibold text-[var(--color-text-primary)]">
        Correction mode
      </legend>
      <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
        {GRAMMAR_MODES.map((item) => {
          const active = item.id === mode;
          return (
            <button
              key={item.id}
              type="button"
              aria-pressed={active}
              onClick={() => onChangeMode?.(item.id)}
              className={cn(
                'flex flex-col items-start rounded-[var(--radius-md)] border p-3 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-primary)]',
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
