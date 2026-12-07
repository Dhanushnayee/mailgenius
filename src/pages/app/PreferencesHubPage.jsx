import { Link } from 'react-router-dom';
import {
  ArrowRight,
  Bell,
  Lock,
  Palette,
  PenLine,
  Shield,
  SlidersHorizontal,
  User,
} from 'lucide-react';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { useUserProfile } from '@/hooks/useUserProfile';
import PageContainer from '@/components/layout/PageContainer';
import PageHeader from '@/components/layout/PageHeader';
import {
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  Skeleton,
} from '@/components/ui';

/**
 * Centralized Preferences Hub (/app/preferences).
 * Summarizes real persisted Phase 06 preferences and links directly into each settings editor.
 */
export default function PreferencesHubPage() {
  useDocumentTitle('Preferences');
  const { profile, preferences, isLoading } = useUserProfile();

  const notificationCount = preferences
    ? [
        preferences.email_notifications,
        preferences.security_alerts,
        preferences.product_updates,
        preferences.weekly_summary,
        preferences.ai_usage_alerts,
      ].filter(Boolean).length
    : 0;

  const cards = [
    {
      title: 'AI Writing Defaults',
      description: 'Default email tone, length, writing style, language, and auto-signature.',
      to: '/app/settings/writing',
      icon: PenLine,
      rows: [
        { label: 'Default tone', value: preferences?.default_email_tone || 'professional' },
        { label: 'Email length', value: preferences?.default_email_length || 'medium' },
        { label: 'Writing language', value: preferences?.preferred_writing_language || 'en' },
      ],
    },
    {
      title: 'Application & Display',
      description: 'Theme mode, interface density, timezone, and date formatting.',
      to: '/app/settings/application',
      icon: Palette,
      rows: [
        { label: 'Theme', value: preferences?.theme || 'system' },
        { label: 'Timezone', value: profile?.timezone || preferences?.timezone || 'UTC' },
        { label: 'Interface language', value: preferences?.interface_language || 'en' },
      ],
    },
    {
      title: 'Notifications',
      description: 'Control email alerts, security notices, weekly digests, and usage notices.',
      to: '/app/settings/notifications',
      icon: Bell,
      rows: [
        { label: 'Enabled channels', value: `${notificationCount} of 5` },
        {
          label: 'Security alerts',
          value: preferences?.security_alerts === false ? 'Paused' : 'Enabled',
        },
        {
          label: 'Weekly summary',
          value: preferences?.weekly_summary ? 'Enabled' : 'Disabled',
        },
      ],
    },
    {
      title: 'Account & Profile Identity',
      description: 'Update your full name, job title, company, bio, and private avatar.',
      to: '/app/profile',
      icon: User,
      rows: [
        {
          label: 'Profile completion',
          value: `${profile?.profile_completion_percentage ?? 0}%`,
        },
        { label: 'Job title', value: profile?.job_title || 'Not set' },
        { label: 'Company', value: profile?.company || 'Not set' },
      ],
    },
    {
      title: 'Security & Sessions',
      description: 'Rotate your password, review login timestamps, and sign out all sessions.',
      to: '/app/settings/security',
      icon: Lock,
      rows: [
        { label: 'Session storage', value: 'HttpOnly JWT cookies' },
        { label: 'Password policy', value: 'Argon2id + strength rules' },
      ],
    },
    {
      title: 'Privacy & Data Controls',
      description: 'Download your JSON account export, deactivate, or permanently delete account.',
      to: '/app/settings/privacy',
      icon: Shield,
      rows: [
        { label: 'Data export', value: 'Self-service JSON download' },
        { label: 'Account ownership', value: 'Strictly user-scoped' },
      ],
    },
  ];

  return (
    <PageContainer size="wide">
      <PageHeader
        breadcrumbs={[{ label: 'Account' }, { label: 'Preferences' }]}
        title="Preferences"
        description="Review your persisted Phase 06 workspace settings and jump directly into any configuration view."
        actions={
          <Button
            to="/app/settings/account"
            variant="outline"
            size="sm"
            leftIcon={<SlidersHorizontal className="h-3.5 w-3.5" strokeWidth={1.75} />}
          >
            All Settings
          </Button>
        }
      />

      {isLoading && !preferences ? (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 6 }).map((_, idx) => (
            <Skeleton key={idx} className="h-48 w-full" />
          ))}
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {cards.map((item) => {
            const Icon = item.icon;
            return (
              <Card key={item.to} className="flex flex-col">
                <CardHeader>
                  <div className="mb-1 flex items-center gap-2 text-[var(--color-text-secondary)]">
                    <Icon className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
                    <CardTitle as="h2">{item.title}</CardTitle>
                  </div>
                  <CardDescription>{item.description}</CardDescription>
                </CardHeader>
                <CardContent className="flex flex-1 flex-col justify-between gap-4">
                  <dl className="space-y-2 border-t border-[var(--color-border)] pt-3 text-xs">
                    {item.rows.map((row) => (
                      <div key={row.label} className="flex items-center justify-between gap-3">
                        <dt className="text-[var(--color-text-muted)]">{row.label}</dt>
                        <dd className="truncate font-medium capitalize text-[var(--color-text-primary)]">
                          {row.value}
                        </dd>
                      </div>
                    ))}
                  </dl>
                  <Link
                    to={item.to}
                    className="inline-flex items-center gap-1.5 text-xs font-medium text-[var(--color-primary-soft-text)] hover:underline"
                  >
                    <span>Manage {item.title.toLowerCase()}</span>
                    <ArrowRight className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden="true" />
                  </Link>
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}
    </PageContainer>
  );
}
