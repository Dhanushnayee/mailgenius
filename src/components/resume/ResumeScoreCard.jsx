import { Info } from 'lucide-react';
import { ATS_ESTIMATE_DISCLAIMER } from '@/constants/phase17';
import { Card, CardContent, Progress } from '@/components/ui';

function scoreTone(score) {
  if (score == null) return 'text-[var(--color-text-muted)]';
  if (score >= 80) return 'text-[var(--color-success-text)]';
  if (score >= 60) return 'text-[var(--color-warning-text)]';
  return 'text-[var(--color-error-text)]';
}

export default function ResumeScoreCard({
  qualityScore = null,
  atsEstimatedScore = null,
  scoreBreakdown = {},
  disclaimer = ATS_ESTIMATE_DISCLAIMER,
}) {
  const entries = Object.entries(scoreBreakdown || {});

  return (
    <Card>
      <CardContent className="space-y-4 pt-5">
        <div className="grid gap-4 sm:grid-cols-2">
          <div className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-4">
            <p className="text-xs font-medium text-[var(--color-text-muted)]">
              Estimated Quality Score
            </p>
            <p className={`mt-1 text-3xl font-semibold tabular-nums ${scoreTone(qualityScore)}`}>
              {qualityScore != null ? `${qualityScore}` : '—'}
              <span className="text-sm font-normal text-[var(--color-text-muted)]"> / 100</span>
            </p>
            <p className="mt-1 text-[11px] text-[var(--color-text-muted)]">
              Application-generated estimate
            </p>
          </div>

          <div className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-4">
            <p className="text-xs font-medium text-[var(--color-text-muted)]">
              ATS Readiness Estimate
            </p>
            <p className={`mt-1 text-3xl font-semibold tabular-nums ${scoreTone(atsEstimatedScore)}`}>
              {atsEstimatedScore != null ? `${atsEstimatedScore}` : '—'}
              <span className="text-sm font-normal text-[var(--color-text-muted)]"> / 100</span>
            </p>
            <p className="mt-1 text-[11px] text-[var(--color-text-muted)]">
              Not a real employer ATS score
            </p>
          </div>
        </div>

        {entries.length > 0 && (
          <div className="grid gap-3 sm:grid-cols-2">
            {entries.map(([key, val]) => (
              <div key={key} className="space-y-1">
                <div className="flex items-center justify-between text-xs">
                  <span className="text-[var(--color-text-secondary)]">
                    {key.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())}
                  </span>
                  <span className="font-medium tabular-nums text-[var(--color-text)]">{val}/100</span>
                </div>
                <Progress value={Number(val) || 0} max={100} />
              </div>
            ))}
          </div>
        )}

        <div
          role="note"
          className="flex items-start gap-2 rounded-[var(--radius-md)] border border-[var(--color-info-border)] bg-[var(--color-info-soft)] p-3 text-xs text-[var(--color-info-text)]"
        >
          <Info className="mt-0.5 h-4 w-4 shrink-0" strokeWidth={1.75} />
          <span>{disclaimer}</span>
        </div>
      </CardContent>
    </Card>
  );
}
