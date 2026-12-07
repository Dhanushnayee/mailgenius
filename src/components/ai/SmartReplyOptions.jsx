import { SMART_REPLY_OBJECTIVES } from '@/constants/phase12Tools';
import { cn } from '@/utils/cn';

/**
 * Reply objective grid (14 options) and variation count selector (1–3) for Smart Reply.
 */
export default function SmartReplyOptions({
  objective,
  onObjectiveChange,
  variationCount,
  onVariationCountChange,
  disabled = false,
}) {
  return (
    <div className="space-y-4">
      <div className="space-y-2">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="text-sm font-medium text-[var(--color-text-primary)]">
            Reply objective
          </span>
          <span className="text-xs text-[var(--color-text-muted)]">
            14 context-aware response intents
          </span>
        </div>
        <div
          role="radiogroup"
          aria-label="Reply objective"
          className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3"
        >
          {SMART_REPLY_OBJECTIVES.map((item) => {
            const selected = item.id === objective;
            return (
              <button
                key={item.id}
                type="button"
                role="radio"
                aria-checked={selected}
                disabled={disabled}
                onClick={() => onObjectiveChange(item.id)}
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

      <div className="flex flex-wrap items-center justify-between gap-3 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] px-3.5 py-2.5">
        <div>
          <span className="text-xs font-semibold text-[var(--color-text-primary)]">
            Reply variations
          </span>
          <p className="text-[11px] text-[var(--color-text-muted)]">
            Generate 1–3 distinct approaches preserving identical factual accuracy.
          </p>
        </div>
        <div className="inline-flex items-center gap-1.5" role="group" aria-label="Reply variation count">
          {[1, 2, 3].map((count) => {
            const active = variationCount === count;
            return (
              <button
                key={count}
                type="button"
                aria-pressed={active}
                disabled={disabled}
                onClick={() => onVariationCountChange(count)}
                className={cn(
                  'h-8 min-w-[40px] rounded-[var(--radius-sm)] border px-2.5 text-xs font-semibold transition-colors',
                  active
                    ? 'border-[var(--color-primary)] bg-[var(--color-primary)] text-white'
                    : 'border-[var(--color-border)] bg-[var(--color-surface)] text-[var(--color-text-primary)] hover:bg-[var(--color-surface-hover)]',
                )}
              >
                {count} {count === 1 ? 'reply' : 'replies'}
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
}
