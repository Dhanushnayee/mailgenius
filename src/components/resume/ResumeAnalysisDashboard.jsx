import { useState } from 'react';
import { Download, RefreshCw, Sparkles, Wand2 } from 'lucide-react';
import { RESUME_IMPROVE_FOCUS_OPTIONS } from '@/constants/phase17';
import { Badge, Button, Card, CardContent, CardDescription, CardHeader, CardTitle, Input, Textarea } from '@/components/ui';
import ResumeScoreCard from './ResumeScoreCard';

export default function ResumeAnalysisDashboard({
  resume,
  analyses = [],
  onAnalyze,
  onImprove,
  onExport,
  busyAction = '',
}) {
  const [targetRole, setTargetRole] = useState('');
  const [focusArea, setFocusArea] = useState('overall');
  const [improveNotes, setImproveNotes] = useState('');

  const isReady = resume?.processing_status === 'completed';
  const latestQuality = analyses.find((a) => a.analysis_type === 'quality_ats') || null;
  const latestImprove = analyses.find((a) => a.analysis_type === 'improvement') || null;
  const improveData = latestImprove?.improved_content || null;

  return (
    <div className="space-y-5">
      <Card>
        <CardHeader>
          <CardTitle>Quality &amp; ATS Readiness Estimate</CardTitle>
          <CardDescription>
            Evaluates completeness, summary clarity, skills presentation, experience bullet strength,
            grammar, and ATS-oriented structure.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-wrap items-end gap-3">
          <div className="min-w-[220px] flex-1">
            <label htmlFor="analyze-target-role" className="mb-1 block text-xs font-medium text-[var(--color-text-secondary)]">
              Target Role (Optional)
            </label>
            <Input
              id="analyze-target-role"
              value={targetRole}
              onChange={(e) => setTargetRole(e.target.value)}
              placeholder="e.g., Full-Stack Software Engineer"
            />
          </div>
          <Button
            type="button"
            variant="primary"
            size="sm"
            loading={busyAction === 'analyze'}
            disabled={!isReady}
            leftIcon={<Sparkles className="h-3.5 w-3.5" strokeWidth={1.75} />}
            onClick={() => onAnalyze({ targetRole, forceRefresh: false })}
          >
            {latestQuality ? 'Analyze' : 'Run Resume Analysis'}
          </Button>
          {latestQuality && (
            <>
              <Button
                type="button"
                variant="outline"
                size="sm"
                loading={busyAction === 'analyze'}
                disabled={!isReady}
                leftIcon={<RefreshCw className="h-3.5 w-3.5" strokeWidth={1.75} />}
                onClick={() => onAnalyze({ targetRole, forceRefresh: true })}
              >
                Re-run Fresh
              </Button>
              <Button
                type="button"
                variant="outline"
                size="sm"
                loading={busyAction === 'export'}
                leftIcon={<Download className="h-3.5 w-3.5" strokeWidth={1.75} />}
                onClick={() => onExport({ format: 'markdown', analysisId: latestQuality.id })}
              >
                Export MD
              </Button>
              <Button
                type="button"
                variant="ghost"
                size="sm"
                loading={busyAction === 'export'}
                onClick={() => onExport({ format: 'json', analysisId: latestQuality.id })}
              >
                Export JSON
              </Button>
            </>
          )}
        </CardContent>
      </Card>

      {latestQuality && (
        <>
          <ResumeScoreCard
            qualityScore={latestQuality.quality_score}
            atsEstimatedScore={latestQuality.ats_estimated_score}
            scoreBreakdown={latestQuality.score_breakdown}
            disclaimer={latestQuality.ats_disclaimer}
          />

          <div className="grid gap-4 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle className="text-base">Missing Information &amp; Weak Sections</CardTitle>
              </CardHeader>
              <CardContent className="space-y-3 text-sm">
                {(latestQuality.missing_information || []).length > 0 ? (
                  <div>
                    <p className="text-xs font-medium uppercase tracking-wide text-[var(--color-text-muted)]">
                      Missing Information
                    </p>
                    <ul className="mt-1 list-disc space-y-1 pl-4 text-xs text-[var(--color-text-secondary)]">
                      {latestQuality.missing_information.map((item, idx) => (
                        <li key={idx}>{item}</li>
                      ))}
                    </ul>
                  </div>
                ) : (
                  <p className="text-xs text-[var(--color-text-muted)]">No major missing sections flagged.</p>
                )}

                {(latestQuality.weak_sections || []).length > 0 && (
                  <div className="space-y-2 pt-2">
                    <p className="text-xs font-medium uppercase tracking-wide text-[var(--color-text-muted)]">
                      Weak Sections
                    </p>
                    {latestQuality.weak_sections.map((w, idx) => (
                      <div
                        key={idx}
                        className="rounded-[var(--radius-md)] border border-[var(--color-border)] p-2.5 text-xs"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-semibold text-[var(--color-text)]">{w.section}</span>
                          <Badge
                            variant={
                              w.severity === 'high' ? 'error' : w.severity === 'medium' ? 'warning' : 'neutral'
                            }
                          >
                            {w.severity}
                          </Badge>
                        </div>
                        <p className="mt-1 text-[var(--color-text-secondary)]">{w.issue}</p>
                        {w.suggestion && (
                          <p className="mt-1 text-[var(--color-text-muted)]">Suggestion: {w.suggestion}</p>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="text-base">Prioritized Recommendations</CardTitle>
              </CardHeader>
              <CardContent className="space-y-2.5 text-xs">
                {latestQuality.overall_assessment && (
                  <p className="text-sm text-[var(--color-text-secondary)]">
                    {latestQuality.overall_assessment}
                  </p>
                )}
                {(latestQuality.recommendations || []).map((rec, idx) => (
                  <div
                    key={idx}
                    className="rounded-[var(--radius-md)] border border-[var(--color-border)] p-2.5"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-[var(--color-text)]">{rec.title}</span>
                      <Badge
                        variant={
                          rec.priority === 'high'
                            ? 'error'
                            : rec.priority === 'medium'
                              ? 'warning'
                              : 'neutral'
                        }
                      >
                        {rec.priority}
                      </Badge>
                    </div>
                    {rec.detail && (
                      <p className="mt-1 text-[var(--color-text-secondary)]">{rec.detail}</p>
                    )}
                  </div>
                ))}
                {(latestQuality.extracted_skills || []).length > 0 && (
                  <div className="pt-2">
                    <p className="text-xs font-medium uppercase tracking-wide text-[var(--color-text-muted)]">
                      Detected Skills
                    </p>
                    <p className="mt-1 text-xs text-[var(--color-text-secondary)]">
                      {latestQuality.extracted_skills.join(', ')}
                    </p>
                  </div>
                )}
              </CardContent>
            </Card>
          </div>
        </>
      )}

      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center gap-2">
            <CardTitle>AI Writing Improvements</CardTitle>
            <Badge variant="info">Suggestions Only · Never Auto-Applied</Badge>
          </div>
          <CardDescription>
            Generate stronger professional summary options and improved experience or project bullets
            without modifying your original resume file.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label htmlFor="improve-focus-select" className="mb-1 block text-xs font-medium text-[var(--color-text-secondary)]">
                Focus Area
              </label>
              <select
                id="improve-focus-select"
                value={focusArea}
                onChange={(e) => setFocusArea(e.target.value)}
                className="h-9 w-full rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-3 text-sm text-[var(--color-text)]"
              >
                {RESUME_IMPROVE_FOCUS_OPTIONS.map((opt) => (
                  <option key={opt.id} value={opt.id}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="improve-notes" className="mb-1 block text-xs font-medium text-[var(--color-text-secondary)]">
                Additional Instructions (Optional)
              </label>
              <Textarea
                id="improve-notes"
                rows={1}
                value={improveNotes}
                onChange={(e) => setImproveNotes(e.target.value)}
                placeholder="e.g., Emphasize distributed systems work concisely"
              />
            </div>
          </div>
          <Button
            type="button"
            variant="outline"
            size="sm"
            loading={busyAction === 'improve'}
            disabled={!isReady}
            leftIcon={<Wand2 className="h-3.5 w-3.5" strokeWidth={1.75} />}
            onClick={() =>
              onImprove({
                focusArea,
                targetRole,
                additionalInstructions: improveNotes,
              })
            }
          >
            Generate Improvement Suggestions
          </Button>

          {improveData && (
            <div className="space-y-4 border-t border-[var(--color-border)] pt-4 text-xs">
              {improveData.improved_summary && (
                <div>
                  <p className="font-semibold text-[var(--color-text)]">Suggested Summary</p>
                  <p className="mt-1 rounded-[var(--radius-md)] bg-[var(--color-surface-subtle)] p-3 text-sm text-[var(--color-text-secondary)]">
                    {improveData.improved_summary}
                  </p>
                </div>
              )}

              {(improveData.improved_bullets || []).length > 0 && (
                <div className="space-y-2">
                  <p className="font-semibold text-[var(--color-text)]">Suggested Bullet Rewrites</p>
                  {improveData.improved_bullets.map((b, idx) => (
                    <div
                      key={idx}
                      className="rounded-[var(--radius-md)] border border-[var(--color-border)] p-3 space-y-1"
                    >
                      <p className="font-medium text-[var(--color-text-muted)]">{b.section}</p>
                      <p className="text-[var(--color-text-muted)]">Original: {b.original}</p>
                      <p className="font-medium text-[var(--color-text)]">Suggested: {b.suggested}</p>
                      {b.rationale && (
                        <p className="text-[var(--color-text-secondary)]">Why: {b.rationale}</p>
                      )}
                    </div>
                  ))}
                </div>
              )}

              {(improveData.warnings || []).length > 0 && (
                <ul className="list-disc pl-4 text-[var(--color-warning-text)]">
                  {improveData.warnings.map((w, idx) => (
                    <li key={idx}>{w}</li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
