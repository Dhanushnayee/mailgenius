import { useState } from 'react';
import { RefreshCw, Sparkles } from 'lucide-react';
import { DOCUMENT_SUMMARY_STYLES } from '@/constants/phase17';
import { Button, Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui';

export default function DocumentSummary({
  document,
  interactions = [],
  onSummarize,
  busy = false,
}) {
  const [style, setStyle] = useState('short');
  const isReady = document?.processing_status === 'completed';

  const summaryInteractions = interactions.filter((item) => item.operation_type === 'summarize');
  const latest =
    summaryInteractions.find((item) => item.result_payload?.style === style) ||
    summaryInteractions[0] ||
    null;
  const payload = latest?.result_payload || null;

  return (
    <Card>
      <CardHeader>
        <CardTitle>Document Summarization</CardTitle>
        <CardDescription>
          Generate a strictly grounded summary in one of six formats based only on the uploaded file.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="flex flex-wrap items-end gap-3">
          <div className="min-w-[220px] flex-1">
            <label htmlFor="doc-summary-style" className="mb-1 block text-xs font-medium text-[var(--color-text-secondary)]">
              Summary Style
            </label>
            <select
              id="doc-summary-style"
              value={style}
              onChange={(e) => setStyle(e.target.value)}
              className="h-9 w-full rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-3 text-sm text-[var(--color-text)]"
            >
              {DOCUMENT_SUMMARY_STYLES.map((opt) => (
                <option key={opt.id} value={opt.id}>
                  {opt.label} — {opt.hint}
                </option>
              ))}
            </select>
          </div>
          <Button
            type="button"
            variant="primary"
            size="sm"
            loading={busy}
            disabled={!isReady}
            leftIcon={<Sparkles className="h-3.5 w-3.5" strokeWidth={1.75} />}
            onClick={() => onSummarize({ style, forceRefresh: false })}
          >
            Summarize Document
          </Button>
          {payload && (
            <Button
              type="button"
              variant="outline"
              size="sm"
              loading={busy}
              disabled={!isReady}
              leftIcon={<RefreshCw className="h-3.5 w-3.5" strokeWidth={1.75} />}
              onClick={() => onSummarize({ style, forceRefresh: true })}
            >
              Refresh
            </Button>
          )}
        </div>

        {payload && (
          <div className="space-y-3 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-4 text-sm">
            <p className="whitespace-pre-wrap text-[var(--color-text)]">{payload.summary}</p>

            {(payload.key_points || []).length > 0 && (
              <div>
                <p className="text-xs font-semibold uppercase tracking-wide text-[var(--color-text-muted)]">
                  Key Points
                </p>
                <ul className="mt-1 list-disc space-y-1 pl-4 text-xs text-[var(--color-text-secondary)]">
                  {payload.key_points.map((pt, i) => (
                    <li key={i}>{pt}</li>
                  ))}
                </ul>
              </div>
            )}

            {(payload.sections || []).length > 0 && (
              <div className="space-y-1.5">
                <p className="text-xs font-semibold uppercase tracking-wide text-[var(--color-text-muted)]">
                  Section Breakdown
                </p>
                {payload.sections.map((sec, i) => (
                  <div key={i} className="text-xs">
                    <span className="font-semibold text-[var(--color-text)]">
                      {sec.title}
                      {sec.page_reference ? ` (${sec.page_reference})` : ''}:{' '}
                    </span>
                    <span className="text-[var(--color-text-secondary)]">{sec.summary}</span>
                  </div>
                ))}
              </div>
            )}

            {payload.coverage_note && (
              <p className="text-[11px] text-[var(--color-text-muted)]">{payload.coverage_note}</p>
            )}
          </div>
        )}
      </CardContent>
    </Card>
  );
}
