import { Loader2 } from 'lucide-react';

/**
 * Inline live-region progress indicator shown while a real Gmail send request is in flight.
 * Warns the user not to reload or close the tab to avoid uncertain outcomes.
 */
export default function SendProgress({ visible = false, senderEmail = '' }) {
  if (!visible) return null;

  return (
    <div
      role="status"
      aria-live="polite"
      data-testid="gmail-send-progress"
      className="flex items-center gap-2.5 border-b border-[var(--color-border)] bg-[var(--color-primary-soft)] px-4 py-2.5 text-xs text-[var(--color-primary-soft-text)]"
    >
      <Loader2 className="h-4 w-4 shrink-0 animate-spin" aria-hidden="true" />
      <span>
        Sending email through Gmail{senderEmail ? ` (${senderEmail})` : ''}... Please keep this
        window open until Gmail confirms acceptance.
      </span>
    </div>
  );
}
