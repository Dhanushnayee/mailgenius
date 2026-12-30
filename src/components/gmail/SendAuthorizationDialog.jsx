import { Modal } from '@/components/ui';
import GmailSendPermissionGate from '@/components/gmail/GmailSendPermissionGate';

/**
 * Modal prompting the user to connect Google or grant incremental `gmail.send`
 * permission while keeping their current Compose draft intact.
 */
export default function SendAuthorizationDialog({
  open = false,
  onClose,
  reasonCode = 'gmail_send_scope_required',
  connectedEmail = null,
  authorizing = false,
  onAuthorize,
}) {
  return (
    <Modal
      open={open}
      onClose={authorizing ? undefined : onClose}
      title="Gmail Sending Authorization Required"
      description="Your draft will be saved automatically before redirecting to Google."
      size="md"
    >
      <GmailSendPermissionGate
        reasonCode={reasonCode}
        connectedEmail={connectedEmail}
        authorizing={authorizing}
        onAuthorize={onAuthorize}
        onCancel={onClose}
      />
    </Modal>
  );
}
