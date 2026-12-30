import { COMMUNICATION_STYLES } from '@/constants/emailGenerationCategories';
import { cn } from '@/utils/cn';

const VARIATION_COUNTS = [1, 2, 3];

/**
 * Communication style & variation count selector for Phase 10 email generation.
 */
export default function GenerationOptions({
  communicationStyle,
  onChangeStyle,
  variationCount,
  onChangeVariationCount,
  disabled = false,
}) {
  return (
    <div className="grid grid-cols-1 gap-4 rounded-xl border border-neutral-200 bg-white p-4 md:grid-cols-2">
      <div className="space-y-2">
        <p className="text-xs font-semibold text-neutral-900">Communication style</p>
        <div className="grid grid-cols-3 gap-2" role="radiogroup" aria-label="Communication style">
          {COMMUNICATION_STYLES.map((style) => {
            const isSelected = communicationStyle === style.id;
            return (
              <button
                key={style.id}
                type="button"
                role="radio"
                aria-checked={isSelected}
                disabled={disabled}
                onClick={() => onChangeStyle(style.id)}
                className={cn(
                  'rounded-lg border px-2.5 py-2 text-left transition-colors',
                  isSelected
                    ? 'border-primary-600 bg-primary-50/70 text-primary-800'
                    : 'border-neutral-200 bg-white text-neutral-700 hover:bg-neutral-50',
                  disabled && 'cursor-not-allowed opacity-60',
                )}
              >
                <span className="block text-xs font-semibold">{style.label}</span>
                <span className="mt-0.5 block text-[11px] text-neutral-500">
                  {style.description}
                </span>
              </button>
            );
          })}
        </div>
      </div>

      <div className="space-y-2">
        <div className="flex items-center justify-between">
          <p className="text-xs font-semibold text-neutral-900">Draft variations</p>
          <span className="text-[11px] text-neutral-500">Single Gemini request (1–3 options)</span>
        </div>
        <div className="grid grid-cols-3 gap-2" role="radiogroup" aria-label="Draft variation count">
          {VARIATION_COUNTS.map((count) => {
            const isSelected = Number(variationCount) === count;
            return (
              <button
                key={count}
                type="button"
                role="radio"
                aria-checked={isSelected}
                disabled={disabled}
                onClick={() => onChangeVariationCount(count)}
                className={cn(
                  'rounded-lg border px-3 py-2 text-center transition-colors',
                  isSelected
                    ? 'border-primary-600 bg-primary-50/70 text-primary-800'
                    : 'border-neutral-200 bg-white text-neutral-700 hover:bg-neutral-50',
                  disabled && 'cursor-not-allowed opacity-60',
                )}
              >
                <span className="block text-sm font-semibold">{count}</span>
                <span className="block text-[11px] text-neutral-500">
                  {count === 1 ? 'Single draft' : `${count} options`}
                </span>
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
}
