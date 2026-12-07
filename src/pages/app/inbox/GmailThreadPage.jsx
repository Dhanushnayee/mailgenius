import { useParams } from 'react-router-dom';
import { Skeleton } from '@/components/ui';
import { useGmailSync } from '@/hooks/useGmailSync';
import { useGmailThread } from '@/hooks/useGmailThread';
import GmailAuthorizationGate from '@/components/gmail/GmailAuthorizationGate';
import GmailSyncStatus from '@/components/gmail/GmailSyncStatus';
import GmailThreadView from '@/components/gmail/GmailThreadView';

/**
 * Dedicated chronological read-only Gmail conversation thread page (/app/inbox/threads/:threadId).
 */
export default function GmailThreadPage() {
  const { threadId } = useParams();
  const sync = useGmailSync({ autoLoad: true });
  const isReady = Boolean(sync.status && sync.isAuthorized);
  const threadState = useGmailThread(threadId, { enabled: isReady && Boolean(threadId) });

  if (sync.loading && !sync.status) {
    return (
      <div className="mx-auto w-full min-w-0 max-w-4xl space-y-4" aria-busy="true">
        <Skeleton className="h-12 w-full" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }

  if (sync.status && !sync.isAuthorized) {
    return (
      <div className="mx-auto w-full min-w-0 max-w-4xl">
        <GmailAuthorizationGate
          status={sync.status}
          actionLoading={sync.actionLoading}
          onConnectGoogle={sync.connectGoogle}
          onAuthorizeGmail={sync.authorizeGmail}
          onStartSync={sync.startSync}
          returnTarget="inbox"
        />
      </div>
    );
  }

  return (
    <div className="mx-auto w-full min-w-0 max-w-4xl space-y-4">
      <GmailSyncStatus
        status={sync.status}
        compact
        actionLoading={sync.actionLoading}
        onRefreshSync={sync.refreshSync}
        onPauseSync={sync.pauseSync}
        onResumeSync={sync.resumeSync}
        onReauthorize={() => sync.authorizeGmail({ returnTarget: 'inbox' })}
      />

      <GmailThreadView
        thread={threadState.thread}
        loading={threadState.loading}
        error={threadState.error}
        onRetry={threadState.refresh}
        onPageChange={threadState.setPage}
      />
    </div>
  );
}
