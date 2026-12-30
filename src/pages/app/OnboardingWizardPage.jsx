import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useLocation, useNavigate, useSearchParams } from 'react-router-dom';
import {
  ArrowLeft,
  ArrowRight,
  Briefcase,
  Check,
  CheckCircle2,
  ListChecks,
  Mail,
  PenLine,
  ShieldCheck,
  Sparkles,
  User,
} from 'lucide-react';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { useAuth } from '@/hooks/useAuth';
import { useUserProfile } from '@/hooks/useUserProfile';
import { useToast } from '@/hooks/useToast';
import { profileService } from '@/services/profileService';
import { extractFieldErrors, validateFullName } from '@/utils/authValidation';
import {
  EMAIL_LENGTH_OPTIONS,
  EMAIL_TONE_OPTIONS,
  EMPLOYMENT_STATUS_OPTIONS,
  EXPERIENCE_LEVEL_OPTIONS,
  INDUSTRY_OPTIONS,
  LANGUAGE_OPTIONS,
  SIGNATURE_BEHAVIOR_OPTIONS,
  USE_CASE_OPTIONS,
  detectBrowserTimezone,
  findOptionLabel,
  getTimezoneOptions,
} from '@/constants/profileOptions';
import PageContainer from '@/components/layout/PageContainer';
import ResponsiveGrid from '@/components/layout/ResponsiveGrid';
import AuthStatusBanner from '@/components/auth/AuthStatusBanner';
import {
  Badge,
  BrandMark,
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
  Progress,
  RadioGroup,
  Select,
  Skeleton,
  Textarea,
} from '@/components/ui';
import { cn } from '@/utils/cn';

const WIZARD_STEPS = [
  { number: 1, key: 'welcome', label: 'Welcome', optional: false, icon: Sparkles },
  { number: 2, key: 'personal', label: 'Personal', optional: false, icon: User },
  { number: 3, key: 'professional', label: 'Professional', optional: true, icon: Briefcase },
  { number: 4, key: 'writing', label: 'Writing', optional: true, icon: PenLine },
  { number: 5, key: 'use-cases', label: 'Use cases', optional: true, icon: ListChecks },
  { number: 6, key: 'summary', label: 'Finish', optional: false, icon: CheckCircle2 },
];

const WELCOME_HIGHLIGHTS = [
  {
    icon: PenLine,
    title: 'Personalized writing defaults',
    description: 'Set your tone, preferred length, language, and signature behavior once.',
  },
  {
    icon: Mail,
    title: 'Focused communication workspace',
    description: 'Tailor MailGenius AI around job searches, client updates, academics, or support.',
  },
  {
    icon: ShieldCheck,
    title: 'Private by default',
    description: 'Your profile, preferences, and uploads stay scoped strictly to your account.',
  },
];

function buildInitialDraft(user, profile, preferences) {
  const detectedTz = detectBrowserTimezone();
  return {
    full_name: profile?.full_name || user?.full_name || '',
    country: profile?.country || '',
    city: profile?.city || '',
    preferred_language: profile?.preferred_language || 'en',
    timezone:
      profile?.timezone && profile.timezone !== 'UTC'
        ? profile.timezone
        : profile?.timezone || detectedTz,
    job_title: profile?.job_title || '',
    company: profile?.company || '',
    industry: profile?.industry || '',
    experience_level: profile?.experience_level || '',
    employment_status: profile?.employment_status || '',
    default_email_tone: preferences?.default_email_tone || 'professional',
    custom_tone_description: preferences?.custom_tone_description || '',
    default_email_length: preferences?.default_email_length || 'medium',
    preferred_writing_language: preferences?.preferred_writing_language || 'en',
    signature_behavior: preferences?.signature_behavior || 'include_default',
    default_signature_text: preferences?.default_signature_text || '',
    use_cases: Array.isArray(profile?.use_cases) ? profile.use_cases : [],
    other_use_case: profile?.other_use_case || '',
  };
}

export default function OnboardingWizardPage() {
  useDocumentTitle('Onboarding Setup');
  const navigate = useNavigate();
  const location = useLocation();
  const [searchParams] = useSearchParams();
  const { user } = useAuth();
  const { syncFromBundle } = useUserProfile();
  const { showToast } = useToast();

  const isRestartRequested =
    searchParams.get('restart') === '1' || Boolean(location.state?.restart);

  const [step, setStep] = useState(1);
  const [skippedSteps, setSkippedSteps] = useState([]);
  const [draft, setDraft] = useState(() => buildInitialDraft(user, null, null));
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState('');
  const [saving, setSaving] = useState(false);
  const [completing, setCompleting] = useState(false);
  const [formError, setFormError] = useState('');
  const [fieldErrors, setFieldErrors] = useState({});

  const userRef = useRef(user);
  userRef.current = user;

  const timezoneOptions = useMemo(
    () => getTimezoneOptions([draft.timezone]),
    [draft.timezone],
  );

  const loadOnboardingState = useCallback(async () => {
    setLoading(true);
    setLoadError('');
    try {
      const response = isRestartRequested
        ? await profileService.saveOnboardingProgress({ restart: true })
        : await profileService.getOnboarding();

      const data = response?.data;
      if (!data) {
        throw new Error('Unexpected response loading onboarding state.');
      }

      syncFromBundle({
        user: data.user,
        profile: data.profile,
        preferences: data.preferences,
      });

      if (data.onboarding_completed && !isRestartRequested) {
        navigate('/app/dashboard', { replace: true });
        return;
      }

      setDraft(buildInitialDraft(data.user || userRef.current, data.profile, data.preferences));
      setStep(Math.min(6, Math.max(1, Number(data.current_step) || 1)));
      setSkippedSteps(Array.isArray(data.skipped_steps) ? data.skipped_steps : []);
    } catch (err) {
      setLoadError(err?.message || 'Unable to load your onboarding progress.');
    } finally {
      setLoading(false);
    }
  }, [isRestartRequested, navigate, syncFromBundle]);

  useEffect(() => {
    loadOnboardingState();
  }, [loadOnboardingState]);

  const updateField = (name, value) => {
    setDraft((prev) => ({ ...prev, [name]: value }));
    if (fieldErrors[name]) {
      setFieldErrors((prev) => ({ ...prev, [name]: '' }));
    }
    if (formError) {
      setFormError('');
    }
  };

  const toggleUseCase = (slug) => {
    setDraft((prev) => {
      const current = Array.isArray(prev.use_cases) ? prev.use_cases : [];
      const exists = current.includes(slug);
      const next = exists ? current.filter((item) => item !== slug) : [...current, slug];
      return {
        ...prev,
        use_cases: next,
        other_use_case: next.includes('other') ? prev.other_use_case : '',
      };
    });
    if (formError) {
      setFormError('');
    }
  };

  const validateCurrentStep = (targetStep) => {
    const errors = {};
    if (targetStep === 2) {
      const nameError = validateFullName(draft.full_name);
      if (nameError) {
        errors.full_name = nameError;
      }
      if (!String(draft.timezone || '').trim()) {
        errors.timezone = 'Please select your time zone.';
      }
    }
    if (targetStep === 4 && draft.default_email_tone === 'custom') {
      if (!String(draft.custom_tone_description || '').trim()) {
        errors.custom_tone_description = 'Describe your custom email tone or choose a preset tone.';
      }
    }
    return errors;
  };

  const buildStepPayload = (currentStepNumber, nextStepNumber, nextSkipped) => {
    const payload = {
      current_step: nextStepNumber,
      skipped_steps: nextSkipped,
    };

    if (currentStepNumber === 2) {
      payload.profile = {
        full_name: draft.full_name.trim(),
        country: draft.country.trim(),
        city: draft.city.trim(),
        preferred_language: draft.preferred_language,
        timezone: draft.timezone,
      };
    } else if (currentStepNumber === 3) {
      payload.profile = {
        job_title: draft.job_title.trim(),
        company: draft.company.trim(),
        industry: draft.industry,
        experience_level: draft.experience_level,
        employment_status: draft.employment_status,
      };
    } else if (currentStepNumber === 4) {
      payload.preferences = {
        default_email_tone: draft.default_email_tone,
        custom_tone_description:
          draft.default_email_tone === 'custom' ? draft.custom_tone_description.trim() : '',
        default_email_length: draft.default_email_length,
        preferred_writing_language: draft.preferred_writing_language,
        signature_behavior: draft.signature_behavior,
        default_signature_text: draft.default_signature_text.trim(),
      };
    } else if (currentStepNumber === 5) {
      payload.profile = {
        use_cases: draft.use_cases,
        other_use_case: draft.use_cases.includes('other') ? draft.other_use_case.trim() : '',
      };
    }

    return payload;
  };

  const handleNext = async () => {
    const errors = validateCurrentStep(step);
    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors);
      setFormError('Please correct the highlighted fields before continuing.');
      return;
    }

    const nextStep = Math.min(6, step + 1);
    const nextSkipped = skippedSteps.filter((s) => s !== step);

    setSaving(true);
    setFieldErrors({});
    setFormError('');
    try {
      const response = await profileService.saveOnboardingProgress(
        buildStepPayload(step, nextStep, nextSkipped),
      );
      const data = response?.data;
      if (data) {
        syncFromBundle({
          user: data.user,
          profile: data.profile,
          preferences: data.preferences,
        });
      }
      setSkippedSteps(nextSkipped);
      setStep(nextStep);
    } catch (err) {
      const mapped = extractFieldErrors(err?.errors?.profile || err?.errors?.preferences || err?.errors);
      if (Object.keys(mapped).length > 0) {
        setFieldErrors(mapped);
      }
      setFormError(err?.message || 'Unable to save progress right now. Please try again.');
    } finally {
      setSaving(false);
    }
  };

  const handleSkipStep = async () => {
    const stepMeta = WIZARD_STEPS[step - 1];
    if (!stepMeta?.optional) {
      return;
    }
    const nextStep = Math.min(6, step + 1);
    const nextSkipped = Array.from(new Set([...skippedSteps, step])).sort((a, b) => a - b);

    setSaving(true);
    setFieldErrors({});
    setFormError('');
    try {
      const response = await profileService.saveOnboardingProgress({
        current_step: nextStep,
        skipped_steps: nextSkipped,
      });
      const data = response?.data;
      if (data) {
        syncFromBundle({
          user: data.user,
          profile: data.profile,
          preferences: data.preferences,
        });
      }
      setSkippedSteps(nextSkipped);
      setStep(nextStep);
    } catch (err) {
      setFormError(err?.message || 'Unable to skip step right now.');
    } finally {
      setSaving(false);
    }
  };

  const handleBack = () => {
    setFieldErrors({});
    setFormError('');
    setStep((prev) => Math.max(1, prev - 1));
  };

  const handleComplete = async () => {
    const nameError = validateFullName(draft.full_name);
    if (nameError) {
      setFieldErrors({ full_name: nameError });
      setFormError('Please provide your full name in Step 2 before completing onboarding.');
      setStep(2);
      return;
    }

    setCompleting(true);
    setFormError('');
    setFieldErrors({});
    try {
      const response = await profileService.completeOnboarding({
        skipped_steps: skippedSteps,
        profile: {
          full_name: draft.full_name.trim(),
          country: draft.country.trim(),
          city: draft.city.trim(),
          preferred_language: draft.preferred_language,
          timezone: draft.timezone,
          job_title: draft.job_title.trim(),
          company: draft.company.trim(),
          industry: draft.industry,
          experience_level: draft.experience_level,
          employment_status: draft.employment_status,
          use_cases: draft.use_cases,
          other_use_case: draft.use_cases.includes('other') ? draft.other_use_case.trim() : '',
        },
        preferences: {
          default_email_tone: draft.default_email_tone,
          custom_tone_description:
            draft.default_email_tone === 'custom' ? draft.custom_tone_description.trim() : '',
          default_email_length: draft.default_email_length,
          preferred_writing_language: draft.preferred_writing_language,
          signature_behavior: draft.signature_behavior,
          default_signature_text: draft.default_signature_text.trim(),
        },
      });
      const data = response?.data;
      if (data) {
        syncFromBundle({
          user: data.user,
          profile: data.profile,
          preferences: data.preferences,
        });
      }
      showToast({
        title: 'Setup complete',
        description: 'Your profile and writing preferences have been saved.',
        variant: 'success',
      });
      navigate('/app/dashboard', { replace: true });
    } catch (err) {
      setFormError(err?.message || 'Could not finish onboarding. Please try again.');
    } finally {
      setCompleting(false);
    }
  };

  const progressPercent = Math.round((step / WIZARD_STEPS.length) * 100);
  const currentMeta = WIZARD_STEPS[step - 1];

  if (loading) {
    return (
      <PageContainer size="settings">
        <Card className="mx-auto max-w-3xl">
          <CardHeader>
            <Skeleton className="h-5 w-40" />
            <Skeleton className="mt-2 h-4 w-72" />
          </CardHeader>
          <CardContent className="space-y-4">
            <Skeleton className="h-2 w-full" />
            <Skeleton className="h-24 w-full" />
            <Skeleton className="h-24 w-full" />
          </CardContent>
        </Card>
      </PageContainer>
    );
  }

  if (loadError) {
    return (
      <PageContainer size="settings">
        <div className="mx-auto max-w-2xl">
          <ErrorState
            title="Could not load onboarding setup"
            description={loadError}
            onRetry={loadOnboardingState}
          />
        </div>
      </PageContainer>
    );
  }

  return (
    <PageContainer size="settings">
      <div className="mx-auto max-w-3xl space-y-6">
        {/* Top stepper header */}
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <BrandMark size="sm" />
              <div>
                <p className="font-display text-sm font-semibold text-[var(--color-text-primary)]">
                  Account Setup
                </p>
                <p className="text-xs text-[var(--color-text-muted)]">
                  Step {step} of {WIZARD_STEPS.length} · {currentMeta.label}
                </p>
              </div>
            </div>
            <Badge variant="neutral">Progress auto-saved</Badge>
          </div>

          <Progress
            value={progressPercent}
            max={100}
            label="Onboarding progress"
            valueText={`${progressPercent}%`}
            tone="primary"
          />

          <nav aria-label="Onboarding steps" className="hidden grid-cols-6 gap-2 sm:grid">
            {WIZARD_STEPS.map((item) => {
              const completed = item.number < step;
              const active = item.number === step;
              const isSkipped = skippedSteps.includes(item.number);
              return (
                <button
                  key={item.key}
                  type="button"
                  disabled={saving || completing || item.number > step}
                  onClick={() => {
                    if (item.number < step) {
                      setFieldErrors({});
                      setFormError('');
                      setStep(item.number);
                    }
                  }}
                  aria-current={active ? 'step' : undefined}
                  className={cn(
                    'flex items-center gap-1.5 rounded-[var(--radius-md)] border px-2.5 py-2 text-left text-xs font-medium transition-colors',
                    active &&
                      'border-[var(--color-primary)] bg-[var(--color-primary-soft)] text-[var(--color-primary-soft-text)]',
                    completed &&
                      'border-[var(--color-border-strong)] bg-[var(--color-surface)] text-[var(--color-text-primary)] hover:bg-[var(--color-surface-hover)]',
                    !active &&
                      !completed &&
                      'cursor-default border-[var(--color-border)] bg-[var(--color-surface-subtle)] text-[var(--color-text-muted)]',
                  )}
                >
                  <span className="inline-flex h-4 w-4 shrink-0 items-center justify-center rounded-full border border-current text-[10px]">
                    {completed && !isSkipped ? (
                      <Check className="h-2.5 w-2.5" strokeWidth={2.5} aria-hidden="true" />
                    ) : (
                      item.number
                    )}
                  </span>
                  <span className="truncate">{item.label}</span>
                </button>
              );
            })}
          </nav>
        </div>

        {/* Active step card */}
        <Card>
          {step === 1 && (
            <>
              <CardHeader>
                <CardTitle as="h1" className="text-2xl">
                  Welcome to MailGenius AI{draft.full_name ? `, ${draft.full_name.split(' ')[0]}` : ''}
                </CardTitle>
                <CardDescription>
                  Let&apos;s set up your profile and default email writing preferences. This takes
                  about two minutes, saves as you go, and you can update anything later in Settings.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <ResponsiveGrid cols={3} gap="sm">
                  {WELCOME_HIGHLIGHTS.map((item) => {
                    const Icon = item.icon;
                    return (
                      <div
                        key={item.title}
                        className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-4"
                      >
                        <span
                          aria-hidden="true"
                          className="inline-flex h-8 w-8 items-center justify-center rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] text-[var(--color-primary-soft-text)]"
                        >
                          <Icon className="h-4 w-4" strokeWidth={1.75} />
                        </span>
                        <h2 className="mt-3 text-sm font-semibold text-[var(--color-text-primary)]">
                          {item.title}
                        </h2>
                        <p className="mt-1 text-xs leading-relaxed text-[var(--color-text-secondary)]">
                          {item.description}
                        </p>
                      </div>
                    );
                  })}
                </ResponsiveGrid>
                <AuthStatusBanner variant="error" message={formError} />
              </CardContent>
            </>
          )}

          {step === 2 && (
            <>
              <CardHeader>
                <CardTitle as="h1" className="text-xl">
                  Personal information
                </CardTitle>
                <CardDescription>
                  Tell us your name, location, preferred language, and time zone for accurate
                  workspace formatting.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <AuthStatusBanner variant="error" message={formError} />
                <Input
                  name="full_name"
                  label="Full name"
                  placeholder="Alex Morgan"
                  required
                  value={draft.full_name}
                  onChange={(e) => updateField('full_name', e.target.value)}
                  error={fieldErrors.full_name}
                  disabled={saving}
                />
                <ResponsiveGrid cols={2} gap="sm">
                  <Input
                    name="country"
                    label="Country"
                    placeholder="United States"
                    optional
                    value={draft.country}
                    onChange={(e) => updateField('country', e.target.value)}
                    error={fieldErrors.country}
                    disabled={saving}
                  />
                  <Input
                    name="city"
                    label="City"
                    placeholder="San Francisco"
                    optional
                    value={draft.city}
                    onChange={(e) => updateField('city', e.target.value)}
                    error={fieldErrors.city}
                    disabled={saving}
                  />
                </ResponsiveGrid>
                <ResponsiveGrid cols={2} gap="sm">
                  <Select
                    name="preferred_language"
                    label="Preferred language"
                    options={LANGUAGE_OPTIONS}
                    value={draft.preferred_language}
                    onChange={(e) => updateField('preferred_language', e.target.value)}
                    error={fieldErrors.preferred_language}
                    disabled={saving}
                  />
                  <Select
                    name="timezone"
                    label="Time zone"
                    required
                    options={timezoneOptions}
                    value={draft.timezone}
                    onChange={(e) => updateField('timezone', e.target.value)}
                    error={fieldErrors.timezone}
                    disabled={saving}
                  />
                </ResponsiveGrid>
              </CardContent>
            </>
          )}

          {step === 3 && (
            <>
              <CardHeader>
                <div className="flex items-center justify-between gap-2">
                  <CardTitle as="h1" className="text-xl">
                    Professional information
                  </CardTitle>
                  <Badge variant="neutral">Optional</Badge>
                </div>
                <CardDescription>
                  Optional context about your role and background so future writing defaults match
                  your industry.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <AuthStatusBanner variant="error" message={formError} />
                <ResponsiveGrid cols={2} gap="sm">
                  <Input
                    name="job_title"
                    label="Current role / job title"
                    placeholder="Product Manager"
                    optional
                    value={draft.job_title}
                    onChange={(e) => updateField('job_title', e.target.value)}
                    error={fieldErrors.job_title}
                    disabled={saving}
                  />
                  <Input
                    name="company"
                    label="Company or institution"
                    placeholder="Acme Corp"
                    optional
                    value={draft.company}
                    onChange={(e) => updateField('company', e.target.value)}
                    error={fieldErrors.company}
                    disabled={saving}
                  />
                </ResponsiveGrid>
                <Select
                  name="industry"
                  label="Industry"
                  optional
                  options={INDUSTRY_OPTIONS}
                  value={draft.industry}
                  onChange={(e) => updateField('industry', e.target.value)}
                  error={fieldErrors.industry}
                  disabled={saving}
                />
                <ResponsiveGrid cols={2} gap="sm">
                  <Select
                    name="experience_level"
                    label="Experience level"
                    optional
                    options={EXPERIENCE_LEVEL_OPTIONS}
                    value={draft.experience_level}
                    onChange={(e) => updateField('experience_level', e.target.value)}
                    error={fieldErrors.experience_level}
                    disabled={saving}
                  />
                  <Select
                    name="employment_status"
                    label="Employment status"
                    optional
                    options={EMPLOYMENT_STATUS_OPTIONS}
                    value={draft.employment_status}
                    onChange={(e) => updateField('employment_status', e.target.value)}
                    error={fieldErrors.employment_status}
                    disabled={saving}
                  />
                </ResponsiveGrid>
              </CardContent>
            </>
          )}

          {step === 4 && (
            <>
              <CardHeader>
                <div className="flex items-center justify-between gap-2">
                  <CardTitle as="h1" className="text-xl">
                    Email writing preferences
                  </CardTitle>
                  <Badge variant="neutral">Optional</Badge>
                </div>
                <CardDescription>
                  Choose your baseline tone, length, writing language, and default signature
                  behavior.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-5">
                <AuthStatusBanner variant="error" message={formError} />

                <div className="space-y-2">
                  <p className="text-[13px] font-medium text-[var(--color-text-primary)]">
                    Default email tone
                  </p>
                  <RadioGroup
                    name="default_email_tone"
                    options={EMAIL_TONE_OPTIONS}
                    value={draft.default_email_tone}
                    onChange={(val) => updateField('default_email_tone', val)}
                    variant="card"
                    columns={2}
                  />
                </div>

                {draft.default_email_tone === 'custom' && (
                  <Input
                    name="custom_tone_description"
                    label="Custom tone description"
                    placeholder="e.g., Warm, confident, avoiding jargon with clear bullet takeaways"
                    required
                    maxLength={200}
                    value={draft.custom_tone_description}
                    onChange={(e) => updateField('custom_tone_description', e.target.value)}
                    error={fieldErrors.custom_tone_description}
                    disabled={saving}
                  />
                )}

                <div className="space-y-2">
                  <p className="text-[13px] font-medium text-[var(--color-text-primary)]">
                    Default email length
                  </p>
                  <RadioGroup
                    name="default_email_length"
                    options={EMAIL_LENGTH_OPTIONS}
                    value={draft.default_email_length}
                    onChange={(val) => updateField('default_email_length', val)}
                    variant="card"
                    columns={3}
                  />
                </div>

                <ResponsiveGrid cols={2} gap="sm">
                  <Select
                    name="preferred_writing_language"
                    label="Preferred writing language"
                    options={LANGUAGE_OPTIONS}
                    value={draft.preferred_writing_language}
                    onChange={(e) => updateField('preferred_writing_language', e.target.value)}
                    disabled={saving}
                  />
                  <Select
                    name="signature_behavior"
                    label="Default signature preference"
                    options={SIGNATURE_BEHAVIOR_OPTIONS}
                    value={draft.signature_behavior}
                    onChange={(e) => updateField('signature_behavior', e.target.value)}
                    disabled={saving}
                  />
                </ResponsiveGrid>

                {draft.signature_behavior !== 'none' && (
                  <Textarea
                    name="default_signature_text"
                    label="Default plain-text signature"
                    placeholder={'Best regards,\nAlex Morgan'}
                    rows={3}
                    maxLength={500}
                    showCount
                    optional
                    value={draft.default_signature_text}
                    onChange={(e) => updateField('default_signature_text', e.target.value)}
                    disabled={saving}
                  />
                )}
              </CardContent>
            </>
          )}

          {step === 5 && (
            <>
              <CardHeader>
                <div className="flex items-center justify-between gap-2">
                  <CardTitle as="h1" className="text-xl">
                    Interests and use cases
                  </CardTitle>
                  <Badge variant="neutral">Optional</Badge>
                </div>
                <CardDescription>
                  Select all email workflows you plan to use. You can update these anytime from your
                  profile.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <AuthStatusBanner variant="error" message={formError} />
                <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                  {USE_CASE_OPTIONS.map((item) => {
                    const selected = draft.use_cases.includes(item.value);
                    return (
                      <button
                        key={item.value}
                        type="button"
                        role="checkbox"
                        aria-checked={selected}
                        disabled={saving}
                        onClick={() => toggleUseCase(item.value)}
                        className={cn(
                          'flex items-start gap-3 rounded-[var(--radius-md)] border p-3.5 text-left transition-colors',
                          'focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--color-focus-ring)]',
                          selected
                            ? 'border-[var(--color-primary)] bg-[var(--color-primary-soft)]'
                            : 'border-[var(--color-border)] bg-[var(--color-surface)] hover:border-[var(--color-border-strong)] hover:bg-[var(--color-surface-subtle)]',
                        )}
                      >
                        <span
                          aria-hidden="true"
                          className={cn(
                            'mt-0.5 inline-flex h-4 w-4 shrink-0 items-center justify-center rounded-[4px] border',
                            selected
                              ? 'border-[var(--color-primary)] bg-[var(--color-primary)] text-[var(--color-primary-foreground)]'
                              : 'border-[var(--color-border-strong)] bg-[var(--color-surface)]',
                          )}
                        >
                          {selected && <Check className="h-3 w-3" strokeWidth={2.75} />}
                        </span>
                        <span className="min-w-0 flex-1">
                          <span className="block text-[13px] font-semibold text-[var(--color-text-primary)]">
                            {item.label}
                          </span>
                          <span className="mt-0.5 block text-xs leading-relaxed text-[var(--color-text-secondary)]">
                            {item.description}
                          </span>
                        </span>
                      </button>
                    );
                  })}
                </div>

                {draft.use_cases.includes('other') && (
                  <Input
                    name="other_use_case"
                    label="Tell us about your other use case"
                    placeholder="e.g., Investor newsletters or vendor coordination"
                    maxLength={160}
                    optional
                    value={draft.other_use_case}
                    onChange={(e) => updateField('other_use_case', e.target.value)}
                    disabled={saving}
                  />
                )}
              </CardContent>
            </>
          )}

          {step === 6 && (
            <>
              <CardHeader>
                <CardTitle as="h1" className="text-xl">
                  Review and finish setup
                </CardTitle>
                <CardDescription>
                  Confirm your profile and default preferences below. Onboarding is marked complete
                  only after your selections are saved to the server.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-5">
                <AuthStatusBanner variant="error" message={formError} />

                <div className="space-y-4 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-4">
                  <div className="flex items-center justify-between gap-2">
                    <h2 className="text-sm font-semibold text-[var(--color-text-primary)]">
                      Personal information
                    </h2>
                    <Button type="button" variant="ghost" size="sm" onClick={() => setStep(2)}>
                      Edit
                    </Button>
                  </div>
                  <dl className="grid grid-cols-1 gap-x-4 gap-y-2 text-[13px] sm:grid-cols-2">
                    <div>
                      <dt className="text-xs text-[var(--color-text-muted)]">Full name</dt>
                      <dd className="font-medium text-[var(--color-text-primary)]">
                        {draft.full_name || 'Not set'}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-xs text-[var(--color-text-muted)]">Location</dt>
                      <dd className="text-[var(--color-text-primary)]">
                        {[draft.city, draft.country].filter(Boolean).join(', ') || 'Not set'}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-xs text-[var(--color-text-muted)]">Preferred language</dt>
                      <dd className="text-[var(--color-text-primary)]">
                        {findOptionLabel(LANGUAGE_OPTIONS, draft.preferred_language)}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-xs text-[var(--color-text-muted)]">Time zone</dt>
                      <dd className="text-[var(--color-text-primary)]">
                        {draft.timezone || 'UTC'}
                      </dd>
                    </div>
                  </dl>

                  <Divider />

                  <div className="flex items-center justify-between gap-2">
                    <h2 className="text-sm font-semibold text-[var(--color-text-primary)]">
                      Professional details
                    </h2>
                    <Button type="button" variant="ghost" size="sm" onClick={() => setStep(3)}>
                      Edit
                    </Button>
                  </div>
                  <dl className="grid grid-cols-1 gap-x-4 gap-y-2 text-[13px] sm:grid-cols-2">
                    <div>
                      <dt className="text-xs text-[var(--color-text-muted)]">Role</dt>
                      <dd className="text-[var(--color-text-primary)]">
                        {draft.job_title || 'Skipped / Not set'}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-xs text-[var(--color-text-muted)]">Company</dt>
                      <dd className="text-[var(--color-text-primary)]">
                        {draft.company || 'Not set'}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-xs text-[var(--color-text-muted)]">Industry</dt>
                      <dd className="text-[var(--color-text-primary)]">
                        {findOptionLabel(INDUSTRY_OPTIONS, draft.industry)}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-xs text-[var(--color-text-muted)]">Experience</dt>
                      <dd className="text-[var(--color-text-primary)]">
                        {findOptionLabel(EXPERIENCE_LEVEL_OPTIONS, draft.experience_level)}
                      </dd>
                    </div>
                  </dl>

                  <Divider />

                  <div className="flex items-center justify-between gap-2">
                    <h2 className="text-sm font-semibold text-[var(--color-text-primary)]">
                      Email writing defaults
                    </h2>
                    <Button type="button" variant="ghost" size="sm" onClick={() => setStep(4)}>
                      Edit
                    </Button>
                  </div>
                  <dl className="grid grid-cols-1 gap-x-4 gap-y-2 text-[13px] sm:grid-cols-2">
                    <div>
                      <dt className="text-xs text-[var(--color-text-muted)]">Default tone</dt>
                      <dd className="text-[var(--color-text-primary)]">
                        {findOptionLabel(EMAIL_TONE_OPTIONS, draft.default_email_tone)}
                        {draft.default_email_tone === 'custom' && draft.custom_tone_description
                          ? ` — ${draft.custom_tone_description}`
                          : ''}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-xs text-[var(--color-text-muted)]">Default length</dt>
                      <dd className="text-[var(--color-text-primary)]">
                        {findOptionLabel(EMAIL_LENGTH_OPTIONS, draft.default_email_length)}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-xs text-[var(--color-text-muted)]">Writing language</dt>
                      <dd className="text-[var(--color-text-primary)]">
                        {findOptionLabel(LANGUAGE_OPTIONS, draft.preferred_writing_language)}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-xs text-[var(--color-text-muted)]">Signature behavior</dt>
                      <dd className="text-[var(--color-text-primary)]">
                        {findOptionLabel(SIGNATURE_BEHAVIOR_OPTIONS, draft.signature_behavior)}
                      </dd>
                    </div>
                  </dl>

                  <Divider />

                  <div className="flex items-center justify-between gap-2">
                    <h2 className="text-sm font-semibold text-[var(--color-text-primary)]">
                      Selected use cases
                    </h2>
                    <Button type="button" variant="ghost" size="sm" onClick={() => setStep(5)}>
                      Edit
                    </Button>
                  </div>
                  {draft.use_cases.length > 0 ? (
                    <div className="flex flex-wrap gap-1.5">
                      {draft.use_cases.map((slug) => (
                        <Badge key={slug} variant="brand">
                          {findOptionLabel(USE_CASE_OPTIONS, slug, slug)}
                        </Badge>
                      ))}
                    </div>
                  ) : (
                    <p className="text-xs text-[var(--color-text-muted)]">
                      No use cases selected (optional).
                    </p>
                  )}
                </div>
              </CardContent>
            </>
          )}

          <CardFooter className="flex-wrap gap-2">
            <div>
              {step > 1 && (
                <Button
                  type="button"
                  variant="outline"
                  onClick={handleBack}
                  disabled={saving || completing}
                  leftIcon={<ArrowLeft className="h-4 w-4" strokeWidth={1.75} />}
                >
                  Back
                </Button>
              )}
            </div>

            <div className="flex flex-wrap items-center gap-2">
              {currentMeta.optional && (
                <Button
                  type="button"
                  variant="ghost"
                  onClick={handleSkipStep}
                  disabled={saving || completing}
                >
                  Skip for now
                </Button>
              )}

              {step < 6 ? (
                <Button
                  type="button"
                  variant="primary"
                  loading={saving}
                  disabled={saving}
                  rightIcon={!saving ? <ArrowRight className="h-4 w-4" strokeWidth={1.75} /> : null}
                  onClick={handleNext}
                >
                  {step === 1 ? 'Get started' : saving ? 'Saving...' : 'Save & continue'}
                </Button>
              ) : (
                <Button
                  type="button"
                  variant="primary"
                  loading={completing}
                  disabled={completing}
                  leftIcon={
                    !completing ? <CheckCircle2 className="h-4 w-4" strokeWidth={1.75} /> : null
                  }
                  onClick={handleComplete}
                >
                  {completing ? 'Completing setup...' : 'Complete setup'}
                </Button>
              )}
            </div>
          </CardFooter>
        </Card>
      </div>
    </PageContainer>
  );
}
