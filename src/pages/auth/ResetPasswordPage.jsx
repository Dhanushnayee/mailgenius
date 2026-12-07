import { useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { KeyRound, Lock, Mail } from 'lucide-react';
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
import PasswordStrengthChecklist from '@/components/auth/PasswordStrengthChecklist';
import {
  extractFieldErrors,
  normalizeEmail,
  validatePasswordResetConfirmForm,
} from '@/utils/authValidation';

const SERVER_FIELD_MAP = {
  email: 'email',
  token: 'token',
  new_password: 'newPassword',
  confirm_password: 'confirmPassword',
};

export default function ResetPasswordPage() {
  useDocumentTitle('Set new password');
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const { confirmPasswordReset } = useAuth();
  const { showToast } = useToast();

  const [form, setForm] = useState({
    email: searchParams.get('email') || '',
    token: searchParams.get('token') || '',
    newPassword: '',
    confirmPassword: '',
  });
  const [fieldErrors, setFieldErrors] = useState({});
  const [formError, setFormError] = useState('');
  const [completed, setCompleted] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  const updateField = (name, value) => {
    setForm((prev) => ({ ...prev, [name]: value }));
    if (fieldErrors[name]) {
      setFieldErrors((prev) => ({ ...prev, [name]: '' }));
    }
    if (formError) {
      setFormError('');
    }
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    const errors = validatePasswordResetConfirmForm(form);
    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors);
      setFormError('Please correct the highlighted fields and try again.');
      return;
    }

    setSubmitting(true);
    setFieldErrors({});
    setFormError('');

    const normalized = normalizeEmail(form.email);
    try {
      await confirmPasswordReset({
        email: normalized,
        token: form.token.trim(),
        newPassword: form.newPassword,
        confirmPassword: form.confirmPassword,
      });

      setCompleted(true);
      showToast({
        title: 'Password updated',
        description: 'All previous sessions were signed out. Please sign in again.',
        variant: 'success',
      });
    } catch (error) {
      const mapped = extractFieldErrors(error?.errors, SERVER_FIELD_MAP);
      if (Object.keys(mapped).length > 0) {
        setFieldErrors(mapped);
      }
      setFormError(
        error?.message || 'Unable to reset your password. Your token may be invalid or expired.',
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle as="h1" className="text-xl">
          Set a new password
        </CardTitle>
        <CardDescription>
          Choose a strong password. Existing sessions on other devices will be revoked
          automatically.
        </CardDescription>
      </CardHeader>

      <CardContent>
        {completed ? (
          <div className="space-y-4">
            <AuthStatusBanner
              variant="success"
              title="Password reset complete"
              message="Your password has been securely updated and active sessions were signed out."
            />
            <Button
              type="button"
              fullWidth
              onClick={() =>
                navigate('/login', {
                  replace: true,
                  state: {
                    email: normalizeEmail(form.email),
                    passwordResetSuccess: true,
                  },
                })
              }
            >
              Continue to sign in
            </Button>
          </div>
        ) : (
          <form onSubmit={handleSubmit} noValidate className="space-y-4">
            <AuthStatusBanner variant="error" message={formError} />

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

            <Input
              name="token"
              type="text"
              label="Reset token"
              placeholder="Paste the token from your reset email"
              autoComplete="off"
              required
              leftIcon={<KeyRound className="h-4 w-4" strokeWidth={1.75} />}
              inputClassName="font-code text-xs"
              value={form.token}
              onChange={(e) => updateField('token', e.target.value)}
              error={fieldErrors.token}
              disabled={submitting}
            />

            <div className="space-y-2">
              <Input
                name="newPassword"
                type="password"
                label="New password"
                placeholder="Create a strong password"
                autoComplete="new-password"
                required
                leftIcon={<Lock className="h-4 w-4" strokeWidth={1.75} />}
                value={form.newPassword}
                onChange={(e) => updateField('newPassword', e.target.value)}
                error={fieldErrors.newPassword}
                disabled={submitting}
              />
              <PasswordStrengthChecklist password={form.newPassword} />
            </div>

            <Input
              name="confirmPassword"
              type="password"
              label="Confirm new password"
              placeholder="Re-enter your new password"
              autoComplete="new-password"
              required
              leftIcon={<Lock className="h-4 w-4" strokeWidth={1.75} />}
              value={form.confirmPassword}
              onChange={(e) => updateField('confirmPassword', e.target.value)}
              error={fieldErrors.confirmPassword}
              disabled={submitting}
            />

            <Button type="submit" fullWidth loading={submitting} disabled={submitting}>
              {submitting ? 'Updating password...' : 'Update password'}
            </Button>
          </form>
        )}

        <Divider className="my-5" />

        <div className="flex flex-wrap items-center justify-center gap-x-4 gap-y-1 text-[13px] text-[var(--color-text-secondary)]">
          <Link
            to="/forgot-password"
            className="font-medium text-[var(--color-primary-soft-text)] hover:underline"
          >
            Request a new link
          </Link>
          <span aria-hidden="true" className="text-[var(--color-text-muted)]">
            ·
          </span>
          <Link
            to="/login"
            className="font-medium text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)] hover:underline"
          >
            Back to sign in
          </Link>
        </div>
      </CardContent>
    </Card>
  );
}
