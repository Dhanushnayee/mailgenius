import { Link, useNavigate } from 'react-router-dom';
import { Cpu, FileEdit, Languages, ListChecks, Reply, Type } from 'lucide-react';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import PageHeader from '@/components/layout/PageHeader';
import EmailSummarizer from '@/components/ai/EmailSummarizer';
import { Button, Card, CardContent } from '@/components/ui';
import { cn } from '@/utils/cn';

const PHASE12_NAV = [
  { key: 'smart-reply', label: 'Smart Reply', to: '/app/ai/smart-reply', icon: Reply },
  { key: 'summarize', label: 'Email Summarizer', to: '/app/ai/summarize', icon: ListChecks },
  { key: 'translate', label: 'Email Translator', to: '/app/ai/translate', icon: Languages },
  { key: 'subject-generator', label: 'Subject Generator', to: '/app/ai/subject-generator', icon: Type },
];

export default function EmailSummarizerPage() {
  useDocumentTitle('Email Summarizer');
  const navigate = useNavigate();

  const handleOpenInCompose = (summaryResult) => {
    navigate('/app/email/compose', {
      state: {
        generatedBodyHtml: summaryResult.summary_html,
        generatedBodyText: summaryResult.summary,
      },
    });
  };

  return (
    <div className="space-y-5">
      <PageHeader
        title="Email Summarizer"
        description="Convert long emails into structured summaries, key points, explicit dates, decisions, and action items using Gemini."
        breadcrumbs={[{ label: 'AI Tools' }, { label: 'Email Summarizer' }]}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Button
              to="/app/ai/status"
              variant="outline"
              size="sm"
              leftIcon={<Cpu className="h-3.5 w-3.5" strokeWidth={1.75} />}
            >
              AI Status
            </Button>
            <Button
              to="/app/email/compose"
              variant="outline"
              size="sm"
              leftIcon={<FileEdit className="h-3.5 w-3.5" strokeWidth={1.75} />}
            >
              Compose Email
            </Button>
          </div>
        }
      />

      <nav aria-label="AI Email Intelligence tools" className="overflow-x-auto">
        <div className="inline-flex items-center gap-1 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] p-1">
          {PHASE12_NAV.map((item) => {
            const Icon = item.icon;
            const active = item.key === 'summarize';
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
                <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </div>
      </nav>

      <Card>
        <CardContent className="p-5">
          <EmailSummarizer mode="standalone" onOpenInCompose={handleOpenInCompose} />
        </CardContent>
      </Card>
    </div>
  );
}
