import { Link } from 'react-router-dom';
import { RefreshCw, Settings2, FileEdit } from 'lucide-react';
import { Button, Skeleton } from '@/components/ui';
import GmailLabelList from './GmailLabelList';

/**
 * Left Gmail folder & label navigation rail with independent scroll and quick sync link.
 */
export default function GmailSidebar({
  labelsById = {},
  userLabels = [],
  labelsLoading = false,
  syncStatus = null,
  activeLabelId = null,
  onRefreshSync = null,
  onSelectLabel = null,
  actionLoading = false,
}) {
  return (
    <aside
      aria-label="Gmail sidebar"
      className="flex h-full min-h-0 flex-col border-r border-[var(--color-border)] bg-[var(--color-surface)]"
    >
      <div className="border-b border-[var(--color-border)] p-3 space-y-2">
        <Button
          variant="outline"
          size="sm"
          className="w-full justify-center"
          disabled={actionLoading || Boolean(syncStatus?.is_syncing)}
          onClick={() => onRefreshSync?.()}
          leftIcon={
            <RefreshCw
              className={syncStatus?.is_syncing ? 'h-3.5 w-3.5 animate-spin' : 'h-3.5 w-3.5'}
            />
          }
        >
          {syncStatus?.is_syncing ? 'Syncing…' : 'Sync Now'}
        </Button>
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto p-2.5">
        {labelsLoading ? (
          <div className="space-y-2 p-2">
            <Skeleton className="h-6 w-full" />
            <Skeleton className="h-6 w-4/5" />
            <Skeleton className="h-6 w-full" />
            <Skeleton className="h-6 w-3/4" />
          </div>
        ) : (
          <GmailLabelList
            labelsById={labelsById}
            userLabels={userLabels}
            draftsCount={syncStatus?.counts?.drafts || 0}
            activeLabelId={activeLabelId}
            onSelectLabel={onSelectLabel}
          />
        )}
      </div>

      <div className="border-t border-[var(--color-border)] p-2.5 space-y-1">
        <Link
          to="/app/email/drafts"
          className="flex items-center gap-2 rounded-[var(--radius-md)] px-2.5 py-1.5 text-xs font-medium text-[var(--color-text-secondary)] hover:bg-[var(--color-surface-subtle)] hover:text-[var(--color-text-primary)]"
        >
          <FileEdit className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span>MailGenius Drafts (Editable)</span>
        </Link>
        <Link
          to="/app/inbox/sync"
          className="flex items-center gap-2 rounded-[var(--radius-md)] px-2.5 py-1.5 text-xs font-medium text-[var(--color-text-secondary)] hover:bg-[var(--color-surface-subtle)] hover:text-[var(--color-text-primary)]"
        >
          <Settings2 className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span>Synchronization Settings</span>
        </Link>
      </div>
    </aside>
  );
}
