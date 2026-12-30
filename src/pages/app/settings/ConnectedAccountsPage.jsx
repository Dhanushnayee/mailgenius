import { ShieldCheck } from 'lucide-react';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { useGoogleConnection } from '@/hooks/useGoogleConnection';
import GoogleAccountCard from '@/components/integrations/GoogleAccountCard';
import { Card, CardContent, CardDescription, CardHeader, CardTitle, ErrorState } from '@/components/ui';

/**
 * Settings -> Connected Accounts page (/app/settings/connected-accounts).
 * Manages Google OAuth 2.0 account linking, identity verification, reauthorization,
 * account switching, and safe disconnection.
 */
export default function ConnectedAccountsPage({ onRedirect } = {}) {
  useDocumentTitle('Connected Accounts');

  const {
    status,
    isLoading,
    loadError,
    actionError,
    isConnecting,
    isVerifying,
    isDisconnecting,
    refreshStatus,
    connectGoogle,
    reauthorizeGoogle,
    switchGoogleAccount,
    verifyConnection,
    disconnectAccount,
    clearActionError,
  } = useGoogleConnection({
    returnTarget: 'settings',
    ...(typeof onRedirect === 'function' ? { onRedirect } : {}),
  });

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-lg font-semibold tracking-tight text-[var(--color-text-primary)]">
          Connected Accounts
        </h2>
        <p className="mt-1 text-sm text-[var(--color-text-secondary)]">
          Connect your accounts securely to use MailGenius AI integrations.
        </p>
      </div>

      {loadError ? (
        <ErrorState
          title="Unable to load connected accounts"
          description={loadError}
          onRetry={refreshStatus}
        />
      ) : (
        <GoogleAccountCard
          status={status}
          isLoading={isLoading}
          actionError={actionError}
          isConnecting={isConnecting}
          isVerifying={isVerifying}
          isDisconnecting={isDisconnecting}
          onConnect={connectGoogle}
          onReauthorize={reauthorizeGoogle}
          onSwitchAccount={switchGoogleAccount}
          onVerify={verifyConnection}
          onDisconnect={disconnectAccount}
          onDismissError={clearActionError}
        />
      )}

      <Card>
        <CardHeader>
          <div className="flex items-start gap-2.5">
            <ShieldCheck
              className="mt-0.5 h-4 w-4 shrink-0 text-[var(--color-text-secondary)]"
              strokeWidth={1.75}
              aria-hidden="true"
            />
            <div>
              <CardTitle as="h3" className="text-sm">
                Privacy &amp; Account Isolation
              </CardTitle>
              <CardDescription>
                How MailGenius AI protects your linked external accounts.
              </CardDescription>
            </div>
          </div>
        </CardHeader>
        <CardContent>
          <ul className="list-disc space-y-1.5 pl-4 text-xs leading-relaxed text-[var(--color-text-secondary)]">
            <li>
              Linking a Google account never changes your MailGenius AI login email or merges
              separate accounts.
            </li>
            <li>
              All OAuth token exchanges happen strictly on the backend, and any issued refresh
              tokens are encrypted at rest before storage.
            </li>
            <li>
              Disconnecting revokes access where supported and removes stored Google credentials
              without touching your drafts, templates, or AI history.
            </li>
          </ul>
        </CardContent>
      </Card>
    </div>
  );
}
