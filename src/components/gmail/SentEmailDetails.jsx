import {
  AlertTriangle,
  Check,
  ExternalLink,
  FileEdit,
  Info,
  Paperclip,
  RefreshCw,
  RotateCcw,
  ShieldCheck,
} from 'lucide-react';
import { Button } from '@/components/ui';
import SendStatusBadge from '@/components/gmail/SendStatusBadge';
import {
  HONEST_DELIVERY_NOTE,
  buildSafeGmailSentUrl,
  formatMimeBytes,
} from '@/constants/gmailSend';
import { formatExactDateTime } from '@/utils/emailValidation';

/**
 * Owner-scoped detail panel for a single EmailSendAttempt record.
 * Displays honest Gmail acceptance metadata, sender-only BCC with privacy label,
 * attachment metadata, safe Gmail web link, and read-only reconciliation for uncertain attempts.
 */
export default function SentEmailDetails({
  attempt = null,
  reconciling = false,
  reconcileNotice = '',
  onReconcile = null,
}) {
  if (!attempt) return null;

  const status = attempt.status;
  const isSent = status === 'sent';
  const isFailed = status === 'failed';
  const canReconcile =
    Boolean(attempt.can_reconcile) ||
    status === 'unknown' ||
    status === 'pending_confirmation' ||
    status === 'sending';

  const toList = Array.isArray(attempt.to_recipients) ? attempt.to_recipients : [];
  const ccList = Array.isArray(attempt.cc_recipients) ? attempt.cc_recipients : [];
  const bccList = Array.isArray(attempt.bcc_recipients) ? attempt.bcc_recipients : [];
  const attachments = Array.isArray(attempt.attachment_metadata)
    ? attempt.attachment_metadata
    : [];

  const safeGmailUrl = isSent
    ? buildSafeGmailSentUrl(attempt.provider_message_id) ||
      (attempt.gmail_message_url &&
      attempt.gmail_message_url.startsWith('https://mail.google.com/mail/u/0/#sent/')
        ? attempt.gmail_message_url
        : null)
    : null;

  const subjectText = attempt.subject?.trim() || attempt.subject_snapshot?.trim() || '(No subject)';

  return (
    <article
      aria-label="Sent email details"
      data-testid="sent-email-details"
      className="flex flex-col divide-y divide-[var(--color-border)]"
    >
      {/* Header & actions */}
      <div className="space-y-3 p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2">
            <SendStatusBadge status={status} />
            {attempt.is_reconciled_with_gmail_sync && (
              <span className="inline-flex items-center gap-1 text-xs font-medium text-[var(--color-success-text)]">
                <Check className="h-3.5 w-3.5" strokeWidth={2} aria-hidden="true" />
                Matched with synced Gmail
              </span>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {safeGmailUrl && (
              <a
                href={safeGmailUrl}
                target="_blank"
                rel="noopener noreferrer"
                data-testid="sent-detail-open-gmail-link"
                className="inline-flex h-8 items-center gap-1.5 rounded-[var(--radius-sm)] border border-[var(--color-border)] bg-[var(--color-surface)] px-3 text-xs font-medium text-[var(--color-text-primary)] transition-colors hover:bg-[var(--color-surface-hover)]"
              >
                <span>Open in Gmail</span>
                <ExternalLink className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden="true" />
              </a>
            )}

            {canReconcile && typeof onReconcile === 'function' && (
              <Button
                type="button"
                size="sm"
                variant="primary"
                loading={reconciling}
                disabled={reconciling}
                onClick={() => onReconcile(attempt.id)}
                leftIcon={<RefreshCw className="h-3.5 w-3.5" strokeWidth={1.75} />}
                data-testid="sent-detail-reconcile-btn"
              >
                {reconciling ? 'Checking Status...' : 'Check Status'}
              </Button>
            )}

            {isFailed && attempt.application_draft_id && (
              <Button
                to={`/app/email/compose?draft=${attempt.application_draft_id}`}
                size="sm"
                variant="primary"
                leftIcon={<RotateCcw className="h-3.5 w-3.5" strokeWidth={1.75} />}
              >
                Retry in Compose
              </Button>
            )}

            {!isFailed && attempt.application_draft_id && (
              <Button
                to={`/app/email/compose?draft=${attempt.application_draft_id}`}
                size="sm"
                variant="outline"
                leftIcon={<FileEdit className="h-3.5 w-3.5" strokeWidth={1.75} />}
              >
                Open Linked Draft
              </Button>
            )}
          </div>
        </div>

        <h2 className="break-words text-lg font-semibold text-[var(--color-text-primary)]">
          {subjectText}
        </h2>

        {canReconcile && (
          <div
            role="status"
            className="flex items-start gap-2 rounded-[var(--radius-md)] border border-amber-300 bg-amber-50 p-3 text-xs text-amber-950"
          >
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" strokeWidth={2} aria-hidden="true" />
            <p>
              This send attempt ended without confirmation. MailGenius AI did not retry
              automatically to prevent duplicate emails. Use <strong>Check Status</strong> or verify
              your Gmail Sent folder before sending again.
            </p>
          </div>
        )}

        {isFailed && attempt.error_message && (
          <div
            role="alert"
            className="rounded-[var(--radius-md)] border border-[var(--color-error-border)] bg-[var(--color-error-soft)] p-3 text-xs text-[var(--color-error-text)]"
          >
            <p className="font-semibold">Failure reason</p>
            <p className="mt-0.5">{attempt.error_message}</p>
          </div>
        )}

        {reconcileNotice && (
          <div
            role="status"
            data-testid="sent-detail-reconcile-notice"
            className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-3 text-xs text-[var(--color-text-primary)]"
          >
            {reconcileNotice}
          </div>
        )}
      </div>

      {/* Recipient metadata */}
      <dl className="grid gap-y-2.5 bg-[var(--color-surface-subtle)] p-5 text-xs">
        <div className="flex gap-3">
          <dt className="w-24 shrink-0 font-medium text-[var(--color-text-muted)]">From</dt>
          <dd className="min-w-0 flex-1 break-all font-medium text-[var(--color-text-primary)]">
            {attempt.sender_email || '—'}
            {attempt.sender_email && (
              <span className="ml-2 inline-flex items-center gap-1 text-[11px] font-normal text-[var(--color-success-text)]">
                <ShieldCheck className="h-3 w-3" aria-hidden="true" />
                Verified Gmail
              </span>
            )}
          </dd>
        </div>

        <div className="flex gap-3">
          <dt className="w-24 shrink-0 font-medium text-[var(--color-text-muted)]">To</dt>
          <dd className="min-w-0 flex-1 break-words text-[var(--color-text-primary)]">
            {toList.length > 0 ? toList.join(', ') : <span className="text-[var(--color-text-muted)]">—</span>}
          </dd>
        </div>

        {ccList.length > 0 && (
          <div className="flex gap-3">
            <dt className="w-24 shrink-0 font-medium text-[var(--color-text-muted)]">CC</dt>
            <dd className="min-w-0 flex-1 break-words text-[var(--color-text-primary)]">
              {ccList.join(', ')}
            </dd>
          </div>
        )}

        {(bccList.length > 0 || attempt.bcc_count > 0) && (
          <div className="flex gap-3">
            <dt className="w-24 shrink-0 font-medium text-[var(--color-text-muted)]">BCC</dt>
            <dd className="min-w-0 flex-1 break-words text-[var(--color-text-primary)]">
              <div data-testid="sent-detail-bcc">
                {bccList.length > 0 ? bccList.join(', ') : `${attempt.bcc_count} hidden recipient(s)`}
              </div>
              <p className="mt-0.5 text-[11px] text-[var(--color-text-muted)]">
                {attempt.bcc_visibility_note || 'Visible only to you as the sender.'}
              </p>
            </dd>
          </div>
        )}
      </dl>

      {/* Body snippet */}
      <div className="space-y-1.5 p-5">
        <h3 className="text-xs font-semibold uppercase tracking-wide text-[var(--color-text-muted)]">
          Message Preview Snippet
        </h3>
        {attempt.body_preview_snippet ? (
          <p className="whitespace-pre-wrap text-sm leading-relaxed text-[var(--color-text-primary)]">
            {attempt.body_preview_snippet}
          </p>
        ) : (
          <p className="text-sm italic text-[var(--color-text-muted)]">
            No text preview stored for this message.
          </p>
        )}
      </div>

      {/* Attachments metadata */}
      {attachments.length > 0 && (
        <div className="space-y-2.5 p-5">
          <div className="flex items-center justify-between text-xs font-semibold uppercase tracking-wide text-[var(--color-text-muted)]">
            <span className="inline-flex items-center gap-1.5">
              <Paperclip className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden="true" />
              Attachments ({attachments.length})
            </span>
          </div>
          <ul className="divide-y divide-[var(--color-border)] rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] text-xs">
            {attachments.map((att, idx) => (
              <li
                key={att.id || `${att.filename || att.original_filename}-${idx}`}
                className="flex items-center justify-between gap-3 px-3.5 py-2"
              >
                <div className="min-w-0 flex-1">
                  <p className="truncate font-medium text-[var(--color-text-primary)]">
                    {att.filename || att.original_filename || 'Attachment'}
                  </p>
                  {att.content_type && (
                    <p className="truncate text-[11px] text-[var(--color-text-muted)]">
                      {att.content_type}
                    </p>
                  )}
                </div>
                <span className="shrink-0 tabular-nums text-[var(--color-text-muted)]">
                  {formatMimeBytes(att.file_size)}
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Technical delivery & audit metadata */}
      <dl className="grid gap-y-2 p-5 text-xs">
        <div className="flex gap-3">
          <dt className="w-32 shrink-0 font-medium text-[var(--color-text-muted)]">Requested At</dt>
          <dd className="min-w-0 flex-1 tabular-nums text-[var(--color-text-primary)]">
            {attempt.requested_at ? formatExactDateTime(attempt.requested_at) : '—'}
          </dd>
        </div>
        {attempt.provider_accepted_at && (
          <div className="flex gap-3">
            <dt className="w-32 shrink-0 font-medium text-[var(--color-text-muted)]">
              Accepted by Gmail
            </dt>
            <dd className="min-w-0 flex-1 tabular-nums text-[var(--color-text-primary)]">
              {formatExactDateTime(attempt.provider_accepted_at)}
            </dd>
          </div>
        )}
        {attempt.completed_at && (
          <div className="flex gap-3">
            <dt className="w-32 shrink-0 font-medium text-[var(--color-text-muted)]">Completed At</dt>
            <dd className="min-w-0 flex-1 tabular-nums text-[var(--color-text-primary)]">
              {formatExactDateTime(attempt.completed_at)}
            </dd>
          </div>
        )}
        {attempt.mime_size_bytes > 0 && (
          <div className="flex gap-3">
            <dt className="w-32 shrink-0 font-medium text-[var(--color-text-muted)]">
              Encoded MIME Size
            </dt>
            <dd className="min-w-0 flex-1 tabular-nums text-[var(--color-text-primary)]">
              {formatMimeBytes(attempt.mime_size_bytes)}
            </dd>
          </div>
        )}
        {attempt.provider_message_id && (
          <div className="flex gap-3">
            <dt className="w-32 shrink-0 font-medium text-[var(--color-text-muted)]">
              Gmail Message ID
            </dt>
            <dd className="min-w-0 flex-1 break-all font-mono text-[11px] text-[var(--color-text-primary)]">
              {attempt.provider_message_id}
            </dd>
          </div>
        )}
        {attempt.provider_thread_id && (
          <div className="flex gap-3">
            <dt className="w-32 shrink-0 font-medium text-[var(--color-text-muted)]">
              Gmail Thread ID
            </dt>
            <dd className="min-w-0 flex-1 break-all font-mono text-[11px] text-[var(--color-text-primary)]">
              {attempt.provider_thread_id}
            </dd>
          </div>
        )}
        {attempt.rfc_message_id && (
          <div className="flex gap-3">
            <dt className="w-32 shrink-0 font-medium text-[var(--color-text-muted)]">
              RFC Message-ID
            </dt>
            <dd className="min-w-0 flex-1 break-all font-mono text-[11px] text-[var(--color-text-primary)]">
              {attempt.rfc_message_id}
            </dd>
          </div>
        )}
      </dl>

      {/* Honest delivery note */}
      <div className="flex items-start gap-2 bg-[var(--color-surface-subtle)] px-5 py-3 text-[11px] text-[var(--color-text-muted)]">
        <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" strokeWidth={1.75} aria-hidden="true" />
        <p>{attempt.delivery_note || HONEST_DELIVERY_NOTE}</p>
      </div>
    </article>
  );
}
