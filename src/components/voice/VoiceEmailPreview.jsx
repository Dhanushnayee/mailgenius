import { useState } from 'react';
import { AlertTriangle, Check, Copy } from 'lucide-react';
import { Badge, Button, Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui';
import InsertIntoComposeButton from './InsertIntoComposeButton';

export default function VoiceEmailPreview({ draft, isRtl = false }) {
  const [copied, setCopied] = useState(false);

  if (!draft) return null;

  const handleCopy = async () => {
    const full = draft.subject ? `Subject: ${draft.subject}\n\n${draft.body_text}` : draft.body_text;
    if (!navigator.clipboard?.writeText) return;
    try {
      await navigator.clipboard.writeText(full);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      // Ignore clipboard failure
    }
  };

  return (
    <Card>
      <CardHeader className="flex flex-row flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <CardTitle>Generated Email Draft</CardTitle>
            <Badge variant="info">Not Sent · Review Required</Badge>
          </div>
          <CardDescription>
            Verify all names, dates, and numbers before inserting into Compose Email. Emails are
            never sent automatically.
          </CardDescription>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button
            type="button"
            variant="outline"
            size="sm"
            leftIcon={copied ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
            onClick={handleCopy}
          >
            {copied ? 'Copied' : 'Copy Draft'}
          </Button>
          <InsertIntoComposeButton draft={draft} />
        </div>
      </CardHeader>
      <CardContent className="space-y-4">
        {draft.subject && (
          <div className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] px-3.5 py-2 text-sm">
            <span className="text-xs font-medium text-[var(--color-text-muted)]">Subject: </span>
            <span className="font-semibold text-[var(--color-text)]">{draft.subject}</span>
          </div>
        )}

        <div
          dir={isRtl ? 'rtl' : 'ltr'}
          className="whitespace-pre-wrap rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] p-4 text-sm leading-relaxed text-[var(--color-text)]"
        >
          {draft.body_text}
        </div>

        {(draft.missing_information || []).length > 0 && (
          <div className="rounded-[var(--radius-md)] border border-[var(--color-warning-border)] bg-[var(--color-warning-soft)] p-3 text-xs text-[var(--color-warning-text)]">
            <p className="flex items-center gap-1.5 font-semibold">
              <AlertTriangle className="h-3.5 w-3.5" strokeWidth={1.75} />
              Details to Fill In Before Sending
            </p>
            <ul className="mt-1 list-disc space-y-0.5 pl-4">
              {draft.missing_information.map((item, idx) => (
                <li key={idx}>{item}</li>
              ))}
            </ul>
          </div>
        )}

        {(draft.preserved_details || []).length > 0 && (
          <p className="text-xs text-[var(--color-text-muted)]">
            <span className="font-medium text-[var(--color-text-secondary)]">Preserved facts: </span>
            {draft.preserved_details.join(' · ')}
          </p>
        )}
      </CardContent>
    </Card>
  );
}
