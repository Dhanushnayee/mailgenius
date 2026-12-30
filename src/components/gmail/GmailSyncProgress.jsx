import { Loader2 } from 'lucide-react';
import { Progress } from '@/components/ui';

/**
 * Displays honest synchronization progress strictly while backend reports active synchronization.
 * Never fabricates a percentage when progress_percent is null.
 */
export default function GmailSyncProgress({ status }) {
  if (!status?.is_syncing) {
    return null;
  }

  const hasPercent =
    typeof status.progress_percent === 'number' && Number.isFinite(status.progress_percent);

  return (
    <div
      role="status"
      aria-live="polite"
      className="rounded-[var(--radius-md)] border border-[var(--color-info-border)] bg-[var(--color-info-soft)] px-3.5 py-2.5"
    >
      <div className="flex items-center justify-between gap-2 text-xs font-medium text-[var(--color-info-text)]">
        <span className="inline-flex items-center gap-1.5">
          <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
          <span>Synchronizing your Gmail mailbox in read-only mode…</span>
        </span>
        {hasPercent && <span className="font-code tabular-nums">{status.progress_percent}%</span>}
      </div>
      {hasPercent && (
        <Progress
          value={status.progress_percent}
          max={100}
          tone="primary"
          size="sm"
          className="mt-2"
        />
      )}
    </div>
  );
}
