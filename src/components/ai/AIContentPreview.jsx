import { useState } from 'react';
import { Eye, EyeOff, ShieldCheck } from 'lucide-react';
import { Button } from '@/components/ui';

/**
 * Transparent preview of the exact minimized payload sent to the backend and Gemini.
 * Guarantees users can inspect and verify no private credentials or unsolicited profile data are sent.
 */
export default function AIContentPreview({
  payload = {},
  summaryLabel = 'Only the explicitly supplied fields below are sent to Gemini.',
}) {
  const [open, setOpen] = useState(false);

  return (
    <div className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] px-3.5 py-2.5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 text-xs text-[var(--color-text-secondary)]">
          <ShieldCheck
            className="h-4 w-4 shrink-0 text-[var(--color-success-text)]"
            aria-hidden="true"
          />
          <span>{summaryLabel}</span>
        </div>
        <Button
          type="button"
          variant="ghost"
          size="sm"
          onClick={() => setOpen((prev) => !prev)}
          leftIcon={
            open ? (
              <EyeOff className="h-3.5 w-3.5" aria-hidden="true" />
            ) : (
              <Eye className="h-3.5 w-3.5" aria-hidden="true" />
            )
          }
        >
          {open ? 'Hide Gemini payload' : 'Preview data sent to Gemini'}
        </Button>
      </div>

      {open && (
        <div
          data-testid="phase12-payload-preview"
          className="mt-2.5 rounded-[var(--radius-sm)] border border-[var(--color-border)] bg-[var(--color-surface)] p-3"
        >
          <p className="mb-1.5 text-[11px] font-semibold uppercase tracking-wide text-[var(--color-text-muted)]">
            Exact Request Payload Sent to Server &amp; Gemini
          </p>
          <pre className="max-h-52 overflow-auto rounded bg-neutral-900 p-2.5 text-[11px] leading-relaxed text-neutral-100">
            {JSON.stringify(payload, null, 2)}
          </pre>
        </div>
      )}
    </div>
  );
}
