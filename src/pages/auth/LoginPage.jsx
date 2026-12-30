import { useEffect, useRef, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { Lock, Mail, ShieldCheck, UserCheck } from 'lucide-react';
import { useAuth } from '@/hooks/useAuth';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { useToast } from '@/hooks/useToast';
import { authService } from '@/services/authService';
import { getDemoEnvConfig } from '@/utils/env';
import {
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  Checkbox,
  Divider,
  Input,
} from '@/components/ui';
import AuthStatusBanner from '@/components/auth/AuthStatusBanner';
import {
  extractFieldErrors,
  getSafeRedirectPath,
  normalizeEmail,
  validateLoginForm,
} from '@/utils/authValidation';

export default function LoginPage() {
  useDocumentTitle('Sign in');
  const navigate = useNavigate();
  const location = useLocation();
  const { login, demoLogin, sessionError = '', clearSessionError } = useAuth();
  const { showToast } = useToast();

  const [email, setEmail] = useState(location.state?.email || '');
  const [password, setPassword] = useState('');
  const [rememberMe, setRememberMe] = useState(false);
  const [fieldErrors, setFieldErrors] = useState({});
  const [formError, setFormError] = useState('');
  const [unverifiedEmail, setUnverifiedEmail] = useState('');
  const [submitting, setSubmitting] = useState(false);

  // Demo Account login is enabled by default in production, preview, and development.
  // Credentials are NEVER exposed to the frontend; authentication runs on POST /api/v1/auth/demo-login/.
  const { allowDemoUi, allowOfflinePreview } = getDemoEnvConfig();
  const [demoConfig, setDemoConfig] = useState({
    enabled: allowDemoUi,
    accountReady: allowDemoUi,
    adminEnabled: false,
    adminAccountReady: false,
    isPreviewFallback: false,
  });
  const [demoSubmittingType, setDemoSubmittingType] = useState(null);
  const demoRequestLockRef = useRef(false);

  useEffect(() => {
    if (!allowDemoUi || typeof authService?.getDemoConfig !== 'function') {
      return undefined;
    }

    let active = true;
    authService
      .getDemoConfig()
      .then((res) => {
        if (!active) return;
        const payload = res && typeof res === 'object' ? res.data : null;
        if (!payload || typeof payload !== 'object') {
          setDemoConfig((prev) => ({
            ...prev,
            enabled: allowDemoUi,
            accountReady: false,
            adminEnabled: false,
            adminAccountReady: false,
            isPreviewFallback: false,
          }));
          return;
        }
        const explicitlyDisabledByBackend = payload.enabled === false;
        const adminEnabled =
          payload.admin_enabled !== undefined
            ? Boolean(payload.admin_enabled)
            : Boolean(payload.admin_account_ready);
        setDemoConfig({
          enabled: !explicitlyDisabledByBackend,
          accountReady: !explicitlyDisabledByBackend && payload.account_ready !== false,
          adminEnabled: !explicitlyDisabledByBackend && adminEnabled,
          adminAccountReady: Boolean(payload.admin_account_ready),
          isPreviewFallback: false,
        });
      })
      .catch((err) => {
        if (!active) return;
        const isBackendUnreachable = !err?.status || err.status === 0;
        const canPreview = allowOfflinePreview && isBackendUnreachable;
        // Keep the Demo Account button visible and clickable even if /auth/demo-config/
        // times out during cold start; clicking it still invokes real backend authentication.
        setDemoConfig((prev) => ({
          ...prev,
          enabled: true,
          accountReady: true,
          adminEnabled: canPreview ? true : prev.adminEnabled,
          adminAccountReady: canPreview ? true : prev.adminAccountReady,
          isPreviewFallback: canPreview,
        }));
      });

    return () => {
      active = false;
    };
  }, [allowDemoUi, allowOfflinePreview]);

  const infoNotice = location.state?.passwordResetSuccess
    ? 'Your password has been updated. Sign in with your new password.'
    : location.state?.suspended
      ? location.state?.message ||
        'Your account is currently suspended or inactive. Please contact support.'
      : '';

  const isDemoUserSubmitting = demoSubmittingType === 'user';
  const isDemoAdminSubmitting = demoSubmittingType === 'admin';
  const isBusy = submitting || Boolean(demoSubmittingType);

  const navigateAfterAuth = (payload, { isDemo = false, isDemoAdmin = false } = {}) => {
    const isPreviewMode = Boolean(payload?.data?.preview_mode);
    const toastTitle = isDemoAdmin
      ? 'Signed in to Demo Admin Account'
      : isDemo
        ? 'Signed in to Demo Account'
        : 'Welcome back';
    const toastDescription = isDemoAdmin
      ? isPreviewMode
        ? 'Exploring the Platform Admin Console in preview demo mode (backend server offline).'
        : 'Authenticated securely through the MailGenius AI demo admin login service.'
      : isDemo
        ? isPreviewMode
          ? 'Exploring MailGenius AI in preview demo mode (backend server offline).'
          : 'Authenticated securely through the MailGenius AI demo login service.'
        : 'Signed in securely.';

    showToast({
      title: toastTitle,
      description: toastDescription,
      variant: 'success',
      duration: 2800,
    });

    if (isDemoAdmin) {
      navigate('/admin', { replace: true });
      return;
    }

    const needsOnboarding = payload?.data?.user?.onboarding_completed === false;
    const defaultDestination = needsOnboarding ? '/app/onboarding' : '/app/dashboard';
    const target = isDemo
      ? defaultDestination
      : getSafeRedirectPath(location.state?.from, defaultDestination);
    navigate(target, { replace: true });
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    const errors = validateLoginForm({ email, password });
    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors);
      setFormError('Please enter your email address and password.');
      return;
    }

    setSubmitting(true);
    setFieldErrors({});
    setFormError('');
    setUnverifiedEmail('');
    clearSessionError?.();

    const normalized = normalizeEmail(email);
    try {
      const payload = await login({
        email: normalized,
        password,
        rememberMe,
      });
      navigateAfterAuth(payload);
    } catch (error) {
      if (error?.code === 'EMAIL_NOT_VERIFIED') {
        const targetEmail = error?.errors?.email || normalized;
        setUnverifiedEmail(targetEmail);
        setFormError(
          error?.message || 'Please verify your email address before signing in.',
        );
        return;
      }

      const mapped = extractFieldErrors(error?.errors);
      if (Object.keys(mapped).length > 0) {
        setFieldErrors(mapped);
      }
      setFormError(error?.message || 'Invalid email address or password.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleDemoLogin = async (accountType = 'user') => {
    const isAdminDemo = accountType === 'admin';
    if (!demoConfig.enabled || isBusy || demoRequestLockRef.current) {
      return;
    }
    if (isAdminDemo && !demoConfig.adminEnabled) {
      return;
    }

    demoRequestLockRef.current = true;
    setDemoSubmittingType(isAdminDemo ? 'admin' : 'user');
    setFieldErrors({});
    setFormError('');
    setUnverifiedEmail('');
    clearSessionError?.();

    try {
      const payload = isAdminDemo
        ? await demoLogin({ accountType: 'admin' })
        : await demoLogin();
      navigateAfterAuth(payload, { isDemo: true, isDemoAdmin: isAdminDemo });
    } catch (error) {
      setFormError(
        error?.message ||
          (isAdminDemo
            ? 'Demo admin account login failed. Please verify the backend service is available and try again.'
            : 'Demo account login failed. Please verify the backend service is reachable and try again.'),
      );
    } finally {
      demoRequestLockRef.current = false;
      setDemoSubmittingType(null);
    }
  };

  const showDemoButton = Boolean(allowDemoUi && demoConfig.enabled);
  const showDemoAdminButton = Boolean(showDemoButton && demoConfig.adminEnabled);

  return (
    <Card>
      <CardHeader>
        <CardTitle as="h1" className="text-xl">
          Sign in to your account
        </CardTitle>
        <CardDescription>
          Access your MailGenius AI workspace using your verified email and password.
        </CardDescription>
      </CardHeader>

      <CardContent>
        <form onSubmit={handleSubmit} noValidate className="space-y-4">
          <AuthStatusBanner variant="success" message={infoNotice} />

          <AuthStatusBanner
            variant="error"
            message={formError || sessionError}
            action={
              unverifiedEmail ? (
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  onClick={() =>
                    navigate(`/verify-email?email=${encodeURIComponent(unverifiedEmail)}`, {
                      state: {
                        email: unverifiedEmail,
                        from: location.state?.from,
                      },
                    })
                  }
                >
                  Verify email address
                </Button>
              ) : null
            }
          />

          <Input
            name="email"
            type="email"
            label="Email address"
            placeholder="alex@company.com"
            autoComplete="email"
            required
            leftIcon={<Mail className="h-4 w-4" strokeWidth={1.75} />}
            value={email}
            onChange={(e) => {
              setEmail(e.target.value);
              if (fieldErrors.email) {
                setFieldErrors((prev) => ({ ...prev, email: '' }));
              }
              if (formError) {
                setFormError('');
                setUnverifiedEmail('');
              }
              if (sessionError) {
                clearSessionError?.();
              }
            }}
            error={fieldErrors.email}
            disabled={isBusy}
          />

          <div className="space-y-1.5">
            <Input
              name="password"
              type="password"
              label="Password"
              placeholder="Enter your password"
              autoComplete="current-password"
              required
              leftIcon={<Lock className="h-4 w-4" strokeWidth={1.75} />}
              value={password}
              onChange={(e) => {
                setPassword(e.target.value);
                if (fieldErrors.password) {
                  setFieldErrors((prev) => ({ ...prev, password: '' }));
                }
                if (formError) {
                  setFormError('');
                }
              }}
              error={fieldErrors.password}
              disabled={isBusy}
            />
            <div className="flex justify-end">
              <Link
                to="/forgot-password"
                className="text-xs font-medium text-[var(--color-primary-soft-text)] hover:underline"
              >
                Forgot password?
              </Link>
            </div>
          </div>

          <Checkbox
            name="rememberMe"
            checked={rememberMe}
            onChange={(e) => setRememberMe(e.target.checked)}
            disabled={isBusy}
            label="Keep me signed in for 30 days"
            description="When unchecked, your session expires when you close your browser."
          />

          <Button type="submit" fullWidth loading={submitting} disabled={isBusy}>
            {submitting ? 'Signing in...' : 'Sign in'}
          </Button>
        </form>

        {showDemoButton && (
          <div className="mt-4 space-y-3" data-testid="demo-login-section">
            <Divider label="OR" />

            <div className="space-y-2.5">
              <Button
                type="button"
                variant="outline"
                fullWidth
                loading={isDemoUserSubmitting}
                disabled={isBusy}
                onClick={() => handleDemoLogin('user')}
                leftIcon={<UserCheck className="h-4 w-4" strokeWidth={1.75} />}
                data-testid="demo-user-login-button"
              >
                {isDemoUserSubmitting ? 'Signing in to demo account...' : 'Login with Demo Account'}
              </Button>

              {showDemoAdminButton && (
                <Button
                  type="button"
                  variant="outline"
                  fullWidth
                  loading={isDemoAdminSubmitting}
                  disabled={isBusy}
                  onClick={() => handleDemoLogin('admin')}
                  leftIcon={<ShieldCheck className="h-4 w-4" strokeWidth={1.75} />}
                  data-testid="demo-admin-login-button"
                >
                  {isDemoAdminSubmitting
                    ? 'Signing in to demo admin account...'
                    : 'Login with Demo Admin Account'}
                </Button>
              )}
            </div>

            <p className="text-center text-[11px] leading-relaxed text-[var(--color-text-muted)]">
              {demoConfig.isPreviewFallback
                ? 'Backend server not detected locally — opens an interactive preview demo session.'
                : 'Explore MailGenius AI instantly using an isolated, server-authenticated demo account.'}
            </p>
          </div>
        )}

        <Divider label="New to MailGenius AI?" className="my-5" />

        <p className="text-center text-[13px] text-[var(--color-text-secondary)]">
          Don&apos;t have an account?{' '}
          <Link
            to="/register"
            className="font-medium text-[var(--color-primary-soft-text)] hover:underline"
          >
            Create an account
          </Link>
        </p>
      </CardContent>
    </Card>
  );
}
