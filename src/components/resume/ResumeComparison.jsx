import { useState } from 'react';
import { GitCompare } from 'lucide-react';
import { Button, Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui';

export default function ResumeComparison({
  resume,
  allResumes = [],
  comparison = null,
  onCompare,
  busy = false,
}) {
  const otherOptions = allResumes.filter((item) => item.id !== resume?.id);
  const [otherId, setOtherId] = useState(otherOptions[0]?.id || '');

  const handleCompareDocs = () => {
    if (!otherId) return;
    onCompare({ otherResumeId: otherId });
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>Compare Resume Versions</CardTitle>
        <CardDescription>
          Compare this resume with another uploaded resume version to review score estimate deltas,
          added/removed skills, and line-level text changes.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="flex flex-wrap items-end gap-3">
          <div className="min-w-[220px] flex-1">
            <label htmlFor="compare-resume-select" className="mb-1 block text-xs font-medium text-[var(--color-text-secondary)]">
              Compare Against
            </label>
            <select
              id="compare-resume-select"
              value={otherId}
              onChange={(e) => setOtherId(e.target.value)}
              className="h-9 w-full rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-3 text-sm text-[var(--color-text)]"
            >
              <option value="">Select another resume...</option>
              {otherOptions.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.title} (v{item.version_number})
                </option>
              ))}
            </select>
          </div>
          <Button
            type="button"
            variant="primary"
            size="sm"
            loading={busy}
            disabled={!otherId}
            leftIcon={<GitCompare className="h-3.5 w-3.5" strokeWidth={1.75} />}
            onClick={handleCompareDocs}
          >
            Compare Resumes
          </Button>
          <Button
            type="button"
            variant="outline"
            size="sm"
            loading={busy}
            onClick={() => onCompare({})}
          >
            Compare Latest 2 Analyses
          </Button>
        </div>

        {comparison && (
          <div className="space-y-3 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-4 text-xs">
            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <p className="font-semibold text-[var(--color-text)]">
                  Baseline: {comparison.left?.title || `Analysis v${comparison.left?.analysis_version}`}
                </p>
                <p className="text-[var(--color-text-secondary)]">
                  Quality Est: {comparison.left?.quality_score ?? '—'} · ATS Est:{' '}
                  {comparison.left?.ats_estimated_score ?? '—'}
                </p>
              </div>
              <div>
                <p className="font-semibold text-[var(--color-text)]">
                  Compared: {comparison.right?.title || `Analysis v${comparison.right?.analysis_version}`}
                </p>
                <p className="text-[var(--color-text-secondary)]">
                  Quality Est: {comparison.right?.quality_score ?? '—'} · ATS Est:{' '}
                  {comparison.right?.ats_estimated_score ?? '—'}
                </p>
              </div>
            </div>

            {comparison.text_diff && (
              <p className="text-[var(--color-text-secondary)]">
                Lexical text similarity:{' '}
                <span className="font-semibold text-[var(--color-text)]">
                  {comparison.text_diff.lexical_similarity_percent}%
                </span>{' '}
                ({comparison.text_diff.word_count_a} words vs {comparison.text_diff.word_count_b} words)
              </p>
            )}

            {(comparison.skills_added || []).length > 0 && (
              <p className="text-[var(--color-success-text)]">
                Skills added: {comparison.skills_added.join(', ')}
              </p>
            )}
            {(comparison.skills_removed || []).length > 0 && (
              <p className="text-[var(--color-warning-text)]">
                Skills removed: {comparison.skills_removed.join(', ')}
              </p>
            )}
            <p className="text-[11px] text-[var(--color-text-muted)]">{comparison.ats_disclaimer}</p>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
