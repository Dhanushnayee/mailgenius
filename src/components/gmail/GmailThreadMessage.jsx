import { ChevronDown, ChevronRight, Paperclip } from 'lucide-react';
import { formatGmailTimestamp } from '@/constants/gmailInbox';
import GmailMessageViewer from './GmailMessageViewer';

/**
 * Collapsible message item within a chronological Gmail conversation thread.
 * Strictly read-only (no reply/forward controls in Phase 15).
 */
export default function GmailThreadMessage({ message, expanded = false, onToggle }) {
  const senderDisplay = message.sender_name || message.sender_email || '(Unknown sender)';
  const timestamp = formatGmailTimestamp(message.received_at || message.sent_at, { compact: true });

  return (
    <div className="overflow-hidden rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)]">
      <button
        type="button"
        onClick={() => onToggle?.()}
        aria-expanded={expanded}
        className="flex w-full items-center justify-between gap-3 px-4 py-3 text-left transition-colors hover:bg-[var(--color-surface-subtle)]"
      >
        <div className="flex min-w-0 items-center gap-2">
          {expanded ? (
            <ChevronDown className="h-4 w-4 shrink-0 text-[var(--color-text-muted)]" aria-hidden="true" />
          ) : (
            <ChevronRight className="h-4 w-4 shrink-0 text-[var(--color-text-muted)]" aria-hidden="true" />
          )}
          <div className="min-w-0">
            <p className="truncate text-[13px] font-semibold text-[var(--color-text-primary)]">
              {senderDisplay}
            </p>
            {!expanded && message.snippet && (
              <p className="truncate text-xs text-[var(--color-text-muted)]">{message.snippet}</p>
            )}
          </div>
        </div>

        <div className="flex shrink-0 items-center gap-2 text-xs text-[var(--color-text-muted)]">
          {message.has_attachments && <Paperclip className="h-3.5 w-3.5" aria-label="Has attachments" />}
          <span className="font-code tabular-nums">{timestamp}</span>
        </div>
      </button>

      {expanded && (
        <div className="border-t border-[var(--color-border)]">
          <GmailMessageViewer message={message} compactHeader />
        </div>
      )}
    </div>
  );
}
