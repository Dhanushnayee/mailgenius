import { Mail, PenLine } from 'lucide-react';
import { APP_ROUTE_BY_PATH } from '@/app/navigation';
import ModuleWorkspaceShell from '@/components/layout/ModuleWorkspaceShell';
import EmailSubNav from '@/components/email/EmailSubNav';
import ScheduledEmailsPage from '@/pages/app/scheduling/ScheduledEmailsPage';
import { Button, Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui';

const VIEW_CONTENT = {
  compose: {
    routePath: '/app/email/compose',
    emptyTitle: 'Start composing in the rich-text editor',
    emptyDescription:
      'Use the Phase 08 Compose Email studio to draft formatted messages, manage recipients, attach validated files, and save drafts automatically.',
    nextSteps: [
      { label: 'Open Compose Email', to: '/app/email/compose' },
      { label: 'Manage Local Drafts', to: '/app/email/drafts' },
      { label: 'Review AI Writing Preferences', to: '/app/settings/writing' },
    ],
  },
  inbox: {
    routePath: '/app/email/inbox',
    emptyTitle: 'Connect Gmail to sync your Inbox',
    emptyDescription:
      'Server-side Google OAuth 2.0 authorization (Phase 14) and thread synchronization (Phase 15) will populate your real inbox threads here.',
    nextSteps: [
      { label: 'Compose Local Draft', to: '/app/email/compose' },
      { label: 'View Saved Drafts', to: '/app/email/drafts' },
      { label: 'Gmail Accounts Integration', to: '/app/integrations/gmail' },
    ],
  },
  sent: {
    routePath: '/app/email/sent',
    emptyTitle: 'No sent emails recorded yet',
    emptyDescription:
      'Verified Gmail API sending and delivery records arrive in Phase 16. Sent history will only display real dispatched messages.',
    nextSteps: [
      { label: 'Compose Email', to: '/app/email/compose' },
      { label: 'View Local Drafts', to: '/app/email/drafts' },
      { label: 'Gmail Accounts Integration', to: '/app/integrations/gmail' },
    ],
  },
  drafts: {
    routePath: '/app/email/drafts',
    emptyTitle: 'Manage local workspace drafts',
    emptyDescription:
      'Local drafts and attachments are persisted in PostgreSQL today; two-way Gmail draft synchronization arrives in Phase 15.',
    nextSteps: [
      { label: 'Compose Email', to: '/app/email/compose' },
      { label: 'Open Drafts Workspace', to: '/app/email/drafts' },
      { label: 'Email Templates', to: '/app/templates' },
    ],
  },
  scheduled: {
    routePath: '/app/email/scheduled',
    emptyTitle: 'No scheduled emails queued',
    emptyDescription:
      'Timezone-aware scheduling powered by Celery workers and Redis arrives in Phase 18.',
    nextSteps: [
      { label: 'Compose Email', to: '/app/email/compose' },
      { label: 'Configure Timezone', to: '/app/settings/application' },
      { label: 'Automation Workflows', to: '/app/automation' },
    ],
  },
  history: {
    routePath: '/app/email/history',
    emptyTitle: 'Email revision history is empty',
    emptyDescription:
      'Chronological email history, diff comparisons, and version restoration activate in Phase 13.',
    nextSteps: [
      { label: 'Compose Email', to: '/app/email/compose' },
      { label: 'View Local Drafts', to: '/app/email/drafts' },
      { label: 'Analytics Overview', to: '/app/analytics' },
    ],
  },
};

/**
 * Modular Email Workspace page covering upcoming mailbox sections (Inbox, Sent, Scheduled, History).
 */
export default function EmailWorkspacePage({ section = 'inbox' }) {
  if (section === 'scheduled') {
    return <ScheduledEmailsPage />;
  }
  const config = VIEW_CONTENT[section] || VIEW_CONTENT.inbox;
  const routeMeta = APP_ROUTE_BY_PATH[config.routePath];

  return (
    <ModuleWorkspaceShell
      title={routeMeta?.label || 'Email Workspace'}
      description={routeMeta?.description || ''}
      breadcrumbs={[{ label: 'Email Workspace' }, { label: routeMeta?.label || 'Workspace' }]}
      plannedPhase={routeMeta?.plannedPhase}
      icon={routeMeta?.icon || Mail}
      routePath={config.routePath}
      layoutPattern={routeMeta?.layoutPattern}
      capabilities={routeMeta?.capabilities || []}
      emptyTitle={config.emptyTitle}
      emptyDescription={config.emptyDescription}
      emptyAction={
        <Button
          to="/app/email/compose"
          variant="outline"
          size="sm"
          leftIcon={<PenLine className="h-3.5 w-3.5" strokeWidth={1.75} />}
        >
          Compose Local Draft
        </Button>
      }
      secondaryAction={
        <Button to="/app/email/drafts" variant="ghost" size="sm">
          Open Drafts
        </Button>
      }
      actions={
        <Button
          to="/app/email/compose"
          size="sm"
          leftIcon={<PenLine className="h-3.5 w-3.5" strokeWidth={1.75} />}
        >
          Compose Email
        </Button>
      }
    >
      <EmailSubNav activeSection={section} />

      <Card>
        <CardHeader>
          <CardTitle as="h2">Related workflows</CardTitle>
          <CardDescription>
            Quick links connecting this workspace section with your active local drafts and upcoming
            modules.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="flex flex-wrap gap-2.5">
            {config.nextSteps.map((step) => (
              <Button key={step.to} to={step.to} variant="outline" size="sm">
                {step.label}
              </Button>
            ))}
          </div>
        </CardContent>
      </Card>
    </ModuleWorkspaceShell>
  );
}
