import { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ArrowLeft, Check, RefreshCw, Save } from 'lucide-react';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { useAuth } from '@/hooks/useAuth';
import { useUserProfile } from '@/hooks/useUserProfile';
import { useToast } from '@/hooks/useToast';
import { extractFieldErrors, getUserInitials } from '@/utils/authValidation';
import { validateProfileForm } from '@/utils/profileValidation';
import {
  EDUCATION_LEVEL_OPTIONS,
  EMPLOYMENT_STATUS_OPTIONS,
  EXPERIENCE_LEVEL_OPTIONS,
  INDUSTRY_OPTIONS,
  LANGUAGE_OPTIONS,
  USE_CASE_OPTIONS,
  getTimezoneOptions,
} from '@/constants/profileOptions';
import PageContainer from '@/components/layout/PageContainer';
import PageHeader from '@/components/layout/PageHeader';
import ResponsiveGrid from '@/components/layout/ResponsiveGrid';
import AvatarUploader from '@/components/profile/AvatarUploader';
import AuthStatusBanner from '@/components/auth/AuthStatusBanner';
import {
  Button,
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
  ErrorState,
  Input,
  Progress,
  Select,
  Skeleton,
  Textarea,
} from '@/components/ui';
import { cn } from '@/utils/cn';

function mapProfileToForm(profile, user) {
  return {
    full_name: profile?.full_name || user?.full_name || '',
    phone_number: profile?.phone_number || '',
    country: profile?.country || '',
    state: profile?.state || '',
    city: profile?.city || '',
    timezone: profile?.timezone || 'UTC',
    preferred_language: profile?.preferred_language || 'en',
    bio: profile?.bio || '',
    job_title: profile?.job_title || '',
    company: profile?.company || '',
    industry: profile?.industry || '',
    experience_level: profile?.experience_level || '',
    employment_status: profile?.employment_status || '',
    education_level: profile?.education_level || '',
    use_cases: Array.isArray(profile?.use_cases) ? profile.use_cases : [],
    other_use_case: profile?.other_use_case || '',
  };
}

export default function ProfileEditPage() {
  useDocumentTitle('Edit Profile');
  const navigate = useNavigate();
  const { user } = useAuth();
  const {
    profile,
    isLoading,
    error,
    reloadProfileData,
    updateProfile,
    uploadAvatar,
    removeAvatar,
  } = useUserProfile();
  const { showToast } = useToast();

  const [form, setForm] = useState(() => mapProfileToForm(profile, user));
  const [baseline, setBaseline] = useState(() => JSON.stringify(mapProfileToForm(profile, user)));
  const [fieldErrors, setFieldErrors] = useState({});
  const [formError, setFormError] = useState('');
  const [versionConflict, setVersionConflict] = useState(false);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (profile) {
      const next = mapProfileToForm(profile, user);
      setForm(next);
      setBaseline(JSON.stringify(next));
    }
  }, [profile, user]);

  const isDirty = useMemo(() => JSON.stringify(form) !== baseline, [form, baseline]);
  const timezoneOptions = useMemo(() => getTimezoneOptions([form.timezone]), [form.timezone]);

  const handleFieldChange = (name, value) => {
    setForm((prev) => ({ ...prev, [name]: value }));
    if (fieldErrors[name]) {
      setFieldErrors((prev) => ({ ...prev, [name]: '' }));
    }
    if (formError) {
      setFormError('');
      setVersionConflict(false);
    }
  };

  const toggleUseCase = (slug) => {
    setForm((prev) => {
      const current = Array.isArray(prev.use_cases) ? prev.use_cases : [];
      const next = current.includes(slug)
        ? current.filter((item) => item !== slug)
        : [...current, slug];
      return {
        ...prev,
        use_cases: next,
        other_use_case: next.includes('other') ? prev.other_use_case : '',
      };
    });
  };

  const handleCancel = () => {
    if (profile) {
      const reset = mapProfileToForm(profile, user);
      setForm(reset);
      setBaseline(JSON.stringify(reset));
    }
    setFieldErrors({});
    setFormError('');
    setVersionConflict(false);
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    const errors = validateProfileForm(form);
    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors);
      setFormError('Please correct the highlighted fields before saving.');
      return;
    }

    setSaving(true);
    setFieldErrors({});
    setFormError('');
    setVersionConflict(false);

    try {
      const payload = {
        full_name: form.full_name.trim(),
        phone_number: form.phone_number.trim(),
        country: form.country.trim(),
        state: form.state.trim(),
        city: form.city.trim(),
        timezone: form.timezone,
        preferred_language: form.preferred_language,
        bio: form.bio.trim(),
        job_title: form.job_title.trim(),
        company: form.company.trim(),
        industry: form.industry,
        experience_level: form.experience_level,
        employment_status: form.employment_status,
        education_level: form.education_level,
        use_cases: form.use_cases,
        other_use_case: form.use_cases.includes('other') ? form.other_use_case.trim() : '',
      };
      if (profile?.version) {
        payload.expected_version = profile.version;
      }

      const res = await updateProfile(payload);
      const updated = res?.data?.profile;
      if (updated) {
        const synced = mapProfileToForm(updated, res?.data?.user || user);
        setForm(synced);
        setBaseline(JSON.stringify(synced));
      }
      showToast({
        title: 'Profile saved',
        description: 'Your personal and professional information has been updated.',
        variant: 'success',
      });
    } catch (err) {
      if (err?.status === 409 || err?.code === 'VERSION_CONFLICT') {
        setVersionConflict(true);
        setFormError(
          err?.message ||
            'Your profile was changed in another tab or session. Reload to review the latest version.',
        );
        return;
      }
      const mapped = extractFieldErrors(err?.errors);
      if (Object.keys(mapped).length > 0) {
        setFieldErrors(mapped);
      }
      setFormError(err?.message || 'Unable to save your profile right now.');
    } finally {
      setSaving(false);
    }
  };

  const handleAvatarUpload = async (file) => {
    await uploadAvatar(file);
    showToast({
      title: 'Profile picture updated',
      description: 'Your new private profile photo has been saved.',
      variant: 'success',
    });
  };

  const handleAvatarRemove = async () => {
    await removeAvatar();
    showToast({
      title: 'Profile picture removed',
      description: 'Your profile now displays your initials.',
      variant: 'info',
    });
  };

  if (isLoading && !profile) {
    return (
      <PageContainer size="settings">
        <Skeleton className="h-10 w-56" />
        <Skeleton className="mt-5 h-64 w-full" />
      </PageContainer>
    );
  }

  if (error && !profile) {
    return (
      <PageContainer size="settings">
        <ErrorState
          title="Unable to load profile editor"
          description={error}
          onRetry={reloadProfileData}
        />
      </PageContainer>
    );
  }

  const completionPct = Number(profile?.profile_completion_percentage ?? 0);

  return (
    <PageContainer size="settings">
      <PageHeader
        breadcrumbs={[
          { label: 'Account' },
          { label: 'Profile', to: '/app/profile' },
          { label: 'Edit' },
        ]}
        title="Edit profile"
        description="Update your avatar, personal contact details, professional role, and use cases."
        actions={
          <Button
            type="button"
            variant="outline"
            size="sm"
            leftIcon={<ArrowLeft className="h-3.5 w-3.5" strokeWidth={1.75} />}
            onClick={() => navigate('/app/profile')}
          >
            Back to overview
          </Button>
        }
      />

      <div className="space-y-6">
        {/* Completion progress + Avatar */}
        <Card>
          <CardHeader>
            <CardTitle>Photo &amp; completion</CardTitle>
            <CardDescription>
              Profile pictures are stored privately and accessible only while you are signed in.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-5">
            <AvatarUploader
              displayName={profile?.full_name || user?.full_name || user?.email || ''}
              initials={getUserInitials(user)}
              avatarUrl={profile?.avatar_url || ''}
              hasAvatar={Boolean(profile?.has_avatar)}
              avatarSizeBytes={profile?.avatar_size_bytes || 0}
              onUpload={handleAvatarUpload}
              onRemove={handleAvatarRemove}
            />
            <Progress
              value={completionPct}
              max={100}
              label="Current profile completion"
              valueText={`${completionPct}%`}
              tone={completionPct >= 80 ? 'success' : 'primary'}
            />
          </CardContent>
        </Card>

        {/* Main edit form */}
        <form onSubmit={handleSubmit} noValidate className="space-y-6">
          <AuthStatusBanner
            variant="error"
            message={formError}
            action={
              versionConflict ? (
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  leftIcon={<RefreshCw className="h-3.5 w-3.5" strokeWidth={1.75} />}
                  onClick={async () => {
                    await reloadProfileData();
                    setFormError('');
                    setVersionConflict(false);
                  }}
                >
                  Reload latest
                </Button>
              ) : null
            }
          />

          <Card>
            <CardHeader>
              <CardTitle>Personal information</CardTitle>
              <CardDescription>
                Email address changes use a separate verified workflow in{' '}
                <Link
                  to="/app/settings/account"
                  className="font-medium text-[var(--color-primary-soft-text)] hover:underline"
                >
                  Account settings
                </Link>
                .
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <ResponsiveGrid cols={2} gap="sm">
                <Input
                  name="full_name"
                  label="Full name"
                  required
                  value={form.full_name}
                  onChange={(e) => handleFieldChange('full_name', e.target.value)}
                  error={fieldErrors.full_name}
                  disabled={saving}
                />
                <Input
                  name="email"
                  type="email"
                  label="Email address"
                  value={profile?.email || user?.email || ''}
                  disabled
                  helperText="Verified sign-in email (read-only here)."
                />
              </ResponsiveGrid>

              <ResponsiveGrid cols={2} gap="sm">
                <Input
                  name="phone_number"
                  type="tel"
                  label="Phone number"
                  placeholder="+1 (555) 234-5678"
                  optional
                  value={form.phone_number}
                  onChange={(e) => handleFieldChange('phone_number', e.target.value)}
                  error={fieldErrors.phone_number}
                  disabled={saving}
                />
                <Select
                  name="preferred_language"
                  label="Preferred language"
                  options={LANGUAGE_OPTIONS}
                  value={form.preferred_language}
                  onChange={(e) => handleFieldChange('preferred_language', e.target.value)}
                  error={fieldErrors.preferred_language}
                  disabled={saving}
                />
              </ResponsiveGrid>

              <ResponsiveGrid cols={3} gap="sm">
                <Input
                  name="country"
                  label="Country"
                  placeholder="United States"
                  optional
                  value={form.country}
                  onChange={(e) => handleFieldChange('country', e.target.value)}
                  error={fieldErrors.country}
                  disabled={saving}
                />
                <Input
                  name="state"
                  label="State / region"
                  placeholder="California"
                  optional
                  value={form.state}
                  onChange={(e) => handleFieldChange('state', e.target.value)}
                  error={fieldErrors.state}
                  disabled={saving}
                />
                <Input
                  name="city"
                  label="City"
                  placeholder="San Francisco"
                  optional
                  value={form.city}
                  onChange={(e) => handleFieldChange('city', e.target.value)}
                  error={fieldErrors.city}
                  disabled={saving}
                />
              </ResponsiveGrid>

              <Select
                name="timezone"
                label="Time zone"
                required
                options={timezoneOptions}
                value={form.timezone}
                onChange={(e) => handleFieldChange('timezone', e.target.value)}
                error={fieldErrors.timezone}
                helperText="Syncs automatically with your application time zone preference."
                disabled={saving}
              />

              <Textarea
                name="bio"
                label="Bio / about"
                placeholder="Share a brief summary of your role or communication focus..."
                rows={4}
                maxLength={1000}
                showCount
                optional
                value={form.bio}
                onChange={(e) => handleFieldChange('bio', e.target.value)}
                error={fieldErrors.bio}
                disabled={saving}
              />
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Professional details</CardTitle>
              <CardDescription>
                Helps personalize templates and AI writing context in upcoming phases.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <ResponsiveGrid cols={2} gap="sm">
                <Input
                  name="job_title"
                  label="Job title"
                  placeholder="Senior Software Engineer"
                  optional
                  value={form.job_title}
                  onChange={(e) => handleFieldChange('job_title', e.target.value)}
                  error={fieldErrors.job_title}
                  disabled={saving}
                />
                <Input
                  name="company"
                  label="Company / organization"
                  placeholder="Acme Inc."
                  optional
                  value={form.company}
                  onChange={(e) => handleFieldChange('company', e.target.value)}
                  error={fieldErrors.company}
                  disabled={saving}
                />
              </ResponsiveGrid>

              <ResponsiveGrid cols={2} gap="sm">
                <Select
                  name="industry"
                  label="Industry"
                  optional
                  options={INDUSTRY_OPTIONS}
                  value={form.industry}
                  onChange={(e) => handleFieldChange('industry', e.target.value)}
                  error={fieldErrors.industry}
                  disabled={saving}
                />
                <Select
                  name="experience_level"
                  label="Experience level"
                  optional
                  options={EXPERIENCE_LEVEL_OPTIONS}
                  value={form.experience_level}
                  onChange={(e) => handleFieldChange('experience_level', e.target.value)}
                  error={fieldErrors.experience_level}
                  disabled={saving}
                />
              </ResponsiveGrid>

              <ResponsiveGrid cols={2} gap="sm">
                <Select
                  name="employment_status"
                  label="Employment status"
                  optional
                  options={EMPLOYMENT_STATUS_OPTIONS}
                  value={form.employment_status}
                  onChange={(e) => handleFieldChange('employment_status', e.target.value)}
                  error={fieldErrors.employment_status}
                  disabled={saving}
                />
                <Select
                  name="education_level"
                  label="Education level"
                  optional
                  options={EDUCATION_LEVEL_OPTIONS}
                  value={form.education_level}
                  onChange={(e) => handleFieldChange('education_level', e.target.value)}
                  error={fieldErrors.education_level}
                  disabled={saving}
                />
              </ResponsiveGrid>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Interests &amp; use cases</CardTitle>
              <CardDescription>Select all email categories relevant to your work.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                {USE_CASE_OPTIONS.map((item) => {
                  const selected = form.use_cases.includes(item.value);
                  return (
                    <button
                      key={item.value}
                      type="button"
                      role="checkbox"
                      aria-checked={selected}
                      disabled={saving}
                      onClick={() => toggleUseCase(item.value)}
                      className={cn(
                        'flex items-center gap-2.5 rounded-[var(--radius-md)] border px-3 py-2.5 text-left text-[13px] font-medium transition-colors',
                        selected
                          ? 'border-[var(--color-primary)] bg-[var(--color-primary-soft)] text-[var(--color-primary-soft-text)]'
                          : 'border-[var(--color-border)] bg-[var(--color-surface)] text-[var(--color-text-secondary)] hover:border-[var(--color-border-strong)] hover:text-[var(--color-text-primary)]',
                      )}
                    >
                      <span
                        aria-hidden="true"
                        className={cn(
                          'inline-flex h-4 w-4 shrink-0 items-center justify-center rounded-[4px] border',
                          selected
                            ? 'border-[var(--color-primary)] bg-[var(--color-primary)] text-[var(--color-primary-foreground)]'
                            : 'border-[var(--color-border-strong)] bg-[var(--color-surface)]',
                        )}
                      >
                        {selected && <Check className="h-3 w-3" strokeWidth={2.75} />}
                      </span>
                      <span className="truncate">{item.label}</span>
                    </button>
                  );
                })}
              </div>

              {form.use_cases.includes('other') && (
                <Input
                  name="other_use_case"
                  label="Other use case"
                  placeholder="Describe your communication workflow"
                  maxLength={160}
                  optional
                  value={form.other_use_case}
                  onChange={(e) => handleFieldChange('other_use_case', e.target.value)}
                  disabled={saving}
                />
              )}
            </CardContent>
            <CardFooter className="flex-wrap gap-2">
              <span className="text-xs text-[var(--color-text-muted)]">
                {isDirty ? 'You have unsaved changes.' : 'All changes saved.'}
              </span>
              <div className="flex items-center gap-2">
                <Button
                  type="button"
                  variant="outline"
                  onClick={handleCancel}
                  disabled={!isDirty || saving}
                >
                  Cancel
                </Button>
                <Button
                  type="submit"
                  variant="primary"
                  loading={saving}
                  disabled={!isDirty || saving}
                  leftIcon={!saving ? <Save className="h-4 w-4" strokeWidth={1.75} /> : null}
                >
                  {saving ? 'Saving...' : 'Save changes'}
                </Button>
              </div>
            </CardFooter>
          </Card>
        </form>
      </div>
    </PageContainer>
  );
}
