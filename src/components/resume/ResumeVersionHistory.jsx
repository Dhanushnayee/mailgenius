import { Download, History } from 'lucide-react';
import { formatRelativeDate } from '@/constants/phase17';
import { Badge, Button, Card, CardContent, CardDescription, CardHeader, CardTitle, EmptyState } from '@/components/ui';

const TYPE_LABELS = {
  quality_ats: 'Quality & ATS Est.',
  job_match: 'Job Match',
  improvement: 'Suggestions',
};

export default function ResumeVersionHistory({ analyses = [], onExport }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Analysis Version History</CardTitle>
        <CardDescription>
          Non-destructive history of all quality analyses, job matches, and writing suggestions run
          on this resume.
        </CardDescription>
      </CardHeader>
      <CardContent>
        {!analyses.length ? (
          <EmptyState
            icon={History}
            title="No analyses yet"
            description="Run a resume analysis, job description match, or improvement pass to start tracking history."
          />
        ) : (
          <div className="divide-y divide-[var(--color-border)] rounded-[var(--radius-md)] border border-[var(--color-border)]">
            {analyses.map((item) => (
              <div
                key={item.id}
                className="flex flex-wrap items-center justify-between gap-3 p-3 text-xs"
              >
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-semibold text-[var(--color-text)]">
                      v{item.analysis_version}
                    </span>
                    <Badge variant="neutral">
                      {TYPE_LABELS[item.analysis_type] || item.analysis_type}
                    </Badge>
                    {item.job_title && (
                      <span className="text-[var(--color-text-secondary)]">{item.job_title}</span>
                    )}
                  </div>
                  <p className="mt-1 text-[var(--color-text-muted)]">
                    {formatRelativeDate(item.created_at)}
                    {item.model_used ? ` · ${item.model_used}` : ''}
                    {item.quality_score != null ? ` · Quality Est ${item.quality_score}/100` : ''}
                    {item.ats_estimated_score != null
                      ? ` · Score Est ${item.ats_estimated_score}/100`
                      : ''}
                  </p>
                </div>
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  leftIcon={<Download className="h-3.5 w-3.5" strokeWidth={1.75} />}
                  onClick={() => onExport({ format: 'markdown', analysisId: item.id })}
                >
                  Export
                </Button>
              </div>
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  );
}
