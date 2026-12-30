import { Navigate, Outlet, useLocation } from 'react-router-dom';
import { useAuth } from '@/hooks/useAuth';
import PageLoader from '@/components/layout/PageLoader';
import { getSafeRedirectPath } from '@/utils/authValidation';

/**
 * Redirects already-authenticated, verified users away from guest-only auth routes
 * (/login, /register, /forgot-password, /reset-password) to avoid redundant sign-ins.
 */
export default function GuestOnlyRoute({ children = null }) {
  const { isLoading, isAuthenticated, isEmailVerified, isSuspended, user } = useAuth();
  const location = useLocation();

  if (isLoading) {
    return (
      <div className="flex min-h-dvh items-center justify-center bg-[var(--color-background)]">
        <PageLoader label="Checking session..." />
      </div>
    );
  }

  if (isAuthenticated && isEmailVerified && !isSuspended) {
    const defaultRoute =
      user?.onboarding_completed === false ? '/app/onboarding' : '/app/dashboard';
    const target = getSafeRedirectPath(location.state?.from, defaultRoute);
    return <Navigate to={target} replace />;
  }

  return children || <Outlet />;
}
