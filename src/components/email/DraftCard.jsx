import { Paperclip, Star } from 'lucide-react';
import { cn } from '@/utils/cn';
import { formatDraftTimestamp } from '@/utils/emailValidation';

const STATUS_TEXT = {
  draft: 'Draft',
  ready: 'Ready',
  archived: 'Archived',
};

/**
 * Compact selectable draft list row with unboxed metadata, recipient summary, and snippet.
 */
export default function DraftCard({
  draft,
  selected = false,
  onSelect,
  onToggleStar,
}) {
  const recipients = Array.isArray(draft.to_recipients) ? draft.to_recipients : [];
  const recipientSummary =
    recipients.length === 0
      ? 'No recipients'
      : recipients.length === 1
        ? recipients[0]
        : `${recipients[0]} +${recipients.length - 1}`;

  const snippet = (draft.body_text || '').replace(/\s+/g, ' ').trim();
  const attachmentCount = Number(draft.attachment_count ?? draft.attachments?.length ?? 0);

  return (
    <div
      role="button"
      tabIndex={0}
      aria-current={selected ? 'true' : undefined}
      onClick={() => onSelect?.(draft)}
      onKeyDown={(e) => {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          onSelect?.(draft);
        }
      }}
      className={cn(
        'group relative cursor-pointer border-b border-[var(--color-border)] px-4 py-3 text-left transition-colors last:border-b-0',
        selected
          ? 'bg-[var(--color-primary-soft)]/50 before:absolute before:inset-y-0 before:left-0 before:w-0.5 before:bg-[var(--color-primary)]'
          : 'hover:bg-[var(--color-surface-hover)]',
      )}
    >
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0 flex-1">
          <p className="truncate text-sm font-semibold text-[var(--color-text-primary)]">
            {draft.subject?.trim() || '(No subject)'}
          </p>
          <p className="mt-0.5 truncate text-xs text-[var(--color-text-secondary)]">
            To: {recipientSummary}
          </p>
        </div>

        <div className="flex shrink-0 items-center gap-1.5">
          <span className="text-[11px] text-[var(--color-text-muted)] tabular-nums">
            {formatDraftTimestamp(draft.updated_at)}
          </span>
          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              onToggleStar?.(draft);
            }}
            aria-label={draft.is_starred ? 'Unstar draft' : 'Star draft'}
            className="inline-flex h-6 w-6 items-center justify-center rounded-sm text-[var(--color-text-muted)] hover:bg-[var(--color-surface)] hover:text-[var(--color-text-primary)]"
          >
            <Star
              className={cn(
                'h-3.5 w-3.5',
                draft.is_starred ? 'fill-amber-400 text-amber-500' : '',
              )}
              strokeWidth={1.75}
            />
          </button>
        </div>
      </div>

      {snippet && (
        <p className="mt-1.5 line-clamp-2 text-xs leading-relaxed text-[var(--color-text-muted)]">
          {snippet}
        </p>
      )}

      <div className="mt-2 flex items-center gap-2 text-[11px] text-[var(--color-text-muted)] tabular-nums">
        <span className="font-medium text-[var(--color-text-secondary)]">
          {STATUS_TEXT[draft.status] || 'Draft'}
        </span>
        {draft.word_count > 0 && (
          <>
            <span aria-hidden="true">·</span>
            <span>{draft.word_count} words</span>
          </>
        )}
        {attachmentCount > 0 && (
          <>
            <span aria-hidden="true">·</span>
            <span className="inline-flex items-center gap-1">
              <Paperclip className="h-3 w-3" strokeWidth={1.75} aria-hidden="true" />
              {attachmentCount}
            </span>
          </>
        )}
      </div>
    </div>
  );
}
