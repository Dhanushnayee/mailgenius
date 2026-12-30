import { useState } from 'react';
import { FolderKanban, Plus } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { TEMPLATE_CATEGORY_GROUPS } from '../../constants/phase13Management';
import { useEmailTemplates } from '../../hooks/useEmailTemplates';
import { useToast } from '../../hooks/useToast';
import {
  Badge,
  Button,
  Card,
  CardContent,
  Dialog,
  EmptyState,
  ErrorState,
  Skeleton,
} from '../ui';
import TemplateCard from './TemplateCard';
import TemplateFilters from './TemplateFilters';
import TemplatePreview from './TemplatePreview';
import TemplateSearch from './TemplateSearch';

export default function TemplateLibrary({ section = 'all' }) {
  const navigate = useNavigate();
  const { showToast } = useToast();

  const initialFilters =
    section === 'saved'
      ? { is_favorite: 'true', is_archived: 'false' }
      : { is_archived: 'false' };

  const {
    filters,
    updateFilters,
    resetFilters,
    items,
    counts,
    pagination,
    categories,
    loading,
    actionId,
    error,
    refresh,
    handleToggleFavorite,
    handleToggleArchive,
    handleDuplicate,
    handleDelete,
  } = useEmailTemplates(initialFilters);

  const [previewTarget, setPreviewTarget] = useState(null);
  const [deleteTarget, setDeleteTarget] = useState(null);

  const categoryGroups = categories.length ? categories : TEMPLATE_CATEGORY_GROUPS;

  const handleApplyToCompose = ({ template, renderedSubject, renderedBodyHtml }) => {
    navigate('/app/email/compose', {
      state: {
        templateDraft: {
          templateId: template.id,
          templateName: template.name,
          subject: renderedSubject,
          bodyHtml: renderedBodyHtml,
        },
      },
    });
  };

  const confirmDelete = async () => {
    if (!deleteTarget) return;
    try {
      await handleDelete(deleteTarget.id);
      showToast({
        title: 'Template deleted',
        description: `Deleted "${deleteTarget.name}".`,
        variant: 'success',
      });
    } catch (err) {
      showToast({
        title: 'Delete failed',
        description: err?.message || 'Unable to delete template.',
        variant: 'error',
      });
    } finally {
      setDeleteTarget(null);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-[var(--color-text-primary)]">
            {section === 'saved'
              ? 'Saved & Favorite Templates'
              : section === 'categories'
                ? 'Template Categories'
                : 'Email Templates'}
          </h1>
          <p className="mt-0.5 text-sm text-[var(--color-text-secondary)]">
            Create reusable templates with dynamic {'{{variables}}'} and insert them directly into Compose.
          </p>
        </div>

        <Button
          variant="primary"
          onClick={() => navigate('/app/templates/create')}
          className="gap-1.5"
        >
          <Plus className="h-4 w-4" />
          New Template
        </Button>
      </div>

      {section === 'categories' && (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
          {categoryGroups.map((group) => (
            <Card key={group.id}>
              <CardContent className="space-y-3 p-4">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <FolderKanban className="h-4 w-4 text-[var(--color-brand-primary)]" />
                    <h2 className="text-sm font-semibold text-[var(--color-text-primary)]">
                      {group.label}
                    </h2>
                  </div>
                  <Badge variant="secondary" size="sm">
                    {group.template_count ?? 0} templates
                  </Badge>
                </div>
                <p className="text-xs text-[var(--color-text-secondary)]">{group.description}</p>
                <div className="flex flex-wrap gap-1.5">
                  {(group.categories || []).map((cat) => (
                    <button
                      key={cat.id}
                      type="button"
                      onClick={() =>
                        updateFilters({ category_group: group.id, category: cat.id })
                      }
                      className={`rounded-md border px-2 py-1 text-xs transition-colors ${
                        filters.category === cat.id
                          ? 'border-[var(--color-brand-primary)] bg-[var(--color-brand-primary)] text-white'
                          : 'border-[var(--color-border-default)] bg-[var(--color-surface-subtle)] text-[var(--color-text-secondary)] hover:border-[var(--color-brand-primary)]'
                      }`}
                    >
                      {cat.label}
                      {typeof cat.template_count === 'number' ? ` (${cat.template_count})` : ''}
                    </button>
                  ))}
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      <Card>
        <CardContent className="space-y-4 p-4">
          <div className="flex flex-wrap items-center gap-3">
            <TemplateSearch
              value={filters.q}
              onChange={(q) => updateFilters({ q })}
            />
          </div>
          <TemplateFilters
            filters={filters}
            onUpdate={updateFilters}
            onReset={resetFilters}
            counts={counts}
            hideArchiveTabs={section === 'saved'}
          />
        </CardContent>
      </Card>

      {error ? (
        <ErrorState
          title="Could not load email templates"
          description={error}
          onRetry={refresh}
        />
      ) : loading ? (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
          {Array.from({ length: 6 }).map((_, idx) => (
            <Skeleton key={idx} className="h-56 w-full rounded-xl" />
          ))}
        </div>
      ) : items.length === 0 ? (
        <EmptyState
          title="No email templates found"
          description={
            filters.q || filters.category || filters.category_group
              ? 'Try adjusting or resetting your search and category filters.'
              : 'Create your first reusable email template with dynamic variables to speed up daily writing.'
          }
          action={
            <div className="flex flex-wrap justify-center gap-2">
              {(filters.q || filters.category || filters.category_group) && (
                <Button variant="outline" onClick={resetFilters}>
                  Reset Filters
                </Button>
              )}
              <Button variant="primary" onClick={() => navigate('/app/templates/create')}>
                Create Template
              </Button>
            </div>
          }
        />
      ) : (
        <>
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
            {items.map((tpl) => (
              <TemplateCard
                key={tpl.id}
                template={tpl}
                busy={actionId === tpl.id}
                onUse={(t) => setPreviewTarget(t)}
                onPreview={(t) => setPreviewTarget(t)}
                onEdit={(t) => navigate(`/app/templates/${t.id}/edit`)}
                onDuplicate={async (t) => {
                  try {
                    await handleDuplicate(t.id);
                    showToast({
                      title: 'Template duplicated',
                      description: `Created a copy of "${t.name}".`,
                      variant: 'success',
                    });
                  } catch (err) {
                    showToast({
                      title: 'Duplicate failed',
                      description: err?.message || 'Unable to duplicate template.',
                      variant: 'error',
                    });
                  }
                }}
                onToggleFavorite={async (t) => {
                  try {
                    const updated = await handleToggleFavorite(t.id);
                    showToast({
                      title: updated.is_favorite ? 'Added to favorites' : 'Removed from favorites',
                      variant: 'success',
                    });
                  } catch (err) {
                    showToast({
                      title: 'Update failed',
                      description: err?.message || 'Unable to update favorite.',
                      variant: 'error',
                    });
                  }
                }}
                onToggleArchive={async (t) => {
                  try {
                    const updated = await handleToggleArchive(t.id);
                    showToast({
                      title: updated.is_archived ? 'Template archived' : 'Template restored',
                      variant: 'success',
                    });
                  } catch (err) {
                    showToast({
                      title: 'Update failed',
                      description: err?.message || 'Unable to update archive status.',
                      variant: 'error',
                    });
                  }
                }}
                onDelete={(t) => setDeleteTarget(t)}
              />
            ))}
          </div>

          {pagination.total_pages > 1 && (
            <div className="flex items-center justify-between pt-2 text-sm text-[var(--color-text-secondary)]">
              <span>
                Page {pagination.page} of {pagination.total_pages} ({pagination.total} templates)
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

      <TemplatePreview
        template={previewTarget}
        open={Boolean(previewTarget)}
        onClose={() => setPreviewTarget(null)}
        mode="library"
        onApplyToNewDraft={handleApplyToCompose}
      />

      <Dialog
        open={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        title="Delete Email Template"
        description={`Are you sure you want to permanently delete "${deleteTarget?.name || ''}"? Existing email drafts created from this template will not be affected.`}
        confirmLabel="Delete Template"
        intent="destructive"
        onConfirm={confirmDelete}
      />
    </div>
  );
}
