import { useState } from 'react';
import {
  ArrowLeft,
  Check,
  Copy,
  FilePlus2,
  PenSquare,
  RefreshCw,
  Replace,
} from 'lucide-react';
import { Badge, Button } from '@/components/ui';
import { countWordsAndChars } from '@/utils/sanitizeEmailContent';

/**
 * Reusable dual-pane Original vs Improved email comparison view.
 * Desktop: side-by-side 2-column grid. Mobile: vertically stacked panels.
 * Always renders plain text safely as React text nodes (never raw innerHTML).
 */
export default function EmailComparison({
  originalText = '',
  improvedText = '',
  originalWordCount,
  originalCharCount,
  improvedWordCount,
  improvedCharCount,
  mode = 'standalone',
  selectionScope = 'standalone',
  loading = false,
  staleWarning = false,
  onCopyOriginal = null,
  onCopyImproved = null,
  onReplaceOriginal = null,
  onInsertImproved = null,
  onOpenInCompose = null,
  onGenerateAgain = null,
  onBackToEditor = null,
}) {
  const [copiedTarget, setCopiedTarget] = useState('');

  const origFallback = countWordsAndChars(originalText);
  const impFallback = countWordsAndChars(improvedText);

  const origWords = originalWordCount ?? origFallback.wordCount;
  const origChars = originalCharCount ?? origFallback.charCount;
  const impWords = improvedWordCount ?? impFallback.wordCount;
  const impChars = improvedCharCount ?? impFallback.charCount;

  const wordDelta = impWords - origWords;
  const wordDeltaLabel =
    wordDelta === 0
      ? 'Same length'
      : wordDelta > 0
        ? `+${wordDelta} ${wordDelta === 1 ? 'word' : 'words'}`
        : `${wordDelta} ${Math.abs(wordDelta) === 1 ? 'word' : 'words'}`;

  const copyText = async (target, text, callback) => {
    try {
      if (navigator?.clipboard?.writeText) {
        await navigator.clipboard.writeText(text);
      }
      setCopiedTarget(target);
      window.setTimeout(() => setCopiedTarget(''), 1800);
      callback?.();
    } catch {
      callback?.(false);
    }
  };

  return (
    <section
      aria-label="Original and improved email comparison"
      data-testid="email-comparison"
      className="space-y-3"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <h3 className="text-sm font-semibold text-[var(--color-text-primary)]">
            Original vs. Improved Comparison
          </h3>
          <Badge variant={wordDelta < 0 ? 'info' : wordDelta > 0 ? 'success' : 'neutral'} size="sm">
            {wordDeltaLabel}
          </Badge>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          {typeof onGenerateAgain === 'function' && (
            <Button
              type="button"
              size="sm"
              variant="outline"
              disabled={loading}
              onClick={onGenerateAgain}
              leftIcon={<RefreshCw className="h-3.5 w-3.5" strokeWidth={1.75} />}
            >
              Generate Again
            </Button>
          )}
          {typeof onBackToEditor === 'function' && (
            <Button
              type="button"
              size="sm"
              variant="ghost"
              disabled={loading}
              onClick={onBackToEditor}
              leftIcon={<ArrowLeft className="h-3.5 w-3.5" strokeWidth={1.75} />}
            >
              Back to Editor
            </Button>
          )}
        </div>
      </div>

      {/* Responsive comparison grid: stacked on mobile, dual-pane on lg+ */}
      <div
        data-testid="comparison-grid"
        className="grid grid-cols-1 gap-3 lg:grid-cols-2"
      >
        {/* Left panel — Original Email */}
        <div
          data-testid="comparison-original-panel"
          className="flex flex-col rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)]"
        >
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--color-border)] px-3.5 py-2.5">
            <div>
              <p className="text-xs font-semibold text-[var(--color-text-primary)]">
                Original Email
              </p>
              <p
                data-testid="original-metrics"
                className="text-[11px] text-[var(--color-text-muted)] tabular-nums"
              >
                {origWords} {origWords === 1 ? 'word' : 'words'} · {origChars}{' '}
                {origChars === 1 ? 'character' : 'characters'}
              </p>
            </div>
            <Button
              type="button"
              size="sm"
              variant="ghost"
              onClick={() => copyText('original', originalText, onCopyOriginal)}
              leftIcon={
                copiedTarget === 'original' ? (
                  <Check className="h-3.5 w-3.5 text-[var(--color-success-text)]" />
                ) : (
                  <Copy className="h-3.5 w-3.5" strokeWidth={1.75} />
                )
              }
            >
              {copiedTarget === 'original' ? 'Copied' : 'Copy Original'}
            </Button>
          </div>
          <div className="max-h-[340px] overflow-y-auto px-3.5 py-3 text-sm leading-relaxed whitespace-pre-wrap break-words text-[var(--color-text-secondary)]">
            {originalText}
          </div>
        </div>

        {/* Right panel — Improved Email */}
        <div
          data-testid="comparison-improved-panel"
          className="flex flex-col rounded-[var(--radius-md)] border border-[var(--color-primary)]/40 bg-[var(--color-surface)]"
        >
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--color-border)] bg-[var(--color-primary-soft)]/40 px-3.5 py-2.5">
            <div>
              <p className="text-xs font-semibold text-[var(--color-text-primary)]">
                Improved Email
              </p>
              <p
                data-testid="improved-metrics"
                className="text-[11px] text-[var(--color-text-muted)] tabular-nums"
              >
                {impWords} {impWords === 1 ? 'word' : 'words'} · {impChars}{' '}
                {impChars === 1 ? 'character' : 'characters'}
              </p>
            </div>
            <Button
              type="button"
              size="sm"
              variant="ghost"
              onClick={() => copyText('improved', improvedText, onCopyImproved)}
              leftIcon={
                copiedTarget === 'improved' ? (
                  <Check className="h-3.5 w-3.5 text-[var(--color-success-text)]" />
                ) : (
                  <Copy className="h-3.5 w-3.5" strokeWidth={1.75} />
                )
              }
            >
              {copiedTarget === 'improved' ? 'Copied' : 'Copy Improved'}
            </Button>
          </div>
          <div
            data-testid="improved-email-body"
            className="max-h-[340px] overflow-y-auto px-3.5 py-3 text-sm leading-relaxed whitespace-pre-wrap break-words text-[var(--color-text-primary)]"
          >
            {improvedText}
          </div>
        </div>
      </div>

      {/* Explicit action bar — never overwrites content automatically */}
      <div className="flex flex-wrap items-center justify-end gap-2 pt-1">
        {mode === 'compose' ? (
          <>
            {typeof onInsertImproved === 'function' && (
              <Button
                type="button"
                size="sm"
                variant="outline"
                disabled={loading}
                onClick={onInsertImproved}
                leftIcon={<FilePlus2 className="h-3.5 w-3.5" strokeWidth={1.75} />}
              >
                Insert Improved
              </Button>
            )}
            {typeof onReplaceOriginal === 'function' && (
              <Button
                type="button"
                size="sm"
                disabled={loading || staleWarning}
                onClick={onReplaceOriginal}
                leftIcon={<Replace className="h-3.5 w-3.5" strokeWidth={1.75} />}
              >
                {selectionScope === 'selection' ? 'Replace Selection' : 'Replace Original'}
              </Button>
            )}
          </>
        ) : (
          <>
            {typeof onReplaceOriginal === 'function' && (
              <Button
                type="button"
                size="sm"
                variant="outline"
                disabled={loading}
                onClick={onReplaceOriginal}
                leftIcon={<Replace className="h-3.5 w-3.5" strokeWidth={1.75} />}
              >
                Replace Original
              </Button>
            )}
            {typeof onOpenInCompose === 'function' && (
              <Button
                type="button"
                size="sm"
                disabled={loading}
                onClick={onOpenInCompose}
                leftIcon={<PenSquare className="h-3.5 w-3.5" strokeWidth={1.75} />}
              >
                Insert Improved in Compose
              </Button>
            )}
          </>
        )}
      </div>
    </section>
  );
}
