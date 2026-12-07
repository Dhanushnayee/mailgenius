import { Link } from 'react-router-dom';
import {
  ArrowRight,
  CalendarClock,
  FileEdit,
  Inbox,
  LayoutDashboard,
  LayoutTemplate,
  PenLine,
  Reply,
  ShieldCheck,
} from 'lucide-react';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { getAppName } from '@/utils/env';
import PageContainer from '@/components/layout/PageContainer';
import ResponsiveGrid from '@/components/layout/ResponsiveGrid';
import { Button, Card } from '@/components/ui';

const PLATFORM_PILLARS = [
  {
    icon: PenLine,
    title: 'AI Writing Studio',
    meta: 'Phases 08–12',
    description:
      'Generate, rewrite, reply, translate, summarize, and craft clear subject lines inside one focused workspace.',
    to: '/app/generator',
  },
  {
    icon: Inbox,
    title: 'Real Gmail Integration',
    meta: 'Phases 14–16',
    description:
      'Connect via server-side Google OAuth 2.0 with encrypted credential storage for inbox, drafts, and verified sending.',
    to: '/app/inbox',
  },
  {
    icon: CalendarClock,
    title: 'Documents & Automation',
    meta: 'Phases 17–18',
    description:
      'Ground drafts in uploaded PDFs or resumes, dictate voice notes, schedule timezone-aware sends, and track follow-ups.',
    to: '/app/scheduled',
  },
];

const ARCHITECTURE_PREVIEW_NAV = [
  { label: 'Dashboard', icon: LayoutDashboard, active: true },
  { label: 'AI Generator', icon: PenLine, active: false },
  { label: 'Email Editor', icon: FileEdit, active: false },
  { label: 'Smart Reply', icon: Reply, active: false },
  { label: 'Inbox', icon: Inbox, active: false },
  { label: 'Templates', icon: LayoutTemplate, active: false },
];

export default function HomePage() {
  const appName = getAppName();
  useDocumentTitle('');

  return (
    <div>
      {/* Hero section — crisp 2-column split with architectural AppShell layout preview */}
      <section className="border-b border-[var(--color-border)] bg-[var(--color-surface)]">
        <PageContainer size="default" className="py-12 sm:py-16 lg:py-20">
          <div className="grid grid-cols-1 items-stretch gap-10 lg:grid-cols-12 lg:gap-12">
            <div className="flex flex-col justify-center lg:col-span-6">
              <p className="text-xs font-medium text-[var(--color-text-muted)]">
                MailGenius AI <span aria-hidden="true">·</span> Email Productivity Platform
              </p>
              <h1 className="text-display mt-3 max-w-xl text-[var(--color-text-primary)]">
                Write, refine, and manage email with quiet precision.
              </h1>
              <p className="mt-4 max-w-lg text-[15px] leading-relaxed text-[var(--color-text-secondary)]">
                A calm, structured workspace for generating, editing, translating, summarizing,
                organizing, and sending professional emails with real Gmail integration.
              </p>

              <div className="mt-7 flex flex-wrap items-center gap-3">
                <Button
                  to="/app/dashboard"
                  size="lg"
                  rightIcon={<ArrowRight className="h-4 w-4" strokeWidth={1.85} />}
                >
                  Open Workspace
                </Button>
                <Button to="/features" variant="outline" size="lg">
                  Explore features
                </Button>
              </div>

              <div className="mt-7 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-[var(--color-text-muted)]">
                <span>Phase 04 design system live</span>
                <span aria-hidden="true">·</span>
                <span>Light &amp; dark themes</span>
                <span aria-hidden="true">·</span>
                <Link
                  to="/roadmap"
                  className="font-medium text-[var(--color-text-secondary)] underline-offset-4 hover:text-[var(--color-text-primary)] hover:underline"
                >
                  20-phase roadmap
                </Link>
              </div>
            </div>

            {/* Theme-aware schematic preview of the real AppShell geometry (zero fake data) */}
            <div className="flex items-stretch lg:col-span-6">
              <div
                aria-label="Preview of the MailGenius AI application shell layout"
                className="flex w-full flex-col overflow-hidden rounded-[var(--radius-xl)] border border-[var(--color-border)] bg-[var(--color-background)]"
              >
                {/* Preview Navbar */}
                <div className="flex h-10 shrink-0 items-center justify-between border-b border-[var(--color-border)] bg-[var(--color-navbar)] px-3.5">
                  <div className="flex items-center gap-2">
                    <span className="h-4 w-4 rounded-[4px] bg-[var(--color-primary)]" />
                    <span className="font-display text-xs font-semibold text-[var(--color-text-primary)]">
                      {appName}
                    </span>
                  </div>
                  <div className="hidden h-5 w-36 rounded-[4px] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] sm:block" />
                  <div className="flex items-center gap-1.5">
                    <span className="h-5 w-5 rounded-[4px] bg-[var(--color-surface-subtle)]" />
                    <span className="h-5 w-5 rounded-full border border-[var(--color-border-strong)] bg-[var(--color-surface-subtle)]" />
                  </div>
                </div>

                {/* Preview Body: Sidebar + Main */}
                <div className="flex min-h-[260px] flex-1">
                  <div className="hidden w-40 shrink-0 border-r border-[var(--color-border)] bg-[var(--color-sidebar)] p-2.5 sm:block">
                    <div className="mb-3 h-7 w-full rounded-[6px] bg-[var(--color-primary)]" />
                    <ul className="space-y-1">
                      {ARCHITECTURE_PREVIEW_NAV.map((item) => {
                        const Icon = item.icon;
                        return (
                          <li
                            key={item.label}
                            className={[
                              'flex items-center gap-2 rounded-[6px] px-2 py-1.5 text-[11px] font-medium',
                              item.active
                                ? 'bg-[var(--color-primary-soft)] text-[var(--color-primary-soft-text)]'
                                : 'text-[var(--color-text-muted)]',
                            ].join(' ')}
                          >
                            <Icon className="h-3.5 w-3.5 shrink-0" strokeWidth={1.75} aria-hidden="true" />
                            <span className="truncate">{item.label}</span>
                          </li>
                        );
                      })}
                    </ul>
                  </div>

                  <div className="flex flex-1 flex-col justify-between p-4">
                    <div className="space-y-4">
                      <div className="flex items-center justify-between border-b border-[var(--color-border)] pb-3">
                        <div className="space-y-1.5">
                          <div className="h-3.5 w-32 rounded-[4px] bg-[var(--color-border-strong)]" />
                          <div className="h-2.5 w-48 rounded-[4px] bg-[var(--color-surface-subtle)]" />
                        </div>
                        <div className="h-7 w-24 rounded-[6px] bg-[var(--color-primary)]" />
                      </div>

                      <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
                        {[1, 2, 3, 4].map((slot) => (
                          <div
                            key={slot}
                            className="rounded-[8px] border border-[var(--color-border)] bg-[var(--color-surface)] p-2.5"
                          >
                            <div className="h-2 w-12 rounded bg-[var(--color-surface-subtle)]" />
                            <div className="font-display mt-2 text-sm font-semibold text-[var(--color-text-muted)]">
                              —
                            </div>
                          </div>
                        ))}
                      </div>

                      <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                        <div className="space-y-2 rounded-[8px] border border-[var(--color-border)] bg-[var(--color-surface)] p-3">
                          <div className="h-2.5 w-24 rounded bg-[var(--color-border-strong)]" />
                          <div className="h-2 w-full rounded bg-[var(--color-surface-subtle)]" />
                          <div className="h-2 w-4/5 rounded bg-[var(--color-surface-subtle)]" />
                        </div>
                        <div className="space-y-2 rounded-[8px] border border-[var(--color-border)] bg-[var(--color-surface)] p-3">
                          <div className="h-2.5 w-24 rounded bg-[var(--color-border-strong)]" />
                          <div className="h-2 w-full rounded bg-[var(--color-surface-subtle)]" />
                          <div className="h-2 w-3/4 rounded bg-[var(--color-surface-subtle)]" />
                        </div>
                      </div>
                    </div>

                    <div className="mt-4 flex items-center justify-between text-[11px] text-[var(--color-text-muted)]">
                      <span>Independent sidebar &amp; workspace scroll</span>
                      <Link
                        to="/app/dashboard"
                        className="font-medium text-[var(--color-primary-soft-text)] hover:underline"
                      >
                        Try live shell
                      </Link>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </PageContainer>
      </section>

      {/* Core platform modules overview */}
      <section>
        <PageContainer size="default" className="py-14 sm:py-16">
          <div className="mb-8 max-w-xl space-y-1.5">
            <h2 className="text-page-title text-[var(--color-text-primary)]">
              Designed for serious daily communication
            </h2>
            <p className="text-sm leading-relaxed text-[var(--color-text-secondary)]">
              Every module shares a unified design system, accessible keyboard flows, and strict
              data privacy boundaries.
            </p>
          </div>

          <ResponsiveGrid cols={3} gap="md">
            {PLATFORM_PILLARS.map((pillar) => {
              const Icon = pillar.icon;
              return (
                <Card key={pillar.title} variant="default" padding="lg" className="flex flex-col">
                  <span
                    aria-hidden="true"
                    className="inline-flex h-10 w-10 items-center justify-center rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] text-[var(--color-primary-soft-text)]"
                  >
                    <Icon className="h-5 w-5" strokeWidth={1.75} />
                  </span>
                  <h3 className="text-card-title mt-4 text-[var(--color-text-primary)]">
                    {pillar.title}
                  </h3>
                  <p className="mt-1.5 flex-1 text-sm leading-relaxed text-[var(--color-text-secondary)]">
                    {pillar.description}
                  </p>
                  <div className="mt-5 flex items-center justify-between border-t border-[var(--color-border)] pt-3.5 text-xs">
                    <span className="text-[var(--color-text-muted)]">Planned · {pillar.meta}</span>
                    <Link
                      to={pillar.to}
                      className="font-medium text-[var(--color-primary-soft-text)] hover:underline"
                    >
                      View route
                    </Link>
                  </div>
                </Card>
              );
            })}
          </ResponsiveGrid>

          {/* Quiet security & auth link row */}
          <Card variant="subtle" padding="lg" className="mt-10">
            <div className="flex flex-col items-start justify-between gap-5 md:flex-row md:items-center">
              <div className="flex items-start gap-3.5">
                <span
                  aria-hidden="true"
                  className="mt-0.5 inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] text-[var(--color-text-secondary)]"
                >
                  <ShieldCheck className="h-4.5 w-4.5" strokeWidth={1.75} />
                </span>
                <div className="space-y-1">
                  <h3 className="text-card-title text-[var(--color-text-primary)]">
                    Built on a PostgreSQL &amp; Django REST foundation
                  </h3>
                  <p className="max-w-2xl text-[13px] leading-relaxed text-[var(--color-text-secondary)]">
                    Phases 01–04 cover architecture, environment setup, custom UUID user database
                    schema, and this reusable frontend design system. Registration, OTP, and JWT
                    authentication arrive next in Phase 05.
                  </p>
                </div>
              </div>
              <div className="flex shrink-0 flex-wrap items-center gap-2.5">
                <Button to="/register" variant="outline" size="sm">
                  Auth route preview
                </Button>
                <Button to="/app/settings" variant="primary" size="sm">
                  Inspect components
                </Button>
              </div>
            </div>
          </Card>
        </PageContainer>
      </section>
    </div>
  );
}
