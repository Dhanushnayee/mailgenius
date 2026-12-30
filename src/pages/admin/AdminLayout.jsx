import { Link, Outlet } from 'react-router-dom';
import { ArrowLeft, Shield } from 'lucide-react';
import { useAuth } from '@/hooks/useAuth';
import { Badge, BrandMark } from '@/components/ui';

/**
 * Dedicated Admin Console shell (/admin) separate from the standard user workspace.
 * Protected by <ProtectedRoute allowedRoles={['admin']}> AND independent backend IsPlatformAdmin RBAC.
 */
export default function AdminLayout() {
  const { user } = useAuth();

  return (
    <div className="min-h-dvh bg-[var(--color-background)] text-[var(--color-text-primary)]">
      <header className="sticky top-0 z-20 border-b border-[var(--color-border)] bg-[var(--color-surface)]">
        <div className="mx-auto flex h-14 w-full min-w-0 max-w-[var(--container-wide)] items-center justify-between gap-4 px-[var(--page-padding-x)]">
          <div className="flex items-center gap-3">
            <Link to="/admin" className="inline-flex items-center gap-2 font-semibold">
              <BrandMark size="sm" />
              <span className="text-sm font-semibold">MailGenius Admin</span>
            </Link>
            <Badge variant="primary">
              <span className="inline-flex items-center gap-1">
                <Shield className="h-3 w-3" aria-hidden="true" />
                Platform Admin
              </span>
            </Badge>
          </div>

          <div className="flex items-center gap-3">
            {user?.email && (
              <span className="hidden text-xs text-[var(--color-text-muted)] sm:inline">
                {user.email}
              </span>
            )}
            <Link
              to="/app/dashboard"
              className="inline-flex items-center gap-1.5 rounded-[var(--radius-sm)] border border-[var(--color-border)] px-2.5 py-1.5 text-xs font-medium text-[var(--color-text-secondary)] transition-colors hover:bg-[var(--color-surface-hover)] hover:text-[var(--color-text-primary)]"
            >
              <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Back to Workspace</span>
            </Link>
          </div>
        </div>
      </header>

      <main
        id="main-content"
        className="mg-page-padding mx-auto w-full min-w-0 max-w-[var(--container-wide)]"
      >
        <Outlet />
      </main>
    </div>
  );
}
