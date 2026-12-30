import { Check, Paperclip } from 'lucide-react';
import SendStatusBadge from '@/components/gmail/SendStatusBadge';
import { formatMimeBytes } from '@/constants/gmailSend';
import { formatExactDateTime } from '@/utils/emailValidation';
import { cn } from '@/utils/cn';

/**
 * Filterable, keyboard-accessible list of Phase 16 Gmail send attempts & accepted sent emails.
 */
export default function SentEmailList({
  items = [],
  selectedId = null,
  onSelect,
}) {
  if (!Array.isArray(items) || items.length === 0) {
    return null;
  }

  return (
    <ul
      role="list"
      aria-label="Sent emails list"
      data-testid="sent-email-list"
      className="divide-y divide-[var(--color-border)]"
    >
      {items.map((item) => {
        const isSelected = selectedId && String(selectedId) === String(item.id);
        const toList = Array.isArray(item.to_recipients) ? item.to_recipients : [];
        const ccList = Array.isArray(item.cc_recipients) ? item.cc_recipients : [];
        const primaryRecipient =
          toList[0] || ccList[0] || (item.bcc_count > 0 ? `${item.bcc_count} BCC` : 'No recipients');
        const extraRecipients = Math.max(0, (item.recipient_count || toList.length) - 1);
        const timestamp = item.provider_accepted_at || item.requested_at;
        const subjectText = item.subject?.trim() || item.subject_snapshot?.trim() || '(No subject)';

        return (
          <li key={item.id}>
            <button
              type="button"
              onClick={() => onSelect?.(item.id)}
              aria-current={isSelected ? 'true' : undefined}
              data-testid={`sent-email-row-${item.id}`}
              className={cn(
                'flex w-full flex-col gap-1.5 px-4 py-3 text-left transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-[var(--color-primary)]',
                isSelected
                  ? 'bg-[var(--color-primary-soft)]/60'
                  : 'bg-[var(--color-surface)] hover:bg-[var(--color-surface-hover)]',
              )}
            >
              <div className="flex items-start justify-between gap-2">
                <p className="min-w-0 flex-1 truncate text-sm font-medium text-[var(--color-text-primary)]">
                  {subjectText}
                </p>
                <SendStatusBadge status={item.status} className="shrink-0" />
              </div>

              <div className="flex items-center justify-between gap-2 text-xs text-[var(--color-text-secondary)]">
                <span className="min-w-0 truncate">
                  To: {primaryRecipient}
                  {extraRecipients > 0 && (
                    <span className="ml-1 text-[11px] text-[var(--color-text-muted)]">
                      +{extraRecipients} more
                    </span>
                  )}
                </span>

                <span className="flex shrink-0 items-center gap-2 text-[11px] tabular-nums text-[var(--color-text-muted)]">
                  {item.has_attachments && (
                    <span
                      className="inline-flex items-center gap-0.5"
                      title={`${item.attachment_count || 1} attachment(s)`}
                    >
                      <Paperclip className="h-3 w-3" strokeWidth={1.75} aria-hidden="true" />
                      <span>{item.attachment_count || 1}</span>
                    </span>
                  )}
                  {item.mime_size_bytes > 0 && (
                    <span>{formatMimeBytes(item.mime_size_bytes)}</span>
                  )}
                </span>
              </div>

              <div className="flex items-center justify-between gap-2 text-[11px] text-[var(--color-text-muted)]">
                <span className="tabular-nums">
                  {timestamp ? formatExactDateTime(timestamp) : '—'}
                </span>
                {item.is_reconciled_with_gmail_sync && (
                  <span
                    className="inline-flex items-center gap-1 text-[var(--color-success-text)]"
                    title="Matched with synchronized Gmail message"
                  >
                    <Check className="h-3 w-3" strokeWidth={2} aria-hidden="true" />
                    <span>Synced</span>
                  </span>
                )}
              </div>
            </button>
          </li>
        );
      })}
    </ul>
  );
}
