import { REWRITE_OBJECTIVES, WRITING_MAX_INSTRUCTIONS_CHARS } from '@/constants/writingTools';
import { Textarea } from '@/components/ui';
import { cn } from '@/utils/cn';

/**
 * Rewrite objective selector supporting all 11 objectives + optional/custom instructions.
 */
export default function RewriteOptions({
  objective = 'professional',
  onChangeObjective,
  additionalInstructions = '',
  onChangeInstructions,
  instructionsError = '',
  disabled = false,
}) {
  const isCustom = objective === 'custom';

  return (
    <div className="space-y-3">
      <fieldset className="space-y-2" disabled={disabled}>
        <legend className="text-xs font-semibold text-[var(--color-text-primary)]">
          Rewriting objective
        </legend>
        <div className="grid grid-cols-1 gap-1.5 sm:grid-cols-2 lg:grid-cols-3">
          {REWRITE_OBJECTIVES.map((item) => {
            const active = item.id === objective;
            return (
              <button
                key={item.id}
                type="button"
                aria-pressed={active}
                onClick={() => onChangeObjective?.(item.id)}
                className={cn(
                  'flex flex-col items-start rounded-[var(--radius-md)] border px-3 py-2 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-primary)]',
                  active
                    ? 'border-[var(--color-primary)] bg-[var(--color-primary-soft)] text-[var(--color-primary-soft-text)]'
                    : 'border-[var(--color-border)] bg-[var(--color-surface)] text-[var(--color-text-primary)] hover:bg-[var(--color-surface-hover)]',
                )}
              >
                <span className="text-xs font-medium">{item.label}</span>
                <span className="mt-0.5 text-[11px] leading-snug opacity-80">
                  {item.description}
                </span>
              </button>
            );
          })}
        </div>
      </fieldset>

      <Textarea
        id="ai-rewrite-instructions"
        label={isCustom ? 'Custom rewrite instructions (required)' : 'Additional instructions (optional)'}
        placeholder={
          isCustom
            ? 'Describe exactly how you want this email rewritten...'
            : 'Optional guidance, e.g., keep bullet points or emphasize next Friday deadline...'
        }
        value={additionalInstructions}
        onChange={(e) => onChangeInstructions?.(e.target.value)}
        rows={2}
        maxLength={WRITING_MAX_INSTRUCTIONS_CHARS}
        disabled={disabled}
        error={instructionsError}
        helperText="Optional instructions guide style without inventing new facts."
      />
    </div>
  );
}
