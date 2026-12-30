import { Link } from 'react-router-dom';
import {
  ArrowUpRight,
  CheckCheck,
  FileEdit,
  LayoutTemplate,
  Mail,
  PenLine,
  RefreshCw,
  Reply,
} from 'lucide-react';
import SectionHeader from '@/components/layout/SectionHeader';
import { Card } from '@/components/ui';

const QUICK_ACTION_ITEMS = [
  {
    id: 'compose',
    title: 'Compose Email',
    description: 'Open the email workspace composer layout and draft structure.',
    to: '/app/email/compose',
    icon: FileEdit,
    statusNote: 'Full editor in Phase 08',
  },
  {
    id: 'generate',
    title: 'Generate AI Email',
    description: 'Draft structured emails from prompts using your saved tone defaults.',
    to: '/app/ai/generate',
    icon: PenLine,
    statusNote: 'Gemini AI in Phase 09',
  },
  {
    id: 'rewrite',
    title: 'Rewrite Email',
    description: 'Refine message clarity, conciseness, and structure with diff reviews.',
    to: '/app/ai/rewrite',
    icon: RefreshCw,
    statusNote: 'Rewrite engine in Phase 11',
  },
  {
    id: 'grammar',
    title: 'Grammar Checker',
    description: 'Inspect spelling, punctuation, and sentence clarity before sending.',
    to: '/app/ai/grammar',
    icon: CheckCheck,
    statusNote: 'Grammar diagnostics in Phase 11',
  },
  {
    id: 'smart-reply',
    title: 'Smart Reply',
    description: 'Prepare context-aware responses for incoming email conversations.',
    to: '/app/ai/smart-reply',
    icon: Reply,
    statusNote: 'Smart Reply in Phase 12',
  },
  {
    id: 'template',
    title: 'Create Template',
    description: 'Browse template categories and organize reusable message blueprints.',
    to: '/app/templates',
    icon: LayoutTemplate,
    statusNote: 'Template library in Phase 13',
  },
  {
    id: 'gmail',
    title: 'Connect Gmail',
    description: 'Review Google OAuth 2.0 integration architecture and account controls.',
    to: '/app/integrations/gmail',
    icon: Mail,
    statusNote: 'Gmail OAuth in Phase 14',
  },
];

/**
 * Dashboard Quick Actions grid linking to every core workspace entry point.
 */
export default function QuickActions() {
  return (
    <section aria-labelledby="quick-actions-heading">
      <SectionHeader
        headingId="quick-actions-heading"
        title="Quick actions"
        description="Jump directly to core email, AI writing, template, and Gmail integration workspaces."
      />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
        {QUICK_ACTION_ITEMS.map((item) => {
          const Icon = item.icon;
          return (
            <Link
              key={item.id}
              to={item.to}
              className="group block min-w-0 rounded-[var(--radius-lg)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--color-focus-ring)]"
            >
              <Card variant="interactive" padding="md" className="flex h-full flex-col">
                <div className="flex items-start justify-between gap-3">
                  <span
                    aria-hidden="true"
                    className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] text-[var(--color-text-secondary)] transition-colors group-hover:border-[var(--color-primary-soft-border)] group-hover:bg-[var(--color-primary-soft)] group-hover:text-[var(--color-primary-soft-text)]"
                  >
                    <Icon className="h-4 w-4" strokeWidth={1.75} />
                  </span>
                  <ArrowUpRight
                    aria-hidden="true"
                    className="h-4 w-4 shrink-0 text-[var(--color-text-muted)] transition-transform duration-[var(--duration-fast)] group-hover:translate-x-0.5 group-hover:-translate-y-0.5 group-hover:text-[var(--color-text-primary)]"
                  />
                </div>

                <h3 className="text-card-title mt-3 text-[var(--color-text-primary)]">
                  {item.title}
                </h3>
                <p className="mt-1 flex-1 text-[13px] leading-relaxed text-[var(--color-text-secondary)]">
                  {item.description}
                </p>
                <p className="mt-3 text-xs text-[var(--color-text-muted)]">{item.statusNote}</p>
              </Card>
            </Link>
          );
        })}
      </div>
    </section>
  );
}
