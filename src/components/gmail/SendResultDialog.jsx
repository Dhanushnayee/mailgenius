import {
  AlertTriangle,
  CheckCircle2,
  ExternalLink,
  History,
  Info,
  PenSquare,
  RefreshCw,
  RotateCcw,
  XCircle,
} from 'lucide-react';
import { Button, Modal } from '@/components/ui';
import SendStatusBadge from '@/components/gmail/SendStatusBadge';
import {
  HONEST_DELIVERY_NOTE,
  SEND_ACCEPTED_MESSAGE,
  buildSafeGmailSentUrl,
  formatMimeBytes,
} from '@/constants/gmailSend';
import { formatExactDateTime } from '@/utils/emailValidation';

/**
 * Post-submission outcome dialog for real Gmail sending.
 *
 * Clearly distinguishes:
 * - `sent`: Gmail API confirmed acceptance (exact text: "Email accepted by Gmail successfully.")
 * - `unknown` / `pending_confirmation`: Ambiguous timeout/network drop — NEVER auto-retried;
 *   offers strictly read-only "Check Status" reconciliation.
 * - `failed`: Confirmed non-acceptance — draft preserved untouched; offers safe retry via fresh
 *   preview & confirmation with a new idempotency key.
 */
export default function SendResultDialog({
  open = false,
  onClose,
  attempt = null,
  message = '',
  reconciling = false,
  reconciliationMessage = '',
  onReconcile = null,
  onRetryFailed = null,
  onViewSentHistory = null,
  onComposeNew = null,
}) {
  const status = attempt?.status || 'failed';
  const isSent = status === 'sent';
  const isUncertain =
    status === 'unknown' || status === 'pending_confirmation' || status === 'sending';
  const isFailed = !isSent && !isUncertain;

  const safeGmailUrl = isSent
    ? buildSafeGmailSentUrl(attempt?.provider_message_id) ||
      (attempt?.gmail_message_url &&
      attempt.gmail_message_url.startsWith('https://mail.google.com/mail/u/0/#sent/')
        ? attempt.gmail_message_url
        : null)
    : null;

  const title = isSent
    ? 'Email Accepted by Gmail'
    : isUncertain
      ? 'Send Outcome Uncertain'
      : 'Email Send Failed';

  const acceptedAt = attempt?.provider_accepted_at || attempt?.completed_at || attempt?.requested_at;

  return (
    <Modal
      open={open}
      onClose={reconciling ? undefined : onClose}
      title={title}
      size="md"
      footer={
        <div className="flex w-full flex-wrap items-center justify-end gap-2">
          {isSent && typeof onViewSentHistory === 'function' && (
            <Button
              type="button"
              size="sm"
              variant="outline"
              onClick={() => {
                onClose?.();
                onViewSentHistory();
              }}
              leftIcon={<History className="h-3.5 w-3.5" strokeWidth={1.75} />}
            >
              View Sent History
            </Button>
          )}

          {isSent && typeof onComposeNew === 'function' && (
            <Button
              type="button"
              size="sm"
              variant="outline"
              onClick={() => {
                onClose?.();
                onComposeNew();
              }}
              leftIcon={<PenSquare className="h-3.5 w-3.5" strokeWidth={1.75} />}
            >
              Compose New Email
            </Button>
          )}

          {isUncertain && typeof onReconcile === 'function' && (
            <Button
              type="button"
              size="sm"
              variant="primary"
              loading={reconciling}
              disabled={reconciling}
              onClick={onReconcile}
              leftIcon={<RefreshCw className="h-3.5 w-3.5" strokeWidth={1.75} />}
              data-testid="reconcile-send-status-btn"
            >
              {reconciling ? 'Checking Status...' : 'Check Status'}
            </Button>
          )}

          {isFailed && typeof onRetryFailed === 'function' && (
            <Button
              type="button"
              size="sm"
              variant="primary"
              onClick={() => {
                onClose?.();
                onRetryFailed(attempt);
              }}
              leftIcon={<RotateCcw className="h-3.5 w-3.5" strokeWidth={1.75} />}
              data-testid="retry-failed-send-btn"
            >
              Retry Send
            </Button>
          )}

          <Button
            type="button"
            size="sm"
            variant={isSent ? 'primary' : 'outline'}
            onClick={onClose}
            disabled={reconciling}
          >
            Close
          </Button>
        </div>
      }
    >
      <div className="space-y-4" data-testid="send-result-dialog">
        {/* Outcome summary box */}
        {isSent && (
          <div
            role="status"
            className="flex items-start gap-3 rounded-[var(--radius-md)] border border-[var(--color-success-border)] bg-[var(--color-success-soft)] p-4 text-xs text-[var(--color-success-text)]"
          >
            <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0" strokeWidth={2} aria-hidden="true" />
            <div className="min-w-0 flex-1 space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <p className="text-sm font-semibold">{SEND_ACCEPTED_MESSAGE}</p>
                <SendStatusBadge status="sent" showIcon={false} />
              </div>
              {attempt?.idempotent_replay && (
                <p>Returned existing confirmed send record (duplicate submission prevented).</p>
              )}
              {safeGmailUrl && (
                <div className="pt-1.5">
                  <a
                    href={safeGmailUrl}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1.5 font-medium underline underline-offset-2 hover:opacity-80"
                    data-testid="open-in-gmail-link"
                  >
                    <span>Open in Gmail</span>
                    <ExternalLink className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden="true" />
                  </a>
                </div>
              )}
            </div>
          </div>
        )}

        {isUncertain && (
          <div
            role="alert"
            className="flex items-start gap-3 rounded-[var(--radius-md)] border border-amber-300 bg-amber-50 p-4 text-xs text-amber-950"
          >
            <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-amber-700" strokeWidth={2} aria-hidden="true" />
            <div className="min-w-0 flex-1 space-y-1.5">
              <div className="flex flex-wrap items-center gap-2">
                <p className="text-sm font-semibold">Gmail may have already accepted this email</p>
                <SendStatusBadge status={status} showIcon={false} />
              </div>
              <p>
                {message ||
                  'The connection timed out or dropped before Gmail returned confirmation.'}
              </p>
              <p className="font-medium">
                MailGenius AI did NOT retry automatically to prevent duplicate emails. Your draft is
                safely preserved. Use &ldquo;Check Status&rdquo; or inspect your Gmail Sent folder
                before sending again.
              </p>
            </div>
          </div>
        )}

        {isFailed && (
          <div
            role="alert"
            className="flex items-start gap-3 rounded-[var(--radius-md)] border border-[var(--color-error-border)] bg-[var(--color-error-soft)] p-4 text-xs text-[var(--color-error-text)]"
          >
            <XCircle className="mt-0.5 h-5 w-5 shrink-0" strokeWidth={2} aria-hidden="true" />
            <div className="min-w-0 flex-1 space-y-1.5">
              <div className="flex flex-wrap items-center gap-2">
                <p className="text-sm font-semibold">Gmail did not accept this email</p>
                <SendStatusBadge status="failed" showIcon={false} />
              </div>
              <p>
                {attempt?.error_message ||
                  message ||
                  'The email could not be sent through Gmail.'}
              </p>
              <p className="font-medium">
                Your draft content and attachments have been preserved untouched. You can review and
                retry safely.
              </p>
            </div>
          </div>
        )}

        {reconciliationMessage && (
          <div
            role="status"
            data-testid="reconciliation-result-message"
            className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] px-3.5 py-2.5 text-xs text-[var(--color-text-primary)]"
          >
            {reconciliationMessage}
          </div>
        )}

        {/* Attempt metadata */}
        {attempt && (
          <dl className="grid gap-y-2 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-3.5 text-xs">
            {attempt.sender_email && (
              <div className="flex gap-3">
                <dt className="w-28 shrink-0 font-medium text-[var(--color-text-muted)]">From</dt>
                <dd className="min-w-0 flex-1 break-all text-[var(--color-text-primary)]">
                  {attempt.sender_email}
                </dd>
              </div>
            )}
            <div className="flex gap-3">
              <dt className="w-28 shrink-0 font-medium text-[var(--color-text-muted)]">Subject</dt>
              <dd className="min-w-0 flex-1 break-words text-[var(--color-text-primary)]">
                {attempt.subject || attempt.subject_snapshot || '(No subject)'}
              </dd>
            </div>
            {attempt.provider_message_id && (
              <div className="flex gap-3">
                <dt className="w-28 shrink-0 font-medium text-[var(--color-text-muted)]">
                  Gmail Message ID
                </dt>
                <dd className="min-w-0 flex-1 break-all font-mono text-[11px] text-[var(--color-text-primary)]">
                  {attempt.provider_message_id}
                </dd>
              </div>
            )}
            {attempt.provider_thread_id && (
              <div className="flex gap-3">
                <dt className="w-28 shrink-0 font-medium text-[var(--color-text-muted)]">
                  Gmail Thread ID
                </dt>
                <dd className="min-w-0 flex-1 break-all font-mono text-[11px] text-[var(--color-text-primary)]">
                  {attempt.provider_thread_id}
                </dd>
              </div>
            )}
            {acceptedAt && (
              <div className="flex gap-3">
                <dt className="w-28 shrink-0 font-medium text-[var(--color-text-muted)]">
                  {isSent ? 'Accepted At' : 'Recorded At'}
                </dt>
                <dd className="min-w-0 flex-1 tabular-nums text-[var(--color-text-primary)]">
                  {formatExactDateTime(acceptedAt)}
                </dd>
              </div>
            )}
            {attempt.mime_size_bytes > 0 && (
              <div className="flex gap-3">
                <dt className="w-28 shrink-0 font-medium text-[var(--color-text-muted)]">
                  Message Size
                </dt>
                <dd className="min-w-0 flex-1 tabular-nums text-[var(--color-text-primary)]">
                  {formatMimeBytes(attempt.mime_size_bytes)}
                </dd>
              </div>
            )}
          </dl>
        )}

        {/* Honest delivery terminology reminder */}
        <div className="flex items-start gap-2 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2 text-[11px] text-[var(--color-text-muted)]">
          <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" strokeWidth={1.75} aria-hidden="true" />
          <p>{attempt?.delivery_note || HONEST_DELIVERY_NOTE}</p>
        </div>
      </div>
    </Modal>
  );
}
