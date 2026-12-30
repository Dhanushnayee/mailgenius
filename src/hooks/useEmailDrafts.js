import { useCallback, useEffect, useRef, useState } from 'react';
import { emailService } from '@/services/emailService';

const DEFAULT_PAGINATION = {
  count: 0,
  page: 1,
  pageSize: 20,
  totalPages: 1,
  next: null,
  previous: null,
};

/**
 * Manages paginated, searchable, filterable local email drafts backed by PostgreSQL.
 */
export function useEmailDrafts({ initialStatus = 'all', pageSize = 20 } = {}) {
  const [drafts, setDrafts] = useState([]);
  const [pagination, setPagination] = useState({ ...DEFAULT_PAGINATION, pageSize });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const [searchQuery, setSearchQuery] = useState('');
  const [debouncedQuery, setDebouncedQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState(initialStatus);
  const [starredOnly, setStarredOnly] = useState(false);
  const [withAttachmentsOnly, setWithAttachmentsOnly] = useState(false);
  const [ordering, setOrdering] = useState('updated_desc');
  const [page, setPage] = useState(1);

  const requestSeqRef = useRef(0);

  // Debounce search query changes to avoid spamming the backend while typing
  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebouncedQuery(searchQuery.trim());
      setPage(1);
    }, 280);
    return () => window.clearTimeout(timer);
  }, [searchQuery]);

  const fetchDrafts = useCallback(async () => {
    const reqId = ++requestSeqRef.current;
    setLoading(true);
    setError('');

    try {
      const payload = await emailService.listDrafts({
        q: debouncedQuery,
        status: statusFilter,
        isStarred: starredOnly,
        hasAttachments: withAttachmentsOnly,
        ordering,
        page,
        pageSize,
      });

      if (reqId !== requestSeqRef.current) {
        return;
      }

      const data = payload?.data || {};
      const items = Array.isArray(data.items)
        ? data.items
        : Array.isArray(data.results)
          ? data.results
          : [];
      const count = Number(data.pagination?.total_items ?? data.count ?? items.length);
      const totalPages = Number(data.pagination?.total_pages ?? Math.max(1, Math.ceil(count / pageSize)));

      setDrafts(items);
      setPagination({
        count,
        page: Number(data.pagination?.page ?? page),
        pageSize: Number(data.pagination?.page_size ?? pageSize),
        totalPages,
        next: data.next ?? null,
        previous: data.previous ?? null,
      });
    } catch (err) {
      if (reqId !== requestSeqRef.current) {
        return;
      }
      setError(err?.message || 'Unable to load email drafts. Please try again.');
    } finally {
      if (reqId === requestSeqRef.current) {
        setLoading(false);
      }
    }
  }, [debouncedQuery, statusFilter, starredOnly, withAttachmentsOnly, ordering, page, pageSize]);

  useEffect(() => {
    fetchDrafts();
  }, [fetchDrafts]);

  const updateStatusFilter = useCallback((nextStatus) => {
    setStatusFilter(nextStatus);
    setPage(1);
  }, []);

  const toggleStarredOnly = useCallback(() => {
    setStarredOnly((prev) => !prev);
    setPage(1);
  }, []);

  const toggleWithAttachmentsOnly = useCallback(() => {
    setWithAttachmentsOnly((prev) => !prev);
    setPage(1);
  }, []);

  const updateOrdering = useCallback((nextOrdering) => {
    setOrdering(nextOrdering);
    setPage(1);
  }, []);

  const resetFilters = useCallback(() => {
    setSearchQuery('');
    setDebouncedQuery('');
    setStatusFilter('all');
    setStarredOnly(false);
    setWithAttachmentsOnly(false);
    setOrdering('updated_desc');
    setPage(1);
  }, []);

  const upsertDraftInList = useCallback((savedDraft) => {
    if (!savedDraft?.id) return;
    setDrafts((prev) => {
      const idx = prev.findIndex((item) => item.id === savedDraft.id);
      if (idx === -1) {
        return [savedDraft, ...prev];
      }
      const next = [...prev];
      next[idx] = savedDraft;
      return next;
    });
  }, []);

  const deleteDraftById = useCallback(async (draftId) => {
    await emailService.deleteDraft(draftId);
    setDrafts((prev) => prev.filter((item) => item.id !== draftId));
    setPagination((prev) => ({
      ...prev,
      count: Math.max(0, prev.count - 1),
    }));
  }, []);

  const toggleDraftStar = useCallback(async (draft) => {
    if (!draft?.id) return null;
    const response = await emailService.updateDraft(draft.id, {
      is_starred: !draft.is_starred,
    });
    const updated = response?.data?.draft;
    if (updated) {
      upsertDraftInList(updated);
    }
    return updated;
  }, [upsertDraftInList]);

  const hasActiveFilters = Boolean(
    searchQuery.trim() || statusFilter !== 'all' || starredOnly || withAttachmentsOnly,
  );

  return {
    drafts,
    pagination,
    loading,
    error,
    searchQuery,
    setSearchQuery,
    statusFilter,
    setStatusFilter: updateStatusFilter,
    starredOnly,
    toggleStarredOnly,
    withAttachmentsOnly,
    toggleWithAttachmentsOnly,
    ordering,
    setOrdering: updateOrdering,
    page,
    setPage,
    hasActiveFilters,
    resetFilters,
    refresh: fetchDrafts,
    upsertDraftInList,
    deleteDraftById,
    toggleDraftStar,
  };
}

export default useEmailDrafts;
