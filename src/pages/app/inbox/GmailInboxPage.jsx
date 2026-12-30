import { useCallback, useEffect, useMemo, useState } from 'react';
import { useParams, useSearchParams } from 'react-router-dom';
import { FolderOpen, X } from 'lucide-react';
import { Badge, Button, Skeleton } from '@/components/ui';
import { useToast } from '@/hooks/useToast';
import { useGmailInbox } from '@/hooks/useGmailInbox';
import { useGmailLabels } from '@/hooks/useGmailLabels';
import { useGmailMessage } from '@/hooks/useGmailMessage';
import { useGmailSearch } from '@/hooks/useGmailSearch';
import { useGmailSync } from '@/hooks/useGmailSync';
import { GOOGLE_OAUTH_ERROR_MESSAGES } from '@/constants/googleIntegration';
import { GMAIL_CATEGORY_LABELS, GMAIL_SYSTEM_FOLDERS } from '@/constants/gmailInbox';
import GmailAuthorizationGate from '@/components/gmail/GmailAuthorizationGate';
import GmailErrorState from '@/components/gmail/GmailErrorState';
import GmailFilterPanel from '@/components/gmail/GmailFilterPanel';
import GmailMessageList from '@/components/gmail/GmailMessageList';
import GmailMessageViewer from '@/components/gmail/GmailMessageViewer';
import GmailSearchBar from '@/components/gmail/GmailSearchBar';
import GmailSidebar from '@/components/gmail/GmailSidebar';
import GmailSyncStatus from '@/components/gmail/GmailSyncStatus';

/**
 * Primary Gmail Inbox & Label Workspace (/app/inbox and /app/inbox/labels/:labelId).
 * Renders honest onboarding/authorization gates before sync, and a responsive 3-pane
 * read-only mailbox layout (Folders/Labels + Message List + Message Reading Panel) once synced.
 */
export default function GmailInboxPage() {
  const { labelId = null } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();
  const { showToast } = useToast();

  const [oauthBanner, setOauthBanner] = useState(null);
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [mobileFoldersOpen, setMobileFoldersOpen] = useState(false);
  const [selectedMessageId, setSelectedMessageId] = useState(null);

  const sync = useGmailSync({ autoLoad: true });
  const { refreshStatus } = sync;

  // Consume OAuth redirect query params cleanly once on mount
  useEffect(() => {
    const oauthStatus = searchParams.get('oauth_status');
    const oauthError = searchParams.get('oauth_error');
    if (!oauthStatus && !oauthError) return;

    if (oauthError) {
      setOauthBanner({
        tone: 'error',
        message:
          GOOGLE_OAUTH_ERROR_MESSAGES[oauthError] ||
          'Gmail authorization could not be completed. Your existing account connection was preserved.',
      });
    } else if (oauthStatus === 'gmail_authorized') {
      setOauthBanner({
        tone: 'success',
        message:
          'Read-only Gmail access granted. Choose your synchronization scope below to sync your mailbox.',
      });
    } else if (oauthStatus === 'connected') {
      setOauthBanner({
        tone: 'success',
        message: 'Google account connected. Next, authorize read-only Gmail access when ready.',
      });
    }
    refreshStatus({ silent: true });
    setSearchParams({}, { replace: true });
  }, [searchParams, setSearchParams, refreshStatus]);

  const showMailbox = Boolean(
    sync.status &&
      sync.isAuthorized &&
      (sync.initialSyncCompleted ||
        sync.uiState === 'syncing' ||
        sync.uiState === 'completed' ||
        sync.uiState === 'paused' ||
        sync.uiState === 'failed'),
  );

  const labelsState = useGmailLabels({ enabled: showMailbox });
  const inbox = useGmailInbox({ enabled: showMailbox, labelId });
  const { updateFilters } = inbox;

  const handleDebouncedQuery = useCallback(
    (q) => {
      updateFilters({ q });
    },
    [updateFilters],
  );

  const search = useGmailSearch({
    initialValue: inbox.filters.q,
    delayMs: 300,
    onDebouncedChange: handleDebouncedQuery,
  });

  // Reset selected message when label changes
  useEffect(() => {
    setSelectedMessageId(null);
  }, [labelId]);

  const messageState = useGmailMessage(selectedMessageId, {
    enabled: showMailbox && Boolean(selectedMessageId),
  });

  const activeFilterCount = useMemo(() => {
    const f = inbox.filters;
    return [
      f.sender,
      f.date_from,
      f.date_to,
      f.unread,
      f.starred,
      f.important,
      f.has_attachments,
      f.sort && f.sort !== 'newest' ? f.sort : '',
    ].filter(Boolean).length;
  }, [inbox.filters]);

  const currentFolderTitle = useMemo(() => {
    if (!labelId) return 'Gmail Inbox';
    const sys = GMAIL_SYSTEM_FOLDERS.find((f) => f.id === labelId);
    if (sys) return sys.label;
    const cat = GMAIL_CATEGORY_LABELS.find((c) => c.id === labelId);
    if (cat) return cat.label;
    return inbox.activeLabel?.name || labelsState.labelsById[labelId]?.name || labelId;
  }, [labelId, inbox.activeLabel, labelsState.labelsById]);

  const handleStartSync = async (config) => {
    try {
      await sync.startSync(config);
      showToast({ title: 'Gmail synchronization started.', variant: 'success' });
      labelsState.refresh();
      inbox.refresh();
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
      showToast({ title: 'Gmail synchronization refreshed.', variant: 'success' });
      labelsState.refresh();
      inbox.refresh();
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
      <div className="mx-auto w-full min-w-0 max-w-6xl space-y-4" aria-busy="true">
        <Skeleton className="h-12 w-full" />
        <Skeleton className="h-96 w-full" />
      </div>
    );
  }

  if (sync.error && !sync.status) {
    return (
      <div className="mx-auto w-full min-w-0 max-w-3xl">
        <GmailErrorState
          title="Unable to check Gmail status"
          error={sync.error}
          onRetry={() => sync.refreshStatus()}
        />
      </div>
    );
  }

  return (
    <div className="flex h-full min-h-0 w-full min-w-0 flex-1 flex-col gap-3">
      {oauthBanner && (
        <div
          role="status"
          className={`flex items-center justify-between gap-2 rounded-[var(--radius-md)] border px-3.5 py-2.5 text-xs ${
            oauthBanner.tone === 'error'
              ? 'border-[var(--color-error-border)] bg-[var(--color-error-soft)] text-[var(--color-error-text)]'
              : 'border-[var(--color-success-border)] bg-[var(--color-success-soft)] text-[var(--color-success-text)]'
          }`}
        >
          <span>{oauthBanner.message}</span>
          <button
            type="button"
            onClick={() => setOauthBanner(null)}
            aria-label="Dismiss notification"
            className="rounded p-1 hover:bg-black/5"
          >
            <X className="h-3.5 w-3.5" />
          </button>
        </div>
      )}

      {!showMailbox ? (
        <div className="py-4">
          <GmailAuthorizationGate
            status={sync.status}
            actionLoading={sync.actionLoading}
            onConnectGoogle={sync.connectGoogle}
            onAuthorizeGmail={sync.authorizeGmail}
            onStartSync={handleStartSync}
            returnTarget="inbox"
          />
        </div>
      ) : (
        <>
          <GmailSyncStatus
            status={sync.status}
            actionLoading={sync.actionLoading}
            onRefreshSync={handleRefreshSync}
            onPauseSync={handlePauseSync}
            onResumeSync={handleResumeSync}
            onReauthorize={() => sync.authorizeGmail({ returnTarget: 'inbox' })}
          />

          <div className="flex min-h-[560px] flex-1 overflow-hidden rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)]">
            {/* Desktop Gmail Folders/Labels Sidebar */}
            <div className="hidden w-56 shrink-0 lg:block">
              <GmailSidebar
                labelsById={labelsState.labelsById}
                userLabels={labelsState.userLabels}
                labelsLoading={labelsState.loading}
                syncStatus={sync.status}
                activeLabelId={labelId || 'INBOX'}
                onRefreshSync={handleRefreshSync}
                actionLoading={sync.actionLoading}
              />
            </div>

            {/* Mobile Folders Drawer */}
            {mobileFoldersOpen && (
              <div className="fixed inset-0 z-40 flex lg:hidden">
                <div
                  className="fixed inset-0 bg-black/40"
                  onClick={() => setMobileFoldersOpen(false)}
                  aria-hidden="true"
                />
                <div className="relative z-10 flex h-full w-64 flex-col bg-[var(--color-surface)] shadow-xl">
                  <div className="flex items-center justify-between border-b border-[var(--color-border)] px-3 py-2.5">
                    <span className="text-xs font-semibold text-[var(--color-text-primary)]">
                      Gmail Folders & Labels
                    </span>
                    <button
                      type="button"
                      onClick={() => setMobileFoldersOpen(false)}
                      aria-label="Close folders menu"
                      className="rounded p-1 text-[var(--color-text-muted)] hover:bg-[var(--color-surface-subtle)]"
                    >
                      <X className="h-4 w-4" />
                    </button>
                  </div>
                  <div className="min-h-0 flex-1">
                    <GmailSidebar
                      labelsById={labelsState.labelsById}
                      userLabels={labelsState.userLabels}
                      labelsLoading={labelsState.loading}
                      syncStatus={sync.status}
                      activeLabelId={labelId || 'INBOX'}
                      onRefreshSync={handleRefreshSync}
                      onSelectLabel={() => setMobileFoldersOpen(false)}
                      actionLoading={sync.actionLoading}
                    />
                  </div>
                </div>
              </div>
            )}

            {/* Main Content: Message List + Message Reading Panel */}
            <div className="flex min-w-0 flex-1 flex-col">
              {/* Header + Search + Filters */}
              <div className="border-b border-[var(--color-border)] p-3.5 space-y-2.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      className="lg:hidden"
                      onClick={() => setMobileFoldersOpen(true)}
                      leftIcon={<FolderOpen className="h-3.5 w-3.5" />}
                    >
                      Folders
                    </Button>
                    <h1 className="text-base font-semibold text-[var(--color-text-primary)]">
                      {currentFolderTitle}
                    </h1>
                    {labelId === 'SENT' && (
                      <Badge variant="neutral">Read-Only Synced Sent</Badge>
                    )}
                  </div>
                  <span className="text-xs text-[var(--color-text-muted)] tabular-nums">
                    {inbox.pagination.total_items || 0} synchronized
                  </span>
                </div>

                <GmailSearchBar
                  value={search.inputValue}
                  onChange={search.setInputValue}
                  onClear={search.clear}
                  filtersOpen={filtersOpen}
                  onToggleFilters={() => setFiltersOpen((v) => !v)}
                  activeFilterCount={activeFilterCount}
                />

                {filtersOpen && (
                  <GmailFilterPanel
                    filters={inbox.filters}
                    onChange={inbox.updateFilters}
                    onReset={() => {
                      search.clear();
                      inbox.resetFilters();
                    }}
                    hasActiveFilters={inbox.hasActiveFilters}
                  />
                )}
              </div>

              {/* Split List + Reading Panel */}
              <div className="grid min-h-0 flex-1 grid-cols-1 xl:grid-cols-12">
                <div className="min-h-0 overflow-hidden border-b border-[var(--color-border)] xl:col-span-5 xl:border-b-0 xl:border-r">
                  <GmailMessageList
                    items={inbox.items}
                    pagination={inbox.pagination}
                    loading={inbox.loading}
                    error={inbox.error}
                    selectedMessageId={selectedMessageId}
                    hasActiveFilters={inbox.hasActiveFilters}
                    onSelectMessage={(msg) => setSelectedMessageId(msg.id || msg.gmail_message_id)}
                    onPageChange={inbox.setPage}
                    onRetry={inbox.refresh}
                    onResetFilters={() => {
                      search.clear();
                      inbox.resetFilters();
                    }}
                  />
                </div>

                <div className="min-h-0 overflow-hidden xl:col-span-7">
                  <GmailMessageViewer
                    message={messageState.message}
                    loading={messageState.loading}
                    error={messageState.error}
                    onRetry={messageState.refresh}
                  />
                </div>
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
