import { CheckCircle2 } from 'lucide-react';
import { cn } from '@/utils/cn';

/**
 * Explicit variation selector when 2 or 3 variations are generated.
 * Never auto-inserts into the compose editor without user confirmation.
 */
export default function GenerationVariationList({
  variations = [],
  selectedIndex = 0,
  onSelect,
}) {
  if (!Array.isArray(variations) || variations.length <= 1) {
    return null;
  }

  return (
    <div className="space-y-2" aria-label="Generated email variations">
      <div className="flex items-center justify-between">
        <p className="text-xs font-semibold text-neutral-800">
          Compare generated variations ({variations.length})
        </p>
        <span className="text-[11px] text-neutral-500">
          Select a variation below to inspect before copying or inserting
        </span>
      </div>

      <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
        {variations.map((variation, idx) => {
          const isSelected = idx === selectedIndex;
          const previewSnippet = (variation.body_text || '').replace(/\s+/g, ' ').slice(0, 88);
          return (
            <button
              key={variation.index ?? idx}
              type="button"
              aria-pressed={isSelected}
              onClick={() => onSelect(idx)}
              className={cn(
                'rounded-lg border p-3 text-left transition-all',
                isSelected
                  ? 'border-primary-600 bg-primary-50/70 ring-1 ring-primary-600/20'
                  : 'border-neutral-200 bg-white hover:border-neutral-300 hover:bg-neutral-50',
              )}
            >
              <div className="flex items-center justify-between gap-2">
                <span
                  className={cn(
                    'truncate text-xs font-semibold',
                    isSelected ? 'text-primary-800' : 'text-neutral-900',
                  )}
                >
                  {variation.label || `Option ${idx + 1}`}
                </span>
                {isSelected && <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-primary-600" />}
              </div>
              <p className="mt-1 line-clamp-2 text-[11px] leading-relaxed text-neutral-500">
                {previewSnippet}
              </p>
              <p className="mt-1.5 text-[10px] font-medium text-neutral-400">
                {variation.word_count} words
              </p>
            </button>
          );
        })}
      </div>
    </div>
  );
}
