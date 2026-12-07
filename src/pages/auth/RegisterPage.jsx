import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Lock, Mail, User } from 'lucide-react';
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
  Checkbox,
  Divider,
  Input,
} from '@/components/ui';
import AuthStatusBanner from '@/components/auth/AuthStatusBanner';
import PasswordStrengthChecklist from '@/components/auth/PasswordStrengthChecklist';
import {
  extractFieldErrors,
  normalizeEmail,
  validateRegistrationForm,
} from '@/utils/authValidation';

const SERVER_FIELD_MAP = {
  full_name: 'fullName',
  email: 'email',
  password: 'password',
  confirm_password: 'confirmPassword',
  terms_accepted: 'termsAccepted',
};

const EMAIL_DELIVERY_ERROR_CODES = new Set([
  'EMAIL_DELIVERY_FAILED',
  'EMAIL_PROVIDER_NOT_CONFIGURED',
  'EMAIL_SENDER_DOMAIN_INVALID',
  'EMAIL_PROVIDER_AUTH_ERROR',
  'EMAIL_PROVIDER_RATE_LIMITED',
  'EMAIL_DELIVERY_TIMEOUT',
  'EMAIL_DELIVERY_UNCONFIRMED',
  'EMAIL_RECIPIENT_INVALID',
]);

export default function RegisterPage() {
  useDocumentTitle('Create account');
  const navigate = useNavigate();
  const { register } = useAuth();
  const { showToast } = useToast();

  const [form, setForm] = useState({
    fullName: '',
    email: '',
    password: '',
    confirmPassword: '',
    termsAccepted: false,
  });
  const [fieldErrors, setFieldErrors] = useState({});
  const [formError, setFormError] = useState('');
  const [formErrorTitle, setFormErrorTitle] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const updateField = (name, value) => {
    setForm((prev) => ({ ...prev, [name]: value }));
    if (fieldErrors[name]) {
      setFieldErrors((prev) => ({ ...prev, [name]: '' }));
    }
    if (formError) {
      setFormError('');
      setFormErrorTitle('');
    }
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    const validationErrors = validateRegistrationForm(form);
    if (Object.keys(validationErrors).length > 0) {
      setFieldErrors(validationErrors);
      setFormErrorTitle('');
      setFormError('Please correct the highlighted fields and try again.');
      return;
    }

    setSubmitting(true);
    setFieldErrors({});
    setFormError('');
    setFormErrorTitle('');

    try {
      const normalizedEmail = normalizeEmail(form.email);
      const response = await register({
        fullName: form.fullName.trim(),
        email: normalizedEmail,
        password: form.password,
        confirmPassword: form.confirmPassword,
        termsAccepted: form.termsAccepted,
      });

      const cooldown = response?.data?.resend_cooldown_seconds ?? 60;
      const otpExpiryMinutes = response?.data?.otp_expiry_minutes ?? 5;
      const otpExpiresAt = response?.data?.otp_expires_at || '';

      showToast({
        title: 'Verification email requested',
        description: `Check ${normalizedEmail} for your 6-digit code (valid for ${otpExpiryMinutes} minutes).`,
        variant: 'success',
      });

      navigate(`/verify-email?email=${encodeURIComponent(normalizedEmail)}`, {
        replace: true,
        state: {
          email: normalizedEmail,
          resendCooldownSeconds: cooldown,
          otpExpiryMinutes,
          otpExpiresAt,
          justRegistered: true,
          statusMessage: response?.message || '',
          otpRequestedAt: Date.now(),
        },
      });
    } catch (error) {
      const mapped = extractFieldErrors(error?.errors, SERVER_FIELD_MAP);
      if (Object.keys(mapped).length > 0) {
        setFieldErrors(mapped);
      }
      const errorCode = error?.code || error?.errors?.code || '';
      if (EMAIL_DELIVERY_ERROR_CODES.has(errorCode)) {
        setFormErrorTitle('Verification email could not be delivered');
      } else {
        setFormErrorTitle('');
      }
      setFormError(error?.message || 'Unable to create your account right now. Please try again.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle as="h1" className="text-xl">
          Create your account
        </CardTitle>
        <CardDescription>
          Register with your email address. We&apos;ll send a 6-digit verification code to activate
          your workspace.
        </CardDescription>
      </CardHeader>

      <CardContent>
        <form onSubmit={handleSubmit} noValidate className="space-y-4">
          <AuthStatusBanner variant="error" title={formErrorTitle} message={formError} />

          <Input
            name="fullName"
            type="text"
            label="Full name"
            placeholder="Alex Morgan"
            autoComplete="name"
            required
            leftIcon={<User className="h-4 w-4" strokeWidth={1.75} />}
            value={form.fullName}
            onChange={(e) => updateField('fullName', e.target.value)}
            error={fieldErrors.fullName}
            disabled={submitting}
          />

          <Input
            name="email"
            type="email"
            label="Email address"
            placeholder="alex@company.com"
            autoComplete="email"
            required
            leftIcon={<Mail className="h-4 w-4" strokeWidth={1.75} />}
            value={form.email}
            onChange={(e) => updateField('email', e.target.value)}
            error={fieldErrors.email}
            disabled={submitting}
          />

          <div className="space-y-2">
            <Input
              name="password"
              type="password"
              label="Password"
              placeholder="Create a strong password"
              autoComplete="new-password"
              required
              leftIcon={<Lock className="h-4 w-4" strokeWidth={1.75} />}
              value={form.password}
              onChange={(e) => updateField('password', e.target.value)}
              error={fieldErrors.password}
              disabled={submitting}
            />
            <PasswordStrengthChecklist password={form.password} />
          </div>

          <Input
            name="confirmPassword"
            type="password"
            label="Confirm password"
            placeholder="Re-enter your password"
            autoComplete="new-password"
            required
            leftIcon={<Lock className="h-4 w-4" strokeWidth={1.75} />}
            value={form.confirmPassword}
            onChange={(e) => updateField('confirmPassword', e.target.value)}
            error={fieldErrors.confirmPassword}
            disabled={submitting}
          />

          <div className="space-y-1.5 pt-0.5">
            <Checkbox
              name="termsAccepted"
              checked={form.termsAccepted}
              onChange={(e) => updateField('termsAccepted', e.target.checked)}
              disabled={submitting}
              label="I accept the Terms of Service and Privacy Policy"
              description="Required to create and verify your MailGenius AI account."
            />
            {fieldErrors.termsAccepted && (
              <p role="alert" className="text-xs text-[var(--color-error-text)]">
                {fieldErrors.termsAccepted}
              </p>
            )}
          </div>

          <Button type="submit" fullWidth loading={submitting} disabled={submitting}>
            {submitting ? 'Creating account...' : 'Create account'}
          </Button>
        </form>

        <Divider label="Already registered?" className="my-5" />

        <p className="text-center text-[13px] text-[var(--color-text-secondary)]">
          Have an account?{' '}
          <Link
            to="/login"
            className="font-medium text-[var(--color-primary-soft-text)] hover:underline"
          >
            Sign in
          </Link>
        </p>
      </CardContent>
    </Card>
  );
}
