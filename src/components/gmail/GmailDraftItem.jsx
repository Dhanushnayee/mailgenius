import { Lock, Paperclip } from 'lucide-react';
import { Badge } from '@/components/ui';
import {
  GMAIL_DRAFT_STATUS_META,
  formatGmailTimestamp,
  formatRecipientList,
} from '@/constants/gmailInbox';
import { cn } from '@/utils/cn';

/**
 * Single row for a read-only synchronized Gmail draft (GmailDraftMapping).
 * Clearly differentiated from editable internal MailGenius AI drafts.
 */
export default function GmailDraftItem({ draft, selected = false, onSelect }) {
  const statusMeta =
    GMAIL_DRAFT_STATUS_META[draft.sync_status] || GMAIL_DRAFT_STATUS_META.synced;
  const recipients = formatRecipientList(draft.recipient_metadata);
  const updated = formatGmailTimestamp(draft.provider_updated_at || draft.last_synced_at, {
    compact: true,
  });

  return (
    <button
      type="button"
      onClick={() => onSelect?.(draft)}
      aria-current={selected ? 'true' : undefined}
      className={cn(
        'w-full border-b border-[var(--color-border)] px-4 py-3.5 text-left transition-colors',
        selected
          ? 'bg-[var(--color-primary-soft)]'
          : 'bg-[var(--color-surface)] hover:bg-[var(--color-surface-subtle)]',
      )}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-1.5">
          <Badge variant="neutral" icon={<Lock className="h-3 w-3" />}>
            Gmail Draft (Read-Only)
          </Badge>
          <Badge variant={statusMeta.variant}>{statusMeta.label}</Badge>
        </div>

        <div className="flex items-center gap-1.5 text-xs text-[var(--color-text-muted)]">
          {draft.has_attachments && <Paperclip className="h-3.5 w-3.5" aria-label="Has attachments" />}
          <span className="font-code tabular-nums">{updated}</span>
        </div>
      </div>

      <p className="mt-2 truncate text-[13px] font-semibold text-[var(--color-text-primary)]">
        {draft.subject || '(No subject)'}
      </p>

      <p className="mt-0.5 truncate text-xs text-[var(--color-text-secondary)]">
        To: {recipients}
      </p>

      {draft.snippet && (
        <p className="mt-1 line-clamp-2 text-xs text-[var(--color-text-muted)]">{draft.snippet}</p>
      )}
    </button>
  );
}
