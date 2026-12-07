import { useState } from 'react';
import { Briefcase, Info } from 'lucide-react';
import { ATS_ESTIMATE_DISCLAIMER } from '@/constants/phase17';
import { Badge, Button, Card, CardContent, CardDescription, CardHeader, CardTitle, Input, Progress, Textarea } from '@/components/ui';

export default function JobDescriptionMatcher({
  resume,
  analyses = [],
  onMatchJob,
  busyAction = '',
}) {
  const [jobTitle, setJobTitle] = useState('');
  const [jobDescription, setJobDescription] = useState('');
  const [localError, setLocalError] = useState('');

  const isReady = resume?.processing_status === 'completed';
  const matchAnalyses = analyses.filter((a) => a.analysis_type === 'job_match');
  const [selectedMatchId, setSelectedMatchId] = useState('');
  const activeMatch =
    matchAnalyses.find((a) => a.id === selectedMatchId) || matchAnalyses[0] || null;
  const details = activeMatch?.match_details || null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLocalError('');
    if (jobDescription.trim().length < 30) {
      setLocalError('Paste at least 30 characters of the job description to compare.');
      return;
    }
    const res = await onMatchJob({ jobTitle, jobDescription });
    if (res?.analysis?.id) setSelectedMatchId(res.analysis.id);
  };

  return (
    <div className="space-y-5">
      <Card>
        <CardHeader>
          <CardTitle>Match Against Job Description</CardTitle>
          <CardDescription>
            Compare your resume against a specific role to inspect matched skills, truthful gaps, and
            keyword coverage. Never fabricate skills you do not have.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit} className="space-y-3">
            <div>
              <label htmlFor="jd-title-input" className="mb-1 block text-xs font-medium text-[var(--color-text-secondary)]">
                Job Title (Optional)
              </label>
              <Input
                id="jd-title-input"
                value={jobTitle}
                onChange={(e) => setJobTitle(e.target.value)}
                placeholder="e.g., Backend Software Engineer"
              />
            </div>
            <div>
              <label htmlFor="jd-text-input" className="mb-1 block text-xs font-medium text-[var(--color-text-secondary)]">
                Job Description
              </label>
              <Textarea
                id="jd-text-input"
                rows={6}
                value={jobDescription}
                onChange={(e) => setJobDescription(e.target.value)}
                placeholder="Paste the full job description (requirements, responsibilities, preferred skills)..."
              />
            </div>
            {localError && (
              <p role="alert" className="text-xs font-medium text-[var(--color-error-text)]">
                {localError}
              </p>
            )}
            <Button
              type="submit"
              variant="primary"
              size="sm"
              loading={busyAction === 'match'}
              disabled={!isReady}
              leftIcon={<Briefcase className="h-3.5 w-3.5" strokeWidth={1.75} />}
            >
              Analyze Job Relevance
            </Button>
          </form>
        </CardContent>
      </Card>

      {matchAnalyses.length > 1 && (
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <span className="text-[var(--color-text-muted)]">Saved JD comparisons:</span>
          {matchAnalyses.map((item) => (
            <Button
              key={item.id}
              type="button"
              size="sm"
              variant={activeMatch?.id === item.id ? 'primary' : 'outline'}
              onClick={() => setSelectedMatchId(item.id)}
            >
              {item.job_title || `Match v${item.analysis_version}`} ({item.ats_estimated_score ?? 0}%)
            </Button>
          ))}
        </div>
      )}

      {details && (
        <Card>
          <CardHeader>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <CardTitle className="text-base">
                  {activeMatch.job_title || 'Job Description Match Result'}
                </CardTitle>
                <CardDescription>
                  Estimated Match Score: {details.estimated_match_score}/100 (application-generated
                  estimate)
                </CardDescription>
              </div>
              <Badge variant="info">Estimate Only</Badge>
            </div>
          </CardHeader>
          <CardContent className="space-y-4 text-xs">
            <div className="grid gap-3 sm:grid-cols-2">
              {Object.entries(details.criteria_breakdown || {}).map(([key, val]) => (
                <div key={key} className="space-y-1">
                  <div className="flex justify-between">
                    <span className="text-[var(--color-text-secondary)]">
                      {key.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())}
                    </span>
                    <span className="font-medium tabular-nums text-[var(--color-text)]">{val}/100</span>
                  </div>
                  <Progress value={Number(val) || 0} max={100} />
                </div>
              ))}
            </div>

            {details.summary && (
              <p className="text-sm text-[var(--color-text-secondary)]">{details.summary}</p>
            )}

            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <p className="font-semibold text-[var(--color-success-text)]">Required Skills Found</p>
                <p className="mt-1 text-[var(--color-text-secondary)]">
                  {(details.required_skills_found || []).length > 0
                    ? details.required_skills_found.join(', ')
                    : 'None explicitly matched.'}
                </p>
              </div>
              <div>
                <p className="font-semibold text-[var(--color-warning-text)]">Required Skills Missing</p>
                <p className="mt-1 text-[var(--color-text-secondary)]">
                  {(details.required_skills_missing || []).length > 0
                    ? details.required_skills_missing.join(', ')
                    : 'None flagged.'}
                </p>
              </div>
            </div>

            {(details.gaps || []).length > 0 && (
              <div>
                <p className="font-semibold text-[var(--color-text)]">Identified Gaps</p>
                <ul className="mt-1 list-disc space-y-0.5 pl-4 text-[var(--color-text-secondary)]">
                  {details.gaps.map((g, i) => (
                    <li key={i}>{g}</li>
                  ))}
                </ul>
              </div>
            )}

            {(details.honest_recommendations || []).length > 0 && (
              <div className="space-y-1.5">
                <p className="font-semibold text-[var(--color-text)]">Truthful Recommendations</p>
                {details.honest_recommendations.map((rec, idx) => (
                  <p key={idx} className="text-[var(--color-text-secondary)]">
                    <span className="font-medium capitalize text-[var(--color-text)]">
                      [{rec.priority}] {rec.area}:{' '}
                    </span>
                    {rec.suggestion}
                  </p>
                ))}
              </div>
            )}

            <div className="flex items-start gap-2 rounded-[var(--radius-md)] border border-[var(--color-info-border)] bg-[var(--color-info-soft)] p-3 text-[var(--color-info-text)]">
              <Info className="mt-0.5 h-4 w-4 shrink-0" strokeWidth={1.75} />
              <span>
                {details.ats_disclaimer || ATS_ESTIMATE_DISCLAIMER}{' '}
                {details.truthfulness_note ||
                  'Only add missing skills if you genuinely possess experience with them.'}
              </span>
            </div>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
