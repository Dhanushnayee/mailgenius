import { Clock } from 'lucide-react';
import {
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  EmptyState,
  ErrorState,
  Skeleton,
} from '@/components/ui';
import { cn } from '@/utils/cn';

const ACTIVITY_FILTERS = [
  { id: 'all', label: 'All' },
  { id: 'account', label: 'Account' },
  { id: 'email_created', label: 'Emails' },
  { id: 'draft_updated', label: 'Drafts' },
  { id: 'ai_generation', label: 'AI' },
  { id: 'template_created', label: 'Templates' },
  { id: 'gmail_connected', label: 'Gmail' },
  { id: 'email_sent', label: 'Sent' },
];

function formatActivityTimestamp(isoString) {
  if (!isoString) {
    return '';
  }
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) {
    return '';
  }
  return new Intl.DateTimeFormat('en-US', {
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  }).format(date);
}

/**
 * Dashboard Recent Activity section backed by GET /api/v1/dashboard/activity/.
 * Displays real persisted user audit events and honest empty states for future categories.
 */
export default function RecentActivity({
  activityData,
  selectedCategory,
  onCategoryChange,
  loading,
  error,
  onRetry,
}) {
  const items = activityData?.items || [];
  const notice = activityData?.notice || '';

  return (
    <Card className="flex h-full flex-col">
      <CardHeader>
        <CardTitle as="h2">Recent activity</CardTitle>
        <CardDescription>
          Real account events recorded in PostgreSQL. Email, AI, template, and Gmail events appear
          as those modules launch.
        </CardDescription>
      </CardHeader>

      <CardContent className="flex min-h-0 flex-1 flex-col">
        {/* Category filter bar */}
        <div
          role="tablist"
          aria-label="Recent activity category filter"
          className="mb-4 flex items-center gap-1 overflow-x-auto rounded-[var(--radius-md)] bg-[var(--color-surface-subtle)] p-1"
        >
          {ACTIVITY_FILTERS.map((filter) => {
            const active = selectedCategory === filter.id;
            return (
              <button
                key={filter.id}
                type="button"
                role="tab"
                aria-selected={active}
                onClick={() => onCategoryChange(filter.id)}
                className={cn(
                  'shrink-0 rounded-[var(--radius-sm)] px-2.5 py-1.5 text-xs font-medium whitespace-nowrap transition-colors',
                  active
                    ? 'bg-[var(--color-surface)] text-[var(--color-text-primary)] shadow-[var(--shadow-xs)]'
                    : 'text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)]',
                )}
              >
                {filter.label}
              </button>
            );
          })}
        </div>

        {error ? (
          <ErrorState
            title="Unable to load recent activity"
            description={error}
            onRetry={onRetry}
          />
        ) : loading ? (
          <div className="space-y-3 py-2">
            {Array.from({ length: 4 }).map((_, idx) => (
              <div key={idx} className="flex items-center justify-between gap-4 py-2">
                <div className="flex-1 space-y-1.5">
                  <Skeleton className="h-4 w-44" />
                  <Skeleton className="h-3 w-64" />
                </div>
                <Skeleton className="h-3.5 w-20" />
              </div>
            ))}
          </div>
        ) : items.length === 0 ? (
          <EmptyState
            compact
            icon={Clock}
            title={
              selectedCategory === 'all'
                ? 'No recent activity recorded yet'
                : 'No activity in this category yet'
            }
            description={
              notice ||
              'Update your profile, customize writing preferences, or explore workspace settings to record verified activity.'
            }
            action={
              <Button to="/app/profile" variant="outline" size="sm">
                Update Profile
              </Button>
            }
            secondaryAction={
              <Button to="/app/preferences" variant="ghost" size="sm">
                Preferences
              </Button>
            }
          />
        ) : (
          <ol className="divide-y divide-[var(--color-border)]">
            {items.map((item) => (
              <li
                key={item.id}
                className="flex flex-col gap-1 py-3 first:pt-1 last:pb-0 sm:flex-row sm:items-start sm:justify-between sm:gap-4"
              >
                <div className="min-w-0 flex-1">
                  <p className="text-[13px] font-medium text-[var(--color-text-primary)]">
                    {item.title}
                  </p>
                  <p className="mt-0.5 text-xs leading-relaxed text-[var(--color-text-secondary)]">
                    {item.description}
                  </p>
                </div>
                <div className="flex shrink-0 items-center gap-2 text-xs text-[var(--color-text-muted)] sm:flex-col sm:items-end sm:gap-0.5">
                  <span className="capitalize">{item.category}</span>
                  <time
                    dateTime={item.created_at}
                    className="font-code text-[11px] tabular-nums"
                  >
                    {formatActivityTimestamp(item.created_at)}
                  </time>
                </div>
              </li>
            ))}
          </ol>
        )}
      </CardContent>
    </Card>
  );
}
