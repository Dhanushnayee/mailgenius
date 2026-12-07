import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Mail } from 'lucide-react';
import { useAuth } from '@/hooks/useAuth';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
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
import { normalizeEmail, validateEmail } from '@/utils/authValidation';

export default function ForgotPasswordPage() {
  useDocumentTitle('Forgot password');
  const { requestPasswordReset } = useAuth();

  const [email, setEmail] = useState('');
  const [emailError, setEmailError] = useState('');
  const [formError, setFormError] = useState('');
  const [submittedMessage, setSubmittedMessage] = useState('');
  const [submittedEmail, setSubmittedEmail] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (event) => {
    event.preventDefault();
    const err = validateEmail(email);
    if (err) {
      setEmailError(err);
      setFormError('Enter a valid email address to continue.');
      return;
    }

    setSubmitting(true);
    setEmailError('');
    setFormError('');

    const normalized = normalizeEmail(email);
    try {
      const response = await requestPasswordReset({ email: normalized });
      setSubmittedEmail(normalized);
      setSubmittedMessage(
        response?.message ||
          'If an active account exists for this email address, password reset instructions have been sent.',
      );
    } catch (error) {
      setFormError(
        error?.message || 'Unable to process your password reset request right now.',
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle as="h1" className="text-xl">
          Reset your password
        </CardTitle>
        <CardDescription>
          Enter the email address associated with your account and we&apos;ll send a single-use
          reset link and token.
        </CardDescription>
      </CardHeader>

      <CardContent>
        {submittedMessage ? (
          <div className="space-y-4">
            <AuthStatusBanner
              variant="success"
              title="Check your email"
              message={submittedMessage}
            />
            <p className="text-[13px] leading-relaxed text-[var(--color-text-secondary)]">
              The reset link expires in 30 minutes and can only be used once. If you received a
              manual reset token, you can enter it directly below.
            </p>
            <div className="flex flex-col gap-2 pt-1">
              <Button
                to={`/reset-password?email=${encodeURIComponent(submittedEmail)}`}
                fullWidth
              >
                Enter reset token
              </Button>
              <Button
                type="button"
                variant="outline"
                fullWidth
                onClick={() => {
                  setSubmittedMessage('');
                  setFormError('');
                }}
              >
                Try another email address
              </Button>
            </div>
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
              value={email}
              onChange={(e) => {
                setEmail(e.target.value);
                if (emailError) {
                  setEmailError('');
                }
                if (formError) {
                  setFormError('');
                }
              }}
              error={emailError}
              disabled={submitting}
            />

            <Button type="submit" fullWidth loading={submitting} disabled={submitting}>
              {submitting ? 'Sending instructions...' : 'Send reset instructions'}
            </Button>
          </form>
        )}

        <Divider className="my-5" />

        <p className="text-center text-[13px] text-[var(--color-text-secondary)]">
          Remembered your password?{' '}
          <Link
            to="/login"
            className="font-medium text-[var(--color-primary-soft-text)] hover:underline"
          >
            Back to sign in
          </Link>
        </p>
      </CardContent>
    </Card>
  );
}
