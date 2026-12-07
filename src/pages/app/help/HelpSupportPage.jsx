import { BookOpen, Keyboard, LifeBuoy, Map, ShieldCheck } from 'lucide-react';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import PageContainer from '@/components/layout/PageContainer';
import PageHeader from '@/components/layout/PageHeader';
import { Button, Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui';

const KEYBOARD_SHORTCUTS = [
  { keys: '⌘K / Ctrl+K', action: 'Open global workspace search modal' },
  { keys: '↑ / ↓', action: 'Navigate search results in Quick Search' },
  { keys: 'Enter', action: 'Open highlighted workspace route' },
  { keys: 'Escape', action: 'Close open modal, drawer, or popover' },
];

const SUPPORT_RESOURCES = [
  {
    icon: Map,
    title: '20-Phase Product Roadmap',
    description:
      'Track implemented capabilities (Phases 01–07) and upcoming modules across AI drafting, Gmail sync, and automation.',
    to: '/roadmap',
    cta: 'View Roadmap',
  },
  {
    icon: ShieldCheck,
    title: 'Security & Privacy Controls',
    description:
      'Review password security, active session revocation, JSON account data export, and deletion controls.',
    to: '/app/settings/privacy',
    cta: 'Open Privacy & Data',
  },
  {
    icon: BookOpen,
    title: 'Workspace Preferences',
    description:
      'Configure your default AI email tone, writing language, display theme, timezone, and notification preferences.',
    to: '/app/preferences',
    cta: 'Open Preferences',
  },
];

/**
 * Help & Support page (/app/help).
 * Provides real keyboard shortcuts, workspace guidance, and security/roadmap navigation.
 */
export default function HelpSupportPage() {
  useDocumentTitle('Help & Support');

  return (
    <PageContainer size="wide">
      <PageHeader
        breadcrumbs={[{ label: 'Account' }, { label: 'Help & Support' }]}
        title="Help & Support"
        description="Workspace guidance, keyboard shortcuts, security documentation, and roadmap visibility for MailGenius AI."
        actions={
          <Button
            to="/app/dashboard"
            variant="outline"
            size="sm"
            leftIcon={<LifeBuoy className="h-3.5 w-3.5" strokeWidth={1.75} />}
          >
            Back to Dashboard
          </Button>
        }
      />

      <div className="grid gap-6 lg:grid-cols-12">
        <Card className="lg:col-span-5">
          <CardHeader>
            <div className="flex items-center gap-2 text-[var(--color-text-secondary)]">
              <Keyboard className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
              <CardTitle as="h2">Keyboard shortcuts</CardTitle>
            </div>
            <CardDescription>
              Built-in shortcuts available across all authenticated workspace pages.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <ul className="divide-y divide-[var(--color-border)]">
              {KEYBOARD_SHORTCUTS.map((shortcut) => (
                <li
                  key={shortcut.keys}
                  className="flex items-center justify-between gap-3 py-2.5 first:pt-0 last:pb-0"
                >
                  <span className="text-[13px] text-[var(--color-text-secondary)]">
                    {shortcut.action}
                  </span>
                  <kbd className="shrink-0 rounded-[var(--radius-sm)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] px-2 py-0.5 font-code text-[11px] font-medium text-[var(--color-text-primary)]">
                    {shortcut.keys}
                  </kbd>
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>

        <div className="grid gap-4 sm:grid-cols-2 lg:col-span-7 lg:grid-cols-1">
          {SUPPORT_RESOURCES.map((resource) => {
            const Icon = resource.icon;
            return (
              <Card key={resource.to}>
                <CardContent className="flex flex-col justify-between gap-4 p-5 sm:flex-row sm:items-center">
                  <div className="space-y-1">
                    <div className="flex items-center gap-2 text-[var(--color-text-primary)]">
                      <Icon className="h-4 w-4 text-[var(--color-text-muted)]" strokeWidth={1.75} />
                      <h2 className="text-[14px] font-semibold">{resource.title}</h2>
                    </div>
                    <p className="text-xs leading-relaxed text-[var(--color-text-secondary)]">
                      {resource.description}
                    </p>
                  </div>
                  <Button to={resource.to} variant="outline" size="sm" className="shrink-0">
                    {resource.cta}
                  </Button>
                </CardContent>
              </Card>
            );
          })}
        </div>
      </div>
    </PageContainer>
  );
}
