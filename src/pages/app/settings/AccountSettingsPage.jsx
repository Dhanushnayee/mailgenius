import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { CheckCircle2, KeyRound, Lock, Mail, Save, ShieldCheck } from 'lucide-react';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { useAuth } from '@/hooks/useAuth';
import { useUserProfile } from '@/hooks/useUserProfile';
import { useToast } from '@/hooks/useToast';
import { profileService } from '@/services/profileService';
import { extractFieldErrors, normalizeEmail, validateFullName } from '@/utils/authValidation';
import {
  formatAccountDate,
  validateEmailChangeRequestForm,
  validatePhoneNumber,
} from '@/utils/profileValidation';
import ResponsiveGrid from '@/components/layout/ResponsiveGrid';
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
  ErrorState,
  Input,
  Skeleton,
} from '@/components/ui';

export default function AccountSettingsPage() {
  useDocumentTitle('Account Settings');
  const { user } = useAuth();
  const { profile, preferences, isLoading, error, reloadProfileData, updateProfile, syncFromBundle } =
    useUserProfile();
  const { showToast } = useToast();

  // Personal contact details form
  const [fullName, setFullName] = useState(profile?.full_name || user?.full_name || '');
  const [phoneNumber, setPhoneNumber] = useState(profile?.phone_number || '');
  const [detailsErrors, setDetailsErrors] = useState({});
  const [detailsFormError, setDetailsFormError] = useState('');
  const [savingDetails, setSavingDetails] = useState(false);

  // Verified email change flow
  const [newEmail, setNewEmail] = useState('');
  const [currentPassword, setCurrentPassword] = useState('');
  const [pendingEmail, setPendingEmail] = useState(profile?.pending_email_change?.new_email || '');
  const [otp, setOtp] = useState('');
  const [emailErrors, setEmailErrors] = useState({});
  const [emailBannerError, setEmailBannerError] = useState('');
  const [emailBannerInfo, setEmailBannerInfo] = useState('');
  const [requestingEmail, setRequestingEmail] = useState(false);
  const [confirmingEmail, setConfirmingEmail] = useState(false);

  useEffect(() => {
    if (profile) {
      setFullName(profile.full_name || user?.full_name || '');
      setPhoneNumber(profile.phone_number || '');
      setPendingEmail(profile.pending_email_change?.new_email || '');
    }
  }, [profile, user]);

  const detailsDirty =
    fullName.trim() !== (profile?.full_name || user?.full_name || '').trim() ||
    phoneNumber.trim() !== (profile?.phone_number || '').trim();

  const handleSaveDetails = async (event) => {
    event.preventDefault();
    const errs = {};
    const nameErr = validateFullName(fullName);
    if (nameErr) {
      errs.full_name = nameErr;
    }
    const phoneErr = validatePhoneNumber(phoneNumber);
    if (phoneErr) {
      errs.phone_number = phoneErr;
    }
    if (Object.keys(errs).length > 0) {
      setDetailsErrors(errs);
      setDetailsFormError('Please correct the highlighted fields.');
      return;
    }

    setSavingDetails(true);
    setDetailsErrors({});
    setDetailsFormError('');
    try {
      await updateProfile({
        full_name: fullName.trim(),
        phone_number: phoneNumber.trim(),
        ...(profile?.version ? { expected_version: profile.version } : {}),
      });
      showToast({
        title: 'Account details saved',
        description: 'Your name and phone number have been updated.',
        variant: 'success',
      });
    } catch (err) {
      const mapped = extractFieldErrors(err?.errors);
      if (Object.keys(mapped).length > 0) {
        setDetailsErrors(mapped);
      }
      setDetailsFormError(err?.message || 'Unable to update account details.');
    } finally {
      setSavingDetails(false);
    }
  };

  const handleRequestEmailChange = async (event) => {
    event.preventDefault();
    const errs = validateEmailChangeRequestForm({
      currentPassword,
      newEmail,
      currentEmail: profile?.email || user?.email,
    });
    if (Object.keys(errs).length > 0) {
      setEmailErrors(errs);
      setEmailBannerError('Please enter your current password and a valid new email address.');
      return;
    }

    setRequestingEmail(true);
    setEmailErrors({});
    setEmailBannerError('');
    setEmailBannerInfo('');
    try {
      const res = await profileService.requestEmailChange({
        currentPassword,
        newEmail: normalizeEmail(newEmail),
      });
      const target = res?.data?.pending_email || normalizeEmail(newEmail);
      setPendingEmail(target);
      setCurrentPassword('');
      setNewEmail('');
      setOtp('');
      setEmailBannerInfo(
        res?.message ||
          `We sent a 6-digit verification code to ${target}. Your current email stays active until confirmed.`,
      );
      showToast({
        title: 'Verification code sent',
        description: `Check ${target} for your 6-digit confirmation code.`,
        variant: 'info',
      });
    } catch (err) {
      const mapped = extractFieldErrors(err?.errors);
      if (Object.keys(mapped).length > 0) {
        setEmailErrors(mapped);
      }
      setEmailBannerError(err?.message || 'Unable to initiate email address change.');
    } finally {
      setRequestingEmail(false);
    }
  };

  const handleConfirmEmailChange = async (event) => {
    event.preventDefault();
    if (!/^\d{6}$/.test(otp.trim())) {
      setEmailErrors({ otp: 'Enter the 6-digit numeric verification code.' });
      setEmailBannerError('Please enter the 6-digit verification code sent to your new email.');
      return;
    }

    setConfirmingEmail(true);
    setEmailErrors({});
    setEmailBannerError('');
    setEmailBannerInfo('');
    try {
      const res = await profileService.confirmEmailChange({ otp: otp.trim() });
      const nextUser = res?.data?.user;
      const nextProfile = res?.data?.profile;
      if (nextProfile || nextUser) {
        syncFromBundle({ profile: nextProfile, user: nextUser });
      }
      setPendingEmail('');
      setOtp('');
      setEmailBannerInfo('Your verified email address has been updated.');
      showToast({
        title: 'Email address updated',
        description: 'A security notice was sent to your previous email address.',
        variant: 'success',
      });
    } catch (err) {
      const mapped = extractFieldErrors(err?.errors);
      if (Object.keys(mapped).length > 0) {
        setEmailErrors(mapped);
      }
      setEmailBannerError(err?.message || 'Could not confirm email address change.');
    } finally {
      setConfirmingEmail(false);
    }
  };

  if (isLoading && !profile) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-44 w-full" />
        <Skeleton className="h-44 w-full" />
      </div>
    );
  }

  if (error && !profile) {
    return <ErrorState title="Could not load account settings" description={error} onRetry={reloadProfileData} />;
  }

  const dateFormat = preferences?.date_format || 'MMM D, YYYY';

  return (
    <div className="space-y-6">
      {/* Personal details */}
      <form onSubmit={handleSaveDetails} noValidate>
        <Card>
          <CardHeader>
            <CardTitle as="h2">Personal details</CardTitle>
            <CardDescription>
              Core contact information on your account. For bio, avatar, and professional fields,
              open{' '}
              <Link
                to="/app/profile/edit"
                className="font-medium text-[var(--color-primary-soft-text)] hover:underline"
              >
                Edit profile
              </Link>
              .
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <AuthStatusBanner variant="error" message={detailsFormError} />
            <ResponsiveGrid cols={2} gap="sm">
              <Input
                name="full_name"
                label="Full name"
                required
                value={fullName}
                onChange={(e) => {
                  setFullName(e.target.value);
                  if (detailsErrors.full_name) {
                    setDetailsErrors((prev) => ({ ...prev, full_name: '' }));
                  }
                }}
                error={detailsErrors.full_name}
                disabled={savingDetails}
              />
              <Input
                name="phone_number"
                type="tel"
                label="Phone number"
                placeholder="+1 (555) 234-5678"
                optional
                value={phoneNumber}
                onChange={(e) => {
                  setPhoneNumber(e.target.value);
                  if (detailsErrors.phone_number) {
                    setDetailsErrors((prev) => ({ ...prev, phone_number: '' }));
                  }
                }}
                error={detailsErrors.phone_number}
                disabled={savingDetails}
              />
            </ResponsiveGrid>
            <Input
              name="current_email_readonly"
              label="Current verified email"
              type="email"
              value={profile?.email || user?.email || ''}
              disabled
            />
          </CardContent>
          <CardFooter className="flex-wrap gap-2">
            <span className="text-xs text-[var(--color-text-muted)]">
              {detailsDirty ? 'Unsaved changes' : 'Up to date'}
            </span>
            <div className="flex items-center gap-2">
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={!detailsDirty || savingDetails}
                onClick={() => {
                  setFullName(profile?.full_name || user?.full_name || '');
                  setPhoneNumber(profile?.phone_number || '');
                  setDetailsErrors({});
                  setDetailsFormError('');
                }}
              >
                Cancel
              </Button>
              <Button
                type="submit"
                size="sm"
                loading={savingDetails}
                disabled={!detailsDirty || savingDetails}
                leftIcon={!savingDetails ? <Save className="h-3.5 w-3.5" strokeWidth={1.75} /> : null}
              >
                {savingDetails ? 'Saving...' : 'Save details'}
              </Button>
            </div>
          </CardFooter>
        </Card>
      </form>

      {/* Account metadata */}
      <Card>
        <CardHeader>
          <CardTitle as="h2">Account information</CardTitle>
          <CardDescription>
            System-managed verification, role, and creation metadata. Account roles are managed by
            the backend and cannot be self-promoted.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <dl className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <dt className="text-xs text-[var(--color-text-muted)]">Account created</dt>
              <dd className="mt-1 text-sm font-medium text-[var(--color-text-primary)]">
                {formatAccountDate(profile?.date_joined || user?.date_joined, dateFormat)}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-[var(--color-text-muted)]">Email verification</dt>
              <dd className="mt-1">
                {profile?.is_email_verified ? (
                  <Badge
                    variant="success"
                    icon={<CheckCircle2 className="h-3 w-3" strokeWidth={2} />}
                  >
                    Verified
                  </Badge>
                ) : (
                  <Badge variant="warning">Pending verification</Badge>
                )}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-[var(--color-text-muted)]">Account status</dt>
              <dd className="mt-1">
                <Badge
                  variant={profile?.account_status === 'active' ? 'success' : 'neutral'}
                  icon={<ShieldCheck className="h-3 w-3" strokeWidth={2} />}
                >
                  {profile?.account_status === 'active'
                    ? 'Active'
                    : profile?.account_status || 'Active'}
                </Badge>
              </dd>
            </div>
            <div>
              <dt className="text-xs text-[var(--color-text-muted)]">Account role</dt>
              <dd className="mt-1 text-sm font-medium text-[var(--color-text-primary)]">
                {profile?.role_label || user?.role_label || 'Individual user'}
              </dd>
            </div>
          </dl>
        </CardContent>
      </Card>

      {/* Verified email change */}
      <Card>
        <CardHeader>
          <CardTitle as="h2">Change email address</CardTitle>
          <CardDescription>
            Requires your current password and a 6-digit verification code sent to the new address.
            Your current email remains unchanged until verification succeeds.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <AuthStatusBanner variant="info" message={emailBannerInfo} />
          <AuthStatusBanner variant="error" message={emailBannerError} />

          <form onSubmit={handleRequestEmailChange} noValidate className="space-y-4">
            <ResponsiveGrid cols={2} gap="sm">
              <Input
                name="new_email"
                type="email"
                label="New email address"
                placeholder="new.email@company.com"
                leftIcon={<Mail className="h-4 w-4" strokeWidth={1.75} />}
                value={newEmail}
                onChange={(e) => {
                  setNewEmail(e.target.value);
                  if (emailErrors.new_email) {
                    setEmailErrors((prev) => ({ ...prev, new_email: '' }));
                  }
                }}
                error={emailErrors.new_email}
                disabled={requestingEmail || confirmingEmail}
              />
              <Input
                name="current_password"
                type="password"
                label="Current password"
                placeholder="Confirm your password"
                autoComplete="current-password"
                leftIcon={<Lock className="h-4 w-4" strokeWidth={1.75} />}
                value={currentPassword}
                onChange={(e) => {
                  setCurrentPassword(e.target.value);
                  if (emailErrors.current_password) {
                    setEmailErrors((prev) => ({ ...prev, current_password: '' }));
                  }
                }}
                error={emailErrors.current_password}
                disabled={requestingEmail || confirmingEmail}
              />
            </ResponsiveGrid>
            <div className="flex justify-end">
              <Button
                type="submit"
                variant="outline"
                size="sm"
                loading={requestingEmail}
                disabled={requestingEmail || confirmingEmail}
              >
                {requestingEmail ? 'Sending code...' : 'Send verification code'}
              </Button>
            </div>
          </form>

          {pendingEmail && (
            <>
              <Divider label={`Pending verification: ${pendingEmail}`} />
              <form
                onSubmit={handleConfirmEmailChange}
                noValidate
                className="flex flex-col items-stretch gap-3 sm:flex-row sm:items-end"
              >
                <div className="flex-1">
                  <Input
                    name="email_change_otp"
                    type="text"
                    inputMode="numeric"
                    maxLength={6}
                    label="6-digit verification code"
                    placeholder="000000"
                    leftIcon={<KeyRound className="h-4 w-4" strokeWidth={1.75} />}
                    inputClassName="font-code tracking-[0.25em] font-semibold tabular-nums"
                    value={otp}
                    onChange={(e) => {
                      setOtp(e.target.value.replace(/\D/g, '').slice(0, 6));
                      if (emailErrors.otp) {
                        setEmailErrors((prev) => ({ ...prev, otp: '' }));
                      }
                    }}
                    error={emailErrors.otp}
                    disabled={confirmingEmail}
                  />
                </div>
                <Button
                  type="submit"
                  variant="primary"
                  loading={confirmingEmail}
                  disabled={confirmingEmail}
                >
                  {confirmingEmail ? 'Confirming...' : 'Confirm new email'}
                </Button>
              </form>
            </>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
