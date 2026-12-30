import { Activity, ChevronLeft, ChevronRight, RefreshCw } from 'lucide-react';
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  EmptyState,
  Progress,
  Skeleton,
} from '@/components/ui';
import AIErrorMessage from '@/components/ai/AIErrorMessage';

function formatNumberOrUnavailable(value) {
  if (value === null || value === undefined) return 'Unavailable';
  return Number(value).toLocaleString();
}

function formatFeatureLabel(feature) {
  if (!feature) return 'Core';
  return String(feature)
    .replace(/_/g, ' ')
    .replace(/\b\w/g, (ch) => ch.toUpperCase());
}

function getRequestStatusVariant(status) {
  if (status === 'succeeded') return 'success';
  if (status === 'rate_limited' || status === 'quota_exceeded') return 'warning';
  if (status === 'pending') return 'info';
  return 'error';
}

function formatTimestamp(isoString) {
  if (!isoString) return '—';
  const parsed = new Date(isoString);
  if (Number.isNaN(parsed.getTime())) return isoString;
  return parsed.toLocaleString();
}

/**
 * Displays strictly real caller-owned AI usage counts, quota progress, and recent AI requests.
 * Null provider token metrics are rendered honestly as "Unavailable" rather than fabricated zeros.
 */
export default function AIUsageSummary({
  summary,
  requests = [],
  pagination = null,
  loading = false,
  error = null,
  onRefresh,
  onPageChange,
}) {
  const limits = summary?.limits ?? null;
  const today = summary?.today ?? null;
  const currentMonth = summary?.current_month ?? null;
  const allTime = summary?.all_time ?? null;

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
          <div>
            <CardTitle as="h2">Your AI Usage &amp; Quotas</CardTitle>
            <CardDescription>
              Real database-tracked request counts and provider-reported tokens scoped strictly to
              your account.
            </CardDescription>
          </div>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={onRefresh}
            disabled={loading}
            leftIcon={<RefreshCw className="h-3.5 w-3.5" strokeWidth={1.75} />}
          >
            Refresh Usage
          </Button>
        </CardHeader>

        <CardContent className="space-y-5">
          {loading && !summary && (
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <Skeleton className="h-20 w-full" />
              <Skeleton className="h-20 w-full" />
              <Skeleton className="h-20 w-full" />
              <Skeleton className="h-20 w-full" />
            </div>
          )}

          {error && (
            <AIErrorMessage
              title="Unable to load AI usage metrics"
              error={error}
              onRetry={onRefresh}
            />
          )}

          {summary && (
            <>
              <dl className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
                <div className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-4">
                  <dt className="text-xs text-[var(--color-text-muted)]">Requests Today</dt>
                  <dd className="mt-1.5 text-2xl font-semibold text-[var(--color-text-primary)] tabular-nums">
                    {Number(today?.requests || 0).toLocaleString()}
                  </dd>
                  <p className="mt-0.5 text-xs text-[var(--color-text-muted)]">
                    {Number(today?.successful_requests || 0)} succeeded ·{' '}
                    {Number(today?.failed_requests || 0)} failed
                  </p>
                </div>

                <div className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-4">
                  <dt className="text-xs text-[var(--color-text-muted)]">
                    Requests This Month
                  </dt>
                  <dd className="mt-1.5 text-2xl font-semibold text-[var(--color-text-primary)] tabular-nums">
                    {Number(currentMonth?.requests || 0).toLocaleString()}
                  </dd>
                  <p className="mt-0.5 text-xs text-[var(--color-text-muted)]">
                    Period: {currentMonth?.month || 'Current month'}
                  </p>
                </div>

                <div className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-4">
                  <dt className="text-xs text-[var(--color-text-muted)]">
                    Monthly Tokens Reported
                  </dt>
                  <dd className="mt-1.5 text-2xl font-semibold text-[var(--color-text-primary)] tabular-nums">
                    {formatNumberOrUnavailable(currentMonth?.total_tokens)}
                  </dd>
                  <p className="mt-0.5 text-xs text-[var(--color-text-muted)]">
                    Reported directly by Gemini API
                  </p>
                </div>

                <div className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-4">
                  <dt className="text-xs text-[var(--color-text-muted)]">All-Time AI Requests</dt>
                  <dd className="mt-1.5 text-2xl font-semibold text-[var(--color-text-primary)] tabular-nums">
                    {Number(allTime?.requests || 0).toLocaleString()}
                  </dd>
                  <p className="mt-0.5 text-xs text-[var(--color-text-muted)]">
                    Total tokens: {formatNumberOrUnavailable(allTime?.total_tokens)}
                  </p>
                </div>
              </dl>

              {limits && (
                <div className="grid grid-cols-1 gap-4 border-t border-[var(--color-border)] pt-4 md:grid-cols-2">
                  {limits.daily_request_limit > 0 && (
                    <Progress
                      label="Daily request allowance"
                      value={limits.daily_requests_used || 0}
                      max={limits.daily_request_limit}
                      valueText={`${Number(limits.daily_requests_used || 0).toLocaleString()} / ${Number(limits.daily_request_limit).toLocaleString()}`}
                      tone={
                        (limits.daily_requests_used || 0) >= limits.daily_request_limit
                          ? 'error'
                          : 'primary'
                      }
                    />
                  )}
                  {limits.monthly_token_limit > 0 && (
                    <Progress
                      label="Monthly token allowance"
                      value={limits.monthly_tokens_used || 0}
                      max={limits.monthly_token_limit}
                      valueText={`${formatNumberOrUnavailable(limits.monthly_tokens_used)} / ${Number(limits.monthly_token_limit).toLocaleString()}`}
                      tone={
                        (limits.monthly_tokens_used || 0) >= limits.monthly_token_limit
                          ? 'error'
                          : 'primary'
                      }
                    />
                  )}
                </div>
              )}
            </>
          )}
        </CardContent>
      </Card>

      {/* Recent AI Request Metadata Table */}
      <Card>
        <CardHeader>
          <CardTitle as="h2">Recent AI Requests</CardTitle>
          <CardDescription>
            Audit log of logical AI requests initiated by your account. Raw prompts and email bodies
            are never stored in this table.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {loading && requests.length === 0 ? (
            <div className="space-y-2.5">
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
            </div>
          ) : requests.length === 0 ? (
            <EmptyState
              icon={Activity}
              title="No AI requests recorded yet"
              description="Run a Gemini connection test above to record your first verified AI engine request."
            />
          ) : (
            <div className="space-y-4">
              <div className="overflow-x-auto">
                <table className="w-full border-collapse text-left text-sm">
                  <thead>
                    <tr className="border-b border-[var(--color-border)] text-xs text-[var(--color-text-muted)]">
                      <th className="py-2.5 pr-4 font-medium">Timestamp</th>
                      <th className="py-2.5 pr-4 font-medium">Feature</th>
                      <th className="py-2.5 pr-4 font-medium">Model</th>
                      <th className="py-2.5 pr-4 font-medium">Status</th>
                      <th className="py-2.5 pr-4 font-medium">Tokens</th>
                      <th className="py-2.5 font-medium">Latency</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--color-border)]">
                    {requests.map((item) => (
                      <tr key={item.id} className="text-[var(--color-text-primary)]">
                        <td className="py-2.5 pr-4 text-xs text-[var(--color-text-secondary)] whitespace-nowrap">
                          {formatTimestamp(item.completed_at || item.created_at)}
                        </td>
                        <td className="py-2.5 pr-4 font-medium whitespace-nowrap">
                          {formatFeatureLabel(item.feature)}
                        </td>
                        <td className="py-2.5 pr-4 font-code text-xs text-[var(--color-text-secondary)] whitespace-nowrap">
                          {item.model}
                        </td>
                        <td className="py-2.5 pr-4 whitespace-nowrap">
                          <Badge variant={getRequestStatusVariant(item.request_status)}>
                            {item.request_status.replace(/_/g, ' ')}
                          </Badge>
                        </td>
                        <td className="py-2.5 pr-4 font-code text-xs tabular-nums whitespace-nowrap">
                          {formatNumberOrUnavailable(item.total_token_count)}
                        </td>
                        <td className="py-2.5 font-code text-xs tabular-nums text-[var(--color-text-secondary)] whitespace-nowrap">
                          {item.request_duration_ms !== null && item.request_duration_ms !== undefined
                            ? `${item.request_duration_ms}ms`
                            : '—'}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {pagination && pagination.total_pages > 1 && typeof onPageChange === 'function' && (
                <div className="flex items-center justify-between border-t border-[var(--color-border)] pt-3 text-xs text-[var(--color-text-secondary)]">
                  <span>
                    Page {pagination.page} of {pagination.total_pages} ({pagination.total_items}{' '}
                    total)
                  </span>
                  <div className="flex items-center gap-2">
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      disabled={!pagination.has_previous || loading}
                      onClick={() => onPageChange(pagination.page - 1)}
                      leftIcon={<ChevronLeft className="h-3.5 w-3.5" strokeWidth={1.75} />}
                    >
                      Previous
                    </Button>
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      disabled={!pagination.has_next || loading}
                      onClick={() => onPageChange(pagination.page + 1)}
                      rightIcon={<ChevronRight className="h-3.5 w-3.5" strokeWidth={1.75} />}
                    >
                      Next
                    </Button>
                  </div>
                </div>
              )}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
