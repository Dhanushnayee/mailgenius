import PageContainer from '@/components/layout/PageContainer';
import { Skeleton } from '@/components/ui';

/**
 * Layout-matched Suspense fallback while lazy-loaded route modules resolve.
 */
export default function PageLoader({ label = 'Loading page' }) {
  return (
    <PageContainer size="default">
      <div className="space-y-6" role="status" aria-label={label}>
        <div className="space-y-2 border-b border-[var(--color-border)] pb-5">
          <Skeleton className="h-3.5 w-32" />
          <Skeleton className="h-7 w-64" />
          <Skeleton className="h-4 w-96 max-w-full" />
        </div>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <Skeleton className="h-28 w-full" rounded="lg" />
          <Skeleton className="h-28 w-full" rounded="lg" />
          <Skeleton className="h-28 w-full" rounded="lg" />
        </div>
        <Skeleton className="h-56 w-full" rounded="lg" />
        <span className="sr-only">{label}</span>
      </div>
    </PageContainer>
  );
}
