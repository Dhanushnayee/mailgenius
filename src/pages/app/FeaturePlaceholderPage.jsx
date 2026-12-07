import { useLocation } from 'react-router-dom';
import { ArrowLeft, Calendar, Layers } from 'lucide-react';
import { APP_ROUTE_BY_PATH } from '@/app/navigation';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import PageContainer from '@/components/layout/PageContainer';
import PageHeader from '@/components/layout/PageHeader';
import { Badge, Button, Card, Divider, EmptyState } from '@/components/ui';

/**
 * Consistent lightweight placeholder page for planned /app/* routes.
 * Clearly communicates future roadmap phase without fabricating backend behavior.
 */
export default function FeaturePlaceholderPage({ routePath = '' }) {
  const location = useLocation();
  const resolvedPath = routePath || location.pathname;
  const meta = APP_ROUTE_BY_PATH[resolvedPath];

  const title = meta?.label || 'Planned module';
  const groupLabel = meta?.groupLabel || 'Workspace';
  const description =
    meta?.description || 'This route is registered and reserved for a future roadmap phase.';
  const plannedPhase = meta?.plannedPhase || 'Upcoming phase';
  const Icon = meta?.icon || Layers;

  useDocumentTitle(title);

  return (
    <PageContainer size="default">
      <PageHeader
        breadcrumbs={[{ label: groupLabel }, { label: title }]}
        title={title}
        description={description}
        meta={
          <Badge variant="neutral" icon={<Calendar className="h-3 w-3" strokeWidth={1.75} />}>
            Planned · {plannedPhase}
          </Badge>
        }
        actions={
          <Button
            to="/app/dashboard"
            variant="outline"
            size="sm"
            leftIcon={<ArrowLeft className="h-3.5 w-3.5" strokeWidth={1.75} />}
          >
            Back to Dashboard
          </Button>
        }
      />

      <Card>
        <EmptyState
          icon={Icon}
          title={`${title} is not implemented yet`}
          description={`Only the application shell and route structure are live in Phase 04. Full ${title.toLowerCase()} workflows and backend endpoints are scheduled for ${plannedPhase}.`}
          action={
            <Button to="/roadmap" variant="outline" size="sm">
              View 20-phase roadmap
            </Button>
          }
          secondaryAction={
            <Button to="/app/settings" variant="ghost" size="sm">
              Open display settings
            </Button>
          }
        />

        {meta?.capabilities && meta.capabilities.length > 0 && (
          <>
            <Divider />
            <div className="grid gap-5 px-6 py-5 md:grid-cols-12">
              <div className="space-y-1 md:col-span-4">
                <h2 className="text-[13px] font-semibold text-[var(--color-text-primary)]">
                  Planned scope
                </h2>
                {meta.layoutPattern && (
                  <p className="text-xs text-[var(--color-text-muted)]">
                    Target pattern: {meta.layoutPattern}
                  </p>
                )}
                <p className="font-code text-xs text-[var(--color-text-muted)]">{resolvedPath}</p>
              </div>
              <ul className="space-y-2 text-[13px] text-[var(--color-text-secondary)] md:col-span-8">
                {meta.capabilities.map((capability) => (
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
    </PageContainer>
  );
}
