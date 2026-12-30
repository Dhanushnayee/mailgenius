import { Link } from 'react-router-dom';
import { Link2, Mail, Settings } from 'lucide-react';
import { APP_ROUTE_BY_PATH } from '@/app/navigation';
import PageContainer from '@/components/layout/PageContainer';
import PageHeader from '@/components/layout/PageHeader';
import GoogleAccountCard from '@/components/integrations/GoogleAccountCard';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { useGoogleConnection } from '@/hooks/useGoogleConnection';
import { Button, ErrorState } from '@/components/ui';
import { cn } from '@/utils/cn';

const INTEGRATION_TABS = [
  { key: 'gmail', label: 'Gmail Accounts', to: '/app/integrations/gmail', icon: Mail },
  { key: 'apps', label: 'Connected Applications', to: '/app/integrations/apps', icon: Link2 },
];

/**
 * Integrations workspace covering Gmail Accounts and Connected Applications.
 * Wired to live Phase 14 Google OAuth 2.0 connection APIs.
 */
export default function IntegrationsPage({ section = 'gmail' }) {
  const isGmail = section === 'gmail';
  const routePath = isGmail ? '/app/integrations/gmail' : '/app/integrations/apps';
  const routeMeta = APP_ROUTE_BY_PATH[routePath];
  const heading = routeMeta?.label || (isGmail ? 'Gmail Accounts' : 'Connected Applications');

  useDocumentTitle(heading);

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
    returnTarget: isGmail ? 'integrations' : 'apps',
  });

  return (
    <PageContainer size="wide">
      <div className="space-y-6">
        <PageHeader
          breadcrumbs={[{ label: 'Integrations' }, { label: heading }]}
          title={heading}
          description={
            routeMeta?.description ||
            'Connect and manage your verified Google account via OAuth 2.0.'
          }
          actions={
            <Button to="/app/settings/connected-accounts" variant="outline" size="sm" className="gap-1.5">
              <Settings className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Settings: Connected Accounts</span>
            </Button>
          }
        />

        <nav aria-label="Integrations navigation" className="overflow-x-auto">
          <div className="inline-flex items-center gap-1 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] p-1">
            {INTEGRATION_TABS.map((tab) => {
              const Icon = tab.icon;
              const active = tab.key === section;
              return (
                <Link
                  key={tab.key}
                  to={tab.to}
                  aria-current={active ? 'page' : undefined}
                  className={cn(
                    'inline-flex items-center gap-1.5 rounded-[var(--radius-sm)] px-3 py-1.5 text-xs font-medium whitespace-nowrap transition-colors',
                    active
                      ? 'bg-[var(--color-primary-soft)] text-[var(--color-primary-soft-text)]'
                      : 'text-[var(--color-text-secondary)] hover:bg-[var(--color-surface-hover)] hover:text-[var(--color-text-primary)]',
                  )}
                >
                  <Icon className="h-3.5 w-3.5 shrink-0" strokeWidth={1.75} aria-hidden="true" />
                  <span>{tab.label}</span>
                </Link>
              );
            })}
          </div>
        </nav>

        {loadError ? (
          <ErrorState
            title="Unable to load integration status"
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
      </div>
    </PageContainer>
  );
}
