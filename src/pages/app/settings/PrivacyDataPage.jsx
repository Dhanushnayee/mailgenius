import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { AlertTriangle, Download, Eye, Lock, Trash2 } from 'lucide-react';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { useAuth } from '@/hooks/useAuth';
import { useUserProfile } from '@/hooks/useUserProfile';
import { useToast } from '@/hooks/useToast';
import { profileService } from '@/services/profileService';
import { ACCOUNT_DELETION_PHRASE } from '@/constants/profileOptions';
import { extractFieldErrors } from '@/utils/authValidation';
import { formatAccountDate, validateAccountDeletionConfirm } from '@/utils/profileValidation';
import AuthStatusBanner from '@/components/auth/AuthStatusBanner';
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
  Divider,
  Input,
  Textarea,
} from '@/components/ui';

export default function PrivacyDataPage() {
  useDocumentTitle('Privacy & Data Management');
  const navigate = useNavigate();
  const { user, clearLocalSession } = useAuth();
  const { profile, preferences } = useUserProfile();
  const { showToast } = useToast();

  // Export state
  const [exportPreview, setExportPreview] = useState(null);
  const [loadingPreview, setLoadingPreview] = useState(false);
  const [downloadingExport, setDownloadingExport] = useState(false);
  const [exportError, setExportError] = useState('');

  // Two-step account deletion state
  const [step1Password, setStep1Password] = useState('');
  const [reason, setReason] = useState('');
  const [requestingDelete, setRequestingDelete] = useState(false);
  const [deletionRequest, setDeletionRequest] = useState(null);

  const [confirmPassword, setConfirmPassword] = useState('');
  const [confirmationPhrase, setConfirmationPhrase] = useState('');
  const [confirmingDelete, setConfirmingDelete] = useState(false);
  const [deleteFieldErrors, setDeleteFieldErrors] = useState({});
  const [deleteError, setDeleteError] = useState('');

  const handleLoadPreview = async () => {
    setLoadingPreview(true);
    setExportError('');
    try {
      const res = await profileService.getAccountExport();
      setExportPreview(res?.data?.export ?? null);
    } catch (err) {
      setExportError(err?.message || 'Unable to generate your personal data preview.');
    } finally {
      setLoadingPreview(false);
    }
  };

  const handleDownloadExport = async () => {
    setDownloadingExport(true);
    setExportError('');
    try {
      const { filename } = await profileService.downloadAccountExport();
      showToast({
        title: 'Data export downloaded',
        description: `Saved as ${filename}. Password hashes and tokens are excluded.`,
        variant: 'success',
      });
    } catch (err) {
      setExportError(err?.message || 'Unable to download your data export right now.');
    } finally {
      setDownloadingExport(false);
    }
  };

  const handleRequestDeletion = async (event) => {
    event.preventDefault();
    if (!step1Password) {
      setDeleteFieldErrors({ current_password: 'Enter your current password to continue.' });
      setDeleteError('Password verification is required before initiating account deletion.');
      return;
    }

    setRequestingDelete(true);
    setDeleteFieldErrors({});
    setDeleteError('');
    try {
      const res = await profileService.requestAccountDeletion({
        currentPassword: step1Password,
        reason: reason.trim(),
      });
      setDeletionRequest(res?.data ?? null);
      setConfirmPassword('');
      setConfirmationPhrase('');
      setStep1Password('');
    } catch (err) {
      const mapped = extractFieldErrors(err?.errors);
      if (Object.keys(mapped).length > 0) {
        setDeleteFieldErrors(mapped);
      }
      setDeleteError(err?.message || 'Could not initiate account deletion request.');
    } finally {
      setRequestingDelete(false);
    }
  };

  const handleConfirmDeletion = async (event) => {
    event.preventDefault();
    const errs = validateAccountDeletionConfirm({
      currentPassword: confirmPassword,
      confirmationPhrase,
    });
    if (Object.keys(errs).length > 0) {
      setDeleteFieldErrors(errs);
      setDeleteError('Please complete all required confirmation fields.');
      return;
    }

    setConfirmingDelete(true);
    setDeleteFieldErrors({});
    setDeleteError('');
    try {
      await profileService.confirmAccountDeletion({
        currentPassword: confirmPassword,
        confirmationToken: deletionRequest?.confirmation_token || '',
        confirmationPhrase: confirmationPhrase.trim(),
      });
      clearLocalSession();
      showToast({
        title: 'Account deactivated',
        description:
          'Your account has been scheduled for deletion, profile PII was scrubbed, and active sessions were signed out.',
        variant: 'info',
        duration: 5000,
      });
      navigate('/login', { replace: true });
    } catch (err) {
      const mapped = extractFieldErrors(err?.errors);
      if (Object.keys(mapped).length > 0) {
        setDeleteFieldErrors(mapped);
      }
      setDeleteError(err?.message || 'Could not confirm account deletion.');
    } finally {
      setConfirmingDelete(false);
    }
  };

  const dateFormat = preferences?.date_format || 'MMM D, YYYY';

  return (
    <div className="space-y-6">
      {/* Stored data summary */}
      <Card>
        <CardHeader>
          <CardTitle as="h2">Stored personal information</CardTitle>
          <CardDescription>
            Summary of account data currently saved in PostgreSQL for your user ID.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <dl className="grid grid-cols-1 gap-4 text-[13px] sm:grid-cols-2">
            <div>
              <dt className="text-xs text-[var(--color-text-muted)]">Identity</dt>
              <dd className="mt-1 font-medium text-[var(--color-text-primary)]">
                {profile?.full_name || user?.full_name || 'Not set'} · {profile?.email || user?.email}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-[var(--color-text-muted)]">Location &amp; time zone</dt>
              <dd className="mt-1 text-[var(--color-text-primary)]">
                {[profile?.city, profile?.state, profile?.country].filter(Boolean).join(', ') ||
                  'No location stored'}{' '}
                ({profile?.timezone || 'UTC'})
              </dd>
            </div>
            <div>
              <dt className="text-xs text-[var(--color-text-muted)]">Private profile picture</dt>
              <dd className="mt-1 text-[var(--color-text-primary)]">
                {profile?.has_avatar ? 'Stored privately on backend storage' : 'None uploaded'}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-[var(--color-text-muted)]">Account created</dt>
              <dd className="mt-1 text-[var(--color-text-primary)]">
                {formatAccountDate(profile?.date_joined || user?.date_joined, dateFormat)}
              </dd>
            </div>
          </dl>
        </CardContent>
      </Card>

      {/* Personal data export */}
      <Card>
        <CardHeader>
          <CardTitle as="h2">Export your data</CardTitle>
          <CardDescription>
            Download a JSON copy of your profile, writing/application/notification preferences, and
            recent account security activity. Password hashes, OTPs, and session tokens are never
            included.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <AuthStatusBanner variant="error" message={exportError} />

          <div className="flex flex-wrap items-center gap-2.5">
            <Button
              type="button"
              variant="primary"
              size="sm"
              loading={downloadingExport}
              disabled={downloadingExport || loadingPreview}
              leftIcon={
                !downloadingExport ? <Download className="h-3.5 w-3.5" strokeWidth={1.75} /> : null
              }
              onClick={handleDownloadExport}
            >
              {downloadingExport ? 'Preparing export...' : 'Download JSON export'}
            </Button>
            <Button
              type="button"
              variant="outline"
              size="sm"
              loading={loadingPreview}
              disabled={loadingPreview || downloadingExport}
              leftIcon={!loadingPreview ? <Eye className="h-3.5 w-3.5" strokeWidth={1.75} /> : null}
              onClick={handleLoadPreview}
            >
              {exportPreview ? 'Refresh preview' : 'Inspect exported JSON'}
            </Button>
          </div>

          {exportPreview && (
            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-[var(--color-text-secondary)]">
                  Live export snapshot (generated {formatAccountDate(exportPreview.exported_at, dateFormat)})
                </span>
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  onClick={() => setExportPreview(null)}
                >
                  Hide
                </Button>
              </div>
              <pre className="font-code max-h-80 overflow-auto rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-3.5 text-xs leading-relaxed text-[var(--color-text-primary)]">
                {JSON.stringify(exportPreview, null, 2)}
              </pre>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Account deletion */}
      <Card className="border-[var(--color-error)]/40">
        <CardHeader>
          <div className="flex items-center justify-between gap-2">
            <CardTitle as="h2" className="text-[var(--color-error-text)]">
              Delete account
            </CardTitle>
            <Badge variant="error">Irreversible deactivation</Badge>
          </div>
          <CardDescription>
            Two-step confirmed account deletion with immediate session revocation and PII scrubbing.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="rounded-[var(--radius-md)] border border-[var(--color-error)]/30 bg-[var(--color-surface-subtle)] p-4 text-xs leading-relaxed text-[var(--color-text-secondary)]">
            <p className="flex items-center gap-1.5 font-semibold text-[var(--color-error-text)]">
              <AlertTriangle className="h-4 w-4 shrink-0" strokeWidth={1.75} aria-hidden="true" />
              <span>Please review what happens when you confirm deletion:</span>
            </p>
            <ul className="mt-2 list-disc space-y-1 pl-5">
              <li>Your account is deactivated immediately and cannot be signed into.</li>
              <li>All active refresh tokens and browser sessions are revoked immediately.</li>
              <li>
                Your uploaded profile picture is deleted immediately and mutable profile details
                (phone, bio, location, job title, company) are scrubbed.
              </li>
              <li>
                Your deactivated account record is marked for final purge after a 30-day retention
                window. Minimal non-secret security audit records are retained for legal and fraud
                accountability without passwords or tokens.
              </li>
              <li>Download a personal data export first if you want a copy of your data.</li>
            </ul>
          </div>

          <AuthStatusBanner variant="error" message={deleteError} />

          {!deletionRequest ? (
            <form onSubmit={handleRequestDeletion} noValidate className="space-y-4">
              <Textarea
                name="deletion_reason"
                label="Reason for leaving"
                placeholder="Optional feedback..."
                rows={2}
                maxLength={500}
                optional
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                disabled={requestingDelete}
              />
              <Input
                name="step1_password"
                type="password"
                label="Confirm your current password to begin"
                placeholder="Enter your password"
                autoComplete="current-password"
                required
                leftIcon={<Lock className="h-4 w-4" strokeWidth={1.75} />}
                value={step1Password}
                onChange={(e) => {
                  setStep1Password(e.target.value);
                  if (deleteFieldErrors.current_password) {
                    setDeleteFieldErrors((prev) => ({ ...prev, current_password: '' }));
                  }
                }}
                error={deleteFieldErrors.current_password}
                disabled={requestingDelete}
              />
              <div className="flex justify-end">
                <Button
                  type="submit"
                  variant="destructive"
                  size="sm"
                  loading={requestingDelete}
                  disabled={requestingDelete}
                  leftIcon={
                    !requestingDelete ? <Trash2 className="h-3.5 w-3.5" strokeWidth={1.75} /> : null
                  }
                >
                  {requestingDelete ? 'Verifying...' : 'Request account deletion'}
                </Button>
              </div>
            </form>
          ) : (
            <form onSubmit={handleConfirmDeletion} noValidate className="space-y-4">
              <Divider label="Final confirmation required" />
              <p className="text-xs text-[var(--color-text-secondary)]">
                A short-lived single-use confirmation token has been issued for this session
                (expires in 15 minutes). Re-enter your password and type{' '}
                <strong className="font-code font-semibold text-[var(--color-text-primary)]">
                  {ACCOUNT_DELETION_PHRASE}
                </strong>{' '}
                to permanently deactivate your account.
              </p>

              <Input
                name="confirm_phrase"
                label={`Type "${ACCOUNT_DELETION_PHRASE}"`}
                placeholder={ACCOUNT_DELETION_PHRASE}
                required
                value={confirmationPhrase}
                onChange={(e) => {
                  setConfirmationPhrase(e.target.value);
                  if (deleteFieldErrors.confirmation_phrase) {
                    setDeleteFieldErrors((prev) => ({ ...prev, confirmation_phrase: '' }));
                  }
                }}
                error={deleteFieldErrors.confirmation_phrase}
                disabled={confirmingDelete}
              />

              <Input
                name="confirm_password"
                type="password"
                label="Re-enter current password"
                placeholder="Enter your current password"
                autoComplete="current-password"
                required
                leftIcon={<Lock className="h-4 w-4" strokeWidth={1.75} />}
                value={confirmPassword}
                onChange={(e) => {
                  setConfirmPassword(e.target.value);
                  if (deleteFieldErrors.current_password) {
                    setDeleteFieldErrors((prev) => ({ ...prev, current_password: '' }));
                  }
                }}
                error={deleteFieldErrors.current_password}
                disabled={confirmingDelete}
              />

              <CardFooter className="border-t-0 px-0 pt-1 pb-0">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  disabled={confirmingDelete}
                  onClick={() => {
                    setDeletionRequest(null);
                    setConfirmPassword('');
                    setConfirmationPhrase('');
                    setDeleteError('');
                    setDeleteFieldErrors({});
                  }}
                >
                  Cancel deletion
                </Button>
                <Button
                  type="submit"
                  variant="destructive"
                  size="sm"
                  loading={confirmingDelete}
                  disabled={confirmingDelete}
                >
                  {confirmingDelete ? 'Deactivating account...' : 'Confirm permanent deletion'}
                </Button>
              </CardFooter>
            </form>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
