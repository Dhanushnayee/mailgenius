import { useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import EmailSearchBar from '@/components/search/EmailSearchBar';
import EmailSearchFilters from '@/components/search/EmailSearchFilters';
import EmailSearchResults from '@/components/search/EmailSearchResults';
import EmailSearchSuggestions from '@/components/search/EmailSearchSuggestions';
import TemplatePreview from '@/components/templates/TemplatePreview';
import {
  Badge,
  Button,
  Card,
  CardContent,
  EmptyState,
  ErrorState,
  Skeleton,
} from '@/components/ui';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { useEmailSearch } from '@/hooks/useEmailSearch';
import { getTemplate } from '@/services/emailTemplateService';

export default function AdvancedSearchPage() {
  useDocumentTitle('Advanced Search');
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const initialQuery = searchParams.get('q') || '';

  const {
    filters,
    updateFilters,
    resetFilters,
    submitQuery,
    results,
    counts,
    terms,
    pagination,
    suggestions,
    recentSearches,
    clearRecentSearches,
    loading,
    error,
    refresh,
  } = useEmailSearch(initialQuery ? { q: initialQuery } : {});

  const [previewTemplateObj, setPreviewTemplateObj] = useState(null);

  const handleOpenTemplatePreview = async (item) => {
    try {
      const fullTemplate = await getTemplate(item.id);
      setPreviewTemplateObj(fullTemplate);
    } catch {
      navigate(`/app/templates/${item.id}/edit`);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-[var(--color-text-primary)]">
            Advanced Email & Template Search
          </h1>
          <p className="mt-0.5 text-sm text-[var(--color-text-secondary)]">
            Search across subjects, bodies, recipients, template tags, dates, AI status, and categories.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs">
          <Badge variant="secondary">Total: {counts.total}</Badge>
          <Badge variant="default">Drafts: {counts.drafts}</Badge>
          <Badge variant="default">Templates: {counts.templates}</Badge>
        </div>
      </div>

      <Card>
        <CardContent className="space-y-4 p-4">
          <EmailSearchBar
            value={filters.q}
            onChange={(q) => updateFilters({ q })}
            onSubmit={submitQuery}
            loading={loading}
          />

          <EmailSearchSuggestions
            suggestions={suggestions}
            recentSearches={recentSearches}
            onSelect={(term) => submitQuery(term)}
            onClearRecent={clearRecentSearches}
          />

          <EmailSearchFilters
            filters={filters}
            onUpdate={updateFilters}
            onReset={resetFilters}
          />
        </CardContent>
      </Card>

      {error ? (
        <ErrorState title="Search failed" description={error} onRetry={refresh} />
      ) : loading ? (
        <div className="space-y-3">
          {Array.from({ length: 4 }).map((_, idx) => (
            <Skeleton key={idx} className="h-28 w-full rounded-xl" />
          ))}
        </div>
      ) : results.length === 0 ? (
        <EmptyState
          title="No matching emails or templates"
          description="Try broadening your keywords, clearing date ranges, or resetting active filters."
          action={
            <Button variant="outline" onClick={resetFilters}>
              Reset All Filters
            </Button>
          }
        />
      ) : (
        <>
          <EmailSearchResults
            items={results}
            terms={terms}
            onOpenDraft={(item) => navigate(`/app/email/compose?draft=${item.id}`)}
            onOpenVersions={(item) => navigate(`/app/email/drafts/${item.id}/versions`)}
            onEditTemplate={(item) => navigate(`/app/templates/${item.id}/edit`)}
            onPreviewTemplate={handleOpenTemplatePreview}
          />

          {pagination.total_pages > 1 && (
            <div className="flex items-center justify-between pt-2 text-sm text-[var(--color-text-secondary)]">
              <span>
                Page {pagination.page} of {pagination.total_pages} ({pagination.total} results)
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
        template={previewTemplateObj}
        open={Boolean(previewTemplateObj)}
        onClose={() => setPreviewTemplateObj(null)}
        mode="library"
        onApplyToNewDraft={({ template, renderedSubject, renderedBodyHtml }) => {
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
        }}
      />
    </div>
  );
}
