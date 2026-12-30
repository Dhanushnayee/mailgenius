import { useEffect } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import {
  ChevronLeft,
  ChevronRight,
  PenSquare,
  RefreshCw,
  Search,
  Send,
  X,
} from 'lucide-react';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { useSentHistory } from '@/hooks/useSentHistory';
import PageHeader from '@/components/layout/PageHeader';
import EmailSubNav from '@/components/email/EmailSubNav';
import SentEmailList from '@/components/gmail/SentEmailList';
import SentEmailDetails from '@/components/gmail/SentEmailDetails';
import { Button, EmptyState, ErrorState, Skeleton } from '@/components/ui';
import { HONEST_DELIVERY_NOTE } from '@/constants/gmailSend';

/**
 * Sent Emails & Gmail Delivery Attempts history workspace (/app/email/sent and /app/email/sent/:attemptId).
 *
 * Strictly uses honest Gmail submission statuses ("Accepted by Gmail", "Send Failed",
 * "Outcome Uncertain", "Pending Confirmation") — never false "Delivered", "Opened", or "Read" claims.
 */
export default function SentEmailsPage() {
  useDocumentTitle('Sent Emails');
  const navigate = useNavigate();
  const { attemptId } = useParams();

  const {
    items,
    pagination,
    summary,
    loading,
    error,
    query,
    statusFilter,
    dateFrom,
    dateTo,
    page,
    setPage,
    updateQuery,
    updateStatusFilter,
    updateDateFrom,
    updateDateTo,
    clearFilters,
    refresh,
    selectedId,
    setSelectedId,
    selectedDetail,
    detailLoading,
    detailError,
    reconcilingId,
    reconcileNotice,
    reconcileAttempt,
  } = useSentHistory({ initialAttemptId: attemptId || null });

  useEffect(() => {
    if (attemptId && attemptId !== selectedId) {
      setSelectedId(attemptId);
    }
  }, [attemptId, selectedId, setSelectedId]);

  const handleSelectAttempt = (id) => {
    setSelectedId(id);
    navigate(`/app/email/sent/${id}`, { replace: true });
  };

  const hasActiveFilters = Boolean(
    query.trim() || (statusFilter && statusFilter !== 'all') || dateFrom || dateTo,
  );

  return (
    <div className="space-y-5">
      <PageHeader
        title="Sent Emails"
        description="Track Gmail send attempts, confirmed Gmail acceptance records, and safe status checks for uncertain outcomes."
        breadcrumbs={[{ label: 'Email Workspace' }, { label: 'Sent Emails' }]}
        actions={
          <div className="flex items-center gap-2">
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => refresh()}
              disabled={loading}
              leftIcon={<RefreshCw className="h-3.5 w-3.5" strokeWidth={1.75} />}
            >
              Refresh
            </Button>
            <Button
              to="/app/email/compose"
              variant="primary"
              size="sm"
              leftIcon={<PenSquare className="h-3.5 w-3.5" strokeWidth={1.75} />}
            >
              Compose Email
            </Button>
          </div>
        }
      />

      <EmailSubNav activeSection="sent" />

      {/* Compact honest summary strip */}
      <section
        aria-label="Sent history summary"
        className="grid grid-cols-2 gap-3 sm:grid-cols-4"
      >
        <div className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-4 py-3">
          <p className="text-xs text-[var(--color-text-muted)]">Total Attempts</p>
          <p className="mt-1 text-xl font-semibold tabular-nums text-[var(--color-text-primary)]">
            {summary?.total ?? 0}
          </p>
        </div>
        <div className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-4 py-3">
          <p className="text-xs text-[var(--color-text-muted)]">Accepted by Gmail</p>
          <p className="mt-1 text-xl font-semibold tabular-nums text-[var(--color-success-text)]">
            {summary?.sent ?? 0}
          </p>
        </div>
        <div className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-4 py-3">
          <p className="text-xs text-[var(--color-text-muted)]">Failed</p>
          <p className="mt-1 text-xl font-semibold tabular-nums text-[var(--color-error-text)]">
            {summary?.failed ?? 0}
          </p>
        </div>
        <div className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-4 py-3">
          <p className="text-xs text-[var(--color-text-muted)]">Uncertain</p>
          <p className="mt-1 text-xl font-semibold tabular-nums text-amber-700">
            {summary?.uncertain ?? 0}
          </p>
        </div>
      </section>

      {/* Search & Filters */}
      <div className="flex flex-wrap items-end gap-3 rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-4">
        <div className="min-w-[220px] flex-1">
          <label
            htmlFor="sent-search-input"
            className="mb-1 block text-xs font-medium text-[var(--color-text-secondary)]"
          >
            Search
          </label>
          <div className="relative">
            <Search
              className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[var(--color-text-muted)]"
              aria-hidden="true"
            />
            <input
              id="sent-search-input"
              type="search"
              value={query}
              onChange={(e) => updateQuery(e.target.value)}
              placeholder="Subject, recipient, or Gmail message ID"
              className="h-9 w-full rounded-[var(--radius-sm)] border border-[var(--color-border)] bg-[var(--color-surface)] pl-8 pr-3 text-sm text-[var(--color-text-primary)] placeholder:text-[var(--color-text-muted)] focus:border-[var(--color-primary)] focus:outline-none"
            />
          </div>
        </div>

        <div className="w-44">
          <label
            htmlFor="sent-status-filter"
            className="mb-1 block text-xs font-medium text-[var(--color-text-secondary)]"
          >
            Status
          </label>
          <select
            id="sent-status-filter"
            value={statusFilter}
            onChange={(e) => updateStatusFilter(e.target.value)}
            className="h-9 w-full rounded-[var(--radius-sm)] border border-[var(--color-border)] bg-[var(--color-surface)] px-2.5 text-sm text-[var(--color-text-primary)] focus:border-[var(--color-primary)] focus:outline-none"
          >
            <option value="all">All statuses</option>
            <option value="sent">Accepted by Gmail</option>
            <option value="failed">Send Failed</option>
            <option value="unknown">Outcome Uncertain</option>
            <option value="pending_confirmation">Pending Confirmation</option>
            <option value="sending">Sending</option>
          </select>
        </div>

        <div>
          <label
            htmlFor="sent-date-from"
            className="mb-1 block text-xs font-medium text-[var(--color-text-secondary)]"
          >
            From date
          </label>
          <input
            id="sent-date-from"
            type="date"
            value={dateFrom}
            onChange={(e) => updateDateFrom(e.target.value)}
            className="h-9 rounded-[var(--radius-sm)] border border-[var(--color-border)] bg-[var(--color-surface)] px-2.5 text-sm text-[var(--color-text-primary)] focus:border-[var(--color-primary)] focus:outline-none"
          />
        </div>

        <div>
          <label
            htmlFor="sent-date-to"
            className="mb-1 block text-xs font-medium text-[var(--color-text-secondary)]"
          >
            To date
          </label>
          <input
            id="sent-date-to"
            type="date"
            value={dateTo}
            onChange={(e) => updateDateTo(e.target.value)}
            className="h-9 rounded-[var(--radius-sm)] border border-[var(--color-border)] bg-[var(--color-surface)] px-2.5 text-sm text-[var(--color-text-primary)] focus:border-[var(--color-primary)] focus:outline-none"
          />
        </div>

        {hasActiveFilters && (
          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={clearFilters}
            leftIcon={<X className="h-3.5 w-3.5" strokeWidth={1.75} />}
          >
            Clear Filters
          </Button>
        )}
      </div>

      {/* Main two-pane list & detail workspace */}
      <div className="grid gap-4 lg:grid-cols-12">
        {/* Left pane: paginated list */}
        <div className="flex flex-col overflow-hidden rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] lg:col-span-5">
          {loading ? (
            <div className="space-y-3 p-4" data-testid="sent-list-loading">
              <Skeleton className="h-16 w-full" />
              <Skeleton className="h-16 w-full" />
              <Skeleton className="h-16 w-full" />
            </div>
          ) : error ? (
            <div className="p-5">
              <ErrorState
                title="Could not load sent emails"
                description={error}
                onRetry={() => refresh()}
              />
            </div>
          ) : items.length === 0 ? (
            <div className="p-6">
              <EmptyState
                icon={Send}
                title={hasActiveFilters ? 'No matching sent emails' : 'No sent emails yet'}
                description={
                  hasActiveFilters
                    ? 'Try adjusting or clearing your search and date filters.'
                    : 'Emails you confirm and send through your connected Gmail account will appear here.'
                }
                action={
                  hasActiveFilters ? (
                    <Button type="button" size="sm" variant="outline" onClick={clearFilters}>
                      Clear Filters
                    </Button>
                  ) : (
                    <Button to="/app/email/compose" size="sm" variant="primary">
                      Compose Email
                    </Button>
                  )
                }
              />
            </div>
          ) : (
            <>
              <div className="flex-1 overflow-y-auto">
                <SentEmailList
                  items={items}
                  selectedId={selectedId}
                  onSelect={handleSelectAttempt}
                />
              </div>

              {pagination.total_pages > 1 && (
                <div className="flex items-center justify-between border-t border-[var(--color-border)] bg-[var(--color-surface-subtle)] px-4 py-2.5 text-xs text-[var(--color-text-secondary)]">
                  <span className="tabular-nums">
                    Page {pagination.page || page} of {pagination.total_pages} (
                    {pagination.total_count} total)
                  </span>
                  <div className="flex items-center gap-1.5">
                    <Button
                      type="button"
                      size="xs"
                      variant="outline"
                      disabled={!pagination.has_previous}
                      onClick={() => setPage((p) => Math.max(1, p - 1))}
                      leftIcon={<ChevronLeft className="h-3.5 w-3.5" />}
                    >
                      Previous
                    </Button>
                    <Button
                      type="button"
                      size="xs"
                      variant="outline"
                      disabled={!pagination.has_next}
                      onClick={() => setPage((p) => p + 1)}
                      rightIcon={<ChevronRight className="h-3.5 w-3.5" />}
                    >
                      Next
                    </Button>
                  </div>
                </div>
              )}
            </>
          )}
        </div>

        {/* Right pane: detail metadata */}
        <div className="overflow-hidden rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] lg:col-span-7">
          {!selectedId ? (
            <div className="flex min-h-[320px] items-center justify-center p-8 text-center">
              <EmptyState
                icon={Send}
                title="Select a sent email"
                description="Choose a send record from the list to inspect Gmail acceptance IDs, recipients, sender-only BCC, attachment metadata, or check an uncertain status."
              />
            </div>
          ) : detailLoading ? (
            <div className="space-y-3 p-5">
              <Skeleton className="h-6 w-36" />
              <Skeleton className="h-7 w-3/4" />
              <Skeleton className="h-24 w-full" />
              <Skeleton className="h-32 w-full" />
            </div>
          ) : detailError ? (
            <div className="p-5">
              <ErrorState
                title="Could not load details"
                description={detailError}
                onRetry={() => setSelectedId(selectedId)}
              />
            </div>
          ) : (
            <SentEmailDetails
              attempt={selectedDetail}
              reconciling={reconcilingId === selectedDetail?.id}
              reconcileNotice={reconcileNotice}
              onReconcile={reconcileAttempt}
            />
          )}
        </div>
      </div>

      <p className="text-[11px] text-[var(--color-text-muted)]">{HONEST_DELIVERY_NOTE}</p>
    </div>
  );
}
