import { Dialog } from '@/components/ui';

/**
 * Confirmation dialog prior to revoking and disconnecting a linked Google account.
 * Explicitly reassures the user that MailGenius AI data remains untouched.
 */
export default function GoogleDisconnectDialog({
  open,
  onClose,
  onConfirm,
  googleEmail = '',
  loading = false,
}) {
  const emailDisplay = googleEmail ? ` (${googleEmail})` : '';
  return (
    <Dialog
      open={open}
      onClose={onClose}
      title="Disconnect Google Account"
      description={`Are you sure you want to disconnect your Google account${emailDisplay}? MailGenius AI will revoke and remove stored Google credentials. Your MailGenius AI account, email drafts, templates, and AI history will remain completely intact.`}
      confirmLabel={loading ? 'Disconnecting...' : 'Disconnect Account'}
      cancelLabel="Cancel"
      intent="destructive"
      loading={loading}
      onConfirm={onConfirm}
    />
  );
}
