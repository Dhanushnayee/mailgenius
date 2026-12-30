import { useState } from 'react';
import {
  AlertTriangle,
  CalendarClock,
  Check,
  Copy,
  FileEdit,
  HelpCircle,
  ListChecks,
  RefreshCw,
  Users,
} from 'lucide-react';
import { Badge, Button } from '@/components/ui';
import ActionItemsList from '@/components/ai/ActionItemsList';
import AIResultActions from '@/components/ai/AIResultActions';
import { useToast } from '@/hooks/useToast';

function InfoSection({ title, icon: Icon, items }) {
  if (!Array.isArray(items) || items.length === 0) return null;
  return (
    <div className="space-y-1.5 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-3.5">
      <h4 className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-[var(--color-text-secondary)]">
        <Icon className="h-3.5 w-3.5 text-[var(--color-primary)]" aria-hidden="true" />
        <span>{title}</span>
      </h4>
      <ul className="list-disc space-y-1 pl-4 text-xs leading-relaxed text-[var(--color-text-primary)]">
        {items.map((item, idx) => (
          <li key={idx}>{item}</li>
        ))}
      </ul>
    </div>
  );
}

/**
 * Displays structured Email Summarization results with copy, regenerate, and Compose handoff.
 */
export default function SummaryResult({
  result,
  mode = 'standalone',
  onRegenerate,
  onOpenInCompose = null,
  loading = false,
}) {
  const { showToast } = useToast();
  const [copiedSummary, setCopiedSummary] = useState(false);

  if (!result) return null;

  const handleCopySummary = async () => {
    const parts = [result.summary];
    if (result.key_points?.length) {
      parts.push('\nKey Points:\n' + result.key_points.map((p) => `- ${p}`).join('\n'));
    }
    try {
      await navigator.clipboard.writeText(parts.join('\n'));
      setCopiedSummary(true);
      showToast({
        title: 'Summary copied',
        description: 'Email summary copied to your clipboard.',
        variant: 'success',
        duration: 2000,
      });
      setTimeout(() => setCopiedSummary(false), 2000);
    } catch {
      showToast({
        title: 'Copy failed',
        description: 'Please copy the summary text manually.',
        variant: 'error',
      });
    }
  };

  return (
    <div
      data-testid="summary-result"
      className="space-y-4 rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <h3 className="text-sm font-semibold text-[var(--color-text-primary)]">
            Email Summary
          </h3>
          <Badge variant="primary">{result.summary_format.replace(/_/g, ' ')}</Badge>
          <Badge variant="neutral">{result.summary_length.replace(/_/g, ' ')}</Badge>
          <span className="text-xs text-[var(--color-text-muted)] tabular-nums">
            {result.original_word_count} → {result.summary_word_count} words
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button
            type="button"
            size="sm"
            variant="outline"
            onClick={handleCopySummary}
            leftIcon={
              copiedSummary ? (
                <Check className="h-3.5 w-3.5" aria-hidden="true" />
              ) : (
                <Copy className="h-3.5 w-3.5" aria-hidden="true" />
              )
            }
          >
            {copiedSummary ? 'Copied Summary' : 'Copy Summary'}
          </Button>
          <Button
            type="button"
            size="sm"
            variant="outline"
            disabled={loading}
            onClick={onRegenerate}
            leftIcon={<RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />}
          >
            Regenerate Summary
          </Button>
          {typeof onOpenInCompose === 'function' && (
            <Button
              type="button"
              size="sm"
              variant="primary"
              onClick={() => onOpenInCompose(result)}
              leftIcon={<FileEdit className="h-3.5 w-3.5" aria-hidden="true" />}
            >
              {mode === 'compose' ? 'Insert Summary' : 'Open in Compose Email'}
            </Button>
          )}
        </div>
      </div>

      {/* Main summary text */}
      <div
        data-testid="summary-main-text"
        className="whitespace-pre-wrap rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-4 text-sm leading-relaxed text-[var(--color-text-primary)]"
      >
        {result.summary}
      </div>

      {/* Structured extracted categories */}
      <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
        <InfoSection title="Key Points" icon={ListChecks} items={result.key_points} />
        <InfoSection
          title="Important Dates & Deadlines"
          icon={CalendarClock}
          items={result.important_dates}
        />
        <InfoSection title="People & Organizations" icon={Users} items={result.people} />
        <InfoSection title="Decisions Made" icon={Check} items={result.decisions} />
        <InfoSection
          title="Pending Questions"
          icon={HelpCircle}
          items={result.pending_questions}
        />
      </div>

      {/* Action items with dedicated copy control */}
      <ActionItemsList items={result.action_items} />

      {/* Honest warnings / missing info */}
      {Array.isArray(result.warnings) && result.warnings.length > 0 && (
        <div className="rounded-[var(--radius-md)] border border-[var(--color-warning-border)] bg-[var(--color-warning-soft)] p-3.5">
          <p className="inline-flex items-center gap-1.5 text-xs font-semibold text-[var(--color-warning-text)]">
            <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Warnings &amp; Missing Information</span>
          </p>
          <ul className="mt-1.5 list-disc space-y-1 pl-4 text-xs text-[var(--color-warning-text)]">
            {result.warnings.map((warning, idx) => (
              <li key={idx}>{warning}</li>
            ))}
          </ul>
        </div>
      )}

      <AIResultActions result={result} />
    </div>
  );
}
