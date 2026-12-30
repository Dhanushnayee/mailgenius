import { useEffect, useMemo, useState } from 'react';
import { Save } from 'lucide-react';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { useTheme } from '@/hooks/useTheme';
import { useSidebar } from '@/hooks/useSidebar';
import { useUserProfile } from '@/hooks/useUserProfile';
import { useToast } from '@/hooks/useToast';
import {
  DATE_FORMAT_OPTIONS,
  LANGUAGE_OPTIONS,
  THEME_OPTIONS,
  TIME_FORMAT_OPTIONS,
  getTimezoneOptions,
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
  RadioGroup,
  Select,
  Skeleton,
  Switch,
} from '@/components/ui';

function mapAppPrefs(preferences, currentTheme) {
  return {
    theme: preferences?.theme || currentTheme || 'system',
    interface_language: preferences?.interface_language || 'en',
    timezone: preferences?.timezone || 'UTC',
    date_format: preferences?.date_format || 'YYYY-MM-DD',
    time_format: preferences?.time_format || '12h',
  };
}

export default function ApplicationPreferencesPage() {
  useDocumentTitle('Application Preferences');
  const { theme, resolvedTheme, setTheme } = useTheme();
  const { collapsed, setCollapsed } = useSidebar();
  const { preferences, isLoading, error, reloadProfileData, updatePreferences } = useUserProfile();
  const { showToast } = useToast();

  const [form, setForm] = useState(() => mapAppPrefs(preferences, theme));
  const [baseline, setBaseline] = useState(() => JSON.stringify(mapAppPrefs(preferences, theme)));
  const [formError, setFormError] = useState('');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (preferences) {
      const next = mapAppPrefs(preferences, theme);
      setForm(next);
      setBaseline(JSON.stringify(next));
    }
  }, [preferences, theme]);

  const isDirty = useMemo(() => JSON.stringify(form) !== baseline, [form, baseline]);
  const timezoneOptions = useMemo(() => getTimezoneOptions([form.timezone]), [form.timezone]);

  const handleSave = async (event) => {
    event.preventDefault();
    setSaving(true);
    setFormError('');
    try {
      const res = await updatePreferences({
        ...form,
        ...(preferences?.version ? { expected_version: preferences.version } : {}),
      });
      if (res?.data?.preferences) {
        const synced = mapAppPrefs(res.data.preferences, res.data.preferences.theme);
        setForm(synced);
        setBaseline(JSON.stringify(synced));
      }
      showToast({
        title: 'Application preferences saved',
        description: `Theme (${form.theme}) and formatting settings synced to your account.`,
        variant: 'success',
      });
    } catch (err) {
      setFormError(err?.message || 'Unable to save application preferences.');
    } finally {
      setSaving(false);
    }
  };

  const handleCancel = () => {
    if (preferences) {
      const reset = mapAppPrefs(preferences, preferences.theme);
      setForm(reset);
      setTheme(reset.theme);
    }
    setFormError('');
  };

  if (isLoading && !preferences) {
    return <Skeleton className="h-72 w-full" />;
  }

  if (error && !preferences) {
    return (
      <ErrorState
        title="Could not load application preferences"
        description={error}
        onRetry={reloadProfileData}
      />
    );
  }

  return (
    <div className="space-y-6">
      <form onSubmit={handleSave} noValidate>
        <Card>
          <CardHeader>
            <CardTitle as="h2">Appearance &amp; regional settings</CardTitle>
            <CardDescription>
              Saved to your account in PostgreSQL and applied automatically when you sign in. Active
              resolved theme:{' '}
              <strong className="font-medium text-[var(--color-text-primary)]">
                {resolvedTheme}
              </strong>
              .
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-6">
            <AuthStatusBanner variant="error" message={formError} />

            <div className="space-y-2">
              <p className="text-[13px] font-medium text-[var(--color-text-primary)]">Theme</p>
              <RadioGroup
                name="app-theme-preference"
                options={THEME_OPTIONS}
                value={form.theme}
                onChange={(nextTheme) => {
                  setForm((prev) => ({ ...prev, theme: nextTheme }));
                  // Live preview immediately; reverted if user clicks Cancel.
                  setTheme(nextTheme);
                }}
                variant="card"
                columns={3}
              />
            </div>

            <ResponsiveGrid cols={2} gap="sm">
              <Select
                name="interface_language"
                label="Interface language"
                options={LANGUAGE_OPTIONS}
                value={form.interface_language}
                onChange={(e) =>
                  setForm((prev) => ({ ...prev, interface_language: e.target.value }))
                }
                helperText="Preference is saved to your account. Interface labels currently render in English."
                disabled={saving}
              />
              <Select
                name="timezone"
                label="Time zone"
                options={timezoneOptions}
                value={form.timezone}
                onChange={(e) => setForm((prev) => ({ ...prev, timezone: e.target.value }))}
                helperText="Kept synchronized with your profile time zone."
                disabled={saving}
              />
            </ResponsiveGrid>

            <ResponsiveGrid cols={2} gap="sm">
              <Select
                name="date_format"
                label="Date format"
                options={DATE_FORMAT_OPTIONS}
                value={form.date_format}
                onChange={(e) => setForm((prev) => ({ ...prev, date_format: e.target.value }))}
                disabled={saving}
              />
              <Select
                name="time_format"
                label="Time format"
                options={TIME_FORMAT_OPTIONS}
                value={form.time_format}
                onChange={(e) => setForm((prev) => ({ ...prev, time_format: e.target.value }))}
                disabled={saving}
              />
            </ResponsiveGrid>
          </CardContent>
          <CardFooter className="flex-wrap gap-2">
            <span className="text-xs text-[var(--color-text-muted)]">
              {isDirty ? 'Unsaved preference changes.' : 'Synced with your account.'}
            </span>
            <div className="flex items-center gap-2">
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={!isDirty || saving}
                onClick={handleCancel}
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

      <Card>
        <CardHeader>
          <CardTitle as="h2">Device navigation layout</CardTitle>
          <CardDescription>
            Local display preference stored for this browser only (non-sensitive UI key).
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Switch
            checked={collapsed}
            onChange={(next) => {
              setCollapsed(next);
              showToast({
                title: next ? 'Desktop sidebar collapsed' : 'Desktop sidebar expanded',
                variant: 'info',
                duration: 2200,
              });
            }}
            label="Compact icon-only desktop sidebar"
            description="Collapses the left sidebar on desktop screens (1024px+) while keeping independent scroll regions."
          />
        </CardContent>
      </Card>
    </div>
  );
}
