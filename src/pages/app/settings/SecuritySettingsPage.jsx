import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { KeyRound, Lock, ShieldCheck } from 'lucide-react';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { useAuth } from '@/hooks/useAuth';
import { useToast } from '@/hooks/useToast';
import { profileService } from '@/services/profileService';
import { extractFieldErrors } from '@/utils/authValidation';
import { validateChangePasswordForm } from '@/utils/profileValidation';
import AuthStatusBanner from '@/components/auth/AuthStatusBanner';
import PasswordStrengthChecklist from '@/components/auth/PasswordStrengthChecklist';
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
  Checkbox,
  Input,
} from '@/components/ui';

export default function SecuritySettingsPage() {
  useDocumentTitle('Security Settings');
  const navigate = useNavigate();
  const { user, clearLocalSession } = useAuth();
  const { showToast } = useToast();

  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [keepCurrentSession, setKeepCurrentSession] = useState(true);
  const [fieldErrors, setFieldErrors] = useState({});
  const [formError, setFormError] = useState('');
  const [successMessage, setSuccessMessage] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (event) => {
    event.preventDefault();
    const errors = validateChangePasswordForm({
      currentPassword,
      newPassword,
      confirmPassword,
    });
    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors);
      setFormError('Please review the password fields below.');
      return;
    }

    setSubmitting(true);
    setFieldErrors({});
    setFormError('');
    setSuccessMessage('');

    try {
      const res = await profileService.changePassword({
        currentPassword,
        newPassword,
        confirmPassword,
        keepCurrentSession,
      });

      setCurrentPassword('');
      setNewPassword('');
      setConfirmPassword('');

      if (!keepCurrentSession) {
        clearLocalSession();
        showToast({
          title: 'Password updated',
          description: 'All active sessions were signed out. Please sign in again.',
          variant: 'success',
        });
        navigate('/login', { replace: true, state: { passwordResetSuccess: true } });
        return;
      }

      const revoked = Number(res?.data?.revoked_sessions ?? 0);
      setSuccessMessage(
        revoked > 0
          ? `Password updated securely. Previous refresh tokens (${revoked}) were revoked and your current session was refreshed.`
          : 'Password updated securely with Argon2id hashing.',
      );
      showToast({
        title: 'Password updated',
        description: 'Your password was changed and other sessions were signed out.',
        variant: 'success',
      });
    } catch (err) {
      const mapped = extractFieldErrors(err?.errors);
      if (Object.keys(mapped).length > 0) {
        setFieldErrors(mapped);
      }
      setFormError(err?.message || 'Unable to change password right now.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Security posture overview */}
      <Card>
        <CardHeader>
          <CardTitle as="h2">Session &amp; credential protection</CardTitle>
          <CardDescription>
            Active security safeguards enforced by the backend authentication layer.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <dl className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-3.5">
              <dt className="text-xs text-[var(--color-text-muted)]">Password hashing</dt>
              <dd className="mt-1.5 flex items-center gap-2 text-sm font-semibold text-[var(--color-text-primary)]">
                <ShieldCheck className="h-4 w-4 text-[var(--color-primary-soft-text)]" strokeWidth={1.75} aria-hidden="true" />
                <span>Argon2id</span>
              </dd>
            </div>
            <div className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-3.5">
              <dt className="text-xs text-[var(--color-text-muted)]">Session transport</dt>
              <dd className="mt-1.5 text-sm font-semibold text-[var(--color-text-primary)]">
                HttpOnly JWT cookies
              </dd>
            </div>
            <div className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-3.5">
              <dt className="text-xs text-[var(--color-text-muted)]">Email status</dt>
              <dd className="mt-1.5">
                <Badge variant={user?.is_email_verified ? 'success' : 'warning'}>
                  {user?.is_email_verified ? 'Verified' : 'Unverified'}
                </Badge>
              </dd>
            </div>
          </dl>
        </CardContent>
      </Card>

      {/* Change password form */}
      <form onSubmit={handleSubmit} noValidate>
        <Card>
          <CardHeader>
            <CardTitle as="h2">Change password</CardTitle>
            <CardDescription>
              Confirm your current password before choosing a new one. Updating your password
              revokes previously issued refresh tokens.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <AuthStatusBanner variant="success" message={successMessage} />
            <AuthStatusBanner variant="error" message={formError} />

            <Input
              name="current_password"
              type="password"
              label="Current password"
              placeholder="Enter your current password"
              autoComplete="current-password"
              required
              leftIcon={<Lock className="h-4 w-4" strokeWidth={1.75} />}
              value={currentPassword}
              onChange={(e) => {
                setCurrentPassword(e.target.value);
                if (fieldErrors.current_password) {
                  setFieldErrors((prev) => ({ ...prev, current_password: '' }));
                }
                if (formError) {
                  setFormError('');
                }
              }}
              error={fieldErrors.current_password}
              disabled={submitting}
            />

            <div className="space-y-2.5">
              <Input
                name="new_password"
                type="password"
                label="New password"
                placeholder="Choose a strong new password"
                autoComplete="new-password"
                required
                leftIcon={<KeyRound className="h-4 w-4" strokeWidth={1.75} />}
                value={newPassword}
                onChange={(e) => {
                  setNewPassword(e.target.value);
                  if (fieldErrors.new_password) {
                    setFieldErrors((prev) => ({ ...prev, new_password: '' }));
                  }
                }}
                error={fieldErrors.new_password}
                disabled={submitting}
              />
              <PasswordStrengthChecklist password={newPassword} />
            </div>

            <Input
              name="confirm_password"
              type="password"
              label="Confirm new password"
              placeholder="Re-enter your new password"
              autoComplete="new-password"
              required
              leftIcon={<KeyRound className="h-4 w-4" strokeWidth={1.75} />}
              value={confirmPassword}
              onChange={(e) => {
                setConfirmPassword(e.target.value);
                if (fieldErrors.confirm_password) {
                  setFieldErrors((prev) => ({ ...prev, confirm_password: '' }));
                }
              }}
              error={fieldErrors.confirm_password}
              disabled={submitting}
            />

            <Checkbox
              name="keep_current_session"
              checked={keepCurrentSession}
              onChange={(e) => setKeepCurrentSession(e.target.checked)}
              disabled={submitting}
              label="Keep me signed in on this browser"
              description="Other devices will be signed out immediately. Uncheck to sign out everywhere including this browser."
            />
          </CardContent>
          <CardFooter className="flex-wrap gap-2">
            <span className="text-xs text-[var(--color-text-muted)]">
              Current password is never displayed or stored in plaintext.
            </span>
            <Button type="submit" size="sm" loading={submitting} disabled={submitting}>
              {submitting ? 'Updating password...' : 'Update password'}
            </Button>
          </CardFooter>
        </Card>
      </form>
    </div>
  );
}
