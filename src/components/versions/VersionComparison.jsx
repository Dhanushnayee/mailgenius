import { ArrowRight, GitCompare } from 'lucide-react';
import { formatRelativeOrShortDate } from '../../constants/phase13Management';
import { Badge, Card, CardContent } from '../ui';

function DiffSegments({ segments = [] }) {
  return (
    <span>
      {segments.map((seg, idx) => {
        if (seg.type === 'added') {
          return (
            <span
              key={idx}
              className="rounded bg-emerald-100 px-0.5 text-emerald-900 dark:bg-emerald-900/50 dark:text-emerald-200"
            >
              {seg.text}
            </span>
          );
        }
        if (seg.type === 'removed') {
          return (
            <span
              key={idx}
              className="rounded bg-red-100 px-0.5 text-red-900 line-through dark:bg-red-900/50 dark:text-red-200"
            >
              {seg.text}
            </span>
          );
        }
        return <span key={idx}>{seg.text}</span>;
      })}
    </span>
  );
}

/**
 * Visual Draft Version Comparison (side-by-side on desktop, stacked on mobile).
 * Renders structured diff tokens cleanly using React text nodes (zero raw HTML injection).
 */
export default function VersionComparison({ data }) {
  if (!data?.comparison) return null;

  const { previous, current, comparison } = data;
  const { summary, diff_rows: rows = [] } = comparison;

  const formatDelta = (n) => (n > 0 ? `+${n}` : `${n}`);

  return (
    <Card>
      <CardContent className="space-y-4 p-5">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--color-border-subtle)] pb-3">
          <div className="flex flex-wrap items-center gap-2 text-sm font-semibold text-[var(--color-text-primary)]">
            <GitCompare className="h-4 w-4 text-[var(--color-brand-primary)]" />
            <span>{previous?.label || 'Previous Version'}</span>
            <ArrowRight className="h-3.5 w-3.5 text-[var(--color-text-muted)]" />
            <span>{current?.label || 'Current Version'}</span>
          </div>

          <div className="flex flex-wrap items-center gap-1.5 text-xs">
            <Badge variant="success" size="sm">
              +{summary?.added_lines ?? 0} added
            </Badge>
            <Badge variant="danger" size="sm">
              -{summary?.removed_lines ?? 0} removed
            </Badge>
            <Badge variant="warning" size="sm">
              ~{summary?.modified_lines ?? 0} modified
            </Badge>
            <Badge variant="secondary" size="sm">
              Words: {formatDelta(summary?.word_delta ?? 0)}
            </Badge>
            <Badge variant="secondary" size="sm">
              Chars: {formatDelta(summary?.character_delta ?? 0)}
            </Badge>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-3 text-xs md:grid-cols-2">
          <div className="rounded-lg border border-[var(--color-border-subtle)] bg-[var(--color-surface-subtle)]/50 p-3">
            <p className="font-semibold text-[var(--color-text-primary)]">
              Previous: {previous?.label}
            </p>
            <p className="mt-0.5 text-[var(--color-text-muted)]">
              {formatRelativeOrShortDate(previous?.created_at)} · {previous?.word_count ?? 0} words
            </p>
            <p className="mt-1.5 font-medium text-[var(--color-text-primary)]">
              Subject: {comparison.previous_subject || '(No subject)'}
            </p>
          </div>

          <div className="rounded-lg border border-[var(--color-border-subtle)] bg-[var(--color-surface-subtle)]/50 p-3">
            <p className="font-semibold text-[var(--color-text-primary)]">
              Current: {current?.label}
            </p>
            <p className="mt-0.5 text-[var(--color-text-muted)]">
              {formatRelativeOrShortDate(current?.created_at)} · {current?.word_count ?? 0} words
            </p>
            <p className="mt-1.5 font-medium text-[var(--color-text-primary)]">
              Subject: {comparison.current_subject || '(No subject)'}
            </p>
          </div>
        </div>

        {comparison.subject_changed && (
          <div className="rounded-lg border border-amber-200 bg-amber-50/70 p-3 text-xs dark:border-amber-900/50 dark:bg-amber-950/30">
            <p className="mb-1 font-semibold text-amber-800 dark:text-amber-300">
              Subject Line Changes
            </p>
            <p className="text-sm text-[var(--color-text-primary)]">
              <DiffSegments segments={comparison.subject_segments || []} />
            </p>
          </div>
        )}

        {!comparison.has_changes ? (
          <p className="rounded-lg border border-dashed border-[var(--color-border-default)] p-4 text-center text-sm text-[var(--color-text-muted)]">
            No content differences between these two versions.
          </p>
        ) : (
          <div className="overflow-hidden rounded-xl border border-[var(--color-border-default)]">
            <div className="hidden grid-cols-2 border-b border-[var(--color-border-subtle)] bg-[var(--color-surface-subtle)] px-3 py-2 text-xs font-semibold text-[var(--color-text-secondary)] md:grid">
              <span>{previous?.label || 'Previous'}</span>
              <span>{current?.label || 'Current'}</span>
            </div>

            <div className="divide-y divide-[var(--color-border-subtle)] text-xs leading-relaxed">
              {rows.map((row, idx) => {
                const leftBg =
                  row.type === 'removed' || row.type === 'modified'
                    ? 'bg-red-50/70 dark:bg-red-950/25'
                    : 'bg-[var(--color-surface-elevated)]';
                const rightBg =
                  row.type === 'added' || row.type === 'modified'
                    ? 'bg-emerald-50/70 dark:bg-emerald-950/25'
                    : 'bg-[var(--color-surface-elevated)]';

                return (
                  <div key={idx} className="grid grid-cols-1 md:grid-cols-2">
                    <div
                      className={`border-b border-[var(--color-border-subtle)] px-3 py-2 font-mono whitespace-pre-wrap break-words md:border-b-0 md:border-r ${leftBg}`}
                    >
                      <span className="mr-2 select-none text-[10px] text-[var(--color-text-muted)]">
                        {row.previous_line_number ?? '·'}
                      </span>
                      <span className="text-[var(--color-text-primary)]">
                        {row.type === 'removed' ? (
                          <span className="text-red-800 line-through dark:text-red-300">
                            {row.previous_text}
                          </span>
                        ) : (
                          row.previous_text
                        )}
                      </span>
                    </div>

                    <div
                      className={`px-3 py-2 font-mono whitespace-pre-wrap break-words ${rightBg}`}
                    >
                      <span className="mr-2 select-none text-[10px] text-[var(--color-text-muted)]">
                        {row.current_line_number ?? '·'}
                      </span>
                      <span className="text-[var(--color-text-primary)]">
                        {row.type === 'modified' ? (
                          <DiffSegments segments={row.inline_segments || []} />
                        ) : row.type === 'added' ? (
                          <span className="text-emerald-900 dark:text-emerald-200">
                            {row.current_text}
                          </span>
                        ) : (
                          row.current_text
                        )}
                      </span>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
