import { useEffect, useState } from 'react';
import { FileEdit, Mail } from 'lucide-react';
import { Button, Dialog, EmptyState } from '@/components/ui';
import EmailSearch from '@/components/email/EmailSearch';
import EmailFilters from '@/components/email/EmailFilters';
import DraftList from '@/components/email/DraftList';
import EmailPreview from '@/components/email/EmailPreview';
import ComposeEmail from '@/components/email/ComposeEmail';
import { useEmailDrafts } from '@/hooks/useEmailDrafts';
import { useToast } from '@/hooks/useToast';
import { cn } from '@/utils/cn';

/**
 * Responsive master-detail Email Workspace combining search, category filters,
 * paginated local drafts list, email preview pane, and inline composer.
 */
export default function EmailWorkspace({
  initialMode = 'list', // 'list' | 'compose'
  initialDraftId = null,
}) {
  const { showToast } = useToast();
  const {
    drafts,
    pagination,
    loading,
    error,
    searchQuery,
    setSearchQuery,
    statusFilter,
    setStatusFilter,
    starredOnly,
    toggleStarredOnly,
    withAttachmentsOnly,
    toggleWithAttachmentsOnly,
    ordering,
    setOrdering,
    setPage,
    hasActiveFilters,
    resetFilters,
    refresh,
    upsertDraftInList,
    deleteDraftById,
    toggleDraftStar,
  } = useEmailDrafts();

  const [selectedDraftId, setSelectedDraftId] = useState(initialDraftId);
  const [composerOpen, setComposerOpen] = useState(initialMode === 'compose');
  const [editingDraft, setEditingDraft] = useState(null);
  const [composerKey, setComposerKey] = useState('new-0');
  const [composerExpanded, setComposerExpanded] = useState(false);

  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);
  const [starringId, setStarringId] = useState(null);

  const selectedDraft = drafts.find((item) => item.id === selectedDraftId) || null;

  // Automatically select the first draft when list loads and none is selected
  useEffect(() => {
    if (!composerOpen && !selectedDraftId && drafts.length > 0) {
      setSelectedDraftId(drafts[0].id);
    }
  }, [composerOpen, selectedDraftId, drafts]);

  const handleOpenNewCompose = () => {
    setEditingDraft(null);
    setComposerKey(`new-${Date.now()}`);
    setComposerOpen(true);
    setComposerExpanded(false);
  };

  const handleEditDraft = (draft) => {
    setEditingDraft(draft);
    setSelectedDraftId(draft.id);
    setComposerKey(`edit-${draft.id}-${draft.updated_at || ''}`);
    setComposerOpen(true);
  };

  const handleSelectDraft = (draft) => {
    setSelectedDraftId(draft.id);
    setComposerOpen(false);
    setComposerExpanded(false);
  };

  const handleToggleStar = async (draft) => {
    setStarringId(draft.id);
    try {
      await toggleDraftStar(draft);
    } catch (err) {
      showToast({
        title: 'Update failed',
        description: err?.message || 'Unable to update draft star status.',
        variant: 'error',
      });
    } finally {
      setStarringId(null);
    }
  };

  const handleConfirmDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await deleteDraftById(deleteTarget.id);
      if (selectedDraftId === deleteTarget.id) {
        setSelectedDraftId(null);
      }
      setDeleteTarget(null);
      showToast({
        title: 'Draft deleted',
        description: 'The local email draft was permanently removed.',
        variant: 'info',
        duration: 2400,
      });
    } catch (err) {
      showToast({
        title: 'Delete failed',
        description: err?.message || 'Unable to delete draft.',
        variant: 'error',
      });
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div className="space-y-4">
      {/* Toolbar: Search + Compose CTA */}
      <div className="flex flex-col gap-3 rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-3.5">
        <div className="flex flex-wrap items-center gap-2.5">
          <EmailSearch value={searchQuery} onChange={setSearchQuery} />
          <Button
            type="button"
            size="sm"
            onClick={handleOpenNewCompose}
            leftIcon={<FileEdit className="h-3.5 w-3.5" strokeWidth={1.75} />}
          >
            Compose Email
          </Button>
        </div>

        <EmailFilters
          status={statusFilter}
          onStatusChange={setStatusFilter}
          starredOnly={starredOnly}
          onToggleStarred={toggleStarredOnly}
          withAttachmentsOnly={withAttachmentsOnly}
          onToggleWithAttachments={toggleWithAttachmentsOnly}
          ordering={ordering}
          onOrderingChange={setOrdering}
          hasActiveFilters={hasActiveFilters}
          onReset={resetFilters}
        />
      </div>

      {/* Main Responsive Split Grid */}
      <div
        className={cn(
          'grid gap-4',
          composerOpen && composerExpanded
            ? 'grid-cols-1'
            : 'grid-cols-1 lg:grid-cols-12',
        )}
      >
        {/* Left pane: Draft list (hidden only when composer is expanded full-width) */}
        {!(composerOpen && composerExpanded) && (
          <div className="min-w-0 lg:col-span-5 xl:col-span-4">
            <DraftList
              drafts={drafts}
              selectedDraftId={selectedDraftId}
              loading={loading}
              error={error}
              pagination={pagination}
              hasActiveFilters={hasActiveFilters}
              onSelectDraft={handleSelectDraft}
              onToggleStar={handleToggleStar}
              onPageChange={setPage}
              onRetry={refresh}
              onResetFilters={resetFilters}
              onComposeNew={handleOpenNewCompose}
            />
          </div>
        )}

        {/* Right pane: Composer or Preview */}
        <div
          className={cn(
            'min-w-0',
            composerOpen && composerExpanded
              ? 'col-span-1'
              : 'lg:col-span-7 xl:col-span-8',
          )}
        >
          {composerOpen ? (
            <ComposeEmail
              key={composerKey}
              initialDraft={editingDraft}
              expanded={composerExpanded}
              onToggleExpand={() => setComposerExpanded((prev) => !prev)}
              onDraftSaved={(saved) => {
                upsertDraftInList(saved);
                if (saved?.id) {
                  setSelectedDraftId(saved.id);
                }
              }}
              onDraftDeleted={(deletedId) => {
                if (selectedDraftId === deletedId) {
                  setSelectedDraftId(null);
                }
                refresh();
              }}
              onClose={() => {
                setComposerOpen(false);
                setComposerExpanded(false);
              }}
            />
          ) : selectedDraft ? (
            <EmailPreview
              draft={selectedDraft}
              onEdit={handleEditDraft}
              onDelete={(draft) => setDeleteTarget(draft)}
              onToggleStar={handleToggleStar}
              starring={starringId === selectedDraft.id}
            />
          ) : (
            <div className="flex min-h-[340px] items-center justify-center rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-6">
              <EmptyState
                icon={Mail}
                title="Select a draft or compose a new email"
                description="Choose any local draft on the left to inspect its formatted preview and attachments, or start writing a new email."
                action={
                  <Button
                    type="button"
                    size="sm"
                    onClick={handleOpenNewCompose}
                    leftIcon={<FileEdit className="h-3.5 w-3.5" strokeWidth={1.75} />}
                  >
                    Compose Email
                  </Button>
                }
              />
            </div>
          )}
        </div>
      </div>

      {/* Delete Draft Confirmation Dialog */}
      <Dialog
        open={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        onConfirm={handleConfirmDelete}
        title="Delete email draft?"
        description={`"${deleteTarget?.subject?.trim() || '(No subject)'}" and its attachments will be permanently removed.`}
        confirmLabel="Delete draft"
        cancelLabel="Cancel"
        intent="destructive"
        loading={deleting}
      />
    </div>
  );
}
