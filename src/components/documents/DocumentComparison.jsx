import { useState } from 'react';
import { GitCompare, Info } from 'lucide-react';
import { DOCUMENT_COMPARISON_DISCLAIMER } from '@/constants/phase17';
import { Button, Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui';

export default function DocumentComparison({
  documents = [],
  primaryDocumentId = '',
  comparisonResult = null,
  onCompare,
  busy = false,
}) {
  const readyDocs = documents.filter((d) => d.processing_status === 'completed');
  const [docAId, setDocAId] = useState(primaryDocumentId || readyDocs[0]?.id || '');
  const [docBId, setDocBId] = useState(
    readyDocs.find((d) => d.id !== (primaryDocumentId || readyDocs[0]?.id))?.id || '',
  );

  const canCompare = Boolean(docAId && docBId && docAId !== docBId);

  return (
    <Card>
      <CardHeader>
        <CardTitle>Compare Two Documents</CardTitle>
        <CardDescription>
          Inspect similarities, differences, added/removed points, and changed dates or figures across
          two ready documents in your library.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <label htmlFor="compare-doc-a" className="mb-1 block text-xs font-medium text-[var(--color-text-secondary)]">
              Document A
            </label>
            <select
              id="compare-doc-a"
              value={docAId}
              onChange={(e) => setDocAId(e.target.value)}
              className="h-9 w-full rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-3 text-sm text-[var(--color-text)]"
            >
              <option value="">Select first document...</option>
              {readyDocs.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.title} ({d.document_type.toUpperCase()})
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="compare-doc-b" className="mb-1 block text-xs font-medium text-[var(--color-text-secondary)]">
              Document B
            </label>
            <select
              id="compare-doc-b"
              value={docBId}
              onChange={(e) => setDocBId(e.target.value)}
              className="h-9 w-full rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-3 text-sm text-[var(--color-text)]"
            >
              <option value="">Select second document...</option>
              {readyDocs.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.title} ({d.document_type.toUpperCase()})
                </option>
              ))}
            </select>
          </div>
        </div>

        <Button
          type="button"
          variant="primary"
          size="sm"
          loading={busy}
          disabled={!canCompare}
          leftIcon={<GitCompare className="h-3.5 w-3.5" strokeWidth={1.75} />}
          onClick={() => onCompare({ documentAId: docAId, documentBId: docBId })}
        >
          Compare Documents
        </Button>

        {comparisonResult && (
          <div className="space-y-3 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-4 text-xs">
            <p className="text-sm text-[var(--color-text)]">{comparisonResult.summary}</p>
            {comparisonResult.deterministic_diff && (
              <p className="text-[var(--color-text-muted)]">
                Lexical line similarity:{' '}
                <strong className="text-[var(--color-text)]">
                  {comparisonResult.deterministic_diff.lexical_similarity_percent}%
                </strong>
              </p>
            )}

            {(comparisonResult.similarities || []).length > 0 && (
              <div>
                <p className="font-semibold text-[var(--color-text)]">Key Similarities</p>
                <ul className="mt-1 list-disc pl-4 text-[var(--color-text-secondary)]">
                  {comparisonResult.similarities.map((s, i) => (
                    <li key={i}>{s}</li>
                  ))}
                </ul>
              </div>
            )}

            {(comparisonResult.differences || []).length > 0 && (
              <div className="space-y-1.5">
                <p className="font-semibold text-[var(--color-text)]">Key Differences</p>
                {comparisonResult.differences.map((diff, i) => (
                  <div key={i} className="rounded border border-[var(--color-border)] bg-[var(--color-surface)] p-2">
                    <p className="font-medium text-[var(--color-text)]">{diff.topic}</p>
                    <p className="text-[var(--color-text-secondary)]">A: {diff.document_a}</p>
                    <p className="text-[var(--color-text-secondary)]">B: {diff.document_b}</p>
                  </div>
                ))}
              </div>
            )}

            {(comparisonResult.changed_values_or_dates || []).length > 0 && (
              <div>
                <p className="font-semibold text-[var(--color-text)]">Changed Values or Dates</p>
                <ul className="mt-1 list-disc pl-4 text-[var(--color-text-secondary)]">
                  {comparisonResult.changed_values_or_dates.map((cv, i) => (
                    <li key={i}>
                      <strong>{cv.item}:</strong> {cv.value_in_a} → {cv.value_in_b}
                    </li>
                  ))}
                </ul>
              </div>
            )}

            <div
              role="note"
              className="flex items-start gap-2 rounded-[var(--radius-md)] border border-[var(--color-info-border)] bg-[var(--color-info-soft)] p-2.5 text-[var(--color-info-text)]"
            >
              <Info className="mt-0.5 h-4 w-4 shrink-0" strokeWidth={1.75} />
              <span>{comparisonResult.disclaimer || DOCUMENT_COMPARISON_DISCLAIMER}</span>
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
