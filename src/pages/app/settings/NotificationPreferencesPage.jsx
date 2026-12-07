import { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { Bell, Info, Lock, Save } from 'lucide-react';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { useUserProfile } from '@/hooks/useUserProfile';
import { useToast } from '@/hooks/useToast';
import { notificationService } from '@/services/notificationService';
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
  Skeleton,
  Switch,
} from '@/components/ui';

const NOTIFICATION_TOGGLES = [
  {
    key: 'email_notifications',
    label: 'Email notifications',
    description: 'Master toggle for optional workspace notifications delivered by email.',
  },
  {
    key: 'in_app_notifications',
    label: 'In-app notifications',
    description: 'Show optional workspace updates inside the MailGenius AI notification center.',
  },
  {
    key: 'security_notifications',
    label: 'Security notifications',
    description:
      'Alerts for password changes, email updates, and account status changes. Critical security notices remain enforced.',
  },
  {
    key: 'billing_notifications',
    label: 'Billing & subscription alerts',
    description:
      'Plan changes, renewal confirmations, and payment failures. Critical billing alerts remain enforced.',
  },
  {
    key: 'usage_alerts',
    label: 'Usage & quota alerts',
    description: 'Notifications when daily or monthly AI and automation quotas approach plan limits.',
  },
  {
    key: 'scheduled_email_reminders',
    label: 'Scheduled email notifications',
    description: 'Status updates when queued emails are dispatched or fail to send.',
  },
  {
    key: 'follow_up_reminders',
    label: 'Follow-up reminders',
    description: 'Reminders when sent message follow-ups become due or overdue.',
  },
  {
    key: 'automation_notifications',
    label: 'Automation notifications',
    description: 'Alerts when automation rules execute, require approval, or encounter errors.',
  },
  {
    key: 'gmail_notifications',
    label: 'Gmail integration alerts',
    description: 'Notifications when Gmail OAuth tokens expire or sync errors occur.',
  },
  {
    key: 'product_updates',
    label: 'Product updates',
    description: 'Occasional announcements about new MailGenius AI capabilities and releases.',
  },
];

function mapNotifPrefs(preferences) {
  return {
    email_notifications: Boolean(preferences?.email_notifications ?? true),
    in_app_notifications: Boolean(preferences?.in_app_notifications ?? true),
    security_notifications: Boolean(preferences?.security_notifications ?? true),
    billing_notifications: Boolean(preferences?.billing_notifications ?? true),
    usage_alerts: Boolean(preferences?.usage_alerts ?? true),
    scheduled_email_reminders: Boolean(preferences?.scheduled_email_reminders ?? true),
    follow_up_reminders: Boolean(preferences?.follow_up_reminders ?? true),
    automation_notifications: Boolean(preferences?.automation_notifications ?? true),
    gmail_notifications: Boolean(preferences?.gmail_notifications ?? true),
    product_updates: Boolean(preferences?.product_updates ?? false),
  };
}

export default function NotificationPreferencesPage() {
  useDocumentTitle('Notification Preferences');
  const { preferences, isLoading, error, reloadProfileData, updatePreferences } = useUserProfile();
  const { showToast } = useToast();

  const [form, setForm] = useState(() => mapNotifPrefs(preferences));
  const [baseline, setBaseline] = useState(() => JSON.stringify(mapNotifPrefs(preferences)));
  const [formError, setFormError] = useState('');
  const [saving, setSaving] = useState(false);
  const [deliveryInfo, setDeliveryInfo] = useState(null);

  useEffect(() => {
    if (preferences) {
      const next = mapNotifPrefs(preferences);
      setForm(next);
      setBaseline(JSON.stringify(next));
    }
  }, [preferences]);

  useEffect(() => {
    let active = true;
    if (typeof notificationService?.getPreferences === 'function') {
      notificationService
        .getPreferences()
        .then((res) => {
          if (active && res?.data?.email_delivery) {
            setDeliveryInfo(res.data.email_delivery);
          }
        })
        .catch(() => {
          // Graceful fallback when optional delivery metadata endpoint is unavailable
        });
    }
    return () => {
      active = false;
    };
  }, []);

  const isDirty = useMemo(() => JSON.stringify(form) !== baseline, [form, baseline]);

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
        const synced = mapNotifPrefs(res.data.preferences);
        setForm(synced);
        setBaseline(JSON.stringify(synced));
      }
      showToast({
        title: 'Notification preferences saved',
        description: 'Your notification configuration has been persisted.',
        variant: 'success',
      });
    } catch (err) {
      setFormError(err?.message || 'Unable to save notification preferences.');
    } finally {
      setSaving(false);
    }
  };

  if (isLoading && !preferences) {
    return <Skeleton className="h-72 w-full" />;
  }

  if (error && !preferences) {
    return (
      <ErrorState
        title="Could not load notification preferences"
        description={error}
        onRetry={reloadProfileData}
      />
    );
  }

  return (
    <form onSubmit={handleSave} noValidate className="space-y-5">
      <Card>
        <CardHeader className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
          <div>
            <CardTitle as="h2">Notification preferences</CardTitle>
            <CardDescription>
              Control in-app and optional email notification channels across MailGenius AI.
            </CardDescription>
          </div>
          <Link
            to="/app/notifications"
            className="inline-flex items-center gap-1.5 text-xs font-medium text-[var(--color-primary-soft-text)] hover:underline"
          >
            <Bell className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Open Notification Center</span>
          </Link>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex items-start gap-2.5 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-3 text-xs leading-relaxed text-[var(--color-text-secondary)]">
            <Info
              className="mt-0.5 h-4 w-4 shrink-0 text-[var(--color-text-muted)]"
              strokeWidth={1.75}
              aria-hidden="true"
            />
            <div className="space-y-1">
              <p>
                Preferences are stored in PostgreSQL and enforced by the backend notification engine.
                In-app notifications are active immediately.
              </p>
              {deliveryInfo && (
                <p>
                  Email delivery status:{' '}
                  <Badge variant={deliveryInfo.configured ? 'success' : 'warning'}>
                    {deliveryInfo.configured ? `configured (${deliveryInfo.provider})` : 'pending_config'}
                  </Badge>
                  {!deliveryInfo.configured
                    ? ' — Email notifications require EMAIL_PROVIDER and NOTIFICATION_EMAIL_DELIVERY_ENABLED.'
                    : ''}
                </p>
              )}
            </div>
          </div>

          <div className="flex items-start gap-2.5 rounded-[var(--radius-md)] border border-amber-500/35 bg-amber-500/10 p-3 text-xs leading-relaxed text-[var(--color-text-primary)]">
            <Lock className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" strokeWidth={1.75} aria-hidden="true" />
            <p>
              <strong>Mandatory notifications:</strong> Critical account security alerts (password
              changes, suspension, role updates) and critical billing alerts (payment failures,
              subscription expirations) cannot be fully disabled and are always delivered in-app.
            </p>
          </div>

          <AuthStatusBanner variant="error" message={formError} />

          <div className="divide-y divide-[var(--color-border)]">
            {NOTIFICATION_TOGGLES.map((item) => (
              <div key={item.key} className="py-3.5 first:pt-1 last:pb-1">
                <Switch
                  checked={form[item.key]}
                  disabled={saving}
                  onChange={(checked) => {
                    setForm((prev) => ({ ...prev, [item.key]: checked }));
                    if (formError) {
                      setFormError('');
                    }
                  }}
                  label={item.label}
                  description={item.description}
                />
              </div>
            ))}
          </div>

          <Divider />
          <p className="text-xs text-[var(--color-text-muted)]">
            Essential account verification and password-reset emails always continue to be sent when
            requested.
          </p>
        </CardContent>
        <CardFooter className="flex-wrap gap-2">
          <span className="text-xs text-[var(--color-text-muted)]">
            {isDirty ? 'Unsaved changes.' : 'All notification settings saved.'}
          </span>
          <div className="flex items-center gap-2">
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={!isDirty || saving}
              onClick={() => {
                if (preferences) {
                  setForm(mapNotifPrefs(preferences));
                }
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
              {saving ? 'Saving...' : 'Save settings'}
            </Button>
          </div>
        </CardFooter>
      </Card>
    </form>
  );
}
