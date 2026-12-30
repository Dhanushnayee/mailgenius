import { useEffect, useState } from 'react';
import { Link, Navigate, useLocation, useNavigate, useSearchParams } from 'react-router-dom';
import { Mail, RefreshCw, ShieldCheck } from 'lucide-react';
import { useAuth } from '@/hooks/useAuth';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { useToast } from '@/hooks/useToast';
import {
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  Divider,
  Input,
} from '@/components/ui';
import AuthStatusBanner from '@/components/auth/AuthStatusBanner';
import OtpCodeInput from '@/components/auth/OtpCodeInput';
import {
  extractFieldErrors,
  getSafeRedirectPath,
  maskEmailAddress,
  normalizeEmail,
  validateEmail,
  validateOtpForm,
} from '@/utils/authValidation';

const DELIVERY_ERROR_CODES = new Set([
  'EMAIL_DELIVERY_FAILED',
  'EMAIL_PROVIDER_NOT_CONFIGURED',
  'EMAIL_SENDER_DOMAIN_INVALID',
  'EMAIL_PROVIDER_AUTH_ERROR',
  'EMAIL_PROVIDER_RATE_LIMITED',
  'EMAIL_DELIVERY_TIMEOUT',
  'EMAIL_DELIVERY_UNCONFIRMED',
  'EMAIL_RECIPIENT_INVALID',
]);

function classifyOtpError(error) {
  const code = error?.code || error?.errors?.code || '';
  const message =
    error?.message || 'Verification failed. Please check your code and try again.';

  if (code === 'OTP_EXPIRED') {
    return {
      code,
      title: 'Verification code expired',
      message,
      shouldClearOtp: true,
    };
  }
  if (code === 'OTP_ATTEMPTS_EXCEEDED') {
    return {
      code,
      title: 'Too many failed attempts',
      message,
      shouldClearOtp: true,
    };
  }
  if (code === 'OTP_INVALID') {
    return {
      code,
      title: 'Incorrect verification code',
      message,
      shouldClearOtp: false,
    };
  }
  if (code === 'OTP_COOLDOWN') {
    return {
      code,
      title: 'Please wait before requesting a new code',
      message,
      shouldClearOtp: false,
    };
  }
  if (DELIVERY_ERROR_CODES.has(code)) {
    return {
      code,
      title: 'Verification email could not be delivered',
      message,
      shouldClearOtp: false,
    };
  }
  return {
    code,
    title: '',
    message,
    shouldClearOtp: false,
  };
}

export default function VerifyEmailPage() {
  useDocumentTitle('Verify email');
  const navigate = useNavigate();
  const location = useLocation();
  const [searchParams] = useSearchParams();
  const {
    user,
    isAuthenticated,
    isEmailVerified,
    pendingVerificationEmail,
    verifyEmail,
    resendOtp,
  } = useAuth();
  const { showToast } = useToast();

  const initialEmail =
    location.state?.email || searchParams.get('email') || pendingVerificationEmail || '';
  const initialCooldown = Number(location.state?.resendCooldownSeconds) || 0;
  const initialExpiryMinutes = Number(location.state?.otpExpiryMinutes) || 5;
  const initialStatusMessage =
    location.state?.statusMessage ||
    (location.state?.justRegistered
      ? `We requested a 6-digit verification code for your email address. Enter it below within ${initialExpiryMinutes} minutes.`
      : '');

  const [email, setEmail] = useState(initialEmail);
  const [showEmailInput, setShowEmailInput] = useState(
    !initialEmail || Boolean(validateEmail(initialEmail)),
  );
  const [otp, setOtp] = useState('');
  const [expiryMinutes, setExpiryMinutes] = useState(initialExpiryMinutes);
  const [fieldErrors, setFieldErrors] = useState({});
  const [formError, setFormError] = useState('');
  const [formErrorTitle, setFormErrorTitle] = useState('');
  const [statusMessage, setStatusMessage] = useState(initialStatusMessage);
  const [statusVariant, setStatusVariant] = useState('info');
  const [remainingAttempts, setRemainingAttempts] = useState(null);
  const [cooldown, setCooldown] = useState(initialCooldown);
  const [verifying, setVerifying] = useState(false);
  const [resending, setResending] = useState(false);

  useEffect(() => {
    if (!location.state?.otpRequestedAt) {
      return;
    }
    const nextEmail = location.state?.email || searchParams.get('email') || '';
    const nextExpiry = Number(location.state?.otpExpiryMinutes) || 5;
    const nextCooldown = Number(location.state?.resendCooldownSeconds) || 0;
    const nextStatus =
      location.state?.statusMessage ||
      `We requested a fresh 6-digit verification code for your email address. Enter it below within ${nextExpiry} minutes.`;

    if (nextEmail) {
      setEmail(nextEmail);
      setShowEmailInput(Boolean(validateEmail(nextEmail)));
    }
    setOtp('');
    setFieldErrors({});
    setFormError('');
    setFormErrorTitle('');
    setRemainingAttempts(null);
    setExpiryMinutes(nextExpiry);
    setCooldown(nextCooldown);
    setStatusVariant('info');
    setStatusMessage(nextStatus);
  }, [location.state, searchParams]);

  useEffect(() => {
    if (cooldown <= 0) {
      return undefined;
    }
    const timer = window.setInterval(() => {
      setCooldown((prev) => (prev <= 1 ? 0 : prev - 1));
    }, 1000);
    return () => window.clearInterval(timer);
  }, [cooldown]);

  if (isAuthenticated && isEmailVerified) {
    const defaultTarget =
      user?.onboarding_completed === false ? '/app/onboarding' : '/app/dashboard';
    const target = getSafeRedirectPath(location.state?.from, defaultTarget);
    return <Navigate to={target} replace />;
  }

  const maskedEmail = !validateEmail(email) ? maskEmailAddress(email) : '';

  const handleOtpChange = (digitsOnly) => {
    setOtp(digitsOnly);
    if (fieldErrors.otp) {
      setFieldErrors((prev) => ({ ...prev, otp: '' }));
    }
    if (formError) {
      setFormError('');
      setFormErrorTitle('');
    }
  };

  const handleVerify = async (event) => {
    event.preventDefault();
    const errors = validateOtpForm({ email, otp });
    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors);
      if (errors.email) {
        setShowEmailInput(true);
      }
      setFormErrorTitle('');
      setFormError('Enter your email address and the 6-digit numeric verification code.');
      return;
    }

    setVerifying(true);
    setFieldErrors({});
    setFormError('');
    setFormErrorTitle('');
    setStatusMessage('');

    try {
      const payload = await verifyEmail({ email: normalizeEmail(email), otp: otp.trim() });
      setStatusVariant('success');
      setStatusMessage('Email verified successfully. Redirecting to your workspace...');
      showToast({
        title: 'Email verified',
        description: 'Your account is active and you are now signed in.',
        variant: 'success',
      });
      const defaultTarget =
        payload?.data?.user?.onboarding_completed === false ? '/app/onboarding' : '/app/dashboard';
      const target = getSafeRedirectPath(location.state?.from, defaultTarget);
      navigate(target, { replace: true });
    } catch (error) {
      const mapped = extractFieldErrors(error?.errors);
      if (Object.keys(mapped).length > 0) {
        setFieldErrors(mapped);
        if (mapped.email) {
          setShowEmailInput(true);
        }
      }
      if (typeof error?.errors?.remaining_attempts === 'number') {
        setRemainingAttempts(error.errors.remaining_attempts);
      } else {
        setRemainingAttempts(null);
      }
      const classified = classifyOtpError(error);
      if (classified.shouldClearOtp) {
        setOtp('');
      }
      setFormErrorTitle(classified.title);
      setFormError(classified.message);
    } finally {
      setVerifying(false);
    }
  };

  const handleResend = async () => {
    const emailErr = validateEmail(email);
    if (emailErr) {
      setShowEmailInput(true);
      setFieldErrors((prev) => ({ ...prev, email: emailErr }));
      setFormErrorTitle('');
      setFormError('Enter a valid email address before requesting a new code.');
      return;
    }

    setResending(true);
    setFormError('');
    setFormErrorTitle('');
    setStatusMessage('');

    try {
      const response = await resendOtp({ email: normalizeEmail(email) });
      const nextCooldown = response?.data?.resend_cooldown_seconds ?? 60;
      const nextExpiry = response?.data?.otp_expiry_minutes;
      if (typeof nextExpiry === 'number' && nextExpiry > 0) {
        setExpiryMinutes(nextExpiry);
      }
      setCooldown(nextCooldown);
      setRemainingAttempts(null);
      setOtp('');
      setStatusVariant('info');
      setStatusMessage(
        response?.message ||
          'If an unverified account exists for this email address, a new verification code has been requested.',
      );
    } catch (error) {
      if (error?.retryAfterSeconds) {
        setCooldown(error.retryAfterSeconds);
      }
      const classified = classifyOtpError(error);
      setFormErrorTitle(classified.title);
      setFormError(classified.message || 'Unable to resend verification code right now.');
    } finally {
      setResending(false);
    }
  };

  const resolvedErrorMessage =
    remainingAttempts !== null && remainingAttempts > 0 && formError
      ? `${formError} (${remainingAttempts} ${remainingAttempts === 1 ? 'attempt' : 'attempts'} remaining.)`
      : formError;

  return (
    <Card>
      <CardHeader>
        <CardTitle as="h1" className="text-xl">
          Verify your email
        </CardTitle>
        <CardDescription>
          Enter the 6-digit single-use verification code sent to your inbox.
        </CardDescription>
      </CardHeader>

      <CardContent>
        <form onSubmit={handleVerify} noValidate className="space-y-4">
          <AuthStatusBanner variant={statusVariant} message={statusMessage} />
          <AuthStatusBanner
            variant="error"
            title={formErrorTitle}
            message={resolvedErrorMessage}
          />

          {maskedEmail && !showEmailInput ? (
            <div className="flex items-center justify-between gap-3 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] px-3.5 py-2.5">
              <div className="flex min-w-0 items-center gap-2.5">
                <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-[var(--color-primary-soft)] text-[var(--color-primary-soft-text)]">
                  <ShieldCheck className="h-4 w-4" strokeWidth={1.85} aria-hidden="true" />
                </span>
                <div className="min-w-0">
                  <p className="text-[11px] font-medium uppercase tracking-wide text-[var(--color-text-muted)]">
                    Verification destination
                  </p>
                  <p className="truncate text-[13px] font-semibold text-[var(--color-text-primary)]">
                    {maskedEmail}
                  </p>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setShowEmailInput(true)}
                disabled={verifying || resending}
                className="shrink-0 text-xs font-medium text-[var(--color-primary-soft-text)] hover:underline disabled:opacity-50"
              >
                Change
              </button>
            </div>
          ) : (
            <Input
              name="email"
              type="email"
              label="Email address"
              placeholder="example@gmail.com"
              autoComplete="email"
              required
              leftIcon={<Mail className="h-4 w-4" strokeWidth={1.75} />}
              value={email}
              onChange={(e) => {
                setEmail(e.target.value);
                if (fieldErrors.email) {
                  setFieldErrors((prev) => ({ ...prev, email: '' }));
                }
              }}
              error={fieldErrors.email}
              disabled={verifying || resending}
            />
          )}

          <OtpCodeInput
            name="otp"
            label="6-digit verification code"
            value={otp}
            onChange={handleOtpChange}
            error={fieldErrors.otp}
            helperText={`Codes expire in ${expiryMinutes} minutes and can only be used once. You can paste all 6 digits directly.`}
            disabled={verifying}
            autoFocus={Boolean(maskedEmail)}
          />

          <Button type="submit" fullWidth loading={verifying} disabled={verifying || resending}>
            {verifying ? 'Verifying...' : 'Verify email & continue'}
          </Button>
        </form>

        <div className="mt-4 flex items-center justify-between gap-3 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] px-3.5 py-2.5">
          <span className="text-xs text-[var(--color-text-secondary)]">
            {cooldown > 0
              ? `Resend available in ${cooldown}s`
              : "Didn't receive the verification email? Check spam or resend."}
          </span>
          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={handleResend}
            loading={resending}
            disabled={cooldown > 0 || resending || verifying}
            leftIcon={!resending ? <RefreshCw className="h-3.5 w-3.5" strokeWidth={1.75} /> : null}
          >
            {cooldown > 0 ? `Wait ${cooldown}s` : 'Resend code'}
          </Button>
        </div>

        <Divider className="my-5" />

        <div className="flex flex-wrap items-center justify-center gap-x-4 gap-y-1 text-[13px] text-[var(--color-text-secondary)]">
          <Link
            to="/login"
            className="font-medium text-[var(--color-primary-soft-text)] hover:underline"
          >
            Back to sign in
          </Link>
          <span aria-hidden="true" className="text-[var(--color-text-muted)]">
            &middot;
          </span>
          <Link
            to="/register"
            className="font-medium text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)] hover:underline"
          >
            Register again or use another email
          </Link>
        </div>
      </CardContent>
    </Card>
  );
}
