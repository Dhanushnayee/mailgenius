import { Navigate, Outlet, useLocation } from 'react-router-dom';
import { useAuth } from '@/hooks/useAuth';
import PageLoader from '@/components/layout/PageLoader';
import AccessDeniedPage from '@/pages/AccessDeniedPage';

const ONBOARDING_PATH = '/app/onboarding';

/**
 * Route guard protecting authenticated workspace routes (/app/*).
 * - Unauthenticated users -> /login
 * - Unverified users -> /verify-email
 * - Newly verified users with onboarding_completed === false -> /app/onboarding (without loops)
 * - Optional RBAC role check -> renders standardized 403 AccessDeniedPage
 *
 * Note: Backend endpoints independently enforce authentication, verification, ownership, and RBAC.
 */
export default function ProtectedRoute({
  children = null,
  requireOnboarding = true,
  allowedRoles = null,
}) {
  const { isLoading, isAuthenticated, isEmailVerified, user } = useAuth();
  const location = useLocation();

  if (isLoading) {
    return (
      <div className="flex min-h-dvh items-center justify-center bg-[var(--color-background)]">
        <PageLoader label="Verifying your session..." />
      </div>
    );
  }

  const intendedPath = `${location.pathname}${location.search || ''}`;

  if (!isAuthenticated) {
    return <Navigate to="/login" replace state={{ from: intendedPath }} />;
  }

  const isSuspendedOrInactive = Boolean(
    user?.is_active === false ||
      user?.account_status === 'suspended' ||
      Boolean(user?.suspended_at),
  );

  if (isSuspendedOrInactive) {
    return (
      <Navigate
        to="/login"
        replace
        state={{
          from: intendedPath,
          suspended: true,
          message: 'Your account is currently suspended or inactive. Please contact support.',
        }}
      />
    );
  }

  if (!isEmailVerified) {
    return (
      <Navigate
        to="/verify-email"
        replace
        state={{ email: user?.email || '', from: intendedPath }}
      />
    );
  }

  const isOnOnboardingRoute = location.pathname === ONBOARDING_PATH;
  const needsOnboarding = user?.onboarding_completed === false;

  if (requireOnboarding && needsOnboarding && !isOnOnboardingRoute) {
    return <Navigate to={ONBOARDING_PATH} replace />;
  }

  if (Array.isArray(allowedRoles) && allowedRoles.length > 0) {
    const userRole = user?.role || 'user';
    const isAuthorized = Boolean(user?.is_staff) || allowedRoles.includes(userRole);
    if (!isAuthorized) {
      return <AccessDeniedPage requiredRoles={allowedRoles} />;
    }
  }

  return children || <Outlet />;
}
