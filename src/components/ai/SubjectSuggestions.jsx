import { useState } from 'react';
import { AlertTriangle, Check, Copy, RefreshCw, Sparkles, Type } from 'lucide-react';
import { Badge, Button } from '@/components/ui';
import AIResultActions from '@/components/ai/AIResultActions';
import { useToast } from '@/hooks/useToast';

/**
 * Displays 3–5 generated subject suggestions with character counts, mobile visibility,
 * copy, select/apply, and regenerate actions. Never modifies email body content.
 */
export default function SubjectSuggestions({
  result,
  mode = 'standalone',
  hasExistingSubject = false,
  staleWarning = false,
  loading = false,
  onSelectSubject,
  onRegenerate,
  onGenerateMore,
}) {
  const { showToast } = useToast();
  const [copiedIdx, setCopiedIdx] = useState(null);

  if (!result || !Array.isArray(result.subjects) || result.subjects.length === 0) {
    return null;
  }

  const handleCopy = async (suggestion) => {
    try {
      await navigator.clipboard.writeText(suggestion.text);
      setCopiedIdx(suggestion.index);
      showToast({
        title: 'Subject copied',
        description: 'Subject line copied to your clipboard.',
        variant: 'success',
        duration: 2000,
      });
      setTimeout(() => setCopiedIdx((prev) => (prev === suggestion.index ? null : prev)), 2000);
    } catch {
      showToast({
        title: 'Copy failed',
        description: 'Please copy the subject line manually.',
        variant: 'error',
      });
    }
  };

  return (
    <div
      data-testid="subject-suggestions"
      className="space-y-4 rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold text-[var(--color-text-primary)]">
            Suggested Subject Lines ({result.subjects.length})
          </h3>
          <p className="text-xs text-[var(--color-text-muted)]">
            Grounded strictly in your email content — selecting a subject never modifies your email body.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button
            type="button"
            size="sm"
            variant="outline"
            disabled={loading}
            onClick={onGenerateMore}
            leftIcon={<Sparkles className="h-3.5 w-3.5" aria-hidden="true" />}
          >
            Generate more
          </Button>
          <Button
            type="button"
            size="sm"
            variant="outline"
            disabled={loading}
            onClick={onRegenerate}
            leftIcon={<RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />}
          >
            Regenerate
          </Button>
        </div>
      </div>

      {staleWarning && (
        <div
          role="alert"
          data-testid="subject-stale-warning"
          className="flex items-start gap-2 rounded-[var(--radius-md)] border border-[var(--color-warning-border)] bg-[var(--color-warning-soft)] px-3.5 py-2.5 text-xs text-[var(--color-warning-text)]"
        >
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>
            Your Compose subject or body changed while suggestions were open. Direct replacement is
            disabled to avoid overwriting newer edits — you can still copy any subject.
          </span>
        </div>
      )}

      <ul className="space-y-2.5">
        {result.subjects.map((suggestion) => (
          <li
            key={suggestion.index}
            data-testid={`subject-option-${suggestion.index}`}
            className="flex flex-col justify-between gap-3 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-3.5 sm:flex-row sm:items-center"
          >
            <div className="min-w-0 flex-1 space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <p className="text-sm font-semibold text-[var(--color-text-primary)]">
                  {suggestion.text}
                </p>
                <Badge variant={suggestion.mobile_friendly ? 'success' : 'neutral'}>
                  {suggestion.char_count} chars
                  {suggestion.mobile_friendly ? ' · Mobile-friendly' : ''}
                </Badge>
              </div>
              {suggestion.reason && (
                <p className="text-xs text-[var(--color-text-muted)]">{suggestion.reason}</p>
              )}
            </div>

            <div className="flex shrink-0 items-center gap-2">
              <Button
                type="button"
                size="sm"
                variant="outline"
                onClick={() => handleCopy(suggestion)}
                leftIcon={
                  copiedIdx === suggestion.index ? (
                    <Check className="h-3.5 w-3.5" aria-hidden="true" />
                  ) : (
                    <Copy className="h-3.5 w-3.5" aria-hidden="true" />
                  )
                }
              >
                {copiedIdx === suggestion.index ? 'Copied' : 'Copy'}
              </Button>
              <Button
                type="button"
                size="sm"
                variant="primary"
                disabled={mode === 'compose' && staleWarning}
                onClick={() => onSelectSubject?.(suggestion)}
                leftIcon={<Type className="h-3.5 w-3.5" aria-hidden="true" />}
              >
                {mode === 'compose'
                  ? hasExistingSubject
                    ? 'Replace Subject'
                    : 'Use Subject'
                  : 'Use in Compose'}
              </Button>
            </div>
          </li>
        ))}
      </ul>

      <AIResultActions result={result} />
    </div>
  );
}
