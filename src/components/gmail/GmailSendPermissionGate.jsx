import { Lock, ShieldCheck } from 'lucide-react';
import { Button } from '@/components/ui';
import { GMAIL_SEND_SCOPE } from '@/constants/gmailSend';

/**
 * Reusable incremental OAuth explanation panel for Gmail sending (`gmail.send`).
 * Explains why least-privilege send permission is needed and guarantees draft preservation.
 */
export default function GmailSendPermissionGate({
  reasonCode = 'gmail_send_scope_required',
  connectedEmail = null,
  authorizing = false,
  onAuthorize,
  onCancel = null,
}) {
  const isNotConnected = reasonCode === 'gmail_connection_required';
  const isReauth = reasonCode === 'gmail_reauthorization_required';

  const heading = isNotConnected
    ? 'Connect your Google account to send emails'
    : isReauth
      ? 'Reauthorize your Google account to resume sending'
      : 'Authorize Gmail sending permission';

  const summary = isNotConnected
    ? 'MailGenius AI sends emails directly through your own connected Gmail account. Connect Google first — your current draft will be saved and reopened automatically.'
    : isReauth
      ? `Your Google authorization${connectedEmail ? ` for ${connectedEmail}` : ''} expired or was revoked. Reauthorize to continue sending emails safely.`
      : `Your Google account${connectedEmail ? ` (${connectedEmail})` : ''} is connected, but Gmail sending permission has not been granted yet. Read-only inbox access does not permit sending emails.`;

  const buttonLabel = isNotConnected
    ? 'Connect Google & Authorize Sending'
    : isReauth
      ? 'Reauthorize Google Account'
      : 'Authorize Gmail Sending';

  const oauthMode = isReauth ? 'reauthorize' : 'authorize_gmail_send';

  return (
    <div className="space-y-4" data-testid="gmail-send-permission-gate">
      <div className="flex items-start gap-3">
        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] text-[var(--color-primary)]">
          <Lock className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
        </div>
        <div className="space-y-1">
          <h3 className="text-sm font-semibold text-[var(--color-text-primary)]">{heading}</h3>
          <p className="text-xs leading-relaxed text-[var(--color-text-secondary)]">{summary}</p>
        </div>
      </div>

      <div className="space-y-2 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-3.5 text-xs">
        <div className="flex items-center gap-2 font-medium text-[var(--color-text-primary)]">
          <ShieldCheck
            className="h-4 w-4 text-[var(--color-success-text)]"
            strokeWidth={1.75}
            aria-hidden="true"
          />
          <span>Minimum permission requested (least privilege)</span>
        </div>
        <p className="font-mono text-[11px] text-[var(--color-text-secondary)] break-all">
          {GMAIL_SEND_SCOPE}
        </p>
        <ul className="list-disc space-y-1 pl-4 text-[var(--color-text-secondary)]">
          <li>Permits sending emails only when you explicitly review and click Confirm &amp; Send.</li>
          <li>Preserves any previously granted identity or read-only inbox permissions.</li>
          <li>Does not request mailbox modification, deletion, or full Gmail access.</li>
          <li>
            <strong>No automatic sending:</strong> after granting permission, you return to this
            exact draft and must click Send again to confirm.
          </li>
        </ul>
      </div>

      <div className="flex flex-wrap items-center justify-end gap-2 pt-1">
        {typeof onCancel === 'function' && (
          <Button type="button" size="sm" variant="outline" onClick={onCancel} disabled={authorizing}>
            Keep Editing Draft
          </Button>
        )}
        <Button
          type="button"
          size="sm"
          variant="primary"
          loading={authorizing}
          onClick={() => onAuthorize?.(oauthMode)}
          data-testid="authorize-gmail-send-btn"
        >
          {buttonLabel}
        </Button>
      </div>
    </div>
  );
}
