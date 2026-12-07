import { useParams } from 'react-router-dom';
import { Skeleton } from '@/components/ui';
import { useGmailMessage } from '@/hooks/useGmailMessage';
import { useGmailSync } from '@/hooks/useGmailSync';
import GmailAuthorizationGate from '@/components/gmail/GmailAuthorizationGate';
import GmailMessageViewer from '@/components/gmail/GmailMessageViewer';
import GmailSyncStatus from '@/components/gmail/GmailSyncStatus';

/**
 * Dedicated full-screen read-only Gmail message viewer (/app/inbox/:messageId).
 */
export default function GmailMessagePage() {
  const { messageId } = useParams();
  const sync = useGmailSync({ autoLoad: true });
  const isReady = Boolean(sync.status && sync.isAuthorized);
  const msg = useGmailMessage(messageId, { enabled: isReady && Boolean(messageId) });

  if (sync.loading && !sync.status) {
    return (
      <div className="mx-auto w-full min-w-0 max-w-4xl space-y-4" aria-busy="true">
        <Skeleton className="h-12 w-full" />
        <Skeleton className="h-80 w-full" />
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

      <div className="overflow-hidden rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)]">
        <GmailMessageViewer
          message={msg.message}
          loading={msg.loading}
          error={msg.error}
          onRetry={msg.refresh}
          showBackLink
        />
      </div>
    </div>
  );
}
