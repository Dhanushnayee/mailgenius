import { Sparkles } from 'lucide-react';
import { Skeleton, Spinner } from '@/components/ui';

/**
 * Accessible loading state while Gemini generates personalized email body variations.
 */
export default function GenerationLoadingState({ variationCount = 1 }) {
  return (
    <div
      role="status"
      aria-live="polite"
      className="space-y-4 rounded-xl border border-primary-200 bg-primary-50/40 p-5"
    >
      <div className="flex items-center gap-3">
        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-primary-600 text-white">
          <Sparkles className="h-4 w-4" />
        </div>
        <div className="min-w-0 flex-1">
          <p className="flex items-center gap-2 text-sm font-semibold text-neutral-900">
            Generating {variationCount > 1 ? `${variationCount} personalized variations` : 'your personalized email'} with Gemini
            <Spinner size="xs" />
          </p>
          <p className="text-xs text-neutral-600">
            Preserving your supplied facts and preparing sanitized content for review before any editor changes.
          </p>
        </div>
      </div>

      <div className="space-y-2.5 rounded-lg border border-neutral-200 bg-white p-4">
        <Skeleton className="h-3.5 w-1/3" />
        <Skeleton className="h-3 w-full" />
        <Skeleton className="h-3 w-11/12" />
        <Skeleton className="h-3 w-4/5" />
        <Skeleton className="mt-3 h-3 w-1/4" />
      </div>
    </div>
  );
}
