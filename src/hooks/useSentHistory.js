import { useCallback, useEffect, useState } from 'react';
import { gmailService } from '@/services/gmailService';

const DEFAULT_PAGINATION = {
  page: 1,
  page_size: 20,
  total_count: 0,
  total_pages: 1,
  has_next: false,
  has_previous: false,
};

const DEFAULT_SUMMARY = {
  total: 0,
  sent: 0,
  failed: 0,
  uncertain: 0,
  in_progress: 0,
};

/**
 * Manages paginated Phase 16 Sent Emails history with search, status filter,
 * date range filtering, detail selection, and read-only reconciliation refresh.
 */
export function useSentHistory({ initialAttemptId = null, pageSize = 20 } = {}) {
  const [query, setQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [page, setPage] = useState(1);

  const [items, setItems] = useState([]);
  const [pagination, setPagination] = useState({ ...DEFAULT_PAGINATION, page_size: pageSize });
  const [summary, setSummary] = useState(DEFAULT_SUMMARY);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const [selectedId, setSelectedId] = useState(initialAttemptId || null);
  const [selectedDetail, setSelectedDetail] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState('');
  const [reconcilingId, setReconcilingId] = useState(null);
  const [reconcileNotice, setReconcileNotice] = useState('');

  const loadList = useCallback(
    async ({ signal } = {}) => {
      setLoading(true);
      setError('');
      try {
        const params = {
          q: query.trim(),
          status: statusFilter,
          date_from: dateFrom,
          date_to: dateTo,
          page,
          page_size: pageSize,
        };
        const hasSearch = Boolean(query.trim());
        const data = hasSearch
          ? await gmailService.searchSentEmails(params, { signal })
          : await gmailService.listSentEmails(params, { signal });

        setItems(Array.isArray(data?.items) ? data.items : []);
        setPagination(data?.pagination || { ...DEFAULT_PAGINATION, page, page_size: pageSize });
        setSummary(data?.summary || DEFAULT_SUMMARY);
      } catch (err) {
        if (err?.code === 'ERR_CANCELED' || err?.name === 'CanceledError') return;
        setError(err?.message || 'Unable to load sent email history.');
      } finally {
        setLoading(false);
      }
    },
    [dateFrom, dateTo, page, pageSize, query, statusFilter],
  );

  useEffect(() => {
    const controller = new AbortController();
    loadList({ signal: controller.signal });
    return () => controller.abort();
  }, [loadList]);

  useEffect(() => {
    if (!selectedId) {
      setSelectedDetail(null);
      setDetailError('');
      return undefined;
    }

    const controller = new AbortController();
    setDetailLoading(true);
    setDetailError('');
    setReconcileNotice('');

    gmailService
      .getSentEmailDetail(selectedId, { signal: controller.signal })
      .then((detail) => {
        setSelectedDetail(detail);
      })
      .catch((err) => {
        if (err?.code === 'ERR_CANCELED' || err?.name === 'CanceledError') return;
        setDetailError(err?.message || 'Unable to load sent email details.');
      })
      .finally(() => {
        setDetailLoading(false);
      });

    return () => controller.abort();
  }, [selectedId]);

  const updateQuery = useCallback((next) => {
    setQuery(next);
    setPage(1);
  }, []);

  const updateStatusFilter = useCallback((next) => {
    setStatusFilter(next);
    setPage(1);
  }, []);

  const updateDateFrom = useCallback((next) => {
    setDateFrom(next);
    setPage(1);
  }, []);

  const updateDateTo = useCallback((next) => {
    setDateTo(next);
    setPage(1);
  }, []);

  const clearFilters = useCallback(() => {
    setQuery('');
    setStatusFilter('all');
    setDateFrom('');
    setDateTo('');
    setPage(1);
  }, []);

  const reconcileAttempt = useCallback(
    async (attemptId) => {
      if (!attemptId || reconcilingId) return null;
      setReconcilingId(attemptId);
      setReconcileNotice('');
      try {
        const result = await gmailService.reconcileSend(attemptId);
        if (result?.attempt) {
          setSelectedDetail((prev) => (prev?.id === attemptId ? result.attempt : prev));
          setItems((prev) =>
            prev.map((row) => (row.id === attemptId ? { ...row, ...result.attempt } : row)),
          );
          if (result.reconciled) {
            loadList();
          }
        }
        setReconcileNotice(result?.message || 'Status verification completed.');
        return result;
      } catch (err) {
        setReconcileNotice(
          err?.message || 'Unable to check status right now. No duplicate email was sent.',
        );
        return null;
      } finally {
        setReconcilingId(null);
      }
    },
    [loadList, reconcilingId],
  );

  return {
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
    refresh: loadList,
    selectedId,
    setSelectedId,
    selectedDetail,
    detailLoading,
    detailError,
    reconcilingId,
    reconcileNotice,
    reconcileAttempt,
  };
}

export default useSentHistory;
