import { Link } from 'react-router-dom';
import { CheckCircle2, Circle } from 'lucide-react';
import {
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

/**
 * Dashboard Getting Started checklist backed by GET /api/v1/dashboard/getting-started/.
 * Tracks real completion status from PostgreSQL and shows honest roadmap states for upcoming steps.
 */
export default function GettingStartedCard({ gettingStarted, loading, error, onRetry }) {
  const steps = gettingStarted?.steps || [];
  const completedCount = gettingStarted?.completed_count ?? 0;
  const totalCount = gettingStarted?.total_count || steps.length || 6;

  return (
    <Card className="flex h-full flex-col">
      <CardHeader>
        <CardTitle as="h2">Getting started</CardTitle>
        <CardDescription>
          Setup checklist tracked against your real account state and upcoming modules.
        </CardDescription>
      </CardHeader>

      <CardContent className="flex-1 space-y-3">
        {error ? (
          <ErrorState
            title="Unable to load getting started checklist"
            description={error}
            onRetry={onRetry}
          />
        ) : loading ? (
          <div className="space-y-3">
            <Skeleton className="h-4 w-full" />
            <Skeleton className="h-12 w-full" />
            <Skeleton className="h-12 w-full" />
            <Skeleton className="h-12 w-full" />
          </div>
        ) : (
          <>
            <Progress
              value={completedCount}
              max={totalCount}
              label="Workspace setup progress"
              valueText={`${completedCount} of ${totalCount} completed`}
              tone="primary"
            />

            <Divider className="my-3" />

            <ol className="divide-y divide-[var(--color-border)]">
              {steps.map((step) => (
                <li
                  key={step.id}
                  className="flex items-start justify-between gap-3 py-3 first:pt-1 last:pb-0"
                >
                  <div className="flex min-w-0 flex-1 items-start gap-2.5">
                    {step.completed ? (
                      <CheckCircle2
                        className="mt-0.5 h-4 w-4 shrink-0 text-[var(--color-success)]"
                        strokeWidth={2}
                        aria-hidden="true"
                      />
                    ) : (
                      <Circle
                        className="mt-0.5 h-4 w-4 shrink-0 text-[var(--color-border-strong)]"
                        strokeWidth={1.75}
                        aria-hidden="true"
                      />
                    )}
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-1.5 text-xs text-[var(--color-text-muted)]">
                        <span className="font-code font-medium tabular-nums">
                          0{step.step_number}
                        </span>
                        <span aria-hidden="true">·</span>
                        <span>
                          {step.completed
                            ? 'Completed'
                            : step.available
                              ? 'Ready now'
                              : step.planned_phase}
                        </span>
                      </div>
                      <p className="mt-0.5 text-[13px] font-medium text-[var(--color-text-primary)]">
                        {step.title}
                      </p>
                      <p className="mt-0.5 text-xs leading-relaxed text-[var(--color-text-secondary)]">
                        {step.description}
                      </p>
                    </div>
                  </div>
                  <Link
                    to={step.route}
                    className="mt-1 shrink-0 text-xs font-medium whitespace-nowrap text-[var(--color-primary-soft-text)] hover:underline"
                  >
                    {step.cta_label}
                  </Link>
                </li>
              ))}
            </ol>
          </>
        )}
      </CardContent>
    </Card>
  );
}
