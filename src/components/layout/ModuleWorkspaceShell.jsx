import { ArrowLeft } from 'lucide-react';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import PageContainer from '@/components/layout/PageContainer';
import PageHeader from '@/components/layout/PageHeader';
import { Button, Card, Divider, EmptyState, ErrorState, Skeleton } from '@/components/ui';

/**
 * Shared layout architecture for major MailGenius AI workspace modules.
 * Guarantees consistent title, description, breadcrumbs, loading/empty/error states,
 * contextual navigation actions, and honest future-phase integration points.
 */
export default function ModuleWorkspaceShell({
  title,
  description,
  breadcrumbs,
  plannedPhase,
  icon: Icon,
  routePath,
  layoutPattern = '',
  capabilities = [],
  actions = null,
  loading = false,
  error = '',
  onRetry = null,
  emptyTitle = '',
  emptyDescription = '',
  emptyAction = null,
  secondaryAction = null,
  children = null,
  size = 'wide',
}) {
  useDocumentTitle(title);

  return (
    <PageContainer size={size}>
      <PageHeader
        breadcrumbs={breadcrumbs}
        title={title}
        description={description}
        meta={
          plannedPhase ? (
            <div className="flex flex-wrap items-center gap-2 text-xs text-[var(--color-text-muted)]">
              <span>Integration point</span>
              <span aria-hidden="true">·</span>
              <span>Scheduled for {plannedPhase}</span>
              {routePath && (
                <>
                  <span aria-hidden="true">·</span>
                  <span className="font-code">{routePath}</span>
                </>
              )}
            </div>
          ) : null
        }
        actions={
          actions || (
            <Button
              to="/app/dashboard"
              variant="outline"
              size="sm"
              leftIcon={<ArrowLeft className="h-3.5 w-3.5" strokeWidth={1.75} />}
            >
              Dashboard
            </Button>
          )
        }
      />

      {error ? (
        <Card padding="lg">
          <ErrorState title={`Unable to load ${title}`} description={error} onRetry={onRetry} />
        </Card>
      ) : loading ? (
        <div className="space-y-4">
          <Skeleton className="h-32 w-full" />
          <Skeleton className="h-56 w-full" />
        </div>
      ) : (
        <div className="space-y-6">
          {children}

          {emptyTitle && (
            <Card>
              <EmptyState
                icon={Icon}
                title={emptyTitle}
                description={emptyDescription}
                action={
                  emptyAction || (
                    <Button to="/roadmap" variant="outline" size="sm">
                      View Roadmap
                    </Button>
                  )
                }
                secondaryAction={
                  secondaryAction || (
                    <Button to="/app/preferences" variant="ghost" size="sm">
                      Configure Preferences
                    </Button>
                  )
                }
              />

              {capabilities.length > 0 && (
                <>
                  <Divider />
                  <div className="grid gap-5 px-6 py-5 md:grid-cols-12">
                    <div className="space-y-1 md:col-span-4">
                      <h2 className="text-[13px] font-semibold text-[var(--color-text-primary)]">
                        Prepared module scope
                      </h2>
                      {layoutPattern && (
                        <p className="text-xs text-[var(--color-text-muted)]">
                          Target workspace: {layoutPattern}
                        </p>
                      )}
                      {plannedPhase && (
                        <p className="text-xs text-[var(--color-text-muted)]">
                          Delivery target: {plannedPhase}
                        </p>
                      )}
                    </div>
                    <ul className="space-y-2 text-[13px] text-[var(--color-text-secondary)] md:col-span-8">
                      {capabilities.map((capability) => (
                        <li key={capability} className="flex items-baseline gap-2.5">
                          <span
                            aria-hidden="true"
                            className="inline-block h-1.5 w-1.5 shrink-0 translate-y-[-1px] rounded-full bg-[var(--color-border-strong)]"
                          />
                          <span>{capability}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                </>
              )}
            </Card>
          )}
        </div>
      )}
    </PageContainer>
  );
}
