import { Modal, Button } from '@/components/ui';
import GoogleConnectButton from './GoogleConnectButton';

/**
 * Guided dialog shown when a linked Google connection is expired, revoked,
 * or requires reauthorization (or when the user wants to switch accounts).
 */
export default function GoogleReauthorizationDialog({
  open,
  onClose,
  googleEmail = '',
  connectionStatus = 'reauthorization_required',
  onReauthorize,
  onSwitchAccount,
  loading = false,
}) {
  const isRevoked = connectionStatus === 'revoked';
  return (
    <Modal
      open={open}
      onClose={onClose}
      title={isRevoked ? 'Google Access Was Revoked' : 'Reconnect Your Google Account'}
      description={
        isRevoked
          ? `Authorization for ${googleEmail || 'your Google account'} was revoked in Google Account settings. Reconnect to verify your identity again.`
          : `Your authorization for ${googleEmail || 'your Google account'} needs to be refreshed. Reconnect the same account or link a different Google account below.`
      }
      size="md"
    >
      <div className="space-y-4">
        <p className="text-sm text-[var(--color-text-secondary)]">
          You will be redirected to Google&apos;s official consent screen. Only basic identity
          permissions (<code>openid</code>, <code>email</code>, <code>profile</code>) are requested.
        </p>

        <div className="flex flex-wrap items-center justify-end gap-2 pt-2">
          <Button type="button" variant="ghost" onClick={onClose} disabled={loading}>
            Cancel
          </Button>
          {onSwitchAccount && (
            <Button
              type="button"
              variant="outline"
              onClick={onSwitchAccount}
              disabled={loading}
            >
              Switch Google Account
            </Button>
          )}
          <GoogleConnectButton
            label="Reconnect Google Account"
            onClick={onReauthorize}
            loading={loading}
          />
        </div>
      </div>
    </Modal>
  );
}
