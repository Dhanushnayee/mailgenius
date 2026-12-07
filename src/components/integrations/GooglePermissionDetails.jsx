import { Check, Info, Lock } from 'lucide-react';
import { PHASE_14_DEFAULT_SCOPE_DETAILS } from '@/constants/googleIntegration';
import { Badge } from '@/components/ui';

/**
 * Transparent permission disclosure showing exactly which identity scopes are granted
 * (and clarifying that Gmail inbox read/send permissions are NOT requested in Phase 14).
 */
export default function GooglePermissionDetails({
  scopeDetails = [],
  connected = false,
}) {
  const scopesToDisplay =
    scopeDetails && scopeDetails.length > 0
      ? scopeDetails
      : PHASE_14_DEFAULT_SCOPE_DETAILS;

  const hasGmailReadonly = scopesToDisplay.some(
    (item) =>
      item?.scope === 'https://www.googleapis.com/auth/gmail.readonly' ||
      item?.category === 'gmail_readonly',
  );
  const hasGmailSend = scopesToDisplay.some(
    (item) =>
      item?.scope === 'https://www.googleapis.com/auth/gmail.send' ||
      item?.category === 'gmail_send',
  );

  const badgeLabel =
    hasGmailReadonly && hasGmailSend
      ? 'Identity + Gmail Read & Send'
      : hasGmailSend
        ? 'Identity + Gmail Send'
        : hasGmailReadonly
          ? 'Identity + Gmail Read-Only'
          : 'Identity Only (Least Privilege)';

  const badgeVariant = hasGmailReadonly || hasGmailSend ? 'info' : 'neutral';

  return (
    <div className="space-y-3 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Lock
            className="h-4 w-4 text-[var(--color-text-secondary)]"
            strokeWidth={1.75}
            aria-hidden="true"
          />
          <h3 className="text-xs font-semibold uppercase tracking-wide text-[var(--color-text-primary)]">
            {connected ? 'Granted Permissions' : 'Permissions Requested'}
          </h3>
        </div>
        <Badge variant={badgeVariant}>{badgeLabel}</Badge>
      </div>

      <ul className="space-y-2">
        {scopesToDisplay.map((item) => (
          <li
            key={item.scope}
            className="flex items-start gap-2.5 text-xs text-[var(--color-text-secondary)]"
          >
            <Check
              className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[var(--color-success)]"
              strokeWidth={2}
              aria-hidden="true"
            />
            <div className="min-w-0">
              <span className="font-medium text-[var(--color-text-primary)]">{item.label}</span>
              <span className="ml-1.5 font-mono text-[11px] text-[var(--color-text-muted)]">
                ({item.scope})
              </span>
              {item.description && (
                <p className="mt-0.5 text-[var(--color-text-secondary)]">{item.description}</p>
              )}
            </div>
          </li>
        ))}
      </ul>

      <div className="flex items-start gap-2 border-t border-[var(--color-border)] pt-2.5 text-xs text-[var(--color-text-muted)]">
        <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" strokeWidth={1.75} aria-hidden="true" />
        <p>
          MailGenius AI does <strong>not</strong> request access to read, modify, or send Gmail
          messages during initial account linking. Gmail read-only access (
          <span className="font-mono text-[11px]">gmail.readonly</span>) and sending access (
          <span className="font-mono text-[11px]">gmail.send</span>) are requested separately via
          incremental opt-in authorization only when you choose to sync your inbox or send an
          email. Broad mailbox modification scopes are never requested.
        </p>
      </div>
    </div>
  );
}
