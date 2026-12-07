import { ArrowRight, BookOpen, CreditCard, Layers, Mail } from 'lucide-react';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import PageContainer from '@/components/layout/PageContainer';
import PageHeader from '@/components/layout/PageHeader';
import ResponsiveGrid from '@/components/layout/ResponsiveGrid';
import { Badge, Button, Card, EmptyState, Input, Textarea } from '@/components/ui';

const PUBLIC_PAGES = {
  features: {
    title: 'Features',
    description:
      'Overview of the 17 planned email productivity modules scheduled across the 20-phase roadmap.',
    icon: Layers,
    phase: 'Planned · Phases 07–19',
    highlights: [
      {
        title: 'AI Writing & Editing',
        detail: 'Generator, Editor with rewrite diffs, Smart Reply, Translator, Summarizer, Subject Lines.',
      },
      {
        title: 'Gmail Sync & Sending',
        detail: 'Server-side Google OAuth 2.0, inbox reading pane, synced drafts, confirmed sending.',
      },
      {
        title: 'Templates & Libraries',
        detail: '14 system template categories, custom reusable templates with {{placeholders}}, favorites.',
      },
      {
        title: 'Documents & Voice',
        detail: 'PDF/DOCX uploads with private storage and browser voice-to-email dictation.',
      },
      {
        title: 'Automation & Scheduling',
        detail: 'Timezone-aware scheduled sends, follow-up reminders, idempotent background execution.',
      },
      {
        title: 'Verified Analytics',
        detail: 'Honest database-backed usage reporting without fabricated tracking pixels.',
      },
    ],
  },
  pricing: {
    title: 'Pricing',
    description:
      'Transparent individual, business, and enterprise plans will be finalized alongside billing in Phase 19.',
    icon: CreditCard,
    phase: 'Planned · Phase 19',
    tiers: [
      {
        name: 'Individual',
        audience: 'For students, job seekers, and solo professionals',
        summary: 'Pricing and monthly AI quotas to be configured in Phase 19.',
      },
      {
        name: 'Business',
        audience: 'For small businesses and growing teams',
        summary: 'Shared template library and multi-seat management planned for Phase 19.',
      },
      {
        name: 'Enterprise',
        audience: 'For organizations requiring governance & custom limits',
        summary: 'Role-based access control, audit logs, and custom allowances planned.',
      },
    ],
  },
  about: {
    title: 'About MailGenius AI',
    description:
      'Built as a focused, privacy-conscious AI communication platform for individuals and teams.',
    icon: BookOpen,
    phase: 'Phase 04 layout placeholder',
    points: [
      'Designed around clear writing, user review before sending, and strict credential separation.',
      'Modular monolith architecture combining a JavaScript-only React SPA with Django REST Framework and PostgreSQL.',
      'Developed methodically across a documented 20-phase engineering roadmap.',
    ],
  },
  contact: {
    title: 'Contact',
    description:
      'Public contact route placeholder. Form delivery backend is not connected in Phase 04.',
    icon: Mail,
    phase: 'Planned · Future phase',
    isContact: true,
  },
};

export default function PublicPlaceholderPage({ pageKey = 'features' }) {
  const config = PUBLIC_PAGES[pageKey] || PUBLIC_PAGES.features;
  const Icon = config.icon;
  useDocumentTitle(config.title);

  return (
    <PageContainer size="default" className="py-10 sm:py-12">
      <PageHeader
        breadcrumbs={[{ label: 'Home', to: '/' }, { label: config.title }]}
        title={config.title}
        description={config.description}
        meta={<Badge variant="neutral">{config.phase}</Badge>}
        actions={
          <Button
            to="/app/dashboard"
            size="sm"
            rightIcon={<ArrowRight className="h-3.5 w-3.5" strokeWidth={1.85} />}
          >
            Open Workspace
          </Button>
        }
      />

      {config.highlights && (
        <ResponsiveGrid cols={3} gap="md">
          {config.highlights.map((item) => (
            <Card key={item.title} padding="md">
              <h2 className="text-card-title text-[var(--color-text-primary)]">{item.title}</h2>
              <p className="mt-1.5 text-[13px] leading-relaxed text-[var(--color-text-secondary)]">
                {item.detail}
              </p>
            </Card>
          ))}
        </ResponsiveGrid>
      )}

      {config.tiers && (
        <ResponsiveGrid cols={3} gap="md">
          {config.tiers.map((tier) => (
            <Card key={tier.name} padding="lg" className="flex flex-col justify-between">
              <div>
                <h2 className="text-section-title text-[var(--color-text-primary)]">{tier.name}</h2>
                <p className="mt-1 text-xs text-[var(--color-text-muted)]">{tier.audience}</p>
                <p className="font-display mt-5 text-2xl font-semibold text-[var(--color-text-primary)] tabular-nums">
                  TBD
                </p>
                <p className="mt-2 text-[13px] leading-relaxed text-[var(--color-text-secondary)]">
                  {tier.summary}
                </p>
              </div>
              <div className="mt-6">
                <Button to="/roadmap" variant="outline" size="sm" fullWidth>
                  View delivery roadmap
                </Button>
              </div>
            </Card>
          ))}
        </ResponsiveGrid>
      )}

      {config.points && (
        <Card padding="lg" className="max-w-3xl space-y-4">
          <h2 className="text-section-title text-[var(--color-text-primary)]">Product principles</h2>
          <ul className="space-y-2.5 text-sm leading-relaxed text-[var(--color-text-secondary)]">
            {config.points.map((point) => (
              <li key={point} className="flex items-baseline gap-2.5">
                <span
                  aria-hidden="true"
                  className="inline-block h-1.5 w-1.5 shrink-0 translate-y-[-1px] rounded-full bg-[var(--color-primary)]"
                />
                <span>{point}</span>
              </li>
            ))}
          </ul>
          <div className="pt-2">
            <Button to="/roadmap" variant="outline" size="sm">
              Read 20-phase roadmap
            </Button>
          </div>
        </Card>
      )}

      {config.isContact && (
        <div className="grid max-w-4xl grid-cols-1 gap-6 md:grid-cols-12">
          <Card padding="lg" className="space-y-4 md:col-span-7">
            <h2 className="text-section-title text-[var(--color-text-primary)]">
              Inquiry form layout
            </h2>
            <p className="text-[13px] text-[var(--color-text-secondary)]">
              Controls below are disabled until a real backend inquiry endpoint is built. No fake
              submission message will be shown.
            </p>
            <Input label="Name" placeholder="Your full name" disabled />
            <Input type="email" label="Email" placeholder="you@company.com" disabled />
            <Textarea label="Message" placeholder="How can we help?" rows={4} disabled />
            <Button disabled>Submission available in a future phase</Button>
          </Card>

          <Card padding="none" className="md:col-span-5">
            <EmptyState
              icon={Icon}
              title="Support inbox not live yet"
              description="This placeholder reserves the /contact route. Official support channels will be configured prior to launch."
              action={
                <Button to="/" variant="outline" size="sm">
                  Return home
                </Button>
              }
            />
          </Card>
        </div>
      )}
    </PageContainer>
  );
}
