import { ArrowLeft } from 'lucide-react';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import PageContainer from '@/components/layout/PageContainer';
import PageHeader from '@/components/layout/PageHeader';
import { Badge, Button, Card } from '@/components/ui';

const ROADMAP_PHASES = [
  { code: '01', title: 'Product Requirements and Complete Architecture', status: 'Complete', variant: 'success' },
  { code: '02', title: 'Project Setup and Development Environment', status: 'Complete', variant: 'success' },
  { code: '03', title: 'Database Design and Backend Foundation', status: 'Complete', variant: 'success' },
  { code: '04', title: 'Frontend Design System and Application Layout', status: 'Active', variant: 'brand' },
  { code: '05', title: 'Registration, Login, OTP and JWT Authentication', status: 'Planned', variant: 'neutral' },
  { code: '06', title: 'User Profiles, Onboarding, Roles and Security', status: 'Planned', variant: 'neutral' },
  { code: '07', title: 'Core Workspace UI & Account Views', status: 'Planned', variant: 'neutral' },
  { code: '08', title: 'Email Management, Drafts & Version History', status: 'Planned', variant: 'neutral' },
  { code: '09', title: 'AI Engine Setup & Email Generator', status: 'Planned', variant: 'neutral' },
  { code: '10', title: 'AI Email Editor, Rewrites & Smart Reply', status: 'Planned', variant: 'neutral' },
  { code: '11', title: 'Translator, Summarizer & Subject Line Generator', status: 'Planned', variant: 'neutral' },
  { code: '12', title: 'Career & Specialized Communication Workflows', status: 'Planned', variant: 'neutral' },
  { code: '13', title: 'Template Library & Custom Templates', status: 'Planned', variant: 'neutral' },
  { code: '14', title: 'Google OAuth 2.0 & Encrypted Credential Vault', status: 'Planned', variant: 'neutral' },
  { code: '15', title: 'Gmail Inbox, Threads & Draft Sync', status: 'Planned', variant: 'neutral' },
  { code: '16', title: 'Verified Email Sending & Attachments', status: 'Planned', variant: 'neutral' },
  { code: '17', title: 'Document Intelligence & Voice Assistant', status: 'Planned', variant: 'neutral' },
  { code: '18', title: 'Scheduled Emails, Follow-ups & Celery Automation', status: 'Planned', variant: 'neutral' },
  { code: '19', title: 'Analytics, Subscriptions & Billing Records', status: 'Planned', variant: 'neutral' },
  { code: '20', title: 'Security Hardening, Testing & Production Launch', status: 'Planned', variant: 'neutral' },
];

export default function RoadmapPage() {
  useDocumentTitle('Roadmap');

  return (
    <PageContainer size="settings" className="py-10 sm:py-12">
      <PageHeader
        breadcrumbs={[{ label: 'Home', to: '/' }, { label: 'Roadmap' }]}
        title="Development roadmap"
        description="Complete 20-phase delivery plan maintained in docs/09-roadmap/DEVELOPMENT_ROADMAP.md."
        actions={
          <Button
            to="/"
            variant="outline"
            size="sm"
            leftIcon={<ArrowLeft className="h-3.5 w-3.5" strokeWidth={1.75} />}
          >
            Back to overview
          </Button>
        }
      />

      <Card className="overflow-hidden">
        <ol className="divide-y divide-[var(--color-border)]">
          {ROADMAP_PHASES.map((phase) => (
            <li
              key={phase.code}
              className="flex flex-wrap items-center justify-between gap-3 px-5 py-3.5 text-sm"
            >
              <div className="flex min-w-0 items-baseline gap-3.5">
                <span className="font-code shrink-0 text-xs font-semibold text-[var(--color-primary-soft-text)] tabular-nums">
                  Phase {phase.code}
                </span>
                <span className="min-w-0 text-[var(--color-text-primary)]">{phase.title}</span>
              </div>
              <Badge variant={phase.variant}>{phase.status}</Badge>
            </li>
          ))}
        </ol>
      </Card>
    </PageContainer>
  );
}
