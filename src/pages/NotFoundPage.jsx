import { useLocation } from 'react-router-dom';
import { ArrowLeft, Compass } from 'lucide-react';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import PageContainer from '@/components/layout/PageContainer';
import { Button, Card } from '@/components/ui';

export default function NotFoundPage() {
  useDocumentTitle('Page not found');
  const { pathname } = useLocation();
  const inWorkspace = pathname.startsWith('/app');

  return (
    <PageContainer size="prose" className="py-16 sm:py-24">
      <Card padding="lg" className="mx-auto max-w-lg text-center">
        <span
          aria-hidden="true"
          className="mx-auto mb-4 inline-flex h-12 w-12 items-center justify-center rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] text-[var(--color-text-muted)]"
        >
          <Compass className="h-5 w-5" strokeWidth={1.75} />
        </span>

        <p className="font-code text-xs font-semibold text-[var(--color-primary-soft-text)]">
          Error 404
        </p>
        <h1 className="text-page-title mt-1.5 text-[var(--color-text-primary)]">Page not found</h1>
        <p className="mt-2 text-sm leading-relaxed text-[var(--color-text-secondary)]">
          The route{' '}
          <code className="font-code rounded-[4px] bg-[var(--color-surface-subtle)] px-1.5 py-0.5 text-xs text-[var(--color-text-primary)]">
            {pathname}
          </code>{' '}
          does not exist in the current MailGenius AI router.
        </p>

        <div className="mt-6 flex flex-wrap items-center justify-center gap-2.5">
          {inWorkspace ? (
            <>
              <Button
                to="/app/dashboard"
                leftIcon={<ArrowLeft className="h-4 w-4" strokeWidth={1.75} />}
              >
                Return to Dashboard
              </Button>
              <Button to="/" variant="outline">
                Public home
              </Button>
            </>
          ) : (
            <>
              <Button to="/" leftIcon={<ArrowLeft className="h-4 w-4" strokeWidth={1.75} />}>
                Return home
              </Button>
              <Button to="/app/dashboard" variant="outline">
                Open Workspace
              </Button>
            </>
          )}
        </div>
      </Card>
    </PageContainer>
  );
}
