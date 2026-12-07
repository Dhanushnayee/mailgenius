import { Calendar, Clock, Edit3, Paperclip, Star, Trash2 } from 'lucide-react';
import { Button } from '@/components/ui';
import AttachmentList from '@/components/email/AttachmentList';
import { sanitizeEmailHtml } from '@/utils/sanitizeEmailContent';
import { formatExactDateTime } from '@/utils/emailValidation';
import { cn } from '@/utils/cn';

const STATUS_LABELS = {
  draft: 'Draft',
  ready: 'Ready',
  archived: 'Archived',
  sent: 'Accepted by Gmail',
};

/**
 * Clean, XSS-safe preview and metadata pane for a saved or in-progress email draft.
 */
export default function EmailPreview({
  draft,
  onEdit = null,
  onDelete = null,
  onToggleStar = null,
  deleting = false,
  starring = false,
  showActions = true,
  className = '',
}) {
  if (!draft) {
    return null;
  }

  const sanitizedHtml = sanitizeEmailHtml(draft.body_html || '');
  const toList = Array.isArray(draft.to_recipients) ? draft.to_recipients : [];
  const ccList = Array.isArray(draft.cc_recipients) ? draft.cc_recipients : [];
  const bccList = Array.isArray(draft.bcc_recipients) ? draft.bcc_recipients : [];
  const attachments = Array.isArray(draft.attachments) ? draft.attachments : [];
  const statusLabel = STATUS_LABELS[draft.status] || 'Draft';

  return (
    <article
      aria-label="Email preview"
      className={cn(
        'flex flex-col rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)]',
        className,
      )}
    >
      {/* Header: Subject & primary actions */}
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-[var(--color-border)] px-5 py-4">
        <div className="min-w-0 flex-1 space-y-1">
          <div className="flex items-center gap-2 text-xs text-[var(--color-text-muted)]">
            <span className="font-medium text-[var(--color-text-secondary)]">{statusLabel}</span>
            <span aria-hidden="true">·</span>
            <span>
              {draft.status === 'sent' ? 'Accepted by Gmail' : 'Local workspace draft'}
            </span>
            {draft.word_count > 0 && (
              <>
                <span aria-hidden="true">·</span>
                <span className="tabular-nums">{draft.word_count} words</span>
              </>
            )}
          </div>
          <h2 className="text-lg font-semibold text-[var(--color-text-primary)] break-words">
            {draft.subject?.trim() || '(No subject)'}
          </h2>
        </div>

        {showActions && (
          <div className="flex shrink-0 items-center gap-1.5">
            {typeof onToggleStar === 'function' && (
              <Button
                type="button"
                variant="ghost"
                size="xs"
                disabled={starring}
                onClick={() => onToggleStar(draft)}
                aria-label={draft.is_starred ? 'Unstar draft' : 'Star draft'}
              >
                <Star
                  className={cn(
                    'h-4 w-4',
                    draft.is_starred
                      ? 'fill-amber-400 text-amber-500'
                      : 'text-[var(--color-text-muted)]',
                  )}
                  strokeWidth={1.75}
                />
              </Button>
            )}

            {typeof onEdit === 'function' && (
              <Button
                type="button"
                variant="outline"
                size="xs"
                onClick={() => onEdit(draft)}
                leftIcon={<Edit3 className="h-3.5 w-3.5" strokeWidth={1.75} />}
              >
                Edit draft
              </Button>
            )}

            {typeof onDelete === 'function' && (
              <Button
                type="button"
                variant="ghost"
                size="xs"
                loading={deleting}
                onClick={() => onDelete(draft)}
                aria-label="Delete draft"
                className="text-[var(--color-error-text)] hover:bg-[var(--color-error-soft)]"
                leftIcon={<Trash2 className="h-3.5 w-3.5" strokeWidth={1.75} />}
              >
                Delete
              </Button>
            )}
          </div>
        )}
      </div>

      {/* Metadata block: From, To, CC, BCC, Created, Updated */}
      <dl className="grid gap-y-2 border-b border-[var(--color-border)] bg-[var(--color-surface-subtle)] px-5 py-3.5 text-xs">
        <div className="flex gap-3">
          <dt className="w-16 shrink-0 font-medium text-[var(--color-text-muted)]">From</dt>
          <dd className="min-w-0 flex-1 text-[var(--color-text-primary)] break-all">
            {draft.from_email || '—'}
          </dd>
        </div>

        <div className="flex gap-3">
          <dt className="w-16 shrink-0 font-medium text-[var(--color-text-muted)]">To</dt>
          <dd className="min-w-0 flex-1 text-[var(--color-text-primary)] break-words">
            {toList.length > 0 ? toList.join(', ') : <span className="text-[var(--color-text-muted)]">No recipients added</span>}
          </dd>
        </div>

        {ccList.length > 0 && (
          <div className="flex gap-3">
            <dt className="w-16 shrink-0 font-medium text-[var(--color-text-muted)]">CC</dt>
            <dd className="min-w-0 flex-1 text-[var(--color-text-primary)] break-words">
              {ccList.join(', ')}
            </dd>
          </div>
        )}

        {bccList.length > 0 && (
          <div className="flex gap-3">
            <dt className="w-16 shrink-0 font-medium text-[var(--color-text-muted)]">BCC</dt>
            <dd className="min-w-0 flex-1 text-[var(--color-text-primary)] break-words">
              <span>{bccList.join(', ')}</span>
              <span className="ml-1.5 text-[11px] text-[var(--color-text-muted)]">
                (visible only to you)
              </span>
            </dd>
          </div>
        )}

        {(draft.created_at || draft.updated_at) && (
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1 pt-1 text-[11px] text-[var(--color-text-muted)]">
            {draft.created_at && (
              <span className="inline-flex items-center gap-1 tabular-nums">
                <Calendar className="h-3 w-3" strokeWidth={1.75} aria-hidden="true" />
                Created {formatExactDateTime(draft.created_at)}
              </span>
            )}
            {draft.updated_at && (
              <span className="inline-flex items-center gap-1 tabular-nums">
                <Clock className="h-3 w-3" strokeWidth={1.75} aria-hidden="true" />
                Modified {formatExactDateTime(draft.updated_at)}
              </span>
            )}
          </div>
        )}
      </dl>

      {/* Sanitized HTML Body */}
      <div className="px-5 py-5">
        {sanitizedHtml ? (
          <div
            className="mg-email-content"
            data-testid="email-preview-body"
            dangerouslySetInnerHTML={{ __html: sanitizedHtml }}
          />
        ) : (
          <p className="text-sm italic text-[var(--color-text-muted)]">
            This draft has no message body yet.
          </p>
        )}
      </div>

      {/* Attachments section */}
      {attachments.length > 0 && (
        <div className="border-t border-[var(--color-border)] px-5 py-4">
          <div className="mb-2.5 flex items-center gap-1.5 text-xs font-medium text-[var(--color-text-secondary)]">
            <Paperclip className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden="true" />
            <span>
              Attachments ({attachments.length})
            </span>
          </div>
          <AttachmentList attachments={attachments} />
        </div>
      )}
    </article>
  );
}
