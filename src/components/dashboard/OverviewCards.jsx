import { Link } from 'react-router-dom';
import {
  ArrowUpRight,
  CalendarClock,
  FileEdit,
  FileText,
  Mail,
  PenLine,
  Send,
} from 'lucide-react';
import SectionHeader from '@/components/layout/SectionHeader';
import { Card, ErrorState, Skeleton } from '@/components/ui';

const METRIC_ICONS = {
  total_emails_created: FileEdit,
  emails_sent: Send,
  draft_emails: FileText,
  ai_generations: PenLine,
  scheduled_emails: CalendarClock,
  connected_gmail_accounts: Mail,
};

const FALLBACK_METRICS = [
  {
    key: 'total_emails_created',
    label: 'Total Emails Created',
    value: null,
    available: false,
    status_label: 'Available in Phase 08',
    route: '/app/email/compose',
  },
  {
    key: 'emails_sent',
    label: 'Emails Sent',
    value: null,
    available: false,
    status_label: 'Available in Phase 16',
    route: '/app/email/sent',
  },
  {
    key: 'draft_emails',
    label: 'Draft Emails',
    value: null,
    available: false,
    status_label: 'Available in Phase 08',
    route: '/app/email/drafts',
  },
  {
    key: 'ai_generations',
    label: 'AI Generations',
    value: null,
    available: false,
    status_label: 'Available in Phase 09',
    route: '/app/ai/generate',
  },
  {
    key: 'scheduled_emails',
    label: 'Scheduled Emails',
    value: null,
    available: false,
    status_label: 'Available in Phase 18',
    route: '/app/email/scheduled',
  },
  {
    key: 'connected_gmail_accounts',
    label: 'Connected Gmail Accounts',
    value: 0,
    available: false,
    status_label: 'OAuth in Phase 14',
    route: '/app/integrations/gmail',
  },
];

/**
 * Six-card Dashboard Overview Statistics strip backed by GET /api/v1/dashboard/overview/.
 * Displays real database counts when available and honest unavailable states otherwise.
 */
export default function OverviewCards({ metrics, loading, error, onRetry }) {
  const displayMetrics = Array.isArray(metrics) && metrics.length > 0 ? metrics : FALLBACK_METRICS;

  return (
    <section aria-labelledby="overview-metrics-heading">
      <SectionHeader
        headingId="overview-metrics-heading"
        title="Overview statistics"
        description="Live backend metrics for your account. Future email and AI counters remain unpopulated until their modules connect."
      />

      {error ? (
        <Card padding="md">
          <ErrorState
            title="Unable to load overview statistics"
            description={error}
            onRetry={onRetry}
          />
        </Card>
      ) : loading ? (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 6 }).map((_, idx) => (
            <Card key={idx} padding="md">
              <Skeleton className="h-4 w-32" />
              <Skeleton className="mt-3 h-8 w-20" />
              <Skeleton className="mt-2 h-3.5 w-28" />
            </Card>
          ))}
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {displayMetrics.map((metric) => {
            const Icon = METRIC_ICONS[metric.key] || FileText;
            const formattedValue =
              metric.available && typeof metric.value === 'number'
                ? metric.value.toLocaleString()
                : typeof metric.value === 'number' && metric.key === 'connected_gmail_accounts'
                  ? String(metric.value)
                  : '—';

            return (
              <Link
                key={metric.key}
                to={metric.route || '/app/dashboard'}
                className="group block min-w-0 rounded-[var(--radius-lg)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--color-focus-ring)]"
              >
                <Card variant="interactive" padding="md" className="h-full">
                  <div className="flex items-start justify-between gap-3">
                    <span className="text-[13px] font-medium text-[var(--color-text-secondary)]">
                      {metric.label}
                    </span>
                    <Icon
                      className="h-4 w-4 shrink-0 text-[var(--color-text-muted)] transition-colors group-hover:text-[var(--color-primary-soft-text)]"
                      strokeWidth={1.75}
                      aria-hidden="true"
                    />
                  </div>

                  <p className="font-display mt-2.5 text-[28px] leading-tight font-semibold tracking-tight text-[var(--color-text-primary)] tabular-nums">
                    {formattedValue}
                  </p>

                  <div className="mt-2 flex items-center justify-between gap-2 text-xs text-[var(--color-text-muted)]">
                    <span className="truncate">
                      {metric.available
                        ? 'Synced from database'
                        : `Not connected · ${metric.status_label || metric.planned_phase}`}
                    </span>
                    <ArrowUpRight
                      className="h-3.5 w-3.5 shrink-0 opacity-60 transition-transform duration-[var(--duration-fast)] group-hover:translate-x-0.5 group-hover:-translate-y-0.5 group-hover:opacity-100"
                      aria-hidden="true"
                    />
                  </div>
                </Card>
              </Link>
            );
          })}
        </div>
      )}
    </section>
  );
}
