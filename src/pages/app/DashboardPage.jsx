import { useCallback, useEffect, useState } from 'react';
import { Inbox } from 'lucide-react';
import { useAuth } from '@/hooks/useAuth';
import { useOptionalUserProfile } from '@/hooks/useUserProfile';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { dashboardService } from '@/services/dashboardService';
import PageContainer from '@/components/layout/PageContainer';
import WelcomeSection from '@/components/dashboard/WelcomeSection';
import OverviewCards from '@/components/dashboard/OverviewCards';
import QuickActions from '@/components/dashboard/QuickActions';
import RecentActivity from '@/components/dashboard/RecentActivity';
import ProductivityOverview from '@/components/dashboard/ProductivityOverview';
import GettingStartedCard from '@/components/dashboard/GettingStartedCard';
import { Button, Card } from '@/components/ui';

/**
 * Complete Phase 07 MailGenius AI Dashboard.
 * Fetches live user-scoped data from /api/v1/dashboard/{overview,activity,productivity,getting-started}/
 * without fabricating email counts, historical activities, or AI metrics.
 */
export default function DashboardPage() {
  useDocumentTitle('Dashboard');
  const { user } = useAuth();
  const userProfile = useOptionalUserProfile();

  const [overview, setOverview] = useState(null);
  const [overviewLoading, setOverviewLoading] = useState(true);
  const [overviewError, setOverviewError] = useState('');

  const [activityCategory, setActivityCategory] = useState('all');
  const [activityData, setActivityData] = useState(null);
  const [activityLoading, setActivityLoading] = useState(true);
  const [activityError, setActivityError] = useState('');

  const [productivity, setProductivity] = useState(null);
  const [productivityLoading, setProductivityLoading] = useState(true);
  const [productivityError, setProductivityError] = useState('');

  const [gettingStarted, setGettingStarted] = useState(null);
  const [gettingStartedLoading, setGettingStartedLoading] = useState(true);
  const [gettingStartedError, setGettingStartedError] = useState('');

  const loadOverview = useCallback(async () => {
    setOverviewLoading(true);
    setOverviewError('');
    try {
      const res = await dashboardService.getOverview();
      setOverview(res?.data ?? null);
    } catch (err) {
      setOverviewError(err?.message || 'Unable to fetch dashboard overview.');
    } finally {
      setOverviewLoading(false);
    }
  }, []);

  const loadActivity = useCallback(async (category) => {
    setActivityLoading(true);
    setActivityError('');
    try {
      const res = await dashboardService.getActivity({ category, limit: 10 });
      setActivityData(res?.data ?? null);
    } catch (err) {
      setActivityError(err?.message || 'Unable to fetch recent activity.');
    } finally {
      setActivityLoading(false);
    }
  }, []);

  const loadProductivity = useCallback(async () => {
    setProductivityLoading(true);
    setProductivityError('');
    try {
      const res = await dashboardService.getProductivity();
      setProductivity(res?.data ?? null);
    } catch (err) {
      setProductivityError(err?.message || 'Unable to fetch productivity metrics.');
    } finally {
      setProductivityLoading(false);
    }
  }, []);

  const loadGettingStarted = useCallback(async () => {
    setGettingStartedLoading(true);
    setGettingStartedError('');
    try {
      const res = await dashboardService.getGettingStarted();
      setGettingStarted(res?.data ?? null);
    } catch (err) {
      setGettingStartedError(err?.message || 'Unable to fetch setup checklist.');
    } finally {
      setGettingStartedLoading(false);
    }
  }, []);

  const isDemoPreview = Boolean(user?.is_demo_preview);
  const demoPreviewUser = isDemoPreview ? user : null;

  useEffect(() => {
    if (isDemoPreview && demoPreviewUser) {
      setOverview({
        user_summary: {
          id: demoPreviewUser.id,
          full_name: demoPreviewUser.full_name,
          first_name: demoPreviewUser.first_name,
          email: demoPreviewUser.email,
          role: demoPreviewUser.role,
          role_label: demoPreviewUser.role_label || 'Individual',
          onboarding_completed: true,
          profile_completion_percentage: 80,
          timezone: 'UTC',
          default_email_tone: 'professional',
        },
        metrics: [
          {
            key: 'total_emails_created',
            label: 'Total Emails Created',
            value: 0,
            available: true,
            status_label: 'Preview session',
            planned_phase: 'Phase 08',
            route: '/app/email/compose',
          },
          {
            key: 'emails_sent',
            label: 'Emails Sent',
            value: null,
            available: false,
            status_label: 'Connect backend to view',
            planned_phase: 'Phase 16',
            route: '/app/email/sent',
          },
          {
            key: 'draft_emails',
            label: 'Draft Emails',
            value: 0,
            available: true,
            status_label: 'Preview session',
            planned_phase: 'Phase 08',
            route: '/app/email/drafts',
          },
          {
            key: 'ai_generations',
            label: 'AI Generations',
            value: null,
            available: false,
            status_label: 'Connect backend to view',
            planned_phase: 'Phase 10',
            route: '/app/ai/status',
          },
          {
            key: 'scheduled_emails',
            label: 'Scheduled Emails',
            value: null,
            available: false,
            status_label: 'Connect backend to view',
            planned_phase: 'Phase 18',
            route: '/app/email/scheduled',
          },
          {
            key: 'connected_gmail_accounts',
            label: 'Connected Gmail Accounts',
            value: 0,
            available: false,
            status_label: 'Connect Google OAuth',
            planned_phase: 'Phase 14',
            route: '/app/integrations/gmail',
          },
        ],
      });
      setOverviewLoading(false);
      setOverviewError('');

      setProductivity({
        email_creation_trends: {
          available: false,
          planned_phase: 'Phase 08 & Phase 19',
          series: [],
          message: 'Connect the Django backend to inspect persisted email creation trends.',
        },
        ai_usage_overview: {
          available: false,
          planned_phase: 'Phase 09 & Phase 19',
          monthly_used: null,
          monthly_limit: null,
          default_tone: 'professional',
          default_length: 'medium',
          preferred_language: 'en',
          writing_style: 'clear',
          message: 'Connect the Django backend and Gemini API key to track live AI usage.',
        },
        workspace_readiness: {
          profile_completion_percentage: 80,
          missing_profile_fields: ['bio'],
          onboarding_completed: true,
          enabled_notification_channels: 4,
          total_notification_channels: 5,
          account_events_last_7_days: 0,
          daily_account_activity: [],
        },
      });
      setProductivityLoading(false);
      setProductivityError('');

      setGettingStarted({
        completed_count: 2,
        total_count: 5,
        completion_percentage: 40,
        steps: [
          {
            id: 'configure_preferences',
            step_number: 1,
            title: 'Configure preferences',
            description: 'Review your default AI tone, email length, theme, and notifications.',
            completed: true,
            available: true,
            status: 'completed',
            planned_phase: 'Phase 06',
            route: '/app/preferences',
            cta_label: 'Review preferences',
          },
          {
            id: 'compose_draft',
            step_number: 2,
            title: 'Compose your first email draft',
            description: 'Explore the TipTap rich-text email composer and recipient chips.',
            completed: false,
            available: true,
            status: 'available',
            planned_phase: 'Phase 08',
            route: '/app/email/compose',
            cta_label: 'Open Composer',
          },
          {
            id: 'ai_status',
            step_number: 3,
            title: 'Check Gemini AI engine status',
            description: 'Inspect server-side Gemini readiness and model configuration.',
            completed: false,
            available: true,
            status: 'available',
            planned_phase: 'Phase 09',
            route: '/app/ai/status',
            cta_label: 'Open AI Status',
          },
        ],
      });
      setGettingStartedLoading(false);
      setGettingStartedError('');
      return;
    }

    loadOverview();
    loadProductivity();
    loadGettingStarted();
  }, [isDemoPreview, demoPreviewUser, loadOverview, loadProductivity, loadGettingStarted]);

  useEffect(() => {
    if (isDemoPreview) {
      setActivityData({
        category: activityCategory,
        items: [],
        total_count: 0,
        available_categories: [
          'all',
          'profile',
          'preferences',
          'security',
          'account',
          'email',
          'ai',
        ],
        source_available: true,
        notice:
          'Preview demo session active — connect the Django backend to view persisted activity.',
      });
      setActivityLoading(false);
      setActivityError('');
      return;
    }
    loadActivity(activityCategory);
  }, [isDemoPreview, activityCategory, loadActivity]);

  return (
    <PageContainer size="wide">
      <WelcomeSection
        userSummary={overview?.user_summary}
        profile={userProfile?.profile}
        user={user}
      />

      <div className="space-y-8">
        <OverviewCards
          metrics={overview?.metrics}
          loading={overviewLoading}
          error={overviewError}
          onRetry={loadOverview}
        />

        <QuickActions />

        <section className="grid min-w-0 grid-cols-1 gap-5 xl:grid-cols-12">
          <div className="min-w-0 xl:col-span-7">
            <RecentActivity
              activityData={activityData}
              selectedCategory={activityCategory}
              onCategoryChange={setActivityCategory}
              loading={activityLoading}
              error={activityError}
              onRetry={() => loadActivity(activityCategory)}
            />
          </div>

          <div className="min-w-0 xl:col-span-5">
            <GettingStartedCard
              gettingStarted={gettingStarted}
              loading={gettingStartedLoading}
              error={gettingStartedError}
              onRetry={loadGettingStarted}
            />
          </div>
        </section>

        <ProductivityOverview
          productivity={productivity}
          loading={productivityLoading}
          error={productivityError}
          onRetry={loadProductivity}
        />

        <Card variant="subtle" padding="md">
          <div className="flex flex-col items-start justify-between gap-4 sm:flex-row sm:items-center">
            <div className="flex min-w-0 items-start gap-3">
              <span
                aria-hidden="true"
                className="mt-0.5 inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] text-[var(--color-text-secondary)]"
              >
                <Inbox className="h-4 w-4" strokeWidth={1.75} />
              </span>
              <div className="min-w-0">
                <p className="text-sm font-semibold text-[var(--color-text-primary)]">
                  Connect Gmail &amp; Inbox
                </p>
                <p className="mt-0.5 text-[13px] text-[var(--color-text-secondary)]">
                  Real Google OAuth 2.0 connection, Gmail inbox sync, draft sync, and verified
                  sending are ready to configure.
                </p>
              </div>
            </div>
            <div className="flex shrink-0 items-center gap-2">
              <Button to="/app/integrations/gmail" variant="outline" size="sm">
                Gmail Accounts
              </Button>
              <Button to="/roadmap" variant="ghost" size="sm">
                View Roadmap
              </Button>
            </div>
          </div>
        </Card>
      </div>
    </PageContainer>
  );
}
