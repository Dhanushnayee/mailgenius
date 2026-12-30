import { AlertTriangle, Info, Paperclip, Send, ShieldCheck } from 'lucide-react';
import { Button, Modal } from '@/components/ui';
import { HONEST_DELIVERY_NOTE, formatMimeBytes } from '@/constants/gmailSend';
import { sanitizeEmailHtml } from '@/utils/sanitizeEmailContent';

/**
 * Mandatory preview & explicit confirmation modal before calling POST /api/v1/gmail/send/.
 *
 * Displays:
 * - Verified connected Gmail sender (`From`)
 * - Final normalized `To`, `CC`, and sender-only `BCC` lists
 * - Cross-field duplicate recipient resolution notices
 * - Subject (warning if empty)
 * - Sanitized HTML body preview
 * - Attachment filenames, types, individual sizes, total count, and estimated MIME/base64 size
 * - Honest note clarifying Gmail API acceptance vs recipient inbox placement
 */
export default function SendConfirmationDialog({
  open = false,
  onClose,
  onConfirm,
  previewData = null,
  isSending = false,
}) {
  const preview = previewData?.preview;
  const warnings = Array.isArray(previewData?.warnings) ? previewData.warnings : [];
  const duplicateNotices = Array.isArray(preview?.duplicate_notices)
    ? preview.duplicate_notices
    : [];
  const toList = Array.isArray(preview?.to_recipients) ? preview.to_recipients : [];
  const ccList = Array.isArray(preview?.cc_recipients) ? preview.cc_recipients : [];
  const bccList = Array.isArray(preview?.bcc_recipients) ? preview.bcc_recipients : [];
  const attachments = Array.isArray(preview?.attachments) ? preview.attachments : [];
  const cleanHtml = sanitizeEmailHtml(preview?.body_html || '');
  const mimeBytes = Number(preview?.estimated_mime_bytes || 0);
  const maxBytes = Number(preview?.max_raw_message_bytes || 25 * 1024 * 1024);

  return (
    <Modal
      open={open}
      onClose={isSending ? undefined : onClose}
      title="Review & Confirm Email Send"
      description="Confirm every recipient, subject, message body, and attachment before submitting through Gmail."
      size="lg"
      className="max-w-[760px]"
      footer={
        <div className="flex w-full flex-wrap items-center justify-between gap-2">
          <span className="text-[11px] text-[var(--color-text-muted)]">
            {preview
              ? `${preview.recipient_count || 0} recipient${preview.recipient_count === 1 ? '' : 's'} · Est. ${formatMimeBytes(mimeBytes)} / ${formatMimeBytes(maxBytes)}`
              : ''}
          </span>
          <div className="flex items-center gap-2">
            <Button
              type="button"
              size="sm"
              variant="outline"
              onClick={onClose}
              disabled={isSending}
            >
              Cancel &amp; Edit
            </Button>
            <Button
              type="button"
              size="sm"
              variant="primary"
              loading={isSending}
              disabled={isSending || !preview}
              onClick={onConfirm}
              leftIcon={<Send className="h-3.5 w-3.5" strokeWidth={1.75} />}
              data-testid="confirm-send-email-btn"
            >
              {isSending ? 'Sending via Gmail...' : 'Confirm & Send'}
            </Button>
          </div>
        </div>
      }
    >
      {preview && (
        <div className="space-y-4" data-testid="send-confirmation-dialog">
          {/* Warnings & duplicate recipient notices */}
          {(warnings.length > 0 || duplicateNotices.length > 0) && (
            <div
              role="status"
              className="space-y-1.5 rounded-[var(--radius-md)] border border-amber-300 bg-amber-50 p-3 text-xs text-amber-900"
            >
              <div className="flex items-center gap-1.5 font-semibold">
                <AlertTriangle className="h-3.5 w-3.5 shrink-0" strokeWidth={2} aria-hidden="true" />
                <span>Please review before sending</span>
              </div>
              <ul className="list-disc space-y-0.5 pl-5">
                {warnings.map((w, idx) => (
                  <li key={`w-${idx}`}>{w}</li>
                ))}
                {duplicateNotices.map((notice, idx) => (
                  <li key={`d-${idx}`}>{notice.message}</li>
                ))}
              </ul>
            </div>
          )}

          {/* Header metadata */}
          <dl className="grid gap-y-2 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-4 text-xs">
            <div className="flex gap-3">
              <dt className="w-20 shrink-0 font-medium text-[var(--color-text-muted)]">From</dt>
              <dd className="min-w-0 flex-1 break-all font-medium text-[var(--color-text-primary)]">
                {preview.from_email}
                <span className="ml-2 inline-flex items-center gap-1 text-[11px] font-normal text-[var(--color-success-text)]">
                  <ShieldCheck className="h-3 w-3" aria-hidden="true" />
                  Verified Gmail
                </span>
              </dd>
            </div>

            {toList.length > 0 && (
              <div className="flex gap-3">
                <dt className="w-20 shrink-0 font-medium text-[var(--color-text-muted)]">To</dt>
                <dd className="min-w-0 flex-1 break-words text-[var(--color-text-primary)]">
                  {toList.join(', ')}
                </dd>
              </div>
            )}

            {ccList.length > 0 && (
              <div className="flex gap-3">
                <dt className="w-20 shrink-0 font-medium text-[var(--color-text-muted)]">CC</dt>
                <dd className="min-w-0 flex-1 break-words text-[var(--color-text-primary)]">
                  {ccList.join(', ')}
                </dd>
              </div>
            )}

            {bccList.length > 0 && (
              <div className="flex gap-3">
                <dt className="w-20 shrink-0 font-medium text-[var(--color-text-muted)]">
                  BCC
                </dt>
                <dd className="min-w-0 flex-1 break-words text-[var(--color-text-primary)]">
                  <div>{bccList.join(', ')}</div>
                  <p className="mt-0.5 text-[11px] text-[var(--color-text-muted)]">
                    Hidden from To/CC recipients — visible only to you as the sender.
                  </p>
                </dd>
              </div>
            )}

            <div className="flex gap-3 border-t border-[var(--color-border)] pt-2">
              <dt className="w-20 shrink-0 font-medium text-[var(--color-text-muted)]">Subject</dt>
              <dd className="min-w-0 flex-1 break-words font-semibold text-[var(--color-text-primary)]">
                {preview.subject || '(No subject)'}
              </dd>
            </div>
          </dl>

          {/* Sanitized Body Preview */}
          <div className="max-h-64 overflow-y-auto rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] p-4">
            {cleanHtml ? (
              <div
                className="mg-email-content text-sm"
                dangerouslySetInnerHTML={{ __html: cleanHtml }}
              />
            ) : preview.body_text ? (
              <p className="whitespace-pre-wrap text-sm text-[var(--color-text-primary)]">
                {preview.body_text}
              </p>
            ) : (
              <p className="text-sm italic text-[var(--color-text-muted)]">
                (No text body — sending with attachment{attachments.length === 1 ? '' : 's'} only)
              </p>
            )}
          </div>

          {/* Attachments summary */}
          {attachments.length > 0 && (
            <div className="space-y-2 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-3.5">
              <div className="flex items-center justify-between text-xs font-medium text-[var(--color-text-primary)]">
                <span className="inline-flex items-center gap-1.5">
                  <Paperclip className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden="true" />
                  Attachments ({attachments.length})
                </span>
                <span className="tabular-nums text-[var(--color-text-muted)]">
                  Raw {formatMimeBytes(preview.raw_attachments_bytes)} · Encoded MIME{' '}
                  {formatMimeBytes(mimeBytes)}
                </span>
              </div>
              <ul className="divide-y divide-[var(--color-border)] text-xs">
                {attachments.map((att) => (
                  <li key={att.id} className="flex items-center justify-between gap-2 py-1.5">
                    <span className="min-w-0 truncate text-[var(--color-text-primary)]">
                      {att.filename}
                    </span>
                    <span className="shrink-0 tabular-nums text-[var(--color-text-muted)]">
                      {formatMimeBytes(att.file_size)}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {/* Honest Gmail acceptance disclaimer */}
          <div className="flex items-start gap-2 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] px-3 py-2 text-[11px] text-[var(--color-text-muted)]">
            <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" strokeWidth={1.75} aria-hidden="true" />
            <p>{previewData?.delivery_note || HONEST_DELIVERY_NOTE}</p>
          </div>
        </div>
      )}
    </Modal>
  );
}
