import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  BarChart3,
  Bot,
  CalendarClock,
  CheckCircle2,
  Download,
  Info,
  Mail,
  RefreshCw,
  Workflow,
} from 'lucide-react';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { useUserProfile } from '@/hooks/useUserProfile';
import { useToast } from '@/hooks/useToast';
import { analyticsService } from '@/services/analyticsService';
import { dashboardService } from '@/services/dashboardService';
import {
  ActivityLineChart,
  FeatureBarChart,
  QuotaProgressBar,
  StatusDonutChart,
} from '@/components/analytics/AnalyticsCharts';
import {
  Badge,
  Breadcrumbs,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  ErrorState,
  Input,
  Skeleton,
} from '@/components/ui';
import { cn } from '@/utils/cn';

const INSIGHT_VIEWS = [
  { key: 'analytics', label: 'Analytics Overview', to: '/app/analytics', icon: BarChart3 },
  { key: 'usage', label: 'Usage & Quotas', to: '/app/analytics/usage', icon: Activity },
];

const DATE_PRESETS = [
  { id: '7d', label: 'Last 7 days' },
  { id: '30d', label: 'Last 30 days' },
  { id: '90d', label: 'Last 90 days' },
  { id: 'this_month', label: 'This month' },
  { id: 'previous_month', label: 'Previous month' },
  { id: 'custom', label: 'Custom range' },
];

function formatRate(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) {
    return 'N/A';
  }
  return `${Number(value).toFixed(1)}%`;
}

function triggerCsvDownload(csvText, filename) {
  const blob = new Blob([csvText], { type: 'text/csv;charset=utf-8;' });
  const url = window.URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.setAttribute('download', filename);
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  window.URL.revokeObjectURL(url);
}

/**
 * Phase 19 Personal Analytics & Usage Statistics Dashboard (/app/analytics, /app/analytics/usage).
 * Displays server-side aggregated metrics across Phases 8-19 with documented formulas,
 * timezone-aligned date filters, CSV export, and zero fabricated statistics.
 */
export default function AnalyticsPage({ section = 'analytics' }) {
  useDocumentTitle(section === 'usage' ? 'Usage & Quotas' : 'Analytics');
  const { profile } = useUserProfile();
  const { showToast } = useToast();

  const userTimezone = profile?.timezone || 'UTC';
  const [preset, setPreset] = useState('30d');
  const [customFrom, setCustomFrom] = useState('');
  const [customTo, setCustomTo] = useState('');
  const [rangeError, setRangeError] = useState('');

  const [overview, setOverview] = useState(null);
  const [readiness, setReadiness] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [exporting, setExporting] = useState(false);

  const queryOptions = useMemo(() => {
    const opts = { preset, timezone: userTimezone };
    if (preset === 'custom') {
      opts.dateFrom = customFrom;
      opts.dateTo = customTo;
    }
    return opts;
  }, [preset, customFrom, customTo, userTimezone]);

  const fetchMetrics = useCallback(
    async (opts = queryOptions) => {
      if (opts.preset === 'custom') {
        if (!opts.dateFrom || !opts.dateTo) {
          setRangeError('Select both start and end dates for a custom range.');
          return;
        }
        if (opts.dateFrom > opts.dateTo) {
          setRangeError('Start date must be on or before the end date.');
          return;
        }
      }
      setRangeError('');
      setLoading(true);
      setError('');

      const [overviewResult, productivityResult] = await Promise.allSettled([
        analyticsService.getOverview(opts),
        dashboardService.getProductivity(),
      ]);

      let hasAnyData = false;
      if (overviewResult.status === 'fulfilled' && overviewResult.value?.data) {
        setOverview(overviewResult.value.data);
        hasAnyData = true;
      } else {
        setOverview(null);
      }

      if (productivityResult.status === 'fulfilled' && productivityResult.value?.data) {
        setReadiness(productivityResult.value.data.workspace_readiness || null);
        hasAnyData = true;
      } else {
        setReadiness(null);
      }

      if (!hasAnyData) {
        const errMsg =
          overviewResult.status === 'rejected'
            ? overviewResult.reason?.message
            : productivityResult.status === 'rejected'
              ? productivityResult.reason?.message
              : '';
        setError(errMsg || 'Unable to load analytics metrics right now.');
      }

      setLoading(false);
    },
    [queryOptions],
  );

  useEffect(() => {
    if (preset !== 'custom') {
      fetchMetrics({ preset, timezone: userTimezone });
    }
  }, [preset, userTimezone, fetchMetrics]);

  const handleApplyCustomRange = (event) => {
    event.preventDefault();
    fetchMetrics({ preset: 'custom', dateFrom: customFrom, dateTo: customTo, timezone: userTimezone });
  };

  const handleExportCsv = async () => {
    if (preset === 'custom' && (!customFrom || !customTo || customFrom > customTo)) {
      setRangeError('Select a valid custom date range before exporting.');
      return;
    }
    setExporting(true);
    try {
      const { csv, filename } = await analyticsService.exportCsv(queryOptions);
      triggerCsvDownload(csv, filename);
      showToast({
        title: 'Analytics CSV exported',
        description: `Downloaded ${filename} with CSV formula protection enabled.`,
        variant: 'success',
      });
    } catch (err) {
      showToast({
        title: 'Export failed',
        description: err?.message || 'Unable to export analytics right now.',
        variant: 'error',
      });
    } finally {
      setExporting(false);
    }
  };

  const ep = overview?.email_productivity;
  const ai = overview?.ai_usage;
  const fup = overview?.followups;
  const auto = overview?.automation;
  const rates = overview?.rates;
  const quota = overview?.subscription_quota;
  const dailySeries = overview?.daily_series || [];
  const aiByFeature = (overview?.ai_by_feature || []).map((item) => ({
    key: item.feature,
    label: item.label || item.feature,
    value: item.request_count,
    sublabel:
      item.total_tokens !== null && item.total_tokens !== undefined
        ? `${Number(item.total_tokens).toLocaleString()} tokens`
        : undefined,
  }));

  const dailyAuditActivity = readiness?.daily_account_activity || [];
  const maxAuditEvents = Math.max(1, ...dailyAuditActivity.map((entry) => entry.events || 0));

  return (
    <div className="space-y-6">
      {/* Header & Breadcrumbs */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div className="space-y-1">
          <Breadcrumbs
            items={[
              { label: 'Insights', to: '/app/analytics' },
              { label: section === 'usage' ? 'Usage & Quotas' : 'Analytics' },
            ]}
          />
          <h1 className="text-xl font-semibold tracking-tight text-[var(--color-text-primary)] sm:text-2xl">
            {section === 'usage' ? 'Usage & Subscription Quotas' : 'Personal Analytics'}
          </h1>
          <p className="text-sm text-[var(--color-text-secondary)]">
            Verified email productivity, AI usage, scheduling, follow-up, and automation metrics
            {overview?.date_range
              ? ` (${overview.date_range.date_from} to ${overview.date_range.date_to}, ${overview.date_range.timezone})`
              : ` (${userTimezone})`}
            .
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => fetchMetrics(queryOptions)}
            disabled={loading}
            leftIcon={<RefreshCw className={cn('h-3.5 w-3.5', loading && 'animate-spin')} strokeWidth={1.75} />}
          >
            Refresh
          </Button>
          <Button
            type="button"
            variant="outline"
            size="sm"
            loading={exporting}
            disabled={loading || !overview}
            onClick={handleExportCsv}
            leftIcon={!exporting ? <Download className="h-3.5 w-3.5" strokeWidth={1.75} /> : null}
          >
            Export CSV
          </Button>
          <Button to="/app/billing" size="sm" variant="primary">
            Manage Plan
          </Button>
        </div>
      </div>

      {/* Sub-navigation tabs */}
      <nav aria-label="Insights sections" className="overflow-x-auto">
        <div className="inline-flex items-center gap-1 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] p-1">
          {INSIGHT_VIEWS.map((view) => {
            const ViewIcon = view.icon;
            const active = view.key === section;
            return (
              <Link
                key={view.key}
                to={view.to}
                aria-current={active ? 'page' : undefined}
                className={cn(
                  'inline-flex items-center gap-1.5 rounded-[var(--radius-sm)] px-3 py-1.5 text-xs font-medium whitespace-nowrap transition-colors',
                  active
                    ? 'bg-[var(--color-primary-soft)] text-[var(--color-primary-soft-text)]'
                    : 'text-[var(--color-text-secondary)] hover:bg-[var(--color-surface-hover)] hover:text-[var(--color-text-primary)]',
                )}
              >
                <ViewIcon className="h-3.5 w-3.5 shrink-0" strokeWidth={1.75} aria-hidden="true" />
                <span>{view.label}</span>
              </Link>
            );
          })}
        </div>
      </nav>

      {/* Server-side Date Filter Bar */}
      <Card>
        <CardContent className="pt-4">
          <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
            <div className="flex flex-wrap items-center gap-1.5" role="group" aria-label="Reporting date presets">
              {DATE_PRESETS.map((item) => {
                const active = preset === item.id;
                return (
                  <button
                    key={item.id}
                    type="button"
                    aria-pressed={active}
                    onClick={() => {
                      setPreset(item.id);
                      setRangeError('');
                    }}
                    className={cn(
                      'rounded-[var(--radius-sm)] border px-2.5 py-1.5 text-xs font-medium transition-colors',
                      active
                        ? 'border-[var(--color-primary)] bg-[var(--color-primary-soft)] text-[var(--color-primary-soft-text)]'
                        : 'border-[var(--color-border)] bg-[var(--color-surface)] text-[var(--color-text-secondary)] hover:bg-[var(--color-surface-hover)]',
                    )}
                  >
                    {item.label}
                  </button>
                );
              })}
            </div>

            {preset === 'custom' && (
              <form
                onSubmit={handleApplyCustomRange}
                className="flex flex-wrap items-end gap-2"
                aria-label="Custom date range filter"
              >
                <Input
                  type="date"
                  label="Start date"
                  value={customFrom}
                  onChange={(e) => setCustomFrom(e.target.value)}
                  className="w-36"
                />
                <Input
                  type="date"
                  label="End date"
                  value={customTo}
                  onChange={(e) => setCustomTo(e.target.value)}
                  className="w-36"
                />
                <Button type="submit" size="sm">
                  Apply range
                </Button>
              </form>
            )}
          </div>
          {rangeError && (
            <p role="alert" className="mt-2 text-xs text-[var(--color-danger)]">
              {rangeError}
            </p>
          )}
        </CardContent>
      </Card>

      {loading && !overview && !readiness ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Skeleton className="h-28 w-full" />
          <Skeleton className="h-28 w-full" />
          <Skeleton className="h-28 w-full" />
          <Skeleton className="h-28 w-full" />
        </div>
      ) : error && !overview && !readiness ? (
        <ErrorState
          title="Could not load analytics"
          description={error}
          onRetry={() => fetchMetrics(queryOptions)}
        />
      ) : null}

      {/* Full Phase 19 Analytics Content */}
      {overview && (
        <>
          {/* Subscription Quota & Plan Utilization (highlighted on usage view, also visible on overview) */}
          {quota && (
            <Card>
              <CardHeader className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                <div>
                  <CardTitle as="h2">Subscription & Quota Usage</CardTitle>
                  <CardDescription>
                    Enforced centrally from your active subscription plan and real usage counters.
                  </CardDescription>
                </div>
                <div className="flex items-center gap-2">
                  <Badge variant="primary">{quota.plan_name}</Badge>
                  <Badge variant="neutral">{quota.subscription_status}</Badge>
                </div>
              </CardHeader>
              <CardContent className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                <QuotaProgressBar
                  label="Daily AI requests"
                  used={quota.usage?.ai_daily_requests ?? 0}
                  limit={quota.limits?.ai_daily_requests ?? 0}
                  unit="req"
                />
                <QuotaProgressBar
                  label="Monthly AI requests"
                  used={quota.usage?.ai_monthly_requests ?? 0}
                  limit={quota.limits?.ai_monthly_requests ?? 0}
                  unit="req"
                />
                <QuotaProgressBar
                  label="Monthly AI tokens"
                  used={quota.usage?.ai_monthly_tokens ?? 0}
                  limit={quota.limits?.ai_monthly_tokens ?? 0}
                  unit="tokens"
                />
                <QuotaProgressBar
                  label="Pending scheduled emails"
                  used={quota.usage?.pending_scheduled_emails ?? 0}
                  limit={quota.limits?.scheduled_emails_pending_max ?? 0}
                  unit="queued"
                />
                <QuotaProgressBar
                  label="Active automation rules"
                  used={quota.usage?.active_automation_rules ?? 0}
                  limit={quota.limits?.active_automation_rules_max ?? 0}
                  unit="rules"
                />
                <QuotaProgressBar
                  label="Connected Gmail accounts"
                  used={quota.usage?.connected_gmail_accounts ?? 0}
                  limit={quota.limits?.gmail_accounts_max ?? 0}
                  unit="accounts"
                />
              </CardContent>
            </Card>
          )}

          {/* Email Productivity KPI Grid */}
          {ep && (
            <section aria-labelledby="email-productivity-heading" className="space-y-3">
              <div className="flex items-center gap-2">
                <Mail className="h-4 w-4 text-[var(--color-primary)]" strokeWidth={1.75} aria-hidden="true" />
                <h2 id="email-productivity-heading" className="text-sm font-semibold text-[var(--color-text-primary)]">
                  Email Productivity
                </h2>
              </div>
              <dl className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
                {[
                  { label: 'Emails Generated', value: ep.emails_generated },
                  { label: 'Accepted by Gmail', value: ep.emails_accepted_by_gmail },
                  { label: 'Drafts Created', value: ep.drafts_created },
                  { label: 'Scheduled Emails', value: ep.scheduled_emails },
                  { label: 'Failed Send Attempts', value: ep.failed_sending_attempts },
                  { label: 'Cancelled Scheduled', value: ep.cancelled_scheduled_emails },
                  { label: 'Follow-ups Created', value: fup?.created ?? 0 },
                  { label: 'Follow-ups Completed', value: fup?.completed ?? 0 },
                  { label: 'Overdue Follow-ups', value: fup?.overdue_current ?? 0 },
                  { label: 'Automation Executions', value: auto?.total_executions ?? 0 },
                ].map((metric) => (
                  <div
                    key={metric.label}
                    className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] p-4"
                  >
                    <dt className="text-xs text-[var(--color-text-muted)]">{metric.label}</dt>
                    <dd className="mt-1 text-2xl font-semibold tabular-nums text-[var(--color-text-primary)]">
                      {Number(metric.value ?? 0).toLocaleString()}
                    </dd>
                  </div>
                ))}
              </dl>
            </section>
          )}

          {/* AI Usage Summary */}
          {ai && (
            <section aria-labelledby="ai-usage-heading" className="space-y-3">
              <div className="flex items-center gap-2">
                <Bot className="h-4 w-4 text-[var(--color-primary)]" strokeWidth={1.75} aria-hidden="true" />
                <h2 id="ai-usage-heading" className="text-sm font-semibold text-[var(--color-text-primary)]">
                  AI Usage & Reliability
                </h2>
              </div>
              <dl className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                <div className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] p-4">
                  <dt className="text-xs text-[var(--color-text-muted)]">Total AI Requests</dt>
                  <dd className="mt-1 text-2xl font-semibold tabular-nums text-[var(--color-text-primary)]">
                    {Number(ai.ai_requests ?? 0).toLocaleString()}
                  </dd>
                </div>
                <div className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] p-4">
                  <dt className="text-xs text-[var(--color-text-muted)]">Successful AI Requests</dt>
                  <dd className="mt-1 text-2xl font-semibold tabular-nums text-[var(--color-text-primary)]">
                    {Number(ai.successful_requests ?? 0).toLocaleString()}
                  </dd>
                </div>
                <div className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] p-4">
                  <dt className="text-xs text-[var(--color-text-muted)]">Failed AI Requests</dt>
                  <dd className="mt-1 text-2xl font-semibold tabular-nums text-[var(--color-text-primary)]">
                    {Number(ai.failed_requests ?? 0).toLocaleString()}
                  </dd>
                </div>
                <div className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] p-4">
                  <dt className="text-xs text-[var(--color-text-muted)]">Reported Tokens</dt>
                  <dd className="mt-1 text-2xl font-semibold tabular-nums text-[var(--color-text-primary)]">
                    {ai.total_tokens !== null && ai.total_tokens !== undefined
                      ? Number(ai.total_tokens).toLocaleString()
                      : 'Not reported'}
                  </dd>
                </div>
              </dl>
            </section>
          )}

          {/* Visualizations Row */}
          <div className="grid gap-5 lg:grid-cols-3">
            <Card className="lg:col-span-2">
              <CardHeader>
                <CardTitle as="h2">Activity Over Time</CardTitle>
                <CardDescription>
                  Daily counts aligned to your {overview.date_range?.timezone || userTimezone} calendar boundaries.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <ActivityLineChart
                  data={dailySeries}
                  ariaLabel="Daily AI requests, emails generated, and emails accepted by Gmail"
                />
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle as="h2">Most-Used AI Tools</CardTitle>
                <CardDescription>Breakdown across Phases 9–18 AI features.</CardDescription>
              </CardHeader>
              <CardContent>
                <FeatureBarChart
                  items={aiByFeature}
                  emptyText="No AI requests recorded during this reporting period."
                  valueLabel="reqs"
                />
              </CardContent>
            </Card>
          </div>

          {/* Status Breakdown + Documented Rates */}
          <div className="grid gap-5 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle as="h2">Scheduled & Automation Status Breakdown</CardTitle>
                <CardDescription>
                  Observed outcomes from Phase 18 scheduling and automation logs.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <StatusDonutChart
                  centerLabel="Jobs"
                  emptyText="No scheduled emails or automation runs in this period."
                  segments={[
                    { key: 'sched_sent', label: 'Scheduled Sent', value: ep?.scheduled_sent ?? 0, color: '#10b981' },
                    { key: 'sched_pending', label: 'Scheduled Pending', value: ep?.scheduled_pending ?? 0, color: '#0ea5e9' },
                    { key: 'sched_failed', label: 'Scheduled Failed', value: ep?.scheduled_failed ?? 0, color: '#ef4444' },
                    { key: 'auto_ok', label: 'Automation Succeeded', value: auto?.succeeded ?? 0, color: '#8b5cf6' },
                    { key: 'auto_fail', label: 'Automation Failed', value: auto?.failed ?? 0, color: '#f59e0b' },
                  ]}
                />
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle as="h2">Productivity Insights & Formulas</CardTitle>
                <CardDescription>
                  Every rate below displays N/A when its denominator is zero.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-3">
                {[
                  {
                    icon: CheckCircle2,
                    label: 'Follow-up completion rate',
                    value: formatRate(rates?.followup_completion_rate),
                    formula: overview.definitions?.followup_completion_rate,
                  },
                  {
                    icon: CalendarClock,
                    label: 'Scheduled email success rate',
                    value: formatRate(rates?.scheduled_email_success_rate),
                    formula: overview.definitions?.scheduled_email_success_rate,
                  },
                  {
                    icon: Mail,
                    label: 'Gmail send acceptance rate',
                    value: formatRate(rates?.gmail_send_acceptance_rate),
                    formula: overview.definitions?.gmail_send_acceptance_rate,
                  },
                  {
                    icon: Workflow,
                    label: 'Automation execution success rate',
                    value: formatRate(rates?.automation_success_rate),
                    formula: overview.definitions?.automation_success_rate,
                  },
                  {
                    icon: Bot,
                    label: 'AI request success rate',
                    value: formatRate(rates?.ai_request_success_rate),
                    formula: overview.definitions?.ai_request_success_rate,
                  },
                ].map((item) => {
                  const Icon = item.icon;
                  return (
                    <div
                      key={item.label}
                      className="rounded-[var(--radius-sm)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-3"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="inline-flex items-center gap-1.5 text-xs font-medium text-[var(--color-text-primary)]">
                          <Icon className="h-3.5 w-3.5 text-[var(--color-text-muted)]" strokeWidth={1.75} aria-hidden="true" />
                          {item.label}
                        </span>
                        <span className="text-sm font-semibold tabular-nums text-[var(--color-text-primary)]">
                          {item.value}
                        </span>
                      </div>
                      {item.formula && (
                        <p className="mt-1 text-[11px] text-[var(--color-text-muted)]">
                          {item.formula}
                        </p>
                      )}
                    </div>
                  );
                })}
              </CardContent>
            </Card>
          </div>

          {/* Honest Measurement Disclosures */}
          {overview.disclosures && (
            <div className="flex items-start gap-2.5 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-3.5 text-xs leading-relaxed text-[var(--color-text-secondary)]">
              <Info className="mt-0.5 h-4 w-4 shrink-0 text-[var(--color-text-muted)]" strokeWidth={1.75} aria-hidden="true" />
              <div className="space-y-1">
                {overview.disclosures.email && <p>{overview.disclosures.email}</p>}
                {overview.disclosures.ai && <p>{overview.disclosures.ai}</p>}
              </div>
            </div>
          )}
        </>
      )}

      {/* Preserved Phase 06/07 Verified Account Activity Card */}
      {readiness && (
        <Card>
          <CardHeader>
            <CardTitle as="h2">Verified account activity (last 7 days)</CardTitle>
            <CardDescription>
              Live counts computed directly from your PostgreSQL account audit log and profile
              state.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-5">
            <dl className="grid gap-4 sm:grid-cols-3">
              <div className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-4">
                <dt className="text-xs text-[var(--color-text-muted)]">Profile completion</dt>
                <dd className="mt-1 text-2xl font-semibold tabular-nums text-[var(--color-text-primary)]">
                  {readiness.profile_completion_percentage ?? 0}%
                </dd>
              </div>
              <div className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-4">
                <dt className="text-xs text-[var(--color-text-muted)]">Account events (7d)</dt>
                <dd className="mt-1 text-2xl font-semibold tabular-nums text-[var(--color-text-primary)]">
                  {readiness.account_events_last_7_days ?? 0}
                </dd>
              </div>
              <div className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-4">
                <dt className="text-xs text-[var(--color-text-muted)]">Notification channels</dt>
                <dd className="mt-1 text-2xl font-semibold tabular-nums text-[var(--color-text-primary)]">
                  {readiness.enabled_notification_channels ?? 0} /{' '}
                  {readiness.total_notification_channels ?? 0}
                </dd>
              </div>
            </dl>

            {dailyAuditActivity.length > 0 && (
              <div>
                <p className="mb-2.5 text-xs font-medium text-[var(--color-text-muted)]">
                  Daily verified audit events
                </p>
                <div className="grid grid-cols-7 gap-2">
                  {dailyAuditActivity.map((day) => {
                    const ratio = Math.round(((day.events || 0) / maxAuditEvents) * 100);
                    const shortDate = day.date ? day.date.slice(5) : '';
                    return (
                      <div key={day.date} className="flex flex-col items-center gap-1.5">
                        <div className="flex h-20 w-full items-end rounded-[var(--radius-sm)] bg-[var(--color-surface-subtle)] p-1">
                          <div
                            className="w-full rounded-[2px] bg-[var(--color-primary)] transition-all"
                            style={{
                              height: day.events > 0 ? `${Math.max(12, ratio)}%` : '2px',
                              opacity: day.events > 0 ? 1 : 0.25,
                            }}
                          />
                        </div>
                        <span className="text-[11px] font-medium tabular-nums text-[var(--color-text-primary)]">
                          {day.events}
                        </span>
                        <span className="font-code text-[10px] text-[var(--color-text-muted)]">
                          {shortDate}
                        </span>
                      </div>
                    );
                  })}
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
