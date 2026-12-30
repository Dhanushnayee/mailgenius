import { Bookmark, Paperclip, Star } from 'lucide-react';
import { formatGmailTimestamp } from '@/constants/gmailInbox';
import { cn } from '@/utils/cn';

/**
 * Single row in the synchronized Gmail message list. Strictly read-only.
 */
export default function GmailMessageItem({ message, selected = false, onSelect }) {
  const senderDisplay = message.sender_name || message.sender_email || '(Unknown sender)';
  const timestamp = formatGmailTimestamp(message.received_at || message.sent_at, { compact: true });
  const threadCount = Number(message.thread_message_count || 1);

  return (
    <button
      type="button"
      onClick={() => onSelect?.(message)}
      aria-current={selected ? 'true' : undefined}
      className={cn(
        'w-full border-b border-[var(--color-border)] px-3.5 py-3 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-[var(--color-primary)]',
        selected
          ? 'bg-[var(--color-primary-soft)]'
          : message.is_unread
            ? 'bg-[var(--color-surface)] hover:bg-[var(--color-surface-subtle)]'
            : 'bg-[var(--color-surface-subtle)]/40 hover:bg-[var(--color-surface-subtle)]',
      )}
    >
      <div className="flex items-start justify-between gap-2">
        <div className="flex min-w-0 items-center gap-1.5">
          {message.is_unread && (
            <span
              className="h-2 w-2 shrink-0 rounded-full bg-[var(--color-primary)]"
              aria-label="Unread"
            />
          )}
          <span
            className={cn(
              'truncate text-[13px]',
              message.is_unread
                ? 'font-semibold text-[var(--color-text-primary)]'
                : 'font-medium text-[var(--color-text-secondary)]',
            )}
          >
            {senderDisplay}
          </span>
          {threadCount > 1 && (
            <span className="font-code shrink-0 rounded bg-[var(--color-surface-subtle)] px-1.5 py-0.5 text-[10px] font-medium text-[var(--color-text-muted)] border border-[var(--color-border)]">
              {threadCount}
            </span>
          )}
        </div>

        <div className="flex shrink-0 items-center gap-1.5">
          {message.is_starred && (
            <Star
              className="h-3.5 w-3.5 fill-amber-400 text-amber-500"
              aria-label="Starred"
            />
          )}
          {message.is_important && (
            <Bookmark
              className="h-3.5 w-3.5 text-amber-600"
              aria-label="Important"
            />
          )}
          {message.has_attachments && (
            <Paperclip
              className="h-3.5 w-3.5 text-[var(--color-text-muted)]"
              aria-label="Has attachments"
            />
          )}
          <span className="font-code text-[11px] text-[var(--color-text-muted)] tabular-nums">
            {timestamp}
          </span>
        </div>
      </div>

      <p
        className={cn(
          'mt-1 truncate text-[13px]',
          message.is_unread
            ? 'font-semibold text-[var(--color-text-primary)]'
            : 'font-normal text-[var(--color-text-primary)]',
        )}
      >
        {message.subject || '(No subject)'}
      </p>

      {message.snippet && (
        <p className="mt-0.5 line-clamp-2 text-xs leading-relaxed text-[var(--color-text-muted)]">
          {message.snippet}
        </p>
      )}
    </button>
  );
}
