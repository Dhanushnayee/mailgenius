import { useEffect, useMemo, useState } from 'react';
import { Save } from 'lucide-react';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { useUserProfile } from '@/hooks/useUserProfile';
import { useToast } from '@/hooks/useToast';
import { extractFieldErrors } from '@/utils/authValidation';
import {
  EMAIL_LENGTH_OPTIONS,
  EMAIL_TONE_OPTIONS,
  FORMALITY_OPTIONS,
  LANGUAGE_OPTIONS,
  SIGNATURE_BEHAVIOR_OPTIONS,
  WRITING_STYLE_OPTIONS,
} from '@/constants/profileOptions';
import ResponsiveGrid from '@/components/layout/ResponsiveGrid';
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
  RadioGroup,
  Select,
  Skeleton,
  Textarea,
} from '@/components/ui';

function mapWritingPrefs(preferences) {
  return {
    default_email_tone: preferences?.default_email_tone || 'professional',
    custom_tone_description: preferences?.custom_tone_description || '',
    default_email_length: preferences?.default_email_length || 'medium',
    preferred_writing_language: preferences?.preferred_writing_language || 'en',
    formality_preference: preferences?.formality_preference || 'balanced',
    writing_style: preferences?.writing_style || 'clear_direct',
    signature_behavior: preferences?.signature_behavior || 'include_default',
    default_signature_text: preferences?.default_signature_text || '',
  };
}

export default function WritingPreferencesPage() {
  useDocumentTitle('AI Writing Preferences');
  const { preferences, isLoading, error, reloadProfileData, updatePreferences } = useUserProfile();
  const { showToast } = useToast();

  const [form, setForm] = useState(() => mapWritingPrefs(preferences));
  const [baseline, setBaseline] = useState(() => JSON.stringify(mapWritingPrefs(preferences)));
  const [fieldErrors, setFieldErrors] = useState({});
  const [formError, setFormError] = useState('');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (preferences) {
      const next = mapWritingPrefs(preferences);
      setForm(next);
      setBaseline(JSON.stringify(next));
    }
  }, [preferences]);

  const isDirty = useMemo(() => JSON.stringify(form) !== baseline, [form, baseline]);

  const setField = (name, value) => {
    setForm((prev) => ({ ...prev, [name]: value }));
    if (fieldErrors[name]) {
      setFieldErrors((prev) => ({ ...prev, [name]: '' }));
    }
    if (formError) {
      setFormError('');
    }
  };

  const handleSave = async (event) => {
    event.preventDefault();
    if (form.default_email_tone === 'custom' && !form.custom_tone_description.trim()) {
      setFieldErrors({
        custom_tone_description: 'Describe your custom tone when selecting the Custom tone option.',
      });
      setFormError('Please provide a description for your custom tone.');
      return;
    }

    setSaving(true);
    setFieldErrors({});
    setFormError('');
    try {
      const res = await updatePreferences({
        ...form,
        custom_tone_description:
          form.default_email_tone === 'custom' ? form.custom_tone_description.trim() : '',
        default_signature_text: form.default_signature_text.trim(),
        ...(preferences?.version ? { expected_version: preferences.version } : {}),
      });
      if (res?.data?.preferences) {
        const synced = mapWritingPrefs(res.data.preferences);
        setForm(synced);
        setBaseline(JSON.stringify(synced));
      }
      showToast({
        title: 'AI writing preferences saved',
        description: 'Your defaults are saved and ready for future AI drafting modules.',
        variant: 'success',
      });
    } catch (err) {
      const mapped = extractFieldErrors(err?.errors);
      if (Object.keys(mapped).length > 0) {
        setFieldErrors(mapped);
      }
      setFormError(err?.message || 'Unable to save writing preferences.');
    } finally {
      setSaving(false);
    }
  };

  if (isLoading && !preferences) {
    return <Skeleton className="h-80 w-full" />;
  }

  if (error && !preferences) {
    return (
      <ErrorState
        title="Could not load writing preferences"
        description={error}
        onRetry={reloadProfileData}
      />
    );
  }

  return (
    <form onSubmit={handleSave} noValidate className="space-y-6">
      <Card>
        <CardHeader>
          <CardTitle as="h2">AI writing preferences</CardTitle>
          <CardDescription>
            Configure your default tone, length, formality, style, writing language, and signature
            behavior. Saved to PostgreSQL and applied once AI generation launches in later phases.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-6">
          <AuthStatusBanner variant="error" message={formError} />

          <div className="space-y-2">
            <p className="text-[13px] font-medium text-[var(--color-text-primary)]">
              Default email tone
            </p>
            <RadioGroup
              name="writing-default-tone"
              options={EMAIL_TONE_OPTIONS}
              value={form.default_email_tone}
              onChange={(val) => setField('default_email_tone', val)}
              variant="card"
              columns={2}
            />
          </div>

          {form.default_email_tone === 'custom' && (
            <Input
              name="custom_tone_description"
              label="Custom tone guidance"
              placeholder="e.g., Direct yet warm, avoiding buzzwords and ending with a clear call to action"
              required
              maxLength={200}
              value={form.custom_tone_description}
              onChange={(e) => setField('custom_tone_description', e.target.value)}
              error={fieldErrors.custom_tone_description}
              disabled={saving}
            />
          )}

          <div className="space-y-2">
            <p className="text-[13px] font-medium text-[var(--color-text-primary)]">
              Default email length
            </p>
            <RadioGroup
              name="writing-default-length"
              options={EMAIL_LENGTH_OPTIONS}
              value={form.default_email_length}
              onChange={(val) => setField('default_email_length', val)}
              variant="card"
              columns={3}
            />
          </div>

          <ResponsiveGrid cols={3} gap="sm">
            <Select
              name="preferred_writing_language"
              label="Preferred writing language"
              options={LANGUAGE_OPTIONS}
              value={form.preferred_writing_language}
              onChange={(e) => setField('preferred_writing_language', e.target.value)}
              disabled={saving}
            />
            <Select
              name="formality_preference"
              label="Formality preference"
              options={FORMALITY_OPTIONS}
              value={form.formality_preference}
              onChange={(e) => setField('formality_preference', e.target.value)}
              disabled={saving}
            />
            <Select
              name="writing_style"
              label="Writing style"
              options={WRITING_STYLE_OPTIONS}
              value={form.writing_style}
              onChange={(e) => setField('writing_style', e.target.value)}
              disabled={saving}
            />
          </ResponsiveGrid>

          <Select
            name="signature_behavior"
            label="Signature behavior"
            options={SIGNATURE_BEHAVIOR_OPTIONS}
            value={form.signature_behavior}
            onChange={(e) => setField('signature_behavior', e.target.value)}
            disabled={saving}
          />

          {form.signature_behavior !== 'none' && (
            <Textarea
              name="default_signature_text"
              label="Default email signature"
              placeholder={'Best regards,\nAlex Morgan\nProduct Manager'}
              rows={4}
              maxLength={500}
              showCount
              optional
              value={form.default_signature_text}
              onChange={(e) => setField('default_signature_text', e.target.value)}
              error={fieldErrors.default_signature_text}
              disabled={saving}
            />
          )}
        </CardContent>
        <CardFooter className="flex-wrap gap-2">
          <span className="text-xs text-[var(--color-text-muted)]">
            {isDirty ? 'You have unsaved changes.' : 'All writing preferences saved.'}
          </span>
          <div className="flex items-center gap-2">
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={!isDirty || saving}
              onClick={() => {
                if (preferences) {
                  setForm(mapWritingPrefs(preferences));
                }
                setFieldErrors({});
                setFormError('');
              }}
            >
              Cancel
            </Button>
            <Button
              type="submit"
              size="sm"
              loading={saving}
              disabled={!isDirty || saving}
              leftIcon={!saving ? <Save className="h-3.5 w-3.5" strokeWidth={1.75} /> : null}
            >
              {saving ? 'Saving...' : 'Save preferences'}
            </Button>
          </div>
        </CardFooter>
      </Card>
    </form>
  );
}
