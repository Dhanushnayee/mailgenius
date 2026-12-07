import { useState } from 'react';
import {
  AlertTriangle,
  ArrowLeftRight,
  CheckCircle2,
  RefreshCw,
  ShieldCheck,
  Unlink,
} from 'lucide-react';
import { formatConnectionTimestamp } from '@/constants/googleIntegration';
import {
  Avatar,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
  Divider,
  Skeleton,
} from '@/components/ui';
import GoogleConnectButton from './GoogleConnectButton';
import GoogleConnectionError from './GoogleConnectionError';
import GoogleConnectionStatus from './GoogleConnectionStatus';
import GoogleDisconnectDialog from './GoogleDisconnectDialog';
import GoogleLogo from './GoogleLogo';
import GooglePermissionDetails from './GooglePermissionDetails';
import GoogleReauthorizationDialog from './GoogleReauthorizationDialog';

/**
 * Production Google Account connection card handling loading, disconnected,
 * connected, and reauthorization-required states cleanly.
 */
export default function GoogleAccountCard({
  status,
  isLoading = false,
  actionError = null,
  isConnecting = false,
  isVerifying = false,
  isDisconnecting = false,
  onConnect,
  onReauthorize,
  onSwitchAccount,
  onVerify,
  onDisconnect,
  onDismissError,
}) {
  const [disconnectOpen, setDisconnectOpen] = useState(false);
  const [reauthOpen, setReauthOpen] = useState(false);

  if (isLoading) {
    return (
      <Card aria-busy="true" aria-label="Loading Google account connection">
        <CardHeader>
          <div className="flex items-center gap-3">
            <Skeleton className="h-10 w-10 rounded-full" />
            <div className="flex-1 space-y-2">
              <Skeleton className="h-4 w-44" />
              <Skeleton className="h-3 w-72" />
            </div>
          </div>
        </CardHeader>
        <CardContent className="space-y-3">
          <Skeleton className="h-16 w-full rounded-lg" />
          <Skeleton className="h-24 w-full rounded-lg" />
        </CardContent>
      </Card>
    );
  }

  const connectionStatus = status?.connection_status || 'disconnected';
  const hasActiveLink = Boolean(
    status?.connected ||
      (status?.google_email && connectionStatus !== 'disconnected'),
  );
  const requiresReauth = Boolean(status?.requires_reauthorization);
  const oauthConfigured = status?.oauth_configured !== false;

  const handleConfirmDisconnect = async () => {
    const ok = await onDisconnect?.();
    if (ok) {
      setDisconnectOpen(false);
    }
  };

  return (
    <>
      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-elevated)]">
                <GoogleLogo className="h-5 w-5" />
              </div>
              <div>
                <CardTitle as="h2" className="text-base">
                  Google Account
                </CardTitle>
                <CardDescription>
                  Link your verified Google identity via OAuth 2.0 to prepare for Gmail integrations.
                </CardDescription>
              </div>
            </div>
            <GoogleConnectionStatus status={connectionStatus} />
          </div>
        </CardHeader>

        <CardContent className="space-y-4">
          {!oauthConfigured && !hasActiveLink && (
            <GoogleConnectionError
              error={{
                code: 'google_oauth_not_configured',
                message:
                  'Google OAuth is not configured on this server yet. An administrator needs to configure Google OAuth credentials on the backend to enable live account linking.',
              }}
            />
          )}

          <GoogleConnectionError
            error={actionError}
            onDismiss={onDismissError}
            onRetry={requiresReauth ? onReauthorize : onConnect}
            retryLabel={requiresReauth ? 'Reconnect Google Account' : 'Try Again'}
          />

          {!hasActiveLink ? (
            <div className="space-y-4">
              <div className="flex flex-col items-start justify-between gap-4 rounded-[var(--radius-md)] border border-dashed border-[var(--color-border-strong)] bg-[var(--color-surface-subtle)] p-4 sm:flex-row sm:items-center">
                <div className="space-y-1">
                  <p className="text-sm font-semibold text-[var(--color-text-primary)]">
                    Connect your Google account
                  </p>
                  <p className="text-xs leading-relaxed text-[var(--color-text-secondary)]">
                    Sign in through Google&apos;s official consent screen to verify your identity
                    and securely link your Google account to MailGenius AI.
                  </p>
                </div>
                <GoogleConnectButton
                  onClick={onConnect}
                  loading={isConnecting}
                  disabled={!oauthConfigured}
                  label="Connect Google Account"
                  className="shrink-0"
                />
              </div>

              <GooglePermissionDetails
                scopeDetails={status?.requested_phase_scopes}
                connected={false}
              />
            </div>
          ) : (
            <div className="space-y-4">
              {requiresReauth && (
                <div
                  role="status"
                  className="flex flex-wrap items-center justify-between gap-3 rounded-[var(--radius-md)] border border-[var(--color-warning)] bg-[var(--color-warning-soft,rgba(245,158,11,0.1))] p-3.5 text-sm"
                >
                  <div className="flex items-start gap-2.5">
                    <AlertTriangle
                      className="mt-0.5 h-4 w-4 shrink-0 text-[var(--color-warning-text,var(--color-warning))]"
                      aria-hidden="true"
                    />
                    <div>
                      <p className="font-medium text-[var(--color-text-primary)]">
                        Reauthorization required
                      </p>
                      <p className="text-xs text-[var(--color-text-secondary)]">
                        Your Google authorization has expired or been revoked. Reconnect to restore
                        verified status.
                      </p>
                    </div>
                  </div>
                  <Button
                    type="button"
                    size="sm"
                    variant="primary"
                    onClick={() => setReauthOpen(true)}
                  >
                    Reconnect
                  </Button>
                </div>
              )}

              {/* Verified Google Identity Summary */}
              <div className="flex flex-wrap items-center gap-3.5 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-elevated)] p-4">
                <Avatar
                  src={status?.google_profile_picture_url || undefined}
                  name={status?.google_display_name || status?.google_email || 'Google'}
                  size="lg"
                />
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="truncate text-sm font-semibold text-[var(--color-text-primary)]">
                      {status?.google_display_name || status?.google_email}
                    </p>
                    {status?.connected && (
                      <span className="inline-flex items-center gap-1 text-xs font-medium text-[var(--color-success)]">
                        <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                        Verified
                      </span>
                    )}
                  </div>
                  <p className="truncate text-xs text-[var(--color-text-secondary)]">
                    {status?.google_email}
                  </p>
                </div>
              </div>

              {/* Connection Metadata */}
              <dl className="grid grid-cols-1 gap-3 text-xs sm:grid-cols-3">
                <div className="rounded-[var(--radius-sm)] border border-[var(--color-border)] p-3">
                  <dt className="text-[var(--color-text-muted)]">Connected Date</dt>
                  <dd className="mt-1 font-medium text-[var(--color-text-primary)]">
                    {formatConnectionTimestamp(status?.connected_at)}
                  </dd>
                </div>
                <div className="rounded-[var(--radius-sm)] border border-[var(--color-border)] p-3">
                  <dt className="text-[var(--color-text-muted)]">Last Verified</dt>
                  <dd className="mt-1 font-medium text-[var(--color-text-primary)]">
                    {formatConnectionTimestamp(status?.last_verified_at)}
                  </dd>
                </div>
                <div className="rounded-[var(--radius-sm)] border border-[var(--color-border)] p-3">
                  <dt className="text-[var(--color-text-muted)]">Gmail Mailbox Access</dt>
                  <dd className="mt-1 font-medium text-[var(--color-text-secondary)]">
                    {status?.gmail_mailbox_access_granted ? (
                      <span className="text-[var(--color-success)]">Read-Only Authorized</span>
                    ) : (
                      'Not authorized yet (Optional)'
                    )}
                  </dd>
                </div>
              </dl>

              <GooglePermissionDetails
                scopeDetails={status?.scope_details}
                connected={true}
              />
            </div>
          )}
        </CardContent>

        {hasActiveLink && (
          <>
            <Divider />
            <CardFooter className="flex flex-wrap items-center justify-between gap-2.5 pt-4">
              <div className="flex flex-wrap items-center gap-2">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={onVerify}
                  disabled={isVerifying || isConnecting || isDisconnecting}
                  className="gap-1.5"
                >
                  <RefreshCw
                    className={`h-3.5 w-3.5 ${isVerifying ? 'animate-spin' : ''}`}
                    aria-hidden="true"
                  />
                  <span>{isVerifying ? 'Verifying...' : 'Verify Connection'}</span>
                </Button>

                {requiresReauth ? (
                  <GoogleConnectButton
                    size="sm"
                    label="Reconnect"
                    onClick={() => setReauthOpen(true)}
                    loading={isConnecting}
                    disabled={isDisconnecting}
                  />
                ) : (
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={onSwitchAccount}
                    disabled={isConnecting || isDisconnecting || !oauthConfigured}
                    className="gap-1.5"
                  >
                    <ArrowLeftRight className="h-3.5 w-3.5" aria-hidden="true" />
                    <span>Switch Account</span>
                  </Button>
                )}
              </div>

              <Button
                type="button"
                variant="destructive-outline"
                size="sm"
                onClick={() => setDisconnectOpen(true)}
                disabled={isDisconnecting || isConnecting}
                className="gap-1.5"
              >
                <Unlink className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Disconnect</span>
              </Button>
            </CardFooter>
          </>
        )}

        {!hasActiveLink && (
          <CardFooter className="border-t border-[var(--color-border)] pt-3">
            <p className="inline-flex items-center gap-1.5 text-xs text-[var(--color-text-muted)]">
              <ShieldCheck className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
              <span>
                OAuth tokens are exchanged and encrypted strictly on the server—never stored in
                your browser.
              </span>
            </p>
          </CardFooter>
        )}
      </Card>

      <GoogleDisconnectDialog
        open={disconnectOpen}
        onClose={() => setDisconnectOpen(false)}
        onConfirm={handleConfirmDisconnect}
        googleEmail={status?.google_email}
        loading={isDisconnecting}
      />

      <GoogleReauthorizationDialog
        open={reauthOpen}
        onClose={() => setReauthOpen(false)}
        googleEmail={status?.google_email}
        connectionStatus={connectionStatus}
        onReauthorize={onReauthorize}
        onSwitchAccount={onSwitchAccount}
        loading={isConnecting}
      />
    </>
  );
}
