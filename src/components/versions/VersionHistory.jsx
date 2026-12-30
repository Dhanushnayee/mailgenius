import { useState } from 'react';
import { BookmarkPlus, GitCompare, History } from 'lucide-react';
import { useEmailVersions } from '../../hooks/useEmailVersions';
import { useToast } from '../../hooks/useToast';
import { Button, EmptyState, ErrorState, Skeleton, Spinner } from '../ui';
import CreateCheckpointDialog from './CreateCheckpointDialog';
import VersionCard from './VersionCard';
import VersionComparison from './VersionComparison';
import VersionRestoreDialog from './VersionRestoreDialog';

export default function VersionHistory({
  draftId,
  onVersionRestored,
  compact = false,
}) {
  const { showToast } = useToast();
  const {
    draftMeta,
    versions,
    comparison,
    loading,
    comparing,
    mutating,
    error,
    compareError,
    refresh,
    runComparison,
    handleCreateCheckpoint,
    handleRestoreVersion,
    handleDeleteVersion,
  } = useEmailVersions(draftId);

  const [selectedPair, setSelectedPair] = useState([]);
  const [restoreTarget, setRestoreTarget] = useState(null);
  const [checkpointOpen, setCheckpointOpen] = useState(false);

  const handleToggleSelect = (version) => {
    setSelectedPair((prev) => {
      if (prev.some((v) => v.id === version.id)) {
        return prev.filter((v) => v.id !== version.id);
      }
      if (prev.length >= 2) {
        return [prev[1], version];
      }
      return [...prev, version];
    });
  };

  const handleCompareSelected = async () => {
    if (selectedPair.length !== 2) return;
    const sorted = [...selectedPair].sort((a, b) => a.version_number - b.version_number);
    await runComparison({ fromVersionId: sorted[0].id, toVersionId: sorted[1].id });
  };

  const handleConfirmRestore = async (version) => {
    try {
      const res = await handleRestoreVersion(version.id);
      showToast({
        title: `Restored Version ${version.version_number}`,
        description: `Saved as Version ${res?.version?.version_number || ''}.`,
        variant: 'success',
      });
      setRestoreTarget(null);
      onVersionRestored?.(res);
    } catch (err) {
      showToast({
        title: 'Restore failed',
        description: err?.message || 'Unable to restore version.',
        variant: 'error',
      });
    }
  };

  if (!draftId) {
    return (
      <EmptyState
        title="Save this draft first to track versions"
        description="Once a draft is saved, you can create checkpoints, compare revisions visually, and restore any prior version."
      />
    );
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <History className="h-5 w-5 text-[var(--color-brand-primary)]" />
            <h2 className={compact ? 'text-lg font-semibold' : 'text-xl font-bold'}>
              Draft Version History
            </h2>
          </div>
          {draftMeta && (
            <p className="mt-0.5 text-xs text-[var(--color-text-secondary)]">
              Draft: {draftMeta.subject || '(No subject)'} · {versions.length} saved{' '}
              {versions.length === 1 ? 'version' : 'versions'}
            </p>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {selectedPair.length === 2 && (
            <Button
              size="sm"
              variant="outline"
              disabled={comparing}
              onClick={handleCompareSelected}
              className="gap-1.5"
            >
              <GitCompare className="h-4 w-4" />
              Compare Selected (v{selectedPair[0].version_number} vs v
              {selectedPair[1].version_number})
            </Button>
          )}
          <Button
            size="sm"
            variant="primary"
            disabled={mutating}
            onClick={() => setCheckpointOpen(true)}
            className="gap-1.5"
          >
            <BookmarkPlus className="h-4 w-4" />
            Save Checkpoint
          </Button>
        </div>
      </div>

      {comparing && (
        <div className="flex items-center gap-2 rounded-lg border border-[var(--color-border-subtle)] bg-[var(--color-surface-subtle)] p-3 text-xs text-[var(--color-text-secondary)]">
          <Spinner size="sm" />
          Computing visual diff...
        </div>
      )}

      {compareError && (
        <div
          role="alert"
          className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-300"
        >
          {compareError}
        </div>
      )}

      {comparison && <VersionComparison data={comparison} />}

      {error ? (
        <ErrorState
          title="Could not load version history"
          description={error}
          onRetry={refresh}
        />
      ) : loading ? (
        <div className="space-y-3">
          <Skeleton className="h-28 w-full rounded-xl" />
          <Skeleton className="h-28 w-full rounded-xl" />
        </div>
      ) : versions.length === 0 ? (
        <EmptyState
          title="No saved checkpoints yet"
          description="Save a checkpoint now to preserve this draft revision before making major edits or applying templates."
          action={
            <Button variant="primary" onClick={() => setCheckpointOpen(true)}>
              Save First Checkpoint
            </Button>
          }
        />
      ) : (
        <div className="space-y-3">
          {versions.map((v, idx) => (
            <VersionCard
              key={v.id}
              version={v}
              isLatest={idx === 0}
              selectedForCompare={selectedPair.some((item) => item.id === v.id)}
              disabled={mutating || comparing}
              onCompareWithCurrent={(target) =>
                runComparison({ fromVersionId: target.id, toVersionId: 'current' })
              }
              onSelectForCompare={handleToggleSelect}
              onRestore={(target) => setRestoreTarget(target)}
              onDelete={async (target) => {
                try {
                  await handleDeleteVersion(target.id);
                  showToast({
                    title: `Deleted Version ${target.version_number}`,
                    variant: 'success',
                  });
                } catch (err) {
                  showToast({
                    title: 'Delete failed',
                    description: err?.message || 'Unable to delete version.',
                    variant: 'error',
                  });
                }
              }}
            />
          ))}
        </div>
      )}

      <CreateCheckpointDialog
        open={checkpointOpen}
        loading={mutating}
        onClose={() => setCheckpointOpen(false)}
        onSubmit={async (note) => {
          await handleCreateCheckpoint(note);
          showToast({
            title: 'Version checkpoint saved',
            variant: 'success',
          });
        }}
      />

      <VersionRestoreDialog
        version={restoreTarget}
        open={Boolean(restoreTarget)}
        loading={mutating}
        onClose={() => setRestoreTarget(null)}
        onConfirm={handleConfirmRestore}
      />
    </div>
  );
}
