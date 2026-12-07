import { useCallback, useEffect } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { ArrowLeft, FileEdit, Lock, Search } from 'lucide-react';
import { Badge, Checkbox, Input, Skeleton } from '@/components/ui';
import { useToast } from '@/hooks/useToast';
import { useGmailDrafts } from '@/hooks/useGmailDrafts';
import { useGmailSearch } from '@/hooks/useGmailSearch';
import { useGmailSync } from '@/hooks/useGmailSync';
import GmailAuthorizationGate from '@/components/gmail/GmailAuthorizationGate';
import GmailDraftList from '@/components/gmail/GmailDraftList';
import GmailMessageViewer from '@/components/gmail/GmailMessageViewer';
import GmailSyncStatus from '@/components/gmail/GmailSyncStatus';

/**
 * Read-only Synchronized Gmail Drafts view (/app/inbox/drafts).
 * Explicitly distinguished from internal editable MailGenius AI drafts (/app/email/drafts).
 */
export default function GmailDraftsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const { showToast } = useToast();
  const sync = useGmailSync({ autoLoad: true });
  const { refreshStatus } = sync;

  useEffect(() => {
    if (searchParams.get('oauth_status') || searchParams.get('oauth_error')) {
      refreshStatus({ silent: true });
      setSearchParams({}, { replace: true });
    }
  }, [searchParams, setSearchParams, refreshStatus]);

  const showDrafts = Boolean(
    sync.status &&
      sync.isAuthorized &&
      (sync.initialSyncCompleted ||
        sync.uiState === 'syncing' ||
        sync.uiState === 'completed' ||
        sync.uiState === 'paused' ||
        sync.uiState === 'failed'),
  );

  const drafts = useGmailDrafts({ enabled: showDrafts });
  const { updateQuery } = drafts;

  const handleDebouncedSearch = useCallback(
    (q) => {
      updateQuery(q);
    },
    [updateQuery],
  );

  const search = useGmailSearch({
    initialValue: drafts.query,
    delayMs: 300,
    onDebouncedChange: handleDebouncedSearch,
  });

  const handleRefreshSync = async () => {
    try {
      await sync.refreshSync();
      showToast({ title: 'Gmail drafts synchronization refreshed.', variant: 'success' });
      drafts.refresh();
    } catch (err) {
      showToast({
        title: err?.message || 'Unable to refresh Gmail synchronization.',
        variant: 'error',
      });
    }
  };

  if (sync.loading && !sync.status) {
    return (
      <div className="mx-auto w-full min-w-0 max-w-6xl space-y-4" aria-busy="true">
        <Skeleton className="h-12 w-full" />
        <Skeleton className="h-96 w-full" />
      </div>
    );
  }

  return (
    <div className="flex h-full min-h-0 w-full min-w-0 flex-1 flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <Link
              to="/app/inbox"
              className="inline-flex items-center gap-1 rounded-[var(--radius-md)] border border-[var(--color-border)] px-2.5 py-1 text-xs font-medium text-[var(--color-text-secondary)] hover:bg-[var(--color-surface-subtle)]"
            >
              <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Gmail Inbox</span>
            </Link>
            <Badge variant="neutral" icon={<Lock className="h-3 w-3" />}>
              Read-Only Gmail Drafts
            </Badge>
          </div>
          <h1 className="text-lg font-semibold text-[var(--color-text-primary)]">
            Synchronized Gmail Drafts
          </h1>
          <p className="text-xs text-[var(--color-text-secondary)]">
            These drafts are synchronized from your Gmail account in read-only mode. Creating, editing,
            or deleting Gmail drafts is not enabled in Phase 15.
          </p>
        </div>

        <Link
          to="/app/email/drafts"
          className="inline-flex items-center gap-1.5 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-1.5 text-xs font-medium text-[var(--color-primary)] hover:bg-[var(--color-surface-subtle)]"
        >
          <FileEdit className="h-3.5 w-3.5" aria-hidden="true" />
          <span>Open Editable MailGenius AI Drafts</span>
        </Link>
      </div>

      {!showDrafts ? (
        <GmailAuthorizationGate
          status={sync.status}
          actionLoading={sync.actionLoading}
          onConnectGoogle={sync.connectGoogle}
          onAuthorizeGmail={sync.authorizeGmail}
          onStartSync={sync.startSync}
          returnTarget="inbox_drafts"
        />
      ) : (
        <>
          <GmailSyncStatus
            status={sync.status}
            compact
            actionLoading={sync.actionLoading}
            onRefreshSync={handleRefreshSync}
            onPauseSync={sync.pauseSync}
            onResumeSync={sync.resumeSync}
            onReauthorize={() => sync.authorizeGmail({ returnTarget: 'inbox_drafts' })}
          />

          <div className="flex min-h-[520px] flex-1 flex-col overflow-hidden rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)]">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--color-border)] p-3.5">
              <div className="w-full max-w-md">
                <Input
                  type="search"
                  value={search.inputValue}
                  onChange={(e) => search.setInputValue(e.target.value)}
                  placeholder="Search synchronized Gmail drafts…"
                  aria-label="Search synchronized Gmail drafts"
                  leftIcon={<Search className="h-4 w-4" />}
                />
              </div>

              <Checkbox
                label="Show drafts deleted in Gmail"
                checked={drafts.includeDeleted}
                onChange={(e) => drafts.toggleIncludeDeleted(e.target.checked)}
              />
            </div>

            <div className="grid min-h-0 flex-1 grid-cols-1 xl:grid-cols-12">
              <div className="min-h-0 overflow-hidden border-b border-[var(--color-border)] xl:col-span-5 xl:border-b-0 xl:border-r">
                <GmailDraftList
                  items={drafts.items}
                  pagination={drafts.pagination}
                  loading={drafts.loading}
                  error={drafts.error}
                  selectedDraftId={drafts.selectedDraft?.id}
                  onSelectDraft={(d) => drafts.loadDraftDetail(d.id || d.gmail_draft_id)}
                  onPageChange={drafts.setPage}
                  onRetry={drafts.refresh}
                />
              </div>

              <div className="min-h-0 overflow-hidden xl:col-span-7">
                {drafts.selectedDraft ? (
                  <GmailMessageViewer
                    message={{
                      ...drafts.selectedDraft,
                      sender_name: sync.status?.gmail_email_address || 'Gmail Draft',
                      sender_email: '',
                      received_at:
                        drafts.selectedDraft.provider_updated_at ||
                        drafts.selectedDraft.last_synced_at,
                      labels: [],
                    }}
                    loading={drafts.detailLoading}
                    error={drafts.detailError}
                    compactHeader
                  />
                ) : (
                  <div className="flex h-full min-h-[260px] flex-col items-center justify-center p-6 text-center text-[var(--color-text-muted)]">
                    <p className="text-sm font-medium text-[var(--color-text-secondary)]">
                      Select a synchronized Gmail draft to inspect
                    </p>
                    <p className="mt-1 max-w-xs text-xs">
                      Gmail drafts are isolated from your internal MailGenius AI drafts so nothing is
                      overwritten.
                    </p>
                  </div>
                )}
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
