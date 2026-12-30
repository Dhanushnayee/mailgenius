import { Link } from 'react-router-dom';
import {
  CheckCheck,
  Cpu,
  Languages,
  ListChecks,
  Maximize2,
  Minimize2,
  PenLine,
  RefreshCw,
  Reply,
  SlidersHorizontal,
  Sparkles,
  Type,
  Wand2,
} from 'lucide-react';
import { APP_ROUTE_BY_PATH } from '@/app/navigation';
import { useOptionalUserProfile } from '@/hooks/useUserProfile';
import ModuleWorkspaceShell from '@/components/layout/ModuleWorkspaceShell';
import { Button, Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui';
import { cn } from '@/utils/cn';

const AI_TOOL_LINKS = [
  { key: 'generate', label: 'Generator', to: '/app/ai/generate', icon: PenLine },
  { key: 'rewrite', label: 'Rewrite', to: '/app/ai/rewrite', icon: RefreshCw },
  { key: 'grammar', label: 'Grammar', to: '/app/ai/grammar', icon: CheckCheck },
  { key: 'tone', label: 'Tone', to: '/app/ai/tone', icon: Wand2 },
  { key: 'shorten', label: 'Shorten', to: '/app/ai/shorten', icon: Minimize2 },
  { key: 'expand', label: 'Expand', to: '/app/ai/expand', icon: Maximize2 },
  { key: 'improve', label: 'Improve', to: '/app/ai/improve', icon: Sparkles },
  { key: 'smart-reply', label: 'Smart Reply', to: '/app/ai/smart-reply', icon: Reply },
  { key: 'summarize', label: 'Summarizer', to: '/app/ai/summarize', icon: ListChecks },
  { key: 'translate', label: 'Translator', to: '/app/ai/translate', icon: Languages },
  { key: 'subject', label: 'Subject Generator', to: '/app/ai/subject-generator', icon: Type },
];

const AI_ROUTE_MAP = {
  generate: '/app/ai/generate',
  rewrite: '/app/ai/rewrite',
  grammar: '/app/ai/grammar',
  tone: '/app/ai/tone',
  shorten: '/app/ai/shorten',
  expand: '/app/ai/expand',
  improve: '/app/ai/improve',
  'smart-reply': '/app/ai/smart-reply',
  summarize: '/app/ai/summarize',
  translate: '/app/ai/translate',
  subject: '/app/ai/subject-generator',
};

/**
 * Modular AI Tools Studio layout covering all 8 planned Gemini writing modules.
 * Displays the user's real persisted Phase 06 writing preferences without fabricating AI outputs.
 */
export default function AiToolsPage({ tool = 'generate' }) {
  const routePath = AI_ROUTE_MAP[tool] || AI_ROUTE_MAP.generate;
  const routeMeta = APP_ROUTE_BY_PATH[routePath];
  const userProfile = useOptionalUserProfile();
  const prefs = userProfile?.preferences ?? null;

  return (
    <ModuleWorkspaceShell
      title={routeMeta?.label || 'AI Writing Tool'}
      description={routeMeta?.description || ''}
      breadcrumbs={[{ label: 'AI Tools' }, { label: routeMeta?.label || 'Tool' }]}
      plannedPhase={routeMeta?.plannedPhase}
      icon={routeMeta?.icon || PenLine}
      routePath={routePath}
      layoutPattern={routeMeta?.layoutPattern}
      capabilities={routeMeta?.capabilities || []}
      emptyTitle={`${routeMeta?.label || 'AI Tool'} connects with Gemini in ${routeMeta?.plannedPhase || 'Phases 09–12'}`}
      emptyDescription="No simulated or hardcoded AI responses are generated here. When the server-side Gemini engine connects, this studio will automatically apply your saved AI writing preferences."
      emptyAction={
        <Button
          to="/app/settings/writing"
          variant="outline"
          size="sm"
          leftIcon={<SlidersHorizontal className="h-3.5 w-3.5" strokeWidth={1.75} />}
        >
          Configure AI Writing Defaults
        </Button>
      }
      secondaryAction={
        <Button to="/app/email/compose" variant="ghost" size="sm">
          Open Compose Workspace
        </Button>
      }
      actions={
        <div className="flex flex-wrap items-center gap-2">
          <Button
            to="/app/ai/status"
            variant="outline"
            size="sm"
            leftIcon={<Cpu className="h-3.5 w-3.5" strokeWidth={1.75} />}
          >
            AI Engine Status
          </Button>
          <Button
            to="/app/settings/writing"
            variant="outline"
            size="sm"
            leftIcon={<SlidersHorizontal className="h-3.5 w-3.5" strokeWidth={1.75} />}
          >
            AI Preferences
          </Button>
        </div>
      }
    >
      {/* Quick switcher across all 8 AI tools */}
      <nav aria-label="AI tools navigation" className="overflow-x-auto">
        <div className="inline-flex items-center gap-1 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] p-1">
          {AI_TOOL_LINKS.map((item) => {
            const ItemIcon = item.icon;
            const active = item.key === tool;
            return (
              <Link
                key={item.key}
                to={item.to}
                aria-current={active ? 'page' : undefined}
                className={cn(
                  'inline-flex items-center gap-1.5 rounded-[var(--radius-sm)] px-3 py-1.5 text-xs font-medium whitespace-nowrap transition-colors',
                  active
                    ? 'bg-[var(--color-primary-soft)] text-[var(--color-primary-soft-text)]'
                    : 'text-[var(--color-text-secondary)] hover:bg-[var(--color-surface-hover)] hover:text-[var(--color-text-primary)]',
                )}
              >
                <ItemIcon className="h-3.5 w-3.5 shrink-0" strokeWidth={1.75} aria-hidden="true" />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </div>
      </nav>

      {/* Live Phase 06 AI writing defaults summary */}
      <Card>
        <CardHeader>
          <CardTitle as="h2">Your active AI writing defaults</CardTitle>
          <CardDescription>
            Persisted in PostgreSQL via Phase 06 preferences and ready for automatic injection in
            Phases 09–12.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <dl className="grid grid-cols-2 gap-4 text-sm sm:grid-cols-4">
            <div>
              <dt className="text-xs text-[var(--color-text-muted)]">Default tone</dt>
              <dd className="mt-1 font-medium capitalize text-[var(--color-text-primary)]">
                {(prefs?.default_email_tone || 'professional').replace(/_/g, ' ')}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-[var(--color-text-muted)]">Email length</dt>
              <dd className="mt-1 font-medium capitalize text-[var(--color-text-primary)]">
                {(prefs?.default_email_length || 'medium').replace(/_/g, ' ')}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-[var(--color-text-muted)]">Formality</dt>
              <dd className="mt-1 font-medium capitalize text-[var(--color-text-primary)]">
                {(prefs?.formality_preference || 'balanced').replace(/_/g, ' ')}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-[var(--color-text-muted)]">Writing language</dt>
              <dd className="mt-1 font-medium uppercase text-[var(--color-text-primary)]">
                {prefs?.preferred_writing_language || 'en'}
              </dd>
            </div>
          </dl>
        </CardContent>
      </Card>
    </ModuleWorkspaceShell>
  );
}
