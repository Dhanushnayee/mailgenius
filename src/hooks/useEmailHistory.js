import { useCallback, useEffect, useState } from 'react';
import {
  archiveEmailHistoryItem,
  deleteEmailHistoryItem,
  duplicateEmailHistoryItem,
  listEmailHistory,
  restoreEmailHistoryItem,
  toggleEmailHistoryFavorite,
} from '../services/emailHistoryService';

const DEFAULT_HISTORY_FILTERS = {
  view: 'all',
  q: '',
  status: '',
  source_type: '',
  ai_generated: '',
  created_from: '',
  created_to: '',
  sort: 'recently_modified',
  page: 1,
  page_size: 20,
};

export function useEmailHistory(initialFilters = {}) {
  const [filters, setFilters] = useState({ ...DEFAULT_HISTORY_FILTERS, ...initialFilters });
  const [items, setItems] = useState([]);
  const [counts, setCounts] = useState({
    all: 0,
    favorites: 0,
    ai_generated: 0,
    archived: 0,
    trash: 0,
  });
  const [pagination, setPagination] = useState({
    page: 1,
    page_size: 20,
    total: 0,
    total_pages: 1,
    has_next: false,
    has_previous: false,
  });
  const [loading, setLoading] = useState(true);
  const [actionId, setActionId] = useState(null);
  const [error, setError] = useState(null);

  const fetchHistory = useCallback(async (activeFilters, signal) => {
    setLoading(true);
    setError(null);
    try {
      const params = {};
      for (const [key, val] of Object.entries(activeFilters)) {
        if (val !== undefined && val !== null && val !== '') {
          params[key] = val;
        }
      }
      const data = await listEmailHistory(params, { signal });
      setItems(data?.items || []);
      setCounts(
        data?.counts || { all: 0, favorites: 0, ai_generated: 0, archived: 0, trash: 0 }
      );
      setPagination(
        data?.pagination || {
          page: 1,
          page_size: 20,
          total: 0,
          total_pages: 1,
          has_next: false,
          has_previous: false,
        }
      );
    } catch (err) {
      if (err?.code === 'ERR_CANCELED' || err?.name === 'CanceledError') return;
      setError(err?.message || 'Unable to load email history.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    const timer = setTimeout(() => {
      fetchHistory(filters, controller.signal);
    }, filters.q ? 220 : 0);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [filters, fetchHistory]);

  const updateFilters = useCallback((patch) => {
    setFilters((prev) => ({
      ...prev,
      ...patch,
      page: patch.page !== undefined ? patch.page : 1,
    }));
  }, []);

  const resetFilters = useCallback(() => {
    setFilters({ ...DEFAULT_HISTORY_FILTERS, ...initialFilters });
  }, [initialFilters]);

  const refresh = useCallback(() => {
    fetchHistory(filters);
  }, [fetchHistory, filters]);

  const handleToggleFavorite = useCallback(
    async (draftId) => {
      setActionId(draftId);
      try {
        const updated = await toggleEmailHistoryFavorite(draftId);
        refresh();
        return updated;
      } finally {
        setActionId(null);
      }
    },
    [refresh]
  );

  const handleArchive = useCallback(
    async (draftId, isArchived = true) => {
      setActionId(draftId);
      try {
        const updated = await archiveEmailHistoryItem(draftId, isArchived);
        refresh();
        return updated;
      } finally {
        setActionId(null);
      }
    },
    [refresh]
  );

  const handleRestore = useCallback(
    async (draftId) => {
      setActionId(draftId);
      try {
        const restored = await restoreEmailHistoryItem(draftId);
        refresh();
        return restored;
      } finally {
        setActionId(null);
      }
    },
    [refresh]
  );

  const handleDuplicate = useCallback(
    async (draftId) => {
      setActionId(draftId);
      try {
        const clone = await duplicateEmailHistoryItem(draftId);
        refresh();
        return clone;
      } finally {
        setActionId(null);
      }
    },
    [refresh]
  );

  const handleDelete = useCallback(
    async (draftId, { permanent = false } = {}) => {
      setActionId(draftId);
      try {
        const res = await deleteEmailHistoryItem(draftId, { permanent });
        refresh();
        return res;
      } finally {
        setActionId(null);
      }
    },
    [refresh]
  );

  return {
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
  };
}
