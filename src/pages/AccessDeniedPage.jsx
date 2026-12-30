import { ArrowLeft, ShieldAlert } from 'lucide-react';
import { useAuth } from '@/hooks/useAuth';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import PageContainer from '@/components/layout/PageContainer';
import { Button, Card, CardContent } from '@/components/ui';

/**
 * Standardized 403 Access Denied view rendered when a user lacks required RBAC permissions.
 */
export default function AccessDeniedPage({ requiredRoles = [] }) {
  useDocumentTitle('Access denied');
  const { user } = useAuth();

  return (
    <PageContainer size="narrow" className="py-12">
      <Card padding="lg">
        <CardContent className="flex flex-col items-center py-6 text-center">
          <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-full border border-[var(--color-border)] bg-[var(--color-surface-subtle)] text-[var(--color-danger)]">
            <ShieldAlert className="h-5 w-5" strokeWidth={1.75} aria-hidden="true" />
          </div>
          <p className="font-code text-xs font-medium uppercase tracking-wider text-[var(--color-text-muted)]">
            403 · Access Restricted
          </p>
          <h1 className="mt-1.5 text-xl font-semibold tracking-tight text-[var(--color-text-primary)]">
            You do not have permission to view this page
          </h1>
          <p className="mt-2 max-w-md text-[13px] leading-relaxed text-[var(--color-text-secondary)]">
            This workspace route requires elevated account privileges. Your current role is{' '}
            <strong className="font-medium text-[var(--color-text-primary)]">
              {user?.role || 'user'}
            </strong>
            {requiredRoles.length > 0 ? ` (required: ${requiredRoles.join(', ')})` : ''}.
          </p>
          <div className="mt-6 flex flex-wrap items-center justify-center gap-2.5">
            <Button
              to="/app/dashboard"
              size="sm"
              leftIcon={<ArrowLeft className="h-3.5 w-3.5" strokeWidth={1.75} />}
            >
              Return to Dashboard
            </Button>
            <Button to="/app/help" variant="outline" size="sm">
              Help &amp; Support
            </Button>
          </div>
        </CardContent>
      </Card>
    </PageContainer>
  );
}
