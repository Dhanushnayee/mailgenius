import { AlertTriangle, Cpu } from 'lucide-react';
import { Badge } from '@/components/ui';
import EmailComparison from '@/components/ai/EmailComparison';
import CorrectionSummary from '@/components/ai/CorrectionSummary';
import { OPERATION_LABELS } from '@/constants/writingTools';

/**
 * Combines the dual-pane EmailComparison, CorrectionSummary, model telemetry metadata,
 * and stale-composer protection notice.
 */
export default function AIWritingResult({
  result,
  mode = 'standalone',
  selectionScope = 'standalone',
  loading = false,
  staleEditorChanged = false,
  onCopyOriginal,
  onCopyImproved,
  onReplaceOriginal,
  onInsertImproved,
  onOpenInCompose,
  onGenerateAgain,
  onBackToEditor,
}) {
  if (!result) return null;

  const opLabel = OPERATION_LABELS[result.operation] || result.operation;
  const totalTokens = result?.usage_metadata?.total_tokens;

  return (
    <div data-testid="ai-writing-result" className="space-y-4">
      {staleEditorChanged && (
        <div
          role="alert"
          data-testid="stale-editor-warning"
          className="flex items-start gap-2.5 rounded-[var(--radius-md)] border border-[var(--color-warning-border)] bg-[var(--color-warning-soft)] p-3 text-xs text-[var(--color-warning-text)]"
        >
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" strokeWidth={1.75} />
          <div className="space-y-0.5">
            <p className="font-semibold">Your email draft changed while AI was running</p>
            <p>
              Direct replacement is paused so your newer edits are not overwritten. Copy the
              improved version, insert it at cursor, or re-run on your updated draft.
            </p>
          </div>
        </div>
      )}

      <div className="flex flex-wrap items-center gap-2 text-[11px] text-[var(--color-text-muted)]">
        <Badge variant="info" size="sm" icon={<Cpu className="h-3 w-3" />}>
          {opLabel}
        </Badge>
        {result.selected_tone && (
          <Badge variant="neutral" size="sm" className="capitalize">
            Tone: {result.selected_tone.replace(/_/g, ' ')}
            {result.tone_intensity ? ` (${result.tone_intensity})` : ''}
          </Badge>
        )}
        {result.selected_mode && !result.selected_tone && (
          <Badge variant="neutral" size="sm" className="capitalize">
            Mode: {result.selected_mode.replace(/_/g, ' ')}
          </Badge>
        )}
        {result.model && <span className="font-code">{result.model}</span>}
        {typeof totalTokens === 'number' && <span>· {totalTokens} tokens</span>}
        {typeof result.duration_ms === 'number' && <span>· {result.duration_ms}ms</span>}
      </div>

      <EmailComparison
        originalText={result.original_text}
        improvedText={result.improved_text}
        originalWordCount={result.original_word_count}
        originalCharCount={result.original_char_count}
        improvedWordCount={result.improved_word_count}
        improvedCharCount={result.improved_char_count}
        mode={mode}
        selectionScope={selectionScope}
        loading={loading}
        staleWarning={staleEditorChanged}
        onCopyOriginal={onCopyOriginal}
        onCopyImproved={onCopyImproved}
        onReplaceOriginal={onReplaceOriginal}
        onInsertImproved={onInsertImproved}
        onOpenInCompose={onOpenInCompose}
        onGenerateAgain={onGenerateAgain}
        onBackToEditor={onBackToEditor}
      />

      <CorrectionSummary
        correctionSummary={result.correction_summary}
        corrections={result.corrections}
        changesMade={result.changes_made}
        warnings={result.warnings}
        missingInformation={result.missing_information}
      />
    </div>
  );
}
