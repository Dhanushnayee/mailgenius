import { Link } from 'react-router-dom';
import { CalendarClock, FileEdit, FileText, History, Inbox, Search, Send } from 'lucide-react';
import { cn } from '@/utils/cn';

const EMAIL_VIEWS = [
  { key: 'compose', label: 'Compose', to: '/app/email/compose', icon: FileEdit },
  { key: 'drafts', label: 'Drafts', to: '/app/email/drafts', icon: FileText },
  { key: 'inbox', label: 'Inbox', to: '/app/inbox', icon: Inbox },
  { key: 'sent', label: 'Sent', to: '/app/email/sent', icon: Send },
  { key: 'scheduled', label: 'Scheduled', to: '/app/email/scheduled', icon: CalendarClock },
  { key: 'history', label: 'History', to: '/app/email/history', icon: History },
  { key: 'search', label: 'Search', to: '/app/search', icon: Search },
];

/**
 * Shared sub-navigation bar connecting all Email Workspace views consistently.
 */
export default function EmailSubNav({ activeSection = 'compose' }) {
  return (
    <nav aria-label="Email workspace sections" className="overflow-x-auto">
      <div className="inline-flex items-center gap-1 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] p-1">
        {EMAIL_VIEWS.map((view) => {
          const ViewIcon = view.icon;
          const active = view.key === activeSection;
          return (
            <Link
              key={view.key}
              to={view.to}
              aria-current={active ? 'page' : undefined}
              className={cn(
                'inline-flex items-center gap-1.5 rounded-[var(--radius-sm)] px-3 py-1.5 text-xs font-medium whitespace-nowrap transition-colors',
                active
                  ? 'bg-[var(--color-primary-soft)] text-[var(--color-primary-soft-text)]'
                  : 'text-[var(--color-text-secondary)] hover:bg-[var(--color-surface-hover)] hover:text-[var(--color-text-primary)]',
              )}
            >
              <ViewIcon className="h-3.5 w-3.5 shrink-0" strokeWidth={1.75} aria-hidden="true" />
              <span>{view.label}</span>
            </Link>
          );
        })}
      </div>
    </nav>
  );
}
