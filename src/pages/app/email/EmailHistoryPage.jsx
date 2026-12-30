import { useEffect, useState } from 'react';
import { ArrowLeft, FileEdit, Search } from 'lucide-react';
import { useNavigate, useParams } from 'react-router-dom';
import EmailSubNav from '@/components/email/EmailSubNav';
import EmailHistoryDetails from '@/components/history/EmailHistoryDetails';
import EmailHistoryFilters from '@/components/history/EmailHistoryFilters';
import EmailHistoryList from '@/components/history/EmailHistoryList';
import {
  Button,
  Card,
  CardContent,
  Dialog,
  EmptyState,
  ErrorState,
  Skeleton,
} from '@/components/ui';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { useEmailHistory } from '@/hooks/useEmailHistory';
import { useToast } from '@/hooks/useToast';
import { getEmailHistoryItem } from '@/services/emailHistoryService';

export default function EmailHistoryPage() {
  const { id: detailId } = useParams();
  useDocumentTitle(detailId ? 'Email History Details' : 'Email History');

  const navigate = useNavigate();
  const { showToast } = useToast();

  const [density, setDensity] = useState('list');
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [detailItem, setDetailItem] = useState(null);
  const [detailLoading, setDetailLoading] = useState(Boolean(detailId));
  const [detailError, setDetailError] = useState(null);

  const {
    filters,
    updateFilters,
    resetFilters,
    items,
    counts,
    pagination,
    loading,
    actionId,
    error,
    refresh,
    handleToggleFavorite,
    handleArchive,
    handleRestore,
    handleDuplicate,
    handleDelete,
  } = useEmailHistory();

  useEffect(() => {
    if (!detailId) {
      setDetailItem(null);
      setDetailLoading(false);
      setDetailError(null);
      return;
    }
    const controller = new AbortController();
    setDetailLoading(true);
    setDetailError(null);
    getEmailHistoryItem(detailId, { signal: controller.signal })
      .then((item) => setDetailItem(item))
      .catch((err) => {
        if (err?.code === 'ERR_CANCELED' || err?.name === 'CanceledError') return;
        setDetailError(err?.message || 'Unable to load history item.');
      })
      .finally(() => setDetailLoading(false));

    return () => controller.abort();
  }, [detailId]);

  const confirmDelete = async () => {
    if (!deleteTarget) return;
    const { item, permanent } = deleteTarget;
    try {
      await handleDelete(item.id, { permanent });
      showToast({
        title: permanent ? 'Draft permanently deleted' : 'Moved to Trash',
        description: permanent
          ? 'The draft and its attachments were permanently removed.'
          : 'You can restore this draft anytime from the Trash tab.',
        variant: 'info',
      });
      if (detailId === item.id) {
        navigate('/app/email/history');
      }
    } catch (err) {
      showToast({
        title: 'Delete failed',
        description: err?.message || 'Unable to delete draft.',
        variant: 'error',
      });
    } finally {
      setDeleteTarget(null);
    }
  };

  if (detailId) {
    return (
      <div className="space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => navigate('/app/email/history')}
              className="mb-1.5 -ml-2 gap-1.5"
            >
              <ArrowLeft className="h-4 w-4" />
              Back to Email History
            </Button>
            <h1 className="text-2xl font-bold tracking-tight text-[var(--color-text-primary)]">
              Email History Details
            </h1>
          </div>
        </div>

        <EmailSubNav activeSection="history" />

        {detailLoading ? (
          <Skeleton className="h-80 w-full rounded-xl" />
        ) : detailError ? (
          <ErrorState
            title="Could not load history item"
            description={detailError}
            onRetry={() => navigate('/app/email/history')}
            retryLabel="Back to History"
          />
        ) : (
          <EmailHistoryDetails
            item={detailItem}
            onOpenCompose={(it) => navigate(`/app/email/compose?draft=${it.id}`)}
            onViewVersions={(it) => navigate(`/app/email/drafts/${it.id}/versions`)}
            onDuplicate={async (it) => {
              try {
                const clone = await handleDuplicate(it.id);
                showToast({
                  title: 'Draft duplicated',
                  description: 'Opening the duplicated draft in Compose.',
                  variant: 'success',
                });
                if (clone?.id) navigate(`/app/email/compose?draft=${clone.id}`);
              } catch (err) {
                showToast({
                  title: 'Duplicate failed',
                  description: err?.message || 'Unable to duplicate draft.',
                  variant: 'error',
                });
              }
            }}
          />
        )}
      </div>
    );
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-[var(--color-text-primary)]">
            Email History
          </h1>
          <p className="mt-0.5 text-sm text-[var(--color-text-secondary)]">
            Review saved drafts, AI-assisted emails, favorites, archived items, and recoverable Trash.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => navigate('/app/search')}
            className="gap-1.5"
          >
            <Search className="h-3.5 w-3.5" />
            Advanced Search
          </Button>
          <Button
            variant="primary"
            size="sm"
            onClick={() => navigate('/app/email/compose')}
            className="gap-1.5"
          >
            <FileEdit className="h-3.5 w-3.5" />
            New Draft
          </Button>
        </div>
      </div>

      <EmailSubNav activeSection="history" />

      <Card>
        <CardContent className="p-4">
          <EmailHistoryFilters
            filters={filters}
            counts={counts}
            density={density}
            onDensityChange={setDensity}
            onUpdate={updateFilters}
            onReset={resetFilters}
          />
        </CardContent>
      </Card>

      {error ? (
        <ErrorState
          title="Could not load email history"
          description={error}
          onRetry={refresh}
        />
      ) : loading ? (
        <div className="space-y-3">
          {Array.from({ length: 4 }).map((_, idx) => (
            <Skeleton key={idx} className="h-24 w-full rounded-xl" />
          ))}
        </div>
      ) : items.length === 0 ? (
        <EmptyState
          title="No email history items found"
          description={
            filters.q || filters.source_type
              ? 'No items matched your active filters.'
              : 'Drafts you compose, save, or generate with AI will appear here for easy organization.'
          }
          action={
            <div className="flex flex-wrap justify-center gap-2">
              {(filters.q || filters.source_type) && (
                <Button variant="outline" onClick={resetFilters}>
                  Reset Filters
                </Button>
              )}
              <Button variant="primary" onClick={() => navigate('/app/email/compose')}>
                Compose Email
              </Button>
            </div>
          }
        />
      ) : (
        <>
          <EmailHistoryList
            items={items}
            density={density}
            actionId={actionId}
            onSelectDetail={(item) => navigate(`/app/history/${item.id}`)}
            onOpenCompose={(item) => navigate(`/app/email/compose?draft=${item.id}`)}
            onViewVersions={(item) => navigate(`/app/email/drafts/${item.id}/versions`)}
            onToggleFavorite={async (item) => {
              try {
                const updated = await handleToggleFavorite(item.id);
                showToast({
                  title: updated.is_favorite ? 'Added to favorites' : 'Removed from favorites',
                  variant: 'success',
                });
              } catch (err) {
                showToast({
                  title: 'Action failed',
                  description: err?.message || 'Unable to update favorite.',
                  variant: 'error',
                });
              }
            }}
            onDuplicate={async (item) => {
              try {
                const clone = await handleDuplicate(item.id);
                showToast({
                  title: 'Draft duplicated',
                  description: `Created "${clone?.subject || 'Copy'}".`,
                  variant: 'success',
                });
              } catch (err) {
                showToast({
                  title: 'Duplicate failed',
                  description: err?.message || 'Unable to duplicate draft.',
                  variant: 'error',
                });
              }
            }}
            onArchive={async (item) => {
              try {
                await handleArchive(item.id, true);
                showToast({ title: 'Draft archived', variant: 'success' });
              } catch (err) {
                showToast({
                  title: 'Archive failed',
                  description: err?.message || 'Unable to archive draft.',
                  variant: 'error',
                });
              }
            }}
            onRestore={async (item) => {
              try {
                await handleRestore(item.id);
                showToast({ title: 'Draft restored to active drafts', variant: 'success' });
              } catch (err) {
                showToast({
                  title: 'Restore failed',
                  description: err?.message || 'Unable to restore draft.',
                  variant: 'error',
                });
              }
            }}
            onDelete={(item, opts) => setDeleteTarget({ item, permanent: Boolean(opts?.permanent) })}
            onSearchRelated={(item) =>
              navigate(`/app/search?q=${encodeURIComponent(item.subject || '')}`)
            }
          />

          {pagination.total_pages > 1 && (
            <div className="flex items-center justify-between pt-2 text-sm text-[var(--color-text-secondary)]">
              <span>
                Page {pagination.page} of {pagination.total_pages} ({pagination.total} items)
              </span>
              <div className="flex gap-2">
                <Button
                  size="sm"
                  variant="outline"
                  disabled={!pagination.has_previous}
                  onClick={() => updateFilters({ page: pagination.page - 1 })}
                >
                  Previous
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  disabled={!pagination.has_next}
                  onClick={() => updateFilters({ page: pagination.page + 1 })}
                >
                  Next
                </Button>
              </div>
            </div>
          )}
        </>
      )}

      <Dialog
        open={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        title={deleteTarget?.permanent ? 'Permanently delete draft?' : 'Move draft to Trash?'}
        description={
          deleteTarget?.permanent
            ? `This will permanently delete "${deleteTarget?.item?.subject || '(No subject)'}" and its attachments. This cannot be undone.`
            : `"${deleteTarget?.item?.subject || '(No subject)'}" will be moved to Trash where you can restore it later.`
        }
        confirmLabel={deleteTarget?.permanent ? 'Delete Permanently' : 'Move to Trash'}
        intent="destructive"
        onConfirm={confirmDelete}
      />
    </div>
  );
}
