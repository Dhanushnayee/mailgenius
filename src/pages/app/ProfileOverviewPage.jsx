import { Link } from 'react-router-dom';
import {
  Briefcase,
  CheckCircle2,
  Edit3,
  Globe,
  Mail,
  MapPin,
  PenLine,
  Phone,
  RotateCcw,
  Settings,
  ShieldCheck,
} from 'lucide-react';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { useAuth } from '@/hooks/useAuth';
import { useUserProfile } from '@/hooks/useUserProfile';
import { resolveAvatarUrl } from '@/services/profileService';
import { getUserInitials } from '@/utils/authValidation';
import { formatAccountDate } from '@/utils/profileValidation';
import {
  EDUCATION_LEVEL_OPTIONS,
  EMAIL_LENGTH_OPTIONS,
  EMAIL_TONE_OPTIONS,
  EMPLOYMENT_STATUS_OPTIONS,
  EXPERIENCE_LEVEL_OPTIONS,
  INDUSTRY_OPTIONS,
  LANGUAGE_OPTIONS,
  PROFILE_FIELD_LABELS,
  SIGNATURE_BEHAVIOR_OPTIONS,
  USE_CASE_OPTIONS,
  findOptionLabel,
} from '@/constants/profileOptions';
import PageContainer from '@/components/layout/PageContainer';
import PageHeader from '@/components/layout/PageHeader';
import ResponsiveGrid from '@/components/layout/ResponsiveGrid';
import {
  Avatar,
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  Divider,
  ErrorState,
  Progress,
  Skeleton,
} from '@/components/ui';

function DetailItem({ label, value, icon: Icon = null }) {
  return (
    <div className="min-w-0">
      <dt className="flex items-center gap-1.5 text-xs text-[var(--color-text-muted)]">
        {Icon && <Icon className="h-3.5 w-3.5 shrink-0" strokeWidth={1.75} aria-hidden="true" />}
        <span>{label}</span>
      </dt>
      <dd className="mt-1 truncate text-[13px] font-medium text-[var(--color-text-primary)]">
        {value || <span className="font-normal text-[var(--color-text-muted)]">Not provided</span>}
      </dd>
    </div>
  );
}

export default function ProfileOverviewPage() {
  useDocumentTitle('Profile');
  const { user } = useAuth();
  const { profile, preferences, isLoading, error, reloadProfileData } = useUserProfile();

  if (isLoading && !profile) {
    return (
      <PageContainer size="wide">
        <div className="space-y-5">
          <Skeleton className="h-10 w-64" />
          <Skeleton className="h-40 w-full" />
          <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
            <Skeleton className="h-56 w-full" />
            <Skeleton className="h-56 w-full" />
          </div>
        </div>
      </PageContainer>
    );
  }

  if (error && !profile) {
    return (
      <PageContainer size="wide">
        <ErrorState
          title="Unable to load your profile"
          description={error}
          onRetry={reloadProfileData}
        />
      </PageContainer>
    );
  }

  const displayName = profile?.full_name || user?.full_name || user?.email || 'Account';
  const avatarSrc = profile?.has_avatar ? resolveAvatarUrl(profile.avatar_url) : '';
  const completionPct = Number(profile?.profile_completion_percentage ?? 0);
  const missingFields = Array.isArray(profile?.missing_fields) ? profile.missing_fields : [];
  const locationText = [profile?.city, profile?.state, profile?.country]
    .filter(Boolean)
    .join(', ');
  const dateFormat = preferences?.date_format || 'MMM D, YYYY';
  const useCases = Array.isArray(profile?.use_cases) ? profile.use_cases : [];

  return (
    <PageContainer size="wide">
      <PageHeader
        breadcrumbs={[{ label: 'Account' }, { label: 'Profile' }]}
        title="Profile overview"
        description="Your personal identity, professional context, and account completion summary."
        actions={
          <>
            <Button
              to="/app/settings/account"
              variant="outline"
              size="md"
              leftIcon={<Settings className="h-4 w-4" strokeWidth={1.75} />}
            >
              Account settings
            </Button>
            <Button
              to="/app/profile/edit"
              variant="primary"
              size="md"
              leftIcon={<Edit3 className="h-4 w-4" strokeWidth={1.75} />}
            >
              Edit profile
            </Button>
          </>
        }
      />

      <div className="space-y-6">
        {/* Identity hero card */}
        <Card>
          <CardContent className="p-6">
            <div className="flex flex-col gap-5 sm:flex-row sm:items-center sm:justify-between">
              <div className="flex min-w-0 items-center gap-4">
                <Avatar
                  src={avatarSrc}
                  name={displayName}
                  initials={getUserInitials(user)}
                  size="2xl"
                  alt={displayName}
                />
                <div className="min-w-0 space-y-1.5">
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="font-display truncate text-xl font-semibold text-[var(--color-text-primary)]">
                      {displayName}
                    </h2>
                    {profile?.is_email_verified && (
                      <Badge
                        variant="success"
                        icon={<CheckCircle2 className="h-3 w-3" strokeWidth={2} />}
                      >
                        Verified
                      </Badge>
                    )}
                    <Badge variant="neutral">{profile?.role_label || user?.role_label || 'Individual user'}</Badge>
                  </div>
                  <p className="truncate text-sm text-[var(--color-text-secondary)]">
                    {profile?.job_title
                      ? `${profile.job_title}${profile.company ? ` at ${profile.company}` : ''}`
                      : profile?.email || user?.email}
                  </p>
                  <p className="text-xs text-[var(--color-text-muted)]">
                    Member since {formatAccountDate(profile?.date_joined || user?.date_joined, dateFormat)}
                    {profile?.updated_at
                      ? ` · Updated ${formatAccountDate(profile.updated_at, dateFormat)}`
                      : ''}
                  </p>
                </div>
              </div>

              <div className="flex shrink-0 flex-wrap items-center gap-2">
                <Button
                  to="/app/onboarding?restart=1"
                  variant="ghost"
                  size="sm"
                  leftIcon={<RotateCcw className="h-3.5 w-3.5" strokeWidth={1.75} />}
                >
                  Restart onboarding
                </Button>
              </div>
            </div>

            {profile?.bio && (
              <>
                <Divider className="my-5" />
                <div>
                  <p className="text-xs font-medium text-[var(--color-text-muted)]">About</p>
                  <p className="mt-1.5 max-w-3xl text-sm leading-relaxed whitespace-pre-line text-[var(--color-text-secondary)]">
                    {profile.bio}
                  </p>
                </div>
              </>
            )}

            <Divider className="my-5" />

            <div className="space-y-3">
              <Progress
                value={completionPct}
                max={100}
                label="Profile completion"
                valueText={`${completionPct}%`}
                tone={completionPct >= 80 ? 'success' : 'primary'}
              />
              {missingFields.length > 0 ? (
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-[var(--color-text-secondary)]">
                  <p>
                    Remaining fields:{' '}
                    <span className="text-[var(--color-text-primary)]">
                      {missingFields
                        .slice(0, 5)
                        .map((field) => PROFILE_FIELD_LABELS[field] || field)
                        .join(', ')}
                      {missingFields.length > 5 ? ` +${missingFields.length - 5} more` : ''}
                    </span>
                  </p>
                  <Link
                    to="/app/profile/edit"
                    className="font-medium text-[var(--color-primary-soft-text)] hover:underline"
                  >
                    Complete profile
                  </Link>
                </div>
              ) : (
                <p className="text-xs text-[var(--color-text-secondary)]">
                  Your profile is 100% complete.
                </p>
              )}
            </div>
          </CardContent>
        </Card>

        {/* Personal & Professional details */}
        <ResponsiveGrid cols={2} gap="md">
          <Card>
            <CardHeader>
              <CardTitle>Personal information</CardTitle>
              <CardDescription>Contact and locale details linked to your account.</CardDescription>
            </CardHeader>
            <CardContent>
              <dl className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <DetailItem label="Email address" value={profile?.email || user?.email} icon={Mail} />
                <DetailItem label="Phone number" value={profile?.phone_number} icon={Phone} />
                <DetailItem label="Location" value={locationText} icon={MapPin} />
                <DetailItem
                  label="Time zone"
                  value={profile?.timezone?.replace(/_/g, ' ') || 'UTC'}
                  icon={Globe}
                />
                <DetailItem
                  label="Preferred language"
                  value={findOptionLabel(LANGUAGE_OPTIONS, profile?.preferred_language, 'English')}
                />
                <DetailItem
                  label="Account status"
                  value={
                    profile?.account_status === 'active'
                      ? 'Active'
                      : profile?.account_status || 'Active'
                  }
                  icon={ShieldCheck}
                />
              </dl>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Professional background</CardTitle>
              <CardDescription>Context used to tailor future writing tools.</CardDescription>
            </CardHeader>
            <CardContent>
              <dl className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <DetailItem label="Job title" value={profile?.job_title} icon={Briefcase} />
                <DetailItem label="Company / organization" value={profile?.company} />
                <DetailItem
                  label="Industry"
                  value={findOptionLabel(INDUSTRY_OPTIONS, profile?.industry, '')}
                />
                <DetailItem
                  label="Experience level"
                  value={findOptionLabel(EXPERIENCE_LEVEL_OPTIONS, profile?.experience_level, '')}
                />
                <DetailItem
                  label="Employment status"
                  value={findOptionLabel(EMPLOYMENT_STATUS_OPTIONS, profile?.employment_status, '')}
                />
                <DetailItem
                  label="Education level"
                  value={findOptionLabel(EDUCATION_LEVEL_OPTIONS, profile?.education_level, '')}
                />
              </dl>
            </CardContent>
          </Card>
        </ResponsiveGrid>

        {/* Interests & AI writing defaults snapshot */}
        <ResponsiveGrid cols={2} gap="md">
          <Card>
            <CardHeader className="flex-row items-start justify-between gap-3">
              <div>
                <CardTitle>Interests &amp; use cases</CardTitle>
                <CardDescription>Email workflows selected for your workspace.</CardDescription>
              </div>
              <Button to="/app/profile/edit" variant="ghost" size="sm">
                Update
              </Button>
            </CardHeader>
            <CardContent>
              {useCases.length > 0 ? (
                <div className="space-y-3">
                  <div className="flex flex-wrap gap-2">
                    {useCases.map((slug) => (
                      <Badge key={slug} variant="brand">
                        {findOptionLabel(USE_CASE_OPTIONS, slug, slug)}
                      </Badge>
                    ))}
                  </div>
                  {profile?.other_use_case && (
                    <p className="text-xs text-[var(--color-text-secondary)]">
                      Other: {profile.other_use_case}
                    </p>
                  )}
                </div>
              ) : (
                <p className="text-sm text-[var(--color-text-muted)]">
                  No use cases selected yet. Add them in Edit profile or run onboarding.
                </p>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex-row items-start justify-between gap-3">
              <div>
                <CardTitle>AI writing defaults</CardTitle>
                <CardDescription>Saved preferences for upcoming AI email tools.</CardDescription>
              </div>
              <Button
                to="/app/settings/writing"
                variant="ghost"
                size="sm"
                leftIcon={<PenLine className="h-3.5 w-3.5" strokeWidth={1.75} />}
              >
                Configure
              </Button>
            </CardHeader>
            <CardContent>
              <dl className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <DetailItem
                  label="Default tone"
                  value={findOptionLabel(EMAIL_TONE_OPTIONS, preferences?.default_email_tone)}
                />
                <DetailItem
                  label="Default length"
                  value={findOptionLabel(EMAIL_LENGTH_OPTIONS, preferences?.default_email_length)}
                />
                <DetailItem
                  label="Writing language"
                  value={findOptionLabel(LANGUAGE_OPTIONS, preferences?.preferred_writing_language)}
                />
                <DetailItem
                  label="Signature behavior"
                  value={findOptionLabel(
                    SIGNATURE_BEHAVIOR_OPTIONS,
                    preferences?.signature_behavior,
                  )}
                />
              </dl>
            </CardContent>
          </Card>
        </ResponsiveGrid>
      </div>
    </PageContainer>
  );
}
