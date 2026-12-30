import { useEffect } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { ArrowLeft } from 'lucide-react';
import { Skeleton } from '@/components/ui';
import { useToast } from '@/hooks/useToast';
import { useGmailLabels } from '@/hooks/useGmailLabels';
import { useGmailSync } from '@/hooks/useGmailSync';
import GmailAuthorizationGate from '@/components/gmail/GmailAuthorizationGate';
import GmailErrorState from '@/components/gmail/GmailErrorState';
import GmailSyncSettings from '@/components/gmail/GmailSyncSettings';

/**
 * Gmail Synchronization Settings, Scope Controls, and Run History (/app/inbox/sync).
 */
export default function GmailSyncPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const { showToast } = useToast();
  const sync = useGmailSync({ autoLoad: true, loadHistory: true });
  const { refreshStatus, refreshHistory } = sync;

  useEffect(() => {
    if (searchParams.get('oauth_status') || searchParams.get('oauth_error')) {
      refreshStatus({ silent: true });
      refreshHistory();
      setSearchParams({}, { replace: true });
    }
  }, [searchParams, setSearchParams, refreshStatus, refreshHistory]);

  const labelsState = useGmailLabels({
    enabled: Boolean(sync.status && sync.isAuthorized),
  });

  const handleStartSync = async (config) => {
    try {
      await sync.startSync(config);
      showToast({ title: 'Gmail synchronization started.', variant: 'success' });
      labelsState.refresh();
    } catch (err) {
      showToast({
        title: err?.message || 'Unable to start Gmail synchronization.',
        variant: 'error',
      });
    }
  };

  const handleRefreshSync = async () => {
    try {
      await sync.refreshSync();
      showToast({ title: 'Incremental Gmail sync triggered.', variant: 'success' });
    } catch (err) {
      showToast({
        title: err?.message || 'Unable to refresh Gmail synchronization.',
        variant: 'error',
      });
    }
  };

  const handlePauseSync = async () => {
    try {
      await sync.pauseSync();
      showToast({ title: 'Automatic Gmail synchronization paused.', variant: 'info' });
    } catch (err) {
      showToast({
        title: err?.message || 'Unable to pause Gmail synchronization.',
        variant: 'error',
      });
    }
  };

  const handleResumeSync = async () => {
    try {
      await sync.resumeSync();
      showToast({ title: 'Automatic Gmail synchronization resumed.', variant: 'success' });
    } catch (err) {
      showToast({
        title: err?.message || 'Unable to resume Gmail synchronization.',
        variant: 'error',
      });
    }
  };

  if (sync.loading && !sync.status) {
    return (
      <div className="mx-auto w-full min-w-0 max-w-4xl space-y-4" aria-busy="true">
        <Skeleton className="h-10 w-64" />
        <Skeleton className="h-48 w-full" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }

  if (sync.error && !sync.status) {
    return (
      <div className="mx-auto w-full min-w-0 max-w-3xl">
        <GmailErrorState
          title="Unable to load Gmail synchronization settings"
          error={sync.error}
          onRetry={() => sync.refreshStatus()}
        />
      </div>
    );
  }

  return (
    <div className="mx-auto w-full min-w-0 max-w-4xl space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="space-y-1">
          <Link
            to="/app/inbox"
            className="inline-flex items-center gap-1 rounded-[var(--radius-md)] border border-[var(--color-border)] px-2.5 py-1 text-xs font-medium text-[var(--color-text-secondary)] hover:bg-[var(--color-surface-subtle)]"
          >
            <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Back to Gmail Inbox</span>
          </Link>
          <h1 className="text-xl font-semibold text-[var(--color-text-primary)]">
            Gmail Synchronization & Privacy Settings
          </h1>
        </div>
      </div>

      {!sync.isAuthorized ? (
        <GmailAuthorizationGate
          status={sync.status}
          actionLoading={sync.actionLoading}
          onConnectGoogle={sync.connectGoogle}
          onAuthorizeGmail={sync.authorizeGmail}
          onStartSync={handleStartSync}
          returnTarget="inbox_sync"
        />
      ) : (
        <GmailSyncSettings
          status={sync.status}
          history={sync.history}
          labels={labelsState.labels}
          actionLoading={sync.actionLoading}
          onStartSync={handleStartSync}
          onRefreshSync={handleRefreshSync}
          onPauseSync={handlePauseSync}
          onResumeSync={handleResumeSync}
        />
      )}
    </div>
  );
}
