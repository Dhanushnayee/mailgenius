import { BarChart3, SlidersHorizontal } from 'lucide-react';
import {
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  Divider,
  ErrorState,
  Progress,
  Skeleton,
} from '@/components/ui';

function formatShortDay(isoDate) {
  if (!isoDate) {
    return '';
  }
  const parts = isoDate.split('-');
  if (parts.length !== 3) {
    return isoDate;
  }
  return `${parts[1]}/${parts[2]}`;
}

/**
 * Dashboard Productivity Overview backed by GET /api/v1/dashboard/productivity/.
 * Renders real workspace readiness & 7-day account activity plus honest Phase 08/09/19 statuses.
 */
export default function ProductivityOverview({ productivity, loading, error, onRetry }) {
  const readiness = productivity?.workspace_readiness || null;
  const aiOverview = productivity?.ai_usage_overview || null;
  const emailTrends = productivity?.email_creation_trends || null;
  const dailyActivity = readiness?.daily_account_activity || [];
  const maxEvents = Math.max(1, ...dailyActivity.map((d) => d.events || 0));

  return (
    <Card>
      <CardHeader>
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <CardTitle as="h2">Productivity overview</CardTitle>
            <CardDescription>
              Verified workspace readiness, recent account activity, and upcoming email and AI
              usage trends.
            </CardDescription>
          </div>
          <Button
            to="/app/analytics"
            variant="outline"
            size="sm"
            leftIcon={<BarChart3 className="h-3.5 w-3.5" strokeWidth={1.75} />}
          >
            Open Analytics
          </Button>
        </div>
      </CardHeader>

      <CardContent>
        {error ? (
          <ErrorState
            title="Unable to load productivity overview"
            description={error}
            onRetry={onRetry}
          />
        ) : loading ? (
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
            <Skeleton className="h-36 w-full" />
            <Skeleton className="h-36 w-full" />
            <Skeleton className="h-36 w-full" />
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
            {/* Column 1: Real 7-day account activity from AccountAuditLog */}
            <div className="flex flex-col justify-between space-y-4">
              <div>
                <p className="text-[13px] font-semibold text-[var(--color-text-primary)]">
                  Account activity (7 days)
                </p>
                <p className="mt-0.5 text-xs text-[var(--color-text-muted)]">
                  <span className="font-code font-medium text-[var(--color-text-primary)] tabular-nums">
                    {readiness?.account_events_last_7_days ?? 0}
                  </span>{' '}
                  verified account events recorded
                </p>
              </div>

              <div
                aria-label="Seven day account activity summary"
                className="flex h-24 items-end gap-2 pt-2"
              >
                {dailyActivity.map((point) => {
                  const pct = point.events > 0 ? Math.max(18, Math.round((point.events / maxEvents) * 100)) : 6;
                  return (
                    <div
                      key={point.date}
                      className="flex min-w-0 flex-1 flex-col items-center gap-1.5"
                    >
                      <div className="flex h-16 w-full items-end justify-center">
                        <div
                          title={`${point.date}: ${point.events} event(s)`}
                          style={{ height: `${pct}%` }}
                          className={
                            point.events > 0
                              ? 'w-full max-w-[26px] rounded-t-[4px] bg-[var(--color-primary)] transition-all'
                              : 'w-full max-w-[26px] rounded-t-[4px] bg-[var(--color-border)]'
                          }
                        />
                      </div>
                      <span className="font-code text-[10px] text-[var(--color-text-muted)] tabular-nums">
                        {formatShortDay(point.date)}
                      </span>
                    </div>
                  );
                })}
              </div>
            </div>

            {/* Column 2: Email Creation Trends (honest Phase 08/19 state) */}
            <div className="flex flex-col justify-between border-t border-[var(--color-border)] pt-5 lg:border-t-0 lg:border-l lg:pt-0 lg:pl-6">
              <div>
                <p className="text-[13px] font-semibold text-[var(--color-text-primary)]">
                  Email creation trends
                </p>
                <p className="mt-1 text-xs leading-relaxed text-[var(--color-text-secondary)]">
                  {emailTrends?.message ||
                    'Email creation volume and draft velocity charts populate once Phase 08 drafting is active.'}
                </p>
              </div>

              <div className="mt-4 space-y-2.5">
                <Progress
                  value={readiness?.profile_completion_percentage ?? 0}
                  max={100}
                  label="Profile readiness"
                  valueText={`${readiness?.profile_completion_percentage ?? 0}%`}
                  tone="primary"
                />
                <p className="text-xs text-[var(--color-text-muted)]">
                  Scheduled for {emailTrends?.planned_phase || 'Phase 08 & Phase 19'}
                </p>
              </div>
            </div>

            {/* Column 3: AI Usage Overview & active writing defaults */}
            <div className="flex flex-col justify-between border-t border-[var(--color-border)] pt-5 lg:border-t-0 lg:border-l lg:pt-0 lg:pl-6">
              <div>
                <p className="text-[13px] font-semibold text-[var(--color-text-primary)]">
                  AI usage overview
                </p>
                <p className="mt-1 text-xs leading-relaxed text-[var(--color-text-secondary)]">
                  {aiOverview?.message ||
                    'Gemini generation counts and monthly quota usage will appear here once Phase 09 launches.'}
                </p>
              </div>

              <div className="mt-4">
                <Divider className="mb-3" />
                <dl className="grid grid-cols-2 gap-x-3 gap-y-2 text-xs">
                  <div>
                    <dt className="text-[var(--color-text-muted)]">Default tone</dt>
                    <dd className="mt-0.5 font-medium capitalize text-[var(--color-text-primary)]">
                      {(aiOverview?.default_tone || 'professional').replace(/_/g, ' ')}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-[var(--color-text-muted)]">Default length</dt>
                    <dd className="mt-0.5 font-medium capitalize text-[var(--color-text-primary)]">
                      {(aiOverview?.default_length || 'medium').replace(/_/g, ' ')}
                    </dd>
                  </div>
                </dl>
                <div className="mt-3">
                  <Button
                    to="/app/settings/writing"
                    variant="ghost"
                    size="sm"
                    leftIcon={<SlidersHorizontal className="h-3.5 w-3.5" strokeWidth={1.75} />}
                  >
                    Edit AI defaults
                  </Button>
                </div>
              </div>
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
