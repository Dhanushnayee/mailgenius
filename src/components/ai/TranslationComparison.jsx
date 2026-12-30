import { useState } from 'react';
import { AlertTriangle, Check, Copy, FileEdit, RefreshCw } from 'lucide-react';
import { Badge, Button } from '@/components/ui';
import AIResultActions from '@/components/ai/AIResultActions';
import { useToast } from '@/hooks/useToast';

/**
 * Side-by-side desktop (`lg:grid-cols-2`) / stacked mobile (`grid-cols-1`) comparison
 * of original and translated email content with RTL support and safe Compose insertion.
 */
export default function TranslationComparison({
  result,
  mode = 'standalone',
  staleWarning = false,
  loading = false,
  onRegenerate,
  onInsertTranslation = null,
  onReplaceTranslation = null,
}) {
  const { showToast } = useToast();
  const [copied, setCopied] = useState(false);

  if (!result) return null;

  const handleCopyTranslation = async () => {
    try {
      await navigator.clipboard.writeText(result.translated_text);
      setCopied(true);
      showToast({
        title: 'Translation copied',
        description: `Translated ${result.target_language} text copied to clipboard.`,
        variant: 'success',
        duration: 2000,
      });
      setTimeout(() => setCopied(false), 2000);
    } catch {
      showToast({
        title: 'Copy failed',
        description: 'Please copy the translated text manually.',
        variant: 'error',
      });
    }
  };

  return (
    <div
      data-testid="translation-comparison"
      className="space-y-4 rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <h3 className="text-sm font-semibold text-[var(--color-text-primary)]">
            Translation Comparison
          </h3>
          <Badge variant="neutral">
            {result.source_language}
            {result.auto_detected ? ' (Detected)' : ''}
          </Badge>
          <span className="text-xs text-[var(--color-text-muted)]">→</span>
          <Badge variant="primary">{result.target_language}</Badge>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button
            type="button"
            size="sm"
            variant="outline"
            onClick={handleCopyTranslation}
            leftIcon={
              copied ? (
                <Check className="h-3.5 w-3.5" aria-hidden="true" />
              ) : (
                <Copy className="h-3.5 w-3.5" aria-hidden="true" />
              )
            }
          >
            {copied ? 'Copied Translation' : 'Copy Translation'}
          </Button>
          <Button
            type="button"
            size="sm"
            variant="outline"
            disabled={loading}
            onClick={onRegenerate}
            leftIcon={<RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />}
          >
            Regenerate Translation
          </Button>
        </div>
      </div>

      {staleWarning && (
        <div
          role="alert"
          data-testid="translation-stale-warning"
          className="flex items-start gap-2 rounded-[var(--radius-md)] border border-[var(--color-warning-border)] bg-[var(--color-warning-soft)] px-3.5 py-2.5 text-xs text-[var(--color-warning-text)]"
        >
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>
            Your Compose draft changed after this translation was generated. Replace is disabled to
            prevent silent overwrites — you can still copy or insert at cursor.
          </span>
        </div>
      )}

      {/* Responsive side-by-side desktop / stacked mobile */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <section
          aria-label="Original email text"
          className="flex flex-col rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)]"
        >
          <div className="flex items-center justify-between border-b border-[var(--color-border)] px-3.5 py-2">
            <span className="text-xs font-semibold text-[var(--color-text-secondary)]">
              Original ({result.source_language})
            </span>
            <span className="text-[11px] text-[var(--color-text-muted)] tabular-nums">
              {result.original_word_count} words
            </span>
          </div>
          <div
            data-testid="translation-original-panel"
            className="whitespace-pre-wrap break-words p-3.5 text-sm leading-relaxed text-[var(--color-text-primary)]"
          >
            {result.original_text}
          </div>
        </section>

        <section
          aria-label="Translated email text"
          className="flex flex-col rounded-[var(--radius-md)] border border-[var(--color-primary)]/40 bg-[var(--color-surface)]"
        >
          <div className="flex items-center justify-between border-b border-[var(--color-border)] bg-[var(--color-primary-soft)]/40 px-3.5 py-2">
            <span className="text-xs font-semibold text-[var(--color-primary-soft-text)]">
              Translated ({result.target_language})
            </span>
            <span className="text-[11px] text-[var(--color-text-muted)] tabular-nums">
              {result.translated_word_count} words
            </span>
          </div>
          <div
            data-testid="translation-output-panel"
            dir={result.target_language_rtl ? 'rtl' : 'ltr'}
            className="whitespace-pre-wrap break-words p-3.5 text-sm leading-relaxed text-[var(--color-text-primary)]"
          >
            {result.translated_text}
          </div>
        </section>
      </div>

      {Array.isArray(result.warnings) && result.warnings.length > 0 && (
        <div className="rounded-[var(--radius-md)] border border-[var(--color-warning-border)] bg-[var(--color-warning-soft)] p-3.5">
          <p className="text-xs font-semibold text-[var(--color-warning-text)]">
            Translation notes:
          </p>
          <ul className="mt-1 list-disc space-y-1 pl-4 text-xs text-[var(--color-warning-text)]">
            {result.warnings.map((note, idx) => (
              <li key={idx}>{note}</li>
            ))}
          </ul>
        </div>
      )}

      <div className="flex flex-wrap items-center justify-end gap-2">
        {mode === 'compose' ? (
          <>
            <Button
              type="button"
              size="sm"
              variant="outline"
              onClick={() => onInsertTranslation?.(result)}
              leftIcon={<FileEdit className="h-3.5 w-3.5" aria-hidden="true" />}
            >
              Insert into Compose Email
            </Button>
            <Button
              type="button"
              size="sm"
              variant="primary"
              disabled={staleWarning}
              onClick={() => onReplaceTranslation?.(result)}
            >
              Replace Existing Content
            </Button>
          </>
        ) : (
          <Button
            type="button"
            size="sm"
            variant="primary"
            onClick={() => onInsertTranslation?.(result)}
            leftIcon={<FileEdit className="h-3.5 w-3.5" aria-hidden="true" />}
          >
            Insert into Compose Email
          </Button>
        )}
      </div>

      <AIResultActions result={result} />
    </div>
  );
}
